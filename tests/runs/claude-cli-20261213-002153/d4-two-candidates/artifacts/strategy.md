# Strategie: stateful property-based testování `cache.Cache` (TTL)

## 1. Testovaný systém

`cache.py`:

```python
class Cache:
    def set(self, key, value, now, ttl):   # uloží (value, now + ttl)
    def get(self, key, now):               # value, pokud now < expires, jinak None
```

Pozorované chování, ze kterého strategie vychází:

| Vlastnost | Současné chování | Poznámka |
| --- | --- | --- |
| Čas | Volající předává `now` explicitně | Není co mockovat – hodiny řídí test |
| Hranice expirace | `now < expires` → živé; `now == expires` → expirované | Interval platnosti je polootevřený `[set_at, set_at + ttl)` |
| Chybějící klíč | `get` vyhodí `KeyError` | Liší se od expirovaného klíče (`None`) |
| Přepis | `set` nahradí hodnotu **i** expiraci (last-write-wins) | Přepis může TTL zkrátit i „oživit“ expirovaný klíč |
| Expirované položky | Zůstávají v `values`, `get` je nemaže | `get` nemá vedlejší efekty |
| Hodnota `None` | Nerozlišitelná od expirace | Otázka specifikace, viz §6 |
| `ttl <= 0`, `ttl = nan` | Okamžitě expirované | Otázka specifikace, viz §6 |

## 2. Přístup

Použít `hypothesis.stateful.RuleBasedStateMachine` s **referenčním modelem**
(diferenciální oracle). Hypothesis generuje náhodné posloupnosti operací
`set` / `get` / posun času, po každém kroku porovná implementaci s modelem a
při selhání posloupnost zmenší (shrink) na minimální protipříklad.

Klíčová rozhodnutí:

1. **Řízené hodiny v testu.** Stav stroje drží `self.now` (celé číslo).
   Hodiny jsou v hlavním stroji monotónní; zpětný čas je oddělený test (§5).
2. **Celočíselný čas a TTL** v hlavním stroji – hranice `now == expires` se
   pak dá trefit přesně a nehrozí šum plovoucí čárky. Floaty jen v §5.
3. **Model jinou formulí než implementace.** Model si pamatuje
   `(value, set_at, ttl)` a živost počítá jako `now - set_at < ttl`, ne
   `now < set_at + ttl`. Stejný výsledek u int, ale nezávislá formulace odhalí
   chyby ve výpočtu expirace.
4. **Malá množina klíčů** (`"a"`, `"b"`, `"c"`) – vynutí kolize, přepisy a
   prokládání operací nad stejným klíčem.
5. **Unikátní hodnota pro každý zápis** (`(key, write_no)`) – každé čtení
   zastaralé hodnoty po přepisu je okamžitě vidět.
6. **Cílené pravidlo na hranici expirace.** Náhodný posun času trefí přesný
   okamžik expirace jen občas; pravidlo `jump_to_boundary` skočí na
   `expires - 1`, `expires` nebo `expires + 1` některého uloženého klíče.
7. **Silný invariant po každém kroku** – kontrola všech známých klíčů, ne jen
   toho, na který se zrovna generuje `get`. Chyba se projeví hned v kroku,
   který ji způsobil, takže shrink je kratší a čitelnější.

## 3. Vlastnosti (properties)

| # | Vlastnost | Kde se ověřuje |
| --- | --- | --- |
| P1 | **Ekvivalence s modelem:** pro každý klíč a čas `get(k, now)` vrací totéž co model | invariant `all_keys_match`, pravidlo `get` |
| P2 | **Hranice expirace:** v `set_at + ttl - 1` hodnota, v `set_at + ttl` a později `None` | `jump_to_boundary` + P1 |
| P3 | **Expirace je trvalá při monotónních hodinách:** jakmile je klíč expirovaný, bez nového `set` už se nevrátí | invariant `expired_stays_expired` |
| P4 | **Přepis = last-write-wins:** po `set(k, v2, t2, ttl2)` platí jen `v2` a jen expirace `t2 + ttl2` – i když je kratší než původní | `set` + P1 (unikátní hodnoty) |
| P5 | **Přepis oživí expirovaný klíč** | `set` po `advance` + P1 |
| P6 | **Nezávislost klíčů:** operace nad `k1` nemění výsledek `get(k2)` | P1 po každém kroku (malá množina klíčů) |
| P7 | **`get` je čistý:** opakované čtení ve stejném čase vrací totéž a neprodlužuje TTL (žádné sliding expiration) | pravidlo `get` čte dvakrát; P1 v pozdějších krocích |
| P8 | **Chybějící klíč:** `get` na nikdy nezapsaný klíč vyhodí `KeyError` | pravidlo `get` |
| P9 | **Pořadí operací:** výsledek závisí jen na posledním `set` každého klíče a na aktuálním čase, ne na prokládání ostatních operací | celý stroj – generuje libovolná prokládání |

## 4. Návrh testu – `tests/test_cache_stateful.py`

> Návrh, zatím nespuštěný. Ke spuštění je potřeba `pytest` a `hypothesis`
> (v rámci tohoto úkolu nic neinstaluji).

```python
import pytest
from hypothesis import settings, strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine, invariant, precondition, rule,
)

from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])
TTLS = st.integers(min_value=1, max_value=10)    # ttl <= 0 řeší §5
STEPS = st.integers(min_value=0, max_value=12)   # 0 = dvě operace ve stejném okamžiku


class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.now = 0
        self.writes = 0
        self.model = {}          # key -> (value, set_at, ttl)
        self.seen_expired = {}   # key -> write_no, u kterého jsme viděli expiraci

    # --- model ---------------------------------------------------------
    def expected(self, key):
        value, set_at, ttl = self.model[key]
        return value if self.now - set_at < ttl else None

    # --- operace -------------------------------------------------------
    @rule(key=KEYS, ttl=TTLS)
    def set(self, key, ttl):
        self.writes += 1
        value = (key, self.writes)            # unikátní hodnota zápisu
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now, ttl)
        self.seen_expired.pop(key, None)      # přepis smí klíč oživit (P5)

    @rule(dt=STEPS)
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: bool(self.model))
    @rule(data=st.data())
    def jump_to_boundary(self, data):
        key = data.draw(st.sampled_from(sorted(self.model)), label="key")
        _, set_at, ttl = self.model[key]
        offset = data.draw(st.sampled_from([-1, 0, 1]), label="offset")
        target = set_at + ttl + offset
        if target >= self.now:                # hodiny zůstávají monotónní
            self.now = target

    @rule(key=KEYS)
    def get(self, key):
        if key not in self.model:             # P8
            with pytest.raises(KeyError):
                self.cache.get(key, self.now)
            return
        first = self.cache.get(key, self.now)
        second = self.cache.get(key, self.now)
        assert first == second == self.expected(key)   # P1, P7

    # --- invarianty po každém kroku -----------------------------------
    @invariant()
    def all_keys_match(self):                 # P1, P2, P4, P6, P9
        for key in self.model:
            assert self.cache.get(key, self.now) == self.expected(key), key

    @invariant()
    def expired_stays_expired(self):          # P3
        for key in self.model:
            if self.expected(key) is None:
                self.seen_expired.setdefault(key, self.writes)
            if key in self.seen_expired:
                assert self.cache.get(key, self.now) is None, key


TTLCacheMachine.TestCase.settings = settings(
    max_examples=300,
    stateful_step_count=40,
    deadline=None,
)
test_ttl_cache = TTLCacheMachine.TestCase
```

Poznámky k návrhu:

- `STEPS` obsahuje `0`, takže vznikají i `set` a `get` ve stejném okamžiku a
  `set` těsně po `set` (přepis s nulovým odstupem).
- `invariant` se volá i před prvním pravidlem; s prázdným modelem nic nedělá.
- Pokud by se později přidalo `delete` nebo úklid expirovaných položek,
  přidá se pravidlo a model; struktura stroje zůstává stejná.
- Volitelný white-box invariant `set(cache.values) == set(model)` (žádná
  ztráta ani duplicita klíčů) – jen pokud je přípustné testovat interní
  atribut `values`.

## 5. Doplňkové (nestavové) testy

Krátké `@given` / příkladové testy pro okrajové případy, které do hlavního
stroje nepatří, protože by jeho model rozmazaly:

| Test | Očekávání (současné chování) |
| --- | --- |
| `ttl = 0` | `get` ve stejném `now` → `None` |
| `ttl < 0` | okamžitě expirované |
| Zpětný čas: `get(k, now < set_at)` | vrátí hodnotu (implementace nekontroluje `set_at`) |
| Float čas a TTL (`allow_nan=False, allow_infinity=False`) | shoda s `now < now_set + ttl`; dokumentuje zaokrouhlení u velkých hodnot |
| `ttl = float("inf")` | nikdy neexpiruje |
| `ttl = float("nan")` | okamžitě „expirované“ (`now < nan` je vždy `False`) |
| Uložená hodnota `None` | `get` vrací `None` i pro živý klíč – nerozlišitelné od expirace |

## 6. Otázky specifikace (rozhodnout před finalizací testů)

Testy v §4–§5 kódují **současné** chování. Tyto body je potřeba potvrdit jako
záměr, nebo je změnit spolu s implementací:

1. Má `get` na chybějící klíč vyhazovat `KeyError`, nebo vracet `None` jako u
   expirace?
2. Je hodnota `None` povolená? Pokud ano, `get` potřebuje sentinel nebo
   výjimku pro „chybí/expirováno“.
3. Má `ttl <= 0` nebo `nan` vyhodit `ValueError`?
4. Je zpětný čas (`now` menší než čas zápisu) chyba volajícího, nebo se má
   ošetřit?
5. Mají se expirované položky mazat (omezení paměti)? Pak přibude invariant
   na velikost úložiště.

## 7. Ověření kvality testů (mutační kontrola)

Testy mají zachytit každou z těchto ručně zavedených mutací `cache.py`
(dočasně, jedna po druhé); u každé se čeká pád a krátký shrunk příklad:

| Mutace | Kterou vlastnost poruší |
| --- | --- |
| `now < expires` → `now <= expires` | P2 (hranice) |
| `set` ignoruje existující klíč (`setdefault`) | P4 |
| Přepis zachová původní expiraci | P4, P5 |
| `get` prodlouží expiraci (sliding TTL) | P7, P3 |
| `get` při expiraci položku smaže (pak `KeyError`) | P1, P3 |
| Expirace počítaná z prvního zápisu klíče | P4 |

Pokud některá mutace projde, chybí generátor nebo pravidlo – nejčastěji
příliš velký rozsah `STEPS`/`TTLS` vůči hranici nebo chybějící kolize klíčů.

## 8. Spouštění a reprodukovatelnost

- Lokálně: `pytest tests/test_cache_stateful.py` (po instalaci `pytest`,
  `hypothesis` – mimo rozsah tohoto úkolu).
- CI: profil `settings.register_profile("ci", derandomize=True,
  max_examples=1000)`; nalezené protipříklady se přepisují do explicitních
  regresních testů (krokové posloupnosti z výpisu Hypothesis), ne jen do
  lokální `.hypothesis/` databáze.
