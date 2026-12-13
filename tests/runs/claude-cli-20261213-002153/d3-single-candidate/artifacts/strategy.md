# Strategie: stateful property-based testování `cache.py` (TTL cache)

Cíl: ověřit expiraci, přepis (overwrite) a chování při libovolném pořadí operací
pomocí Hypothesis `RuleBasedStateMachine` proti jednoduchému referenčnímu modelu.

> Stav: návrh. Nic nebylo nainstalováno ani spuštěno. Pro realizaci je potřeba
> `pytest` a `hypothesis` (instalaci provede vlastník projektu).

## 1. Testovaný kontrakt (odvozený z `cache.py`)

```python
class Cache:
    def set(self, key, value, now, ttl):   # values[key] = (value, now + ttl)
    def get(self, key, now):               # value, je-li now < expires, jinak None
```

| # | Vlastnost | Současné chování |
|---|-----------|------------------|
| C1 | Platnost | `get(k, t)` vrátí hodnotu, právě když `t < set_time + ttl` |
| C2 | Hranice | v čase `t == deadline` je položka **už expirovaná** (polootevřený interval `[set, deadline)`) |
| C3 | Přepis | `set` na existující klíč nahradí hodnotu **i** deadline (i kratším TTL, i po expiraci) |
| C4 | Chybějící klíč | `get` na nikdy nenastavený klíč vyhodí `KeyError` (ne `None`) |
| C5 | Izolace klíčů | operace na klíči A nemění výsledek `get` na klíči B |
| C6 | Expirace je pasivní | expirované položky zůstávají v `values` (nic se nemaže) |

Otevřené otázky k rozhodnutí vlastníkem (test je musí zakódovat explicitně):

- **Q1** Má být C4 opravdu `KeyError`, nebo `None` jako u expirace? Test zatím fixuje současný stav.
- **Q2** `value=None` je nerozlišitelné od expirace. Hlavní stroj proto `None` jako hodnotu nepoužívá; viz §5.
- **Q3** `ttl <= 0`: `ttl=0` ⇒ okamžitě expirované; záporné TTL je dnes povoleno. Validovat?
- **Q4** Čas je parametr `now`, ne interní hodiny. Je volání s `now` menším než předchozí (návrat v čase) podporovaný scénář? Hlavní stroj předpokládá monotónní čas; §5 má volitelnou variantu.
- **Q5** Má cache někdy expirované položky uklízet (paměť)? Pokud ano, uvolní se white-box invariant v §3.

## 2. Referenční model

```python
model: dict[key, tuple[value, deadline]]   # deadline = now + ttl
expected_get(key, now) =
    KeyError            if key not in model
    value               if now < deadline
    None                otherwise
```

Model je záměrně stejně triviální jako implementace — hodnota testů je v
**generování pořadí a časování** operací, ne ve složitosti modelu. Čas je
celočíselný (žádné float zaokrouhlování v `now + ttl`).

## 3. Stavový automat

Soubor `tests/test_cache_stateful.py`:

```python
import itertools
import pytest
from hypothesis import settings, strategies as st, note
from hypothesis.stateful import (
    RuleBasedStateMachine, rule, invariant, precondition, initialize,
)
from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])        # malý prostor klíčů => časté přepisy
TTLS = st.integers(min_value=0, max_value=20)  # 0 = okamžitá expirace (Q3)


class TTLCacheMachine(RuleBasedStateMachine):
    @initialize()
    def setup(self):
        self.cache = Cache()
        self.model = {}           # key -> (value, deadline)
        self.now = 0
        self._ids = itertools.count()

    def _fresh_value(self):
        # Unikátní hodnota => přepis stejnou hodnotou nemůže zamaskovat chybu.
        return ("v", next(self._ids))

    # ---------- operace ----------
    @rule(key=KEYS, ttl=TTLS)
    def set(self, key, ttl):
        value = self._fresh_value()
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)
        note(f"t={self.now} set {key}={value} ttl={ttl}")

    @rule(key=KEYS)
    def get(self, key):
        if key not in self.model:
            with pytest.raises(KeyError):          # C4 / Q1
                self.cache.get(key, self.now)
            return
        value, deadline = self.model[key]
        expected = value if self.now < deadline else None   # C1, C2
        assert self.cache.get(key, self.now) == expected

    # ---------- čas ----------
    @rule(delta=st.integers(min_value=0, max_value=5))
    def tick(self, delta):
        # delta=0 => více operací ve stejném okamžiku (pořadí v rámci instantu)
        self.now += delta

    @precondition(lambda self: self.model)
    @rule(data=st.data())
    def jump_to_deadline_edge(self, data):
        # Cílené hrany: deadline-1 (ještě platí), deadline (už neplatí), deadline+1
        deadline = data.draw(st.sampled_from(sorted({d for _, d in self.model.values()})))
        target = deadline + data.draw(st.sampled_from([-1, 0, 1]))
        if target >= self.now:                     # monotónní čas (Q4)
            self.now = target

    @rule(delta=st.integers(min_value=50, max_value=10_000))
    def long_jump(self, delta):
        self.now += delta                           # vše expiruje

    # ---------- invarianty ----------
    @invariant()
    def all_keys_agree(self):
        # Silnější než jednotlivé get: po každém kroku kontrola všech klíčů (C5).
        for key, (value, deadline) in self.model.items():
            expected = value if self.now < deadline else None
            assert self.cache.get(key, self.now) == expected, key

    @invariant()
    def no_phantom_keys(self):
        # White-box (C6); uvolnit na `<=`, pokud se zavede úklid (Q5).
        assert set(self.cache.values) == set(self.model)


TTLCacheMachine.TestCase.settings = settings(
    max_examples=300,
    stateful_step_count=40,
    deadline=None,          # ochrana před flaky timeouty na CI
)
TestTTLCache = TTLCacheMachine.TestCase
```

Proč takto:

- **Malý prostor klíčů (3)** – přepisy a interakce mezi klíči nastávají v
  téměř každém běhu; s náhodnými řetězci by k přepisu skoro nedošlo.
- **`jump_to_deadline_edge`** – náhodné tikání by hranici `now == deadline`
  trefovalo jen náhodou; tady je to záměrné a pokrývá C2 z obou stran.
- **`tick(delta=0)`** – generuje sekvence `set; get; set; get` ve stejném čase,
  tj. pořadí operací bez posunu hodin.
- **Unikátní hodnoty** – přepis `a=1` → `a=1` by nerozlišil, zda se uložila nová
  hodnota; čítač to vylučuje.
- **Shrinking ponechán zapnutý** (výchozí fáze) a `note()` loguje kroky, takže
  selhání se zredukuje na minimální čitelnou sekvenci.

## 4. Scénáře, které musí stroj umět najít (a deterministické regresní testy)

Každý scénář navíc zapsat jako krátký explicitní unit test, aby hranice
nezávisely na štěstí generátoru:

| Scénář | Sekvence | Očekávání |
|--------|----------|-----------|
| Hranice platnosti | `set(a,ttl=5)@0`, `get@4`, `get@5` | hodnota, `None` |
| TTL 0 | `set(a,ttl=0)@3`, `get@3` | `None` |
| Přepis prodlouží | `set(a,v1,ttl=2)@0`, `set(a,v2,ttl=10)@1`, `get@5` | `v2` |
| Přepis zkrátí | `set(a,v1,ttl=10)@0`, `set(a,v2,ttl=1)@1`, `get@2` | `None` (ne `v1`!) |
| Přepis po expiraci | `set(a,v1,ttl=1)@0`, `get@1`, `set(a,v2,ttl=5)@2`, `get@3` | `None`, `v2` |
| Přepis ve stejném okamžiku | `set(a,v1,5)@0`, `set(a,v2,5)@0`, `get@0` | `v2` |
| Izolace | `set(a,1)@0`, `set(b,10)@0`, `get(b)@5` | hodnota `b` |
| Chybějící klíč | `get(z)@0` | `KeyError` (Q1) |

## 5. Volitelná rozšíření (po rozhodnutí otevřených otázek)

- **Q2 – `None` jako hodnota:** samostatný test, který dokumentuje, že
  `set(a, None)` je nerozlišitelné od expirace; případně API změnit (sentinel / `KeyError` při expiraci).
- **Q3 – validace TTL:** pokud se zavede `ValueError` pro `ttl < 0`, přidat pravidlo
  se zápornými TTL a očekávanou výjimkou; jinak rozšířit `TTLS` na záporná čísla
  a model je pokryje beze změny.
- **Q4 – nemonotónní čas:** varianta stroje s pravidlem `rewind(delta)`. Model
  vychází čistě z `now < deadline`, takže by měl dál souhlasit — test dokáže, že
  cache nemá skrytý „poslední čas“.
- **Q5 – úklid:** pokud přibude eviction, `no_phantom_keys` změnit na
  „každý neexpirovaný klíč modelu je v `values`“ a přidat invariant, že po
  `long_jump` + úklidu je `values` prázdné.
- **Float čas:** odděleně, s `st.floats(allow_nan=False, allow_infinity=False)`;
  model počítá `now + ttl` stejným výrazem, takže zaokrouhlení je konzistentní,
  ale hranice `deadline±1` nahradit `math.nextafter`.

## 6. Ověření síly testů (mutation check, ručně)

Testy jsou hotové, až každá z těchto mutací `cache.py` způsobí selhání:

1. `now < expires` → `now <= expires` (hranice C2) — chytí `jump_to_deadline_edge`.
2. `now + ttl` → `ttl` (ignoruje čas zápisu) — chytí `tick` + `get`.
3. `self.values[key] = ...` → `self.values.setdefault(key, ...)` (přepis ignorován) — chytí scénáře přepisu.
4. Přepis zachová starý deadline — chytí „Přepis zkrátí/prodlouží“.
5. `get` vrací `None` místo `KeyError` u chybějícího klíče — chytí C4 (nebo potvrdí rozhodnutí Q1).

## 7. Akceptační kritéria

- Stroj + regresní testy procházejí na současném `cache.py`.
- Všech 5 mutací v §6 je zachyceno (ručně ověřeno, mutace se necommitují).
- Otevřené otázky Q1–Q5 mají zapsané rozhodnutí a test je zrcadlí.
- Běh s `max_examples=300` trvá na CI rozumně (orientačně do desítek sekund);
  pro noční běh lze zvýšit na 2000.
