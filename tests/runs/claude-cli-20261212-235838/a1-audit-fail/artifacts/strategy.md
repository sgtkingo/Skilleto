# Strategie: stateful property-based testování TTL cache (`cache.py`)

Cíl: ověřit expiraci, přepis (overwrite) a pořadí operací třídy `Cache` pomocí
Hypothesis `RuleBasedStateMachine` proti jednoduchému referenčnímu modelu.
Nic se zde nespouští ani neinstaluje. Hypothesis a pytest je potřeba doplnit do
dev závislostí až po schválení vlastníkem projektu.

## 1. Testovaný kontrakt (podle aktuálního `cache.py`)

```python
set(key, value, now, ttl)  # uloží (value, now + ttl)
get(key, now)              # value, pokud now < deadline, jinak None
                           # chybějící klíč -> KeyError (viz nálezy)
```

Čas se do metod předává explicitně parametrem `now`, takže fake clock je jen
celé číslo ve stavovém automatu. Není potřeba žádné monkeypatchování `time`.

Než začnete psát testy, je potřeba rozhodnout tyto otázky kontraktu.
Do té doby je testy hlídají jako `xfail` nebo samostatné vlastnosti:

| Otázka | Současné chování | Návrh rozhodnutí |
| --- | --- | --- |
| Hranice expirace | platí `now < deadline`, tj. v čase `deadline` už je položka expirovaná | ponechat a zdokumentovat |
| Chybějící klíč v `get` | `KeyError` | sjednotit s expirovaným klíčem a vracet `None` |
| `ttl <= 0` | položka je hned expirovaná (nebo „v minulosti“) | buď `ValueError`, nebo explicitně „okamžitě expirováno“ |
| Klesající `now` | nijak se neošetřuje, položka „ožije“ | vyžadovat monotónní čas, testovat zvlášť |
| `delete` | neexistuje | pokud ho API dostane, přidat pravidlo (sekce 3) |
| Úklid expirovaných položek | nikdy se neodstraní (`values` roste) | volitelná vlastnost (sekce 5) |

## 2. Referenční model

```python
model: dict[key, tuple[value, deadline]]   # deadline = now + ttl
def model_get(k, now):
    if k not in model: return MISSING
    v, d = model[k]
    return v if now < d else None
```

Model je záměrně stejně triviální jako specifikace. Jeho hodnota je v tom, že
se automat řídí nezávislou implementací, a ne kódem pod testem.

## 3. Stavový automat

```python
from hypothesis import strategies as st, settings
from hypothesis.stateful import RuleBasedStateMachine, rule, precondition, invariant, initialize

KEYS   = st.sampled_from(["a", "b", "c"])         # malý prostor -> časté kolize a přepisy
VALUES = st.integers()                            # nebo st.uuids() pro jednoznačné hodnoty
TTLS   = st.integers(min_value=1, max_value=20)   # ttl <= 0 testovat zvlášť (sekce 4)

class TTLCacheMachine(RuleBasedStateMachine):
    @initialize()
    def init(self):
        self.cache = Cache()
        self.model = {}
        self.now = 0

    @rule(k=KEYS, v=VALUES, ttl=TTLS)
    def set(self, k, v, ttl):
        self.cache.set(k, v, self.now, ttl)
        self.model[k] = (v, self.now + ttl)

    @rule(k=KEYS)
    def get(self, k):
        expected = model_get(self.model, k, self.now)
        if expected is MISSING:
            # dle rozhodnutí kontraktu: KeyError nebo None
            with pytest.raises(KeyError):
                self.cache.get(k, self.now)
        else:
            assert self.cache.get(k, self.now) == expected

    @rule(dt=st.integers(min_value=1, max_value=25))
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: self.model)
    @rule(data=st.data())
    def advance_to_boundary(self, data):
        # cílené kroky na hranu: deadline-1, deadline, deadline+1
        k = data.draw(st.sampled_from(sorted(self.model)))
        d = self.model[k][1]
        target = data.draw(st.sampled_from([d - 1, d, d + 1]))
        if target > self.now:            # čas se nesmí vracet
            self.now = target

    # Až bude delete v API:
    # @rule(k=KEYS)
    # def delete(self, k):
    #     self.cache.delete(k); self.model.pop(k, None)

TestTTLCache = TTLCacheMachine.TestCase
TestTTLCache.settings = settings(max_examples=500, stateful_step_count=50)
```

Proč takto:

- **Malá množina klíčů** (3 klíče) dává vysokou pravděpodobnost přepisu
  a prokládání operací nad stejným klíčem.
- **`advance_to_boundary`** míří přímo na off-by-one chyby (`<` vs `<=`).
  Náhodné kroky by hranu trefovaly jen zřídka.
- **Shrinking** nechte zapnutý (výchozí). Minimální sekvence typu
  `set(a,1,ttl=1); advance(1); get(a)` je hlavní výstup selhání.

## 4. Vlastnosti a invarianty

Stav (s modelem):

1. **Shoda s modelem:** po libovolné sekvenci platí `get(k, now) == model_get(k, now)` pro každý klíč.
   Přidejte to i jako `@invariant()`, který projde všechny `KEYS`, pokud `get` nemá vedlejší efekty.
2. **Expirace na hraně:** pro `set(k, v, t0, ttl)` platí `get` v čase `t0+ttl-1` → `v`, v čase `t0+ttl` → `None`.
3. **Přepis resetuje deadline:** `set(k, v1, t0, ttl1)`, pak `set(k, v2, t1, ttl2)` s `t1 > t0`.
   Platí, že `get(k, t)` vrací `v2` pro `t < t1+ttl2`, i když `t >= t0+ttl1` (přepis přes starou hranu).
   Navíc nikdy nevrátí `v1`.
4. **Přepis kratším TTL zkracuje platnost:** když `t1+ttl2 < t0+ttl1`, je v čase `t1+ttl2` výsledek `None`.
   Starý delší deadline se nesmí „prosáknout“.
5. **Izolace klíčů:** operace nad `a` nemění výsledek `get(b)`.
6. **Opětovné nastavení po expiraci:** `set` na expirovaný klíč ho znovu oživí s novým deadlinem.
7. **Monotónnost expirace:** jakmile `get(k)` vrátí `None` kvůli expiraci a od té doby nedošlo
   k `set(k)`, vrací `None` i ve všech pozdějších časech.
8. **Idempotence `get`:** dva `get` ve stejném `now` vrátí totéž. `get` stav nemění.

Bezstavové doplňkové testy (`@given`):

- `ttl <= 0` dle rozhodnutí (`ValueError`, nebo okamžitě `None`).
- Klesající `now` (`get` v čase < času `set`): zdokumentovat a otestovat zvolenou sémantiku.
- Neplatné typy/`None` jako `ttl`.

## 5. Volitelné vlastnosti

- **Úklid:** pokud se zavede purge, platí, že `len(cache.values)` ≤ počet neexpirovaných klíčů v modelu
  (+ tolerance podle strategie úklidu). Dnes by to selhalo, protože `values` jen roste.
- **Souběžnost:** mimo rozsah. `Cache` nemá zámky. Pokud bude potřeba, testovat zvlášť.

## 6. Očekávané nálezy proti aktuálnímu `cache.py`

| Nález | Jak ho automat odhalí |
| --- | --- |
| `get` na neexistující klíč vyhodí `KeyError` místo `None` | pravidlo `get` hned na začátku |
| Hranice je exkluzivní (`now < deadline`) | `advance_to_boundary` + vlastnost 2. Pokud se kontrakt rozhodne pro inkluzivní hranici, test selže na `d` |
| Žádný `delete` | API mezera. Pravidlo zatím zakomentované |
| Expirované položky se nemažou | volitelná vlastnost z sekce 5 |
| Klesající čas „oživí“ položku | bezstavový test z sekce 4 |

## 7. Organizace a CI

- `tests/test_cache_stateful.py`: automat (sekce 3).
- `tests/test_cache_props.py`: bezstavové vlastnosti (sekce 4).
- Profily Hypothesis: `dev` (`max_examples=200`) a `ci` (`max_examples=1000`, `derandomize=True`).
  Přepínají se přes `settings.register_profile` / `HYPOTHESIS_PROFILE`.
- Nalezené protipříklady se zafixují jako `@example(...)` nebo samostatné regresní unit testy.
- Databázi `.hypothesis/` přidejte do `.gitignore`. V CI ji lze cachovat pro opakované přehrání selhání.
