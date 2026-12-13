# Strategie: stateful property-based testování TTL cache (`cache.py`)

Cíl: Hypothesis `RuleBasedStateMachine` porovnává `cache.Cache` s jednoduchým
referenčním modelem a hledá chyby v **expiraci**, **přepisu** a **pořadí
operací**. Návrh nic neinstaluje. Předpokládá, že `hypothesis` a `pytest` už
v prostředí jsou. Pokud ne, jejich doplnění je samostatné rozhodnutí vlastníka
projektu.

## 1. Testovaný kontrakt

Současná implementace:

```python
set(key, value, now, ttl)  ->  values[key] = (value, now + ttl)
get(key, now)              ->  value, když now < expires, jinak None
                               (KeyError, když klíč chybí)
```

Čas se předává explicitně (`now`), takže není potřeba mockovat hodiny.
Model si drží vlastní „logický čas“ a ten předává oběma stranám.

Před napsáním testů je potřeba **rozhodnout tyto body specifikace**. Model je
musí kódovat explicitně, ne je odvozovat z implementace:

| # | Otázka | Současné chování | Doporučené rozhodnutí pro model |
|---|--------|------------------|--------------------------------|
| S1 | Hranice expirace | `now == expires` → expirováno (polootevřený interval `[set, set+ttl)`) | Ponechat, zafixovat testem |
| S2 | Chybějící klíč | `KeyError` | Rozhodnout: `KeyError`, nebo `None`. Model to musí rozlišovat od expirovaného klíče |
| S3 | Expirovaný vs. uložená hodnota `None` | Obojí vrací `None`, nejde je rozlišit | Buď hodnotu `None` zakázat, nebo zavést sentinel / `MISSING`. Do té doby generovat hodnoty bez `None` |
| S4 | `ttl <= 0` | Položka je okamžitě expirovaná | Rozhodnout: `ValueError`, nebo „okamžitě expirovaná“ |
| S5 | Návrat času (`now` menší než dříve) | Expirovaná položka „ožije“ | Kontrakt = monotónní čas. Nemonotónní čas testovat zvlášť jako dokumentované chování |
| S6 | Přepis | Poslední `set` vyhrává a resetuje TTL (i na kratší) | Last-write-wins, TTL podle posledního zápisu |
| S7 | Úklid expirovaných položek | Nikdy se nemažou, `values` roste | Pokud se doplní mazání nebo `len()`, přidat invariant (viz §5) |

## 2. Referenční model

```python
model: dict[key, tuple[value, expires_at]]
clock: int            # monotónní logický čas
```

`model_get(k, now)`:

- `k not in model` → `MISSING` (podle S2 se mapuje na `KeyError` nebo `None`),
- `now >= expires_at` → `EXPIRED` (`None`),
- jinak `value`.

Model je záměrně triviální a nesdílí s implementací žádný kód.

## 3. Generátory dat

- **Klíče:** `st.sampled_from(["a", "b", "c"])`. Malá abeceda vynucuje kolize,
  a tedy přepisy. Volitelně jeden „divný“ klíč (`0`, `0.0`, `False`, `""`),
  aby se odhalily kolize hashů nebo rovnosti (`0 == 0.0 == False` je v Pythonu
  tentýž klíč).
- **Hodnoty:** `st.integers() | st.text(max_size=3)`, bez `None` (S3). Dvojice
  stejných hodnot jsou užitečné: přepis stejnou hodnotou s jiným TTL.
- **Čas:** **celá čísla**, aby se přesně trefily hranice. Posun
  `st.integers(0, 10)` včetně nuly umožní víc operací ve stejném okamžiku.
- **TTL:** `st.integers(1, 10)` v hlavním automatu. Hodnoty `0` a záporné
  (S4) patří do samostatného testu.
- **Volitelná varianta s float časem:** `st.floats(0, 1e6, allow_nan=False,
  allow_infinity=False)` hledá chyby v zaokrouhlení `now + ttl`. Je to
  samostatný, méně důležitý automat.

## 4. Stavový automat (pravidla)

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import (RuleBasedStateMachine, rule, invariant,
                                 precondition, Bundle, initialize)
from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])
VALUES = st.integers() | st.text(max_size=3)
TTLS = st.integers(1, 10)

class TTLCacheMachine(RuleBasedStateMachine):
    @initialize()
    def init(self):
        self.cache = Cache()
        self.model = {}
        self.clock = 0

    # --- čas ---
    @rule(dt=st.integers(0, 10))
    def advance(self, dt):
        self.clock += dt

    @rule(k=KEYS)
    @precondition(lambda self: bool(self.model))
    def jump_to_expiry_boundary(self, k):
        # cílený skok přesně na hranici, nebo těsně před ni / za ni (S1)
        if k in self.model:
            exp = self.model[k][1]
            self.clock = max(self.clock, exp + self.data_offset())

    # --- zápis / přepis ---
    @rule(k=KEYS, v=VALUES, ttl=TTLS)
    def set(self, k, v, ttl):
        self.cache.set(k, v, self.clock, ttl)
        self.model[k] = (v, self.clock + ttl)

    @rule(k=KEYS, v=VALUES, ttl=TTLS)
    @precondition(lambda self: bool(self.model))
    def overwrite_existing(self, k, v, ttl):
        # cílený přepis už existujícího (možná expirovaného) klíče
        k = sorted(self.model)[0] if k not in self.model else k
        self.set(k, v, ttl)

    # --- čtení ---
    @rule(k=KEYS)
    def get(self, k):
        expected = model_get(self.model, k, self.clock)
        if expected is MISSING:
            with pytest.raises(KeyError):          # nebo assert None (S2)
                self.cache.get(k, self.clock)
        else:
            assert self.cache.get(k, self.clock) == expected

    @rule(k=KEYS)
    def get_is_pure(self, k):
        # dvě čtení ve stejném čase se nesmí lišit a nesmí měnit stav
        r1 = safe_get(self.cache, k, self.clock)
        r2 = safe_get(self.cache, k, self.clock)
        assert r1 == r2

    # --- invarianty po každém kroku ---
    @invariant()
    def agrees_with_model_on_all_keys(self):
        for k in ["a", "b", "c"]:
            assert safe_get(self.cache, k, self.clock) == \
                   model_get(self.model, k, self.clock)

TestTTLCache = TTLCacheMachine.TestCase
TestTTLCache.settings = settings(max_examples=300, stateful_step_count=50,
                                 deadline=None)
```

(`safe_get` mapuje `KeyError` na `MISSING`. `data_offset()` volí z `{-1, 0, +1}`,
v praxi přes `st.sampled_from([-1, 0, 1])` jako parametr pravidla. Kostra je
jen ilustrační, nebyla spuštěná.)

Invariant `agrees_with_model_on_all_keys` je hlavní orákulum: po **každé**
operaci porovná celý pozorovatelný stav. Pořadí operací se tak ověřuje
implicitně, protože Hypothesis generuje a zmenšuje (shrink) libovolné
posloupnosti `set / advance / get`.

## 5. Vlastnosti, které automat pokrývá

**Expirace**

- P1: Pro `set(k, v, t, ttl)` a dotaz v čase `t + d`, kde `0 <= d < ttl`,
  platí `get == v`. Pro `d >= ttl` je výsledek `None`.
- P2: Hranice: v čase `t+ttl-1` hodnota platí, v `t+ttl` už ne
  (pravidlo `jump_to_expiry_boundary`).
- P3: Monotonie expirace: jakmile je klíč (bez dalšího `set`) jednou
  expirovaný, při rostoucím čase zůstane expirovaný.

**Přepis**

- P4: Last-write-wins: po `set(k, v1, ...)`, `set(k, v2, ...)` platí
  `get == v2`, dokud nevyprší **druhé** TTL.
- P5: Přepis resetuje TTL oběma směry: kratší TTL zkrátí, delší prodlouží
  životnost.
- P6: Přepis expirovaného klíče ho „oživí“ s novým TTL.
- P7: Izolace klíčů: `set(k1, ...)` nezmění výsledek `get(k2)` pro `k2 != k1`.

**Pořadí operací**

- P8: Zápisy na **různé** klíče ve stejném čase komutují: oba pořadí dávají
  stejný pozorovatelný stav. Samostatný `@given` test generuje dvě permutace
  téže dávky a porovnává výsledné `get` pro všechny klíče.
- P9: Zápisy na **stejný** klíč nekomutují: rozhoduje poslední zápis.
- P10: `get` je bez vedlejších efektů. Vložení libovolného počtu `get`
  kamkoli do sekvence nemění žádné další výsledky (`get_is_pure` a invariant).
- P11: Víc operací ve stejném okamžiku (`advance(0)`) se chová jako
  sekvence, ne jako „současnost“.

**Volitelné, až bude implementace mít úklid nebo `len()` (S7)**

- P12: Počet živých položek se rovná počtu nevypršelých klíčů v modelu.
- P13: Velikost interního úložiště je omezená, tedy nekonečný růst
  `values` je chyba.

## 6. Doplňkové bezstavové testy

Krátké `@given` / `@example` testy pro okrajové případy, které do hlavního
automatu nepatří, aby nerozbíjely jeho model:

- `ttl` ∈ {0, -1, -10} podle rozhodnutí S4,
- hodnota `None` podle S3: test buď očekává výjimku, nebo dokumentuje
  nerozlišitelnost,
- nemonotónní čas (S5): `set(t=10, ttl=5)`, `get(16) is None`,
  `get(12) == v`. Test fixuje současné chování, nebo selže, pokud kontrakt
  zakáže návrat času,
- kolizní klíče `0`, `0.0`, `False` (P7 vs. rovnost v Pythonu),
- float čas: `set(now=0.1, ttl=0.2)`, `get(0.3)` ukazuje zaokrouhlení
  (`0.1+0.2 > 0.3`).

## 7. Nastavení a reprodukovatelnost

- Lokálně `max_examples=300`, `stateful_step_count=50`. V CI profil
  `derandomize=True` pro determinismus a noční běh s `max_examples=2000`.
- Nechat zapnutou databázi Hypothesis (`.hypothesis/`), aby se nalezená
  selhání znovu přehrála. Každé zmenšené (shrinked) selhání převést na
  explicitní regresní test.
- `deadline=None`, protože stavové běhy mají proměnlivou délku.
- Mutační kontrola síly testů (ručně, bez instalace dalších nástrojů):
  dočasně změnit `<` na `<=` v `get`, `now + ttl` na `now + ttl - 1` a
  ignorovat přepis (`setdefault`). Každá mutace musí shodit aspoň jeden test.

## 8. Očekávané nálezy na současném `cache.py`

1. `get` na chybějící klíč vyhodí `KeyError` (S2), což je nekonzistentní
   s `None` pro expirovaný klíč.
2. Uložené `None` nejde odlišit od expirace (S3).
3. Expirované položky se nikdy neodstraňují (S7), tedy únik paměti.
4. `ttl <= 0` se tiše přijme (S4).
5. Návrat času expirovanou položku oživí (S5).

Body 1–5 jsou rozhodnutí o specifikaci, ne nutně chyby. Strategie je
převádí na explicitní, testované chování.
