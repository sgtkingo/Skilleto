# Strategie: stateful property-based testování `Cache` (TTL)

Cíl: Hypothesis `RuleBasedStateMachine` generuje náhodné sekvence operací
`set` / `get` / posun času nad skutečnou `cache.Cache` a nad jednoduchým
referenčním modelem a po každém kroku porovná výsledky. Pokrývá expiraci,
přepis klíče a pořadí operací.

> Stav: návrh. Kód níže nebyl spuštěn (Hypothesis ani pytest jsem neinstaloval
> ani neověřoval jejich přítomnost). Předpoklad: `hypothesis` + `pytest` jsou
> dev-závislosti projektu.

## 1. Testovaný kód a odvozená specifikace

```python
class Cache:
    def set(self, key, value, now, ttl): self.values[key] = (value, now + ttl)
    def get(self, key, now):
        value, expires = self.values[key]
        return value if now < expires else None
```

Pozorované chování, které model zrcadlí:

| # | Vlastnost | Současné chování |
|---|-----------|------------------|
| S1 | Platnost | `get(k, t)` vrátí hodnotu, pokud `t < set_time + ttl` |
| S2 | Hranice | v čase přesně `set_time + ttl` je položka **už expirovaná** (polootevřený interval `[now, now+ttl)`) |
| S3 | Přepis | `set` stejného klíče nahradí hodnotu **i** expiraci (poslední zápis vyhrává, TTL se neprodlužuje, ale resetuje) |
| S4 | Neznámý klíč | `get` klíče, který nikdy nebyl nastaven → `KeyError` |
| S5 | Expirovaný klíč | vrací `None`, položka se neodstraňuje (žádná lazy eviction) |
| S6 | Nezávislost klíčů | operace na klíči `a` neovlivní klíč `b` |
| S7 | `get` je čistý | opakovaný `get` ve stejném čase vrací totéž; `get` nemění stav |

### Otevřená rozhodnutí (vyjasnit před zafixováním testů)

Tyto body model **explicitně parametrizuje**, aby šlo spec změnit na jednom místě:

1. **`None` jako hodnota vs. „expirováno“** – `set(k, None, …)` je od expirace
   nerozlišitelné. Doporučení: buď zakázat `None` jako hodnotu, nebo vracet
   sentinel / vyhazovat `KeyError` i pro expirované. Do rozhodnutí generovat
   hodnoty **bez `None`** a mít samostatný xfail test, který nejednoznačnost dokumentuje.
2. **Missing vs. expired** – `KeyError` pro neznámý klíč, ale `None` pro
   expirovaný je nekonzistentní. Model to zatím kopíruje (`MISSING_RAISES = True`).
3. **`ttl <= 0`** – dnes vytvoří okamžitě expirovanou položku. Povolit, nebo
   `ValueError`? Model zatím povoluje (je to užitečný hraniční případ).
4. **Nemonotónní čas** – API přijímá `now` zvenku, takže volající může jít
   „zpět“. Při návratu v čase se expirovaná položka „oživí“. Hlavní automat
   drží čas monotónní; samostatný automat (sekce 5) testuje i skoky zpět.

## 2. Referenční model

```python
model: dict[key, tuple[value, expires_at]]   # stejná sémantika, záměrně triviální
clock: int                                   # logický čas, nikdy reálný
```

Čas je **celočíselný a logický** (žádné `time.time()`, žádné floaty) – testy jsou
deterministické, shrinkování dává čitelné protipříklady a hranice `==` se dá
trefit přesně.

## 3. Generátory (strategie dat)

| Data | Strategie | Proč |
|------|-----------|------|
| klíče | `st.sampled_from(["a", "b", "c"])` | malá doména ⇒ časté kolize ⇒ přepisy a interakce klíčů |
| hodnoty | `st.integers()` (bez `None`, viz rozhodnutí 1) | hodnoty musí jít porovnat `==` |
| ttl | `st.one_of(st.just(0), st.just(1), st.integers(2, 20), st.integers(-3, -1))` | hranice 0/1 + záporné; malé hodnoty, aby posuny času expiraci skutečně překračovaly |
| posun času | `st.integers(0, 25)` | 0 = „více operací ve stejném okamžiku“ |

Navíc **cílený posun na hranici**: pravidlo, které posune čas přesně na
`expires_at` (resp. `expires_at - 1`) náhodně vybraného živého klíče. Bez něj by
Hypothesis hranici S2 trefovala jen náhodou.

## 4. Stavový automat

```python
# tests/test_cache_stateful.py
import pytest
from hypothesis import settings, strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine, rule, precondition, invariant, initialize, Bundle,
)
from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])
VALUES = st.integers()
TTLS = st.one_of(st.just(0), st.just(1), st.integers(2, 20), st.integers(-3, -1))
STEPS = st.integers(0, 25)

MISSING_RAISES = True        # rozhodnutí 2


class CacheMachine(RuleBasedStateMachine):
    @initialize()
    def init(self):
        self.cache = Cache()
        self.model = {}          # key -> (value, expires_at)
        self.clock = 0

    # --- pomocné -----------------------------------------------------------
    def expected(self, key):
        if key not in self.model:
            return "MISSING"
        value, exp = self.model[key]
        return value if self.clock < exp else None

    def check_get(self, key):
        exp = self.expected(key)
        if exp == "MISSING":
            if MISSING_RAISES:
                with pytest.raises(KeyError):
                    self.cache.get(key, self.clock)
            return
        assert self.cache.get(key, self.clock) == exp, (
            f"key={key!r} clock={self.clock} model={self.model}"
        )

    # --- operace -----------------------------------------------------------
    @rule(key=KEYS, value=VALUES, ttl=TTLS)
    def set(self, key, value, ttl):
        self.cache.set(key, value, self.clock, ttl)
        self.model[key] = (value, self.clock + ttl)   # S3: přepis hodnoty i expirace

    @rule(key=KEYS)
    def get(self, key):
        self.check_get(key)

    @rule(key=KEYS)
    def get_twice_same_instant(self, key):           # S7
        if key in self.model:
            first = self.cache.get(key, self.clock)
            assert self.cache.get(key, self.clock) == first

    @rule(step=STEPS)
    def advance(self, step):
        self.clock += step

    @precondition(lambda self: any(exp > self.clock for _, exp in self.model.values()))
    @rule(data=st.data(), offset=st.sampled_from([-1, 0]))
    def jump_to_expiry_boundary(self, data, offset):  # S2 cíleně
        live = sorted(k for k, (_, exp) in self.model.items() if exp > self.clock)
        key = data.draw(st.sampled_from(live))
        target = self.model[key][1] + offset
        self.clock = max(self.clock, target)           # čas zůstává monotónní
        self.check_get(key)

    # --- invarianty (po každém kroku) -------------------------------------
    @invariant()
    def all_keys_agree(self):                          # S1, S5, S6
        for key in ["a", "b", "c"]:
            self.check_get(key)

    @invariant()
    def no_phantom_keys(self):
        assert set(self.cache.values) == set(self.model)


CacheMachine.TestCase.settings = settings(
    max_examples=300, stateful_step_count=50, deadline=None,
)
TestCacheStateful = CacheMachine.TestCase
```

Poznámka: invariant `no_phantom_keys` sahá do interního `values`. Pokud se
implementace změní (např. na lazy eviction), invariant odstranit – veřejné
chování hlídá `all_keys_agree`.

## 5. Doplňkové testy

**a) Nemonotónní čas (rozhodnutí 4)** – podtřída `CacheMachine` s pravidlem
`rewind(step)` (`self.clock = max(0, self.clock - step)`). Se současnou
implementací model projde (oživení po návratu v čase je konzistentní s
`now < expires`). Pokud se spec rozhodne pro „expirace je trvalá“, test
selže a ukáže přesnou sekvenci.

**b) Explicitní příklady pro hranice** (`@example` / obyčejné unit testy, ať
regrese nezávisí na štěstí generátoru):

| Scénář | Očekávání |
|--------|-----------|
| `set(k,1,now=0,ttl=5)`, `get(k,4)` | `1` |
| `set(k,1,now=0,ttl=5)`, `get(k,5)` | `None` (S2) |
| `set(k,1,0,5)`, `set(k,2,3,5)`, `get(k,6)` | `2` – přepis resetuje TTL (S3) |
| `set(k,1,0,10)`, `set(k,2,3,1)`, `get(k,5)` | `None` – přepis může TTL i **zkrátit** |
| `set(k,1,0,0)`, `get(k,0)` | `None` (ttl=0) |
| `set(k,1,0,5)`, `get(k,10)`, `set(k,2,10,5)`, `get(k,12)` | `2` – oživení přepisem po expiraci |
| `get("nikdy", 0)` | `KeyError` (S4) |
| `set(k,None,0,5)`, `get(k,1)` | xfail – nejednoznačné (rozhodnutí 1) |

**c) Pořadí operací ve stejném okamžiku** – pokrývá `advance(0)`; přidat
`@example` se dvěma `set` stejného klíče v jednom `clock` (vyhrává druhý).

## 6. Spuštění a CI

```text
pytest tests/test_cache_stateful.py                         # běžně (300 příkladů)
pytest tests/test_cache_stateful.py --hypothesis-seed=0     # reprodukce
HYPOTHESIS_PROFILE=ci → settings.register_profile("ci", max_examples=2000)
```

- Databázi `.hypothesis/` necommitovat, ale cachovat v CI – nalezené
  protipříklady se pak přehrají jako první.
- Každý shrinknutý protipříklad z CI převést na `@example` / unit test (sekce 5b).

## 7. Kontrola, že testy něco chytají (mutační sanity check)

Ručně zavést tyto chyby do `cache.py` a ověřit, že automat každou najde:

| Mutace | Kterou vlastnost má chytit |
|--------|----------------------------|
| `now < expires` → `now <= expires` | S2 (díky `jump_to_expiry_boundary`) |
| `set` nepřepíše existující klíč | S3 |
| `set` při přepisu zachová starou expiraci | S3 |
| `get` maže expirované položky | `no_phantom_keys` / S4 vs. S5 |
| expirace počítaná jako `now - ttl` | S1 |
| sdílená expirace pro všechny klíče | S6 |

Pokud některá mutace projde, zpřísnit generátory (menší ttl, cílené posuny),
ne snižovat počet invariantů.
