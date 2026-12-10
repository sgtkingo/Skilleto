# Strategie stateful property-based testování: `cache.py` (TTL cache)

## 1. Testovaný systém

```python
class Cache:
    def set(self, key, value, now, ttl):   # uloží (value, now + ttl)
    def get(self, key, now):               # value pokud now < expires, jinak None
```

Čas se předává explicitně parametrem `now`, takže hodiny se nemusí mockovat.
Řízený čas drží přímo stavový automat.

## 2. Specifikace (referenční model)

Model je obyčejný `dict` `key -> (value, expires_at)` plus aktuální čas `now`.
Pravidla, proti kterým se testuje:

| # | Vlastnost | Formálně |
|---|-----------|----------|
| P1 | Čtení živého záznamu | `set(k, v, t0, ttl)`, pak `get(k, t)` pro `t0 <= t < t0 + ttl` vrátí `v` |
| P2 | Expirace (hranice) | pro `t >= t0 + ttl` vrátí `get` „nenalezeno“; přesně v `t0 + ttl` je záznam **už expirovaný** (polootevřený interval `[t0, t0+ttl)`) |
| P3 | Přepis | poslední `set` daného klíče plně nahradí hodnotu **i** expiraci, a to i když nový TTL je kratší (zkrácení životnosti) |
| P4 | Izolace klíčů | operace nad `k1` nikdy nezmění výsledek `get(k2)` |
| P5 | Nezávislost na pořadí čtení | `get` nemá vedlejší efekty: libovolný počet a pořadí `get` mezi dvěma `set` nic nemění |
| P6 | Monotonie expirace | jakmile `get(k, t)` vrátí „nenalezeno“, pak pro každé `t' >= t` vrátí „nenalezeno“, dokud nepřijde nový `set(k)` |
| P7 | Nulový / záporný TTL | `ttl <= 0` → záznam je okamžitě expirovaný (`get(k, now)` = nenalezeno) |

### Otevřená rozhodnutí, která musí vlastník kódu potvrdit

Současná implementace je v těchto bodech nejednoznačná. Test je musí buď
zafixovat jako specifikaci, nebo odhalit jako chybu:

1. **Chybějící klíč:** `get` na neznámý klíč vyhodí `KeyError`, ale na
   expirovaný vrátí `None`. To jsou dvě různé odpovědi na stejný stav
   „nenalezeno“. Doporučení: sjednotit na `None` nebo na sentinel.
2. **`None` jako hodnota:** `set(k, None, ...)` nejde odlišit od expirace.
   Doporučení: buď hodnotu `None` zakázat, nebo vracet sentinel `MISSING`.
3. **Čas jdoucí zpět:** volání `get(k, now)` s menším `now` záznam „oživí“.
   Je potřeba rozhodnout, jestli je nemonotónní čas platný vstup. Doporučení:
   předpokládat monotónní čas a v testu ho vynucovat (viz pravidlo `advance`).
4. **Úklid:** expirované záznamy zůstávají ve `self.values` navždy, takže
   paměť roste. To není funkční chyba, ale stojí za samostatný invariant
   (P8, volitelný): po `purge()`/`get` expirovaného klíče se záznam odstraní.

V modelu níže je „nenalezeno“ abstrahováno funkcí `observe()`, takže stačí
změnit jedno místo podle toho, jak se rozhodne bod 1.

## 3. Návrh stavového automatu (Hypothesis `RuleBasedStateMachine`)

### Generátory
- **Klíče:** malá množina `st.sampled_from(["a", "b", "c"])`, aby docházelo ke
  kolizím, a tedy k přepisům. To je hlavní zdroj zajímavých sekvencí.
- **Hodnoty:** `st.integers()`. Unikátnost zajistí čítač v automatu, takže
  přepis je vždy pozorovatelný.
- **TTL:** `st.integers(min_value=-2, max_value=10)` včetně 0 a záporných
  hodnot. Celá čísla jsou záměr: hranici `now == expires` je potřeba trefovat
  přesně, s floaty by se trefovala jen náhodou.
- **Posun času:** `st.integers(min_value=0, max_value=12)`. Nula je důležitá:
  dovoluje víc operací ve stejném okamžiku.

### Pravidla
| Pravidlo | Akce na SUT | Akce na modelu | Kontrola |
|----------|-------------|----------------|----------|
| `set(k, ttl)` | `cache.set(k, v, now, ttl)` | `model[k] = (v, now+ttl)` | – |
| `get(k)` | `cache.get(k, now)` | `expected(k)` | výsledek == model |
| `advance(dt)` | – | `now += dt` | – |
| `jump_to_expiry(k)` | – | `now = model[k].expires` (pokud je v budoucnu) | cílené trefení hranice P2 |
| `get_just_before_expiry(k)` | `cache.get(k, expires-1)` | – | vrátí hodnotu (P1). Jen pro `ttl >= 1`, čas se neposouvá zpět, jde o čtení „v minulosti“ jen když se rozhodne bod 3, jinak pravidlo vynechat |

### Invarianty (`@invariant`, kontrolují se po každém kroku)
- **I1 – shoda s modelem:** pro **všechny** klíče z domény platí
  `observe(cache, k, now) == expected(k)`. Pokrývá P1–P5, protože se kontrolují
  i klíče, na které se v daném kroku nesahalo.
- **I2 – monotonie (P6):** automat si pamatuje množinu `dead` klíčů, které už
  byly pozorovány jako expirované. Žádný z nich nesmí ožít, dokud ho nový `set`
  z `dead` neodebere.

### Kostra kódu

```python
# test_cache_stateful.py
import hypothesis.strategies as st
from hypothesis import settings
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant, precondition

from cache import Cache

KEYS = ["a", "b", "c"]
MISSING = object()


def observe(cache, key, now):
    """Sjednocuje 'nenalezeno' (rozhodnutí 1). Až se rozhodne, upravit jen zde."""
    try:
        v = cache.get(key, now)
    except KeyError:
        return MISSING
    return MISSING if v is None else v


class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.model = {}          # key -> (value, expires_at)
        self.now = 0
        self.counter = 0         # unikátní hodnoty => přepis je vždy vidět
        self.dead = set()

    def expected(self, key):
        if key not in self.model:
            return MISSING
        value, exp = self.model[key]
        return value if self.now < exp else MISSING

    @rule(key=st.sampled_from(KEYS), ttl=st.integers(-2, 10))
    def set(self, key, ttl):
        self.counter += 1
        self.cache.set(key, self.counter, self.now, ttl)
        self.model[key] = (self.counter, self.now + ttl)
        self.dead.discard(key)

    @rule(key=st.sampled_from(KEYS))
    def get(self, key):
        assert observe(self.cache, key, self.now) == self.expected(key)

    @rule(dt=st.integers(0, 12))
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: any(exp > self.now for _, exp in self.model.values()))
    @rule(data=st.data())
    def jump_to_expiry(self, data):
        future = sorted({exp for _, exp in self.model.values() if exp > self.now})
        self.now = data.draw(st.sampled_from(future))

    @invariant()
    def matches_model(self):
        for k in KEYS:
            assert observe(self.cache, k, self.now) == self.expected(k), k

    @invariant()
    def expired_stays_expired(self):
        for k in KEYS:
            if observe(self.cache, k, self.now) is MISSING and k in self.model:
                self.dead.add(k)
        for k in self.dead:
            assert observe(self.cache, k, self.now) is MISSING, k


TTLCacheMachine.TestCase.settings = settings(
    max_examples=500, stateful_step_count=50, deadline=None
)
test_ttl_cache = TTLCacheMachine.TestCase
```

## 4. Doplňkové bezstavové vlastnosti (`@given`)

Jsou rychlé a dávají čitelnější selhání než dlouhá sekvence z automatu:

1. **Hranice:** `@given(t0, ttl>=1)` → `get(k, t0+ttl-1) == v` a `get(k, t0+ttl)` je MISSING.
2. **Přepis zkracuje:** `set(k,v1,t0,10); set(k,v2,t0,1)` → v `t0+1` je MISSING
   (ne `v1`).
3. **Přepis prodlužuje:** `set(k,v1,t0,1); set(k,v2,t0,10)` → v `t0+5` je `v2`.
4. **Přepis expirovaného:** po expiraci `set` záznam znovu oživí s novým TTL.
5. **Komutativita nezávislých klíčů:** `set(a)` a `set(b)` v libovolném pořadí
   vedou ke stejnému pozorovatelnému stavu.
6. **Idempotence čtení:** `get` zavolaný N× vrací pokaždé totéž.

## 5. Explicitní regresní příklady (`@example` / unit testy)

Hypothesis je najde sám, ale je dobré je zafixovat, aby běžely vždy:
- `get` na nikdy nevložený klíč → podle rozhodnutí 1 (dnes: `KeyError`).
- `set(k, None, 0, 5); get(k, 0)` → podle rozhodnutí 2 (dnes: nejde odlišit).
- `ttl = 0` → okamžitě MISSING.
- `set(k, v, 10, 5); get(k, 3)` → podle rozhodnutí 3 (dnes vrátí `v`, i když
  čas jde zpět).

## 6. Očekávané nálezy na současném kódu

| Nález | Který test ho zachytí |
|-------|----------------------|
| `KeyError` vs `None` pro „nenalezeno“ | regresní příklad. Funkce `observe` ho záměrně maskuje, aby automat testoval TTL logiku; po rozhodnutí 1 masku odstranit |
| `None` jako hodnota = falešná expirace | regresní příklad, nebo rozšířit generátor hodnot o `None` |
| Neomezený růst `self.values` | volitelný invariant P8 (`len(cache.values) <= počet živých`), až bude existovat úklid |

Logika hranice (`now < expires`) a přepisu je v současné implementaci podle
statické analýzy správná. Automat ji má hlídat proti regresím.

## 7. Provoz

- `pytest test_cache_stateful.py`. Vyžaduje `hypothesis` a `pytest`.
  **Nic nebylo nainstalováno ani spuštěno.** Kód výše je návrh.
- V CI použít profil `max_examples=2000`, lokálně 200. Při selhání nechat
  Hypothesis vypsat zmenšený (shrinked) krok-po-kroku reprodukční skript a
  vložit ho jako `@example`/unit test.
- Databázi `.hypothesis/` necommitovat, ale v CI ji cachovat mezi běhy.
