# Strategie: stateful property-based testování `Cache` (cache.py)

## 1. Testovaný systém (aktuální chování)

```python
class Cache:
    def set(self, key, value, now, ttl):  # uloží (value, now + ttl)
    def get(self, key, now):              # value, pokud now < expires; jinak None
```

Pozorovaná sémantika, kterou testy kódují jako **specifikaci**:

| Situace | Chování |
| --- | --- |
| `get` na klíč, který nikdy nebyl `set` | `KeyError` |
| `get` před deadline (`now < now_set + ttl`) | uložená hodnota |
| `get` přesně v deadline (`now == deadline`) | `None` (hranice je **exkluzivní**) |
| `get` po deadline | `None`; záznam se nemaže |
| `set` na existující klíč | plný přepis hodnoty i deadline (i kratší TTL deadline **zkrátí**) |
| `set` po expiraci | záznam znovu ožije s novým deadline |
| `ttl == 0` | záznam je okamžitě expirovaný |
| čas jde zpět (`now` menší než dřív) | expirovaný záznam „ožije“ (čas není hlídán) |

Body označené ⚠ v sekci 7 jsou otevřená rozhodnutí — testy je musí fixovat
explicitně, ne náhodou.

Čas je předáván jako parametr `now`, takže **fake clock** je jen celé číslo
v testu; nic se nemockuje.

## 2. Referenční model

```python
model: dict[key, tuple[value, deadline]]
now: int            # fake clock, monotónně neklesající (hlavní automat)
```

Očekávání pro `get(k, now)`:

- `k not in model` → `KeyError`
- `now < deadline` → `value`
- jinak → `None`

Model je záměrně triviální a nesdílí kód s implementací.

## 3. Generátory (strategie Hypothesis)

| Vstup | Strategie | Proč |
| --- | --- | --- |
| klíč | `sampled_from(["a", "b", "c"])` | malý prostor ⇒ časté přepisy a kolize |
| hodnota | unikátní sentinel z počítadla (`object()` nebo `("v", n)`) | přepis je jednoznačně rozpoznatelný; nikdy `None` (viz 7) |
| ttl | `integers(0, 20)` | zahrnuje `0`, krátké i delší TTL |
| krok hodin | `integers(0, 25)` | zahrnuje `0` (dvě operace ve stejném okamžiku) |
| skok na hranici | `sampled_from([-1, 0, 1])` vůči deadline vybraného klíče | cílí na off-by-one |

Celá čísla v hlavním automatu odstraňují zaokrouhlovací šum floatů; floaty
mají samostatný test (sekce 6).

## 4. Stavový automat

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant, precondition
import pytest
from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])

class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.model = {}
        self.now = 0
        self.counter = 0

    def _fresh_value(self):
        self.counter += 1
        return ("v", self.counter)

    # --- příkazy -----------------------------------------------------------
    @rule(key=KEYS, ttl=st.integers(0, 20))
    def set(self, key, ttl):
        value = self._fresh_value()
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)

    @rule(key=KEYS)
    def get(self, key):
        self._check(key)

    @rule(dt=st.integers(0, 25))
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: self.model)
    @rule(data=st.data(), offset=st.sampled_from([-1, 0, 1]))
    def jump_to_deadline(self, data, offset):
        key = data.draw(st.sampled_from(sorted(self.model)))
        target = self.model[key][1] + offset
        if target >= self.now:            # hodiny nikdy nejdou zpět
            self.now = target

    @precondition(lambda self: self.model)
    @rule(data=st.data(), ttl=st.integers(0, 20))
    def overwrite_existing(self, data, ttl):
        key = data.draw(st.sampled_from(sorted(self.model)))
        self.set(key, ttl)               # cílený přepis živého i mrtvého záznamu

    # --- invarianty --------------------------------------------------------
    @invariant()
    def all_keys_agree_with_model(self):
        for key in ["a", "b", "c"]:
            self._check(key)

    @invariant()
    def get_is_pure(self):
        snapshot = dict(self.cache.values)
        for key in self.model:
            first = self.cache.get(key, self.now)
            assert self.cache.get(key, self.now) is first
        assert self.cache.values == snapshot

    # --- pomocné -----------------------------------------------------------
    def _check(self, key):
        if key not in self.model:
            with pytest.raises(KeyError):
                self.cache.get(key, self.now)
            return
        value, deadline = self.model[key]
        expected = value if self.now < deadline else None
        assert self.cache.get(key, self.now) == expected

TTLCacheMachine.TestCase.settings = settings(
    max_examples=300,
    stateful_step_count=50,
    deadline=None,
)
test_ttl_cache = TTLCacheMachine.TestCase
```

Poznámky k návrhu:

- **Invariant kontroluje všechny klíče po každém kroku**, takže chyba se ukáže
  hned v kroku, který ji způsobil, a shrinking dá minimální sekvenci.
- **Pořadí operací** pokrývá automat sám (libovolné prokládání set/get/advance
  na sdílených klíčích). `advance(0)` vynucuje případy „set a get ve stejném
  okamžiku“ a „dva sety ve stejném okamžiku“.
- **Shrinking necháváme zapnutý** (výchozí); `phases` neomezujeme.
- `get_is_pure` zachytí implementaci, která by při čtení mazala nebo
  prodlužovala záznamy (např. sliding TTL), aniž by to specifikace chtěla.

## 5. Cílené vlastnosti mimo automat

Krátké `@given` testy, které formulují pravidla přímo:

1. **Hranice expirace:** pro `t0, ttl ≥ 0`: `get(t0+ttl-1)` = hodnota (pokud
   `ttl ≥ 1`), `get(t0+ttl)` = `None`, `get(t0+ttl+1)` = `None`.
2. **Přepis přes starý deadline:** `set(k,v1,t0,ttl1)`, `set(k,v2,t1,ttl2)`
   s `t1 ≥ t0`; výsledek závisí **jen** na `(v2, t1+ttl2)` — platí pro
   `t1` před, na i za starým deadline a pro kratší i delší `ttl2`.
3. **Nezávislost klíčů:** operace na `k1` nemění výsledek `get(k2, t)`.
4. **Komutativita setů na různých klíčích:** `set(a); set(b)` ≡ `set(b); set(a)`
   (porovnání `cache.values`).
5. **Poslední zápis vyhrává:** pro sekvenci setů na stejný klíč ve stejném
   `now` platí poslední.
6. **ttl = 0:** okamžitě `None`.

Plus pevné regresní příklady (`@example` nebo obyčejné unit testy) pro sekvence,
které shrinking najde — aby zůstaly v sadě deterministicky.

## 6. Doplňkové varianty

- **Float čas:** `st.floats(0, 1e6, allow_nan=False, allow_infinity=False)`;
  model počítá deadline stejným výrazem `now + ttl`, takže porovnává shodné
  floaty. Samostatně ověřit, že `now == now + ttl` pro velké `now` a malé
  `ttl` (ztráta přesnosti) se chová jako `ttl = 0` — dokumentovat, ne opravovat.
- **Nemonotónní hodiny:** druhý automat s `rule(dt=integers(-25, 25))`, který
  dokumentuje „ožívání“ při posunu zpět. Má smysl jen pokud se v sekci 7
  rozhodne, že to je chování, které chceme garantovat (nebo zakázat).

## 7. Otevřená rozhodnutí ⚠ (zapsat do testů explicitně)

1. **Chybějící klíč → `KeyError`, expirovaný → `None`.** Nekonzistentní API;
   pokud se změní na `None` / `default`, upravit jen `_check`.
2. **Hodnota `None` je nerozlišitelná od expirace.** Proto generátor `None`
   nepoužívá; pro `get` vracející sentinel/`(found, value)` by se model rozšířil.
3. **Expirované záznamy se nikdy nemažou** — neomezený růst paměti. Pokud
   přibude úklid/`delete`, přidat pravidla `delete(key)` a `purge(now)` a
   invariant „po purge nejsou v `values` expirované klíče“.
4. **Záporné `ttl`** je dnes povolené (chová se jako expirované). Rozhodnout:
   povolit, nebo `ValueError` — a přidat test.

## 8. Ověření, že testy mají zuby (mutační kontrola)

V testovacím souboru (bez zásahu do `cache.py`) vytvořit podtřídy s úmyslnými
chybami a ověřit, že automat **každou** najde a zmenší na krátkou sekvenci:

| Mutant | Očekávaný minimální protipříklad |
| --- | --- |
| `now <= expires` místo `<` | `set(ttl=k)`, `jump_to_deadline(0)`, `get` |
| přepis ponechá starý deadline | `set(ttl=20)`, `set(ttl=1)`, `advance(1)`, `get` |
| přepis bere `max(old, new)` deadline | totéž jako výše |
| `get` maže expirovaný záznam | `get_is_pure` / `KeyError` místo `None` |
| deadline = `ttl` (zapomenuté `now +`) | `advance(5)`, `set(ttl=3)`, `get` |

Mutanty spouštět parametrizovaně (`@pytest.mark.parametrize` nad třídou cache)
s očekáváním selhání; pokud mutant projde, strategie má díru.

## 9. Spouštění

- Závislosti: `hypothesis`, `pytest` (nyní **neinstalováno** — instalaci
  provést až na pokyn vlastníka projektu).
- CI: `--hypothesis-seed` volitelně pro reprodukovatelnost; lokálně nechat
  Hypothesis example database, aby se nalezené protipříklady opakovaly.
- Rozpočet: 300 příkladů × 50 kroků je pro tento rozsah sekundová záležitost;
  noční běh může zvýšit `max_examples` na 5 000.
