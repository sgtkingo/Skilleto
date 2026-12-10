# Strategie: stateful property-based testy pro TTL cache (`cache.py`)

## 1. Testovaný systém

```python
class Cache:
    def set(self, key, value, now, ttl)   # uloží (value, now + ttl)
    def get(self, key, now)               # value pokud now < expires, jinak None
```

Čas se předává explicitně parametrem `now`, takže „fake clock“ je jen celé číslo
držené testem. Žádné mockování `time` není potřeba.

## 2. Kontrakt, proti kterému testujeme (nutno potvrdit)

Testy porovnávají cache s nezávislým modelem, takže kontrakt musí být jednoznačný.
Navrhované znění:

| # | Pravidlo | Současný `cache.py` |
|---|----------|---------------------|
| K1 | Záznam je platný na polootevřeném intervalu `[t_set, t_set + ttl)`. | ✅ (`now < expires`) |
| K2 | `get` po uplynutí deadline vrací „miss“ (`None`). | ✅ |
| K3 | `get` na nikdy nevložený klíč vrací také „miss“ (`None`), nevyhazuje výjimku. | ❌ vyhodí `KeyError` |
| K4 | Expirovaný klíč a chybějící klíč se navenek chovají stejně. | ❌ (`None` vs. `KeyError`) |
| K5 | `set` na existující klíč (platný i expirovaný) nahradí hodnotu **i deadline** podle nového `now + ttl`. | ✅ |
| K6 | `ttl <= 0` znamená okamžitou expiraci (záznam nikdy není viditelný). | ✅ implicitně, netestováno |
| K7 | Čas je monotónní: test nikdy nevolá operaci s menším `now` než předchozí. | předpoklad testu |
| K8 | Klíče jsou nezávislé: operace na `a` nemění výsledek `get(b)`. | ✅ |

Známá nejednoznačnost: uložená hodnota `None` je nerozlišitelná od miss. Řešení
v testech: generovat pouze ne-`None` hodnoty; zvlášť zdokumentovat (nebo zavést
sentinel / `get(key, default)`), pokud má být `None` validní hodnota.

Pokud tým zvolí opačné K3 (miss = `KeyError`), stačí změnit jedinou funkci
`observe()` v testech (viz níže) — model zůstává stejný.

## 3. Nástroj

- **Hypothesis**, `hypothesis.stateful.RuleBasedStateMachine` (dev závislost;
  v rámci tohoto návrhu se nic neinstaluje).
- pytest jako runner: `TestCache = CacheMachine.TestCase`.

## 4. Nezávislý model

Záměrně jiná implementace než SUT: uchovává absolutní deadline a výsledek počítá
samostatně, expirované záznamy aktivně maže.

```python
MISS = None

class Model:
    def __init__(self):
        self.entries = {}          # key -> (value, deadline)

    def set(self, key, value, now, ttl):
        self.entries[key] = (value, now + ttl)

    def get(self, key, now):
        entry = self.entries.get(key)
        if entry is None:
            return MISS
        value, deadline = entry
        if now >= deadline:
            del self.entries[key]  # expirovaný == chybějící (K4)
            return MISS
        return value

    def deadline(self, key):
        e = self.entries.get(key)
        return None if e is None else e[1]
```

## 5. Generátory

| Vstup | Strategie | Proč |
|-------|-----------|------|
| klíč | `st.sampled_from(["a", "b", "c"])` | malý pool ⇒ časté přepisy a kolize |
| hodnota | `st.integers()` (unikátní čítač je ještě lepší) | ne-`None`; unikátní hodnota odhalí, *která* verze se vrátila |
| ttl | `st.one_of(st.just(0), st.just(1), st.integers(1, 10), st.integers(-3, -1))` | hrany 0/1, záporné jen pokud K6 platí |
| posun času | `st.integers(0, 15)` | 0 = více operací ve stejném okamžiku |
| cílený posun | `st.sampled_from([-1, 0, 1])` vůči deadline | `deadline-1`, `deadline`, `deadline+1` |

## 6. Stavový automat

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant, precondition
from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])
TTLS = st.one_of(st.just(0), st.just(1), st.integers(1, 10))

def observe(cache, key, now):
    """Jediné místo, kde se kóduje kontrakt pro miss (K3)."""
    return cache.get(key, now)          # K3: miss == None, výjimka = chyba

class CacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache, self.model = Cache(), Model()
        self.now = 0
        self.counter = 0

    # --- operace -------------------------------------------------------
    @rule(key=KEYS, ttl=TTLS)
    def set(self, key, ttl):
        self.counter += 1                        # unikátní hodnota
        self.cache.set(key, self.counter, self.now, ttl)
        self.model.set(key, self.counter, self.now, ttl)

    @rule(key=KEYS)
    def get(self, key):
        assert observe(self.cache, key, self.now) == self.model.get(key, self.now)

    @rule(dt=st.integers(0, 15))
    def advance(self, dt):
        self.now += dt                           # K7: monotónní čas

    @precondition(lambda self: any(
        d is not None and d - 1 >= self.now
        for d in map(self.model.deadline, "abc")))
    @rule(key=KEYS, offset=st.sampled_from([-1, 0, 1]))
    def jump_to_deadline(self, key, offset):
        d = self.model.deadline(key)
        if d is not None and d + offset >= self.now:
            self.now = d + offset                # cílení na hranu expirace

    # --- invarianty (kontrola po každém kroku) -------------------------
    @invariant()
    def all_keys_agree(self):
        for k in "abc":
            assert observe(self.cache, k, self.now) == self.model.get(k, self.now), k

TestCache = CacheMachine.TestCase
TestCache.settings = settings(max_examples=500, stateful_step_count=50, deadline=None)
```

Poznámky:
- Invariant `all_keys_agree` kontroluje **všechny** klíče po každém kroku, takže
  odhalí i porušení K8 (vedlejší efekt na jiný klíč) a „oživení“ záznamu.
- `get` v invariantu je pro tuto implementaci bez vedlejších efektů; pokud
  cache v budoucnu zavede lazy purge, je volání stále jen veřejné API — v pořádku.
- Pokud API dostane `delete(key)`, přidat pravidlo `delete` + `model.entries.pop(key, None)`.

## 7. Pokryté vlastnosti a scénáře

**Expirace**
- P1 hranice: `get` v `deadline-1` vrací hodnotu, v `deadline` a `deadline+1` miss
  (zajišťuje `jump_to_deadline`).
- P2 `ttl=0` není nikdy viditelný, ani ve stejném `now`.
- P3 expirovaný záznam se neoživí dalším posunem času (monotonie).

**Přepis**
- P4 přepis platného záznamu: nová hodnota, **nový** deadline (kratší i delší TTL).
- P5 přepis přesně v okamžiku původního deadline a po něm.
- P6 opakovaný cyklus expirace → reinsertion → expirace na stejném klíči.
- P7 přepis kratším TTL nesmí ponechat starý (delší) deadline.

**Pořadí operací**
- P8 více operací ve stejném `now` (`advance(0)`): `set` pak `get` vidí novou hodnotu.
- P9 prokládání klíčů: operace na `a` nemění `b`, `c`.
- P10 `get` na klíč, který nikdy nebyl vložen / už expiroval (K3, K4).

## 8. Explicitní regresní sekvence

Shrinking najde minimální protipříklad; každý nalezený a opravený bug zafixovat
jako deterministický test (nezávisle na databázi Hypothesis):

```python
def test_missing_key_is_miss():          # K3 – na současném kódu FAILUJE
    assert Cache().get("x", now=0) is None

def test_boundary():                     # K1
    c = Cache(); c.set("k", 1, now=10, ttl=5)
    assert c.get("k", 14) == 1
    assert c.get("k", 15) is None
    assert c.get("k", 16) is None

def test_overwrite_shorter_ttl():        # P7
    c = Cache(); c.set("k", 1, now=0, ttl=10); c.set("k", 2, now=1, ttl=2)
    assert c.get("k", 2) == 2 and c.get("k", 3) is None

def test_reinsert_after_expiry():        # P6
    c = Cache(); c.set("k", 1, 0, 1); assert c.get("k", 1) is None
    c.set("k", 2, 1, 1); assert c.get("k", 1) == 2
```

## 9. Ověření síly testů (ruční mutanty, bez instalace nástrojů)

Automat musí každý z mutantů zabít během výchozích 500 příkladů:

| Mutant v `cache.py` | Očekávaný minimální protipříklad |
|---------------------|----------------------------------|
| `now < expires` → `now <= expires` | `set(a, ttl=1)`, `advance(1)`, `get(a)` |
| `now + ttl` → `now + ttl + 1` | totéž |
| přepis zachová starý deadline | `set(a, ttl=10)`, `advance(1)`, `set(a, ttl=1)`, `advance(1)`, `get(a)` |
| `set` ignoruje přepis, když klíč existuje | `set(a)`, `set(a)`, `get(a)` |
| sdílený deadline pro všechny klíče | `set(a, ttl=1)`, `set(b, ttl=10)`, `advance(1)`, `get(b)` |

## 10. Očekávané nálezy na současném kódu

1. **`KeyError`** u `get` na nevložený klíč (porušení K3) — automat to najde
   hned v prvním kroku; minimální protipříklad: `get(a)`.
2. **Nekonzistence expirovaný vs. chybějící** (K4): `None` vs. výjimka.
3. **`None` jako hodnota** je nerozlišitelná od miss — rozhodnutí o kontraktu, ne bug testu.
4. (Mimo funkční testy) expirované záznamy se nikdy nemažou ⇒ neomezený růst
   `self.values`; případně doplnit invariant na velikost interního úložiště,
   pokud bude purge součástí kontraktu.

## 11. Běh v CI

- Lokálně: `max_examples=500`; v CI profil `derandomize=True` pro
  reprodukovatelnost + noční profil `max_examples=5000`.
- Zachovat `.hypothesis/` databázi lokálně (rychlé přehrání selhání), v CI
  spoléhat na `print_blob=True` a explicitní regresní testy z §8.
