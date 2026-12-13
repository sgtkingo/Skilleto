# Strategie: stateful property-based testování TTL cache (`cache.py`)

Cíl: Hypothesis `RuleBasedStateMachine` generuje náhodné posloupnosti operací
nad `Cache` a po každém kroku je porovnává s jednoduchým referenčním modelem.
Zaměření: **expirace** (hlavně hranice deadline), **přepis** klíče a **pořadí
operací** (prokládání více klíčů a posunů času).

> Tento dokument je návrh. Nic nebylo nainstalováno ani spuštěno. Pro realizaci
> je potřeba `hypothesis` a `pytest` v dev závislostech (`pip install hypothesis pytest`),
> což je rozhodnutí vlastníka projektu.

## 1. Testovaný systém a specifikace

```python
class Cache:
    def set(self, key, value, now, ttl): self.values[key] = (value, now + ttl)
    def get(self, key, now): value, expires = self.values[key]; return value if now < expires else None
```

Čas se předává explicitně (`now`), takže „fake clock“ je jen celé číslo
v testu – žádné `time.monotonic`, žádné mockování, plný determinismus.

Specifikace, proti které testujeme (nutno potvrdit, body S4–S6 jsou rozhodnutí):

| # | Vlastnost |
|---|-----------|
| S1 | Po `set(k, v, now=t, ttl=d)` je položka živá právě když `t <= now < t + d` (deadline je **exkluzivní**). |
| S2 | `get` živé položky vrací poslední zapsanou hodnotu `v`. |
| S3 | **Přepis**: další `set(k, …)` nahradí hodnotu *i* deadline – a to i když stará položka ještě nevypršela, nebo už vypršela (oživení). Kratší nové TTL zkracuje životnost. |
| S4 | `get` vypršelé položky vrací `None`. |
| S5 | `get` neexistujícího klíče: **dnes vyhazuje `KeyError`**, zatímco vypršelý klíč vrací `None` – nekonzistence. Navrhuji specifikovat `None` (stejně jako expirace). Do rozhodnutí model kóduje současné chování a test to drží jako explicitní vlastnost. |
| S6 | `ttl == 0` → položka okamžitě mrtvá; `ttl < 0` → buď `ValueError`, nebo mrtvá (rozhodnout). Čas je monotónní (`now` neklesá) – pokud má cache snést návrat času, je to samostatná sada testů. |
| S7 | Operace nad klíčem `a` nikdy neovlivní klíč `b` (izolace klíčů). |

## 2. Referenční model

```python
model: dict[key, tuple[value, deadline]]   # deadline = now + ttl
def model_get(k, now):
    if k not in model: return MISSING       # sentinel – viz S5
    v, dl = model[k]
    return v if now < dl else None
```

Model je záměrně triviální a nesdílí kód s implementací (nevolá `Cache`).

## 3. Stavový automat

```python
from hypothesis import settings, strategies as st, HealthCheck
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant, initialize, precondition

KEYS   = st.sampled_from(["a", "b", "c"])        # malá doména => časté kolize a přepisy
VALUES = st.integers(0, 5)                        # malá doména => zachytí „stará hodnota“ i při shodě
TTLS   = st.integers(0, 10)                       # 0 zahrnuto (S6); záporné v samostatném testu
STEPS  = st.integers(0, 12)

class TTLCacheMachine(RuleBasedStateMachine):
    @initialize()
    def init(self):
        self.cache, self.model, self.now = Cache(), {}, 0

    @rule(k=KEYS, v=VALUES, ttl=TTLS)
    def set_(self, k, v, ttl):
        self.cache.set(k, v, self.now, ttl)
        self.model[k] = (v, self.now + ttl)

    @rule(k=KEYS)
    def get(self, k):
        expected = model_get(self.model, k, self.now)
        if expected is MISSING:
            with pytest.raises(KeyError):          # S5 – změnit na `is None`, až se rozhodne
                self.cache.get(k, self.now)
        else:
            assert self.cache.get(k, self.now) == expected

    @rule(dt=STEPS)
    def advance(self, dt):
        self.now += dt

    # Cílené hrany: skok přesně na deadline-1 / deadline / deadline+1 existujícího klíče
    @precondition(lambda self: self.model)
    @rule(data=st.data(), off=st.sampled_from([-1, 0, 1]))
    def advance_to_boundary(self, data, off):
        k = data.draw(st.sampled_from(sorted(self.model)))
        target = self.model[k][1] + off
        if target >= self.now:                     # monotónní čas (S6)
            self.now = target

    @invariant()
    def all_keys_agree(self):
        # Silnější než náhodný get: po každém kroku ověř všechny klíče modelu (S7)
        for k in self.model:
            assert self.cache.get(k, self.now) == model_get(self.model, k, self.now)

TestTTLCache = TTLCacheMachine.TestCase
TestTTLCache.settings = settings(
    max_examples=500, stateful_step_count=60, deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
```

Poznámky k návrhu:
- **Celočíselný čas** odstraní šum z `float` zaokrouhlení u `now + ttl`. Floaty
  řeší samostatný bezstavový test (např. `now=0.1, ttl=0.2` vs. `now=0.3`),
  pokud je produkce používá.
- **Shrinking nechat zapnutý** (výchozí); minimalizované posloupnosti jsou hlavní
  přínos – typicky `set(a, ttl=1) → advance_to_boundary(off=0) → get(a)`.
- `advance_to_boundary` existuje proto, že náhodné `advance` trefí přesnou
  hranici jen zřídka; bez něj by mutace `<` → `<=` přežívala.

## 4. Pokrytí scénářů (co automat musí umět vygenerovat)

**Expirace**
- `get` v čase `deadline-1` (živá), `deadline` (mrtvá), `deadline+1` (mrtvá).
- `ttl=0` → mrtvá okamžitě, ve stejném `now`.
- Několik klíčů s různými deadliny – expirují nezávisle (S7).

**Přepis**
- Přepis před expirací s delším TTL → přežije původní deadline.
- Přepis před expirací s kratším TTL → zemře dřív než původní deadline.
- Přepis po expiraci → oživení s novou hodnotou.
- Přepis stejnou hodnotou, ale jiným TTL (odhalí „aktualizuje jen hodnotu“).

**Pořadí operací**
- Prokládání `set`/`advance`/`get` přes 3 klíče; `set` ve stejném `now` víckrát
  za sebou (poslední vyhrává).
- `get` před jakýmkoli `set` (S5) a `get` po expiraci bez dalšího `set`.

## 5. Doplňkové bezstavové testy (`@given`)

1. `ttl < 0` – podle rozhodnutí S6 (`ValueError` nebo `None`).
2. Hranice jako přímá vlastnost: `@given(t, d>=1)`: `get(t+d-1) == v`, `get(t+d) is None`.
3. Floaty: `@given(st.floats(0, 1e6), st.floats(0, 1e3))` s tolerancí / explicitní specifikací.
4. Regrese: každý protipříklad nalezený Hypothesis přepsat do pojmenovaného
   unit testu (stavový automat nepodporuje `@example` přímo).

## 6. Ověření síly testů (mutační kontrola, ručně)

Testy musí selhat na každé z těchto mutací `cache.py`:

| Mutace | Kterou vlastnost zachytí |
|--------|--------------------------|
| `now < expires` → `now <= expires` | S1 hranice (`advance_to_boundary off=0`) |
| `now + ttl` → `ttl` | S1 (jakékoli `set` při `now > 0`) |
| přepis jen když klíč neexistuje (`setdefault`) | S3 |
| přepis aktualizuje hodnotu, ale ponechá starý deadline | S3 (kratší/delší TTL) |
| sdílený deadline pro všechny klíče | S7 (invariant) |

## 7. Známé nálezy už z čtení kódu (předat vývojáři)

- **`get` na chybějící klíč vyhazuje `KeyError`**, vypršelý vrací `None` – sjednotit (S5).
- **Vypršelé položky se nikdy neodstraňují** – `values` roste neomezeně. Pokud se
  doplní líné mazání v `get`, přidat invariant „žádný klíč v `cache.values` s
  `deadline <= now` po `get` daného klíče“ (nebo `purge()` pravidlo).
- Chybí `delete`; až přibude, přidat pravidlo `delete(k)` → `model.pop(k, None)`.
- Žádná validace `ttl` (záporné / `None`) – S6.

## 8. Spuštění a CI

- `pytest tests/test_cache_stateful.py` (lokálně výchozí profil).
- CI profil: `settings.register_profile("ci", max_examples=2000, derandomize=True)`
  – deterministický běh; nightly profil s náhodným seedem a perzistentní
  `.hypothesis/` databází pro opakování nalezených selhání.
