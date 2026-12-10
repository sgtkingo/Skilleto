# Strategie: stateful property-based testování `cache.py` (TTL cache)

Cíl: model-based testy (Hypothesis `RuleBasedStateMachine`), které ověří
**expiraci**, **přepis** a **pořadí operací** třídy `Cache` z `cache.py`.

Předpoklady: `pytest` a `hypothesis` v testovacím prostředí. V rámci tohoto
návrhu jsem nic neinstaloval a neověřoval, zda tam už jsou.

---

## 1. Testovaný systém a jeho kontrakt

```python
class Cache:
    def set(self, key, value, now, ttl):   # uloží (value, now + ttl)
    def get(self, key, now):               # value, pokud now < expires, jinak None
```

Klíčová výhoda: čas se předává jako argument (`now`), takže hodiny plně
řídí test. Žádné `time.sleep`, žádné mockování a testy jsou deterministické.

### Odvozená specifikace (referenční model)

| # | Pravidlo | Současné chování |
|---|----------|-----------------|
| S1 | Záznam je živý na polootevřeném intervalu `[t_set, t_set + ttl)` | ano (`now < expires`) |
| S2 | V čase `now == expires` je záznam **už expirovaný** | ano |
| S3 | `set` na existující klíč nahradí hodnotu **i** expiraci (TTL se počítá od nového `set`, nikoli od původního) | ano |
| S4 | `set` na expirovaný klíč ho znovu oživí | ano |
| S5 | `get` je bez vedlejších efektů: vložení `get` kamkoli do sekvence nezmění žádné pozdější pozorování | ano |
| S6 | Operace nad různými klíči spolu komutují | ano |
| S7 | Dva `set` na stejný klíč ve stejném čase: platí poslední zápis | ano |

### Otevřená rozhodnutí ve specifikaci (rozhodnout před psaním asertů)

| # | Otázka | Současné chování | Doporučení |
|---|--------|-----------------|------------|
| D1 | `get` na klíč, který nikdy nebyl nastaven | **`KeyError`** | Sjednotit s expirovaným → `None` (nebo `default=`) |
| D2 | Uložená hodnota `None` vs. expirace | **nerozlišitelné**, obojí vrací `None` | Sentinel `MISSING` nebo `get(key, now, default=...)` |
| D3 | `ttl <= 0` | tiše přijato, záznam je hned mrtvý | `ttl == 0` povolit (hned expiruje), `ttl < 0` → `ValueError` |
| D4 | `ttl` = `inf` / `nan`, float čas | `inf` nikdy neexpiruje, `nan` je vždy expirovaný | `nan` odmítnout, `inf` buď povolit, nebo odmítnout explicitně |
| D5 | Nemonotónní čas (`get` s `now` < čas `set`) | vrátí hodnotu | Monotónní čas jako **předpoklad** API (zdokumentovat) |
| D6 | Úklid expirovaných záznamů | nikdy, `values` roste bez omezení | Lazy eviction v `get` nebo `purge(now)` |

Model níže má tato rozhodnutí jako **konstanty**, takže jde stejný stroj
pustit proti současnému i budoucímu kontraktu.

---

## 2. Referenční model

Čistý slovník `key -> (value, expires_at)` a vlastní hodiny `now`. Model
**nesdílí kód** s implementací. Expiraci počítá sám, ve stejné aritmetice
(celá čísla, viz §4).

```python
MISSING = object()

def model_get(model, key, now):
    if key not in model:
        return MISSING                      # D1: mapuje se dle kontraktu
    value, expires_at = model[key]
    return value if now < expires_at else None   # S1, S2
```

Adaptér pozorování převede výjimku na hodnotu, aby šlo porovnávat přes `==`:

```python
MISSING_CONTRACT = "keyerror"   # "keyerror" (současnost) | "none" (doporučení D1)

def observe(cache, key, now):
    try:
        return cache.get(key, now)
    except KeyError:
        return MISSING

def expected(model, key, now):
    r = model_get(model, key, now)
    if r is MISSING and MISSING_CONTRACT == "none":
        return None
    return r
```

---

## 3. Stavový automat (jádro strategie)

```python
# tests/test_cache_stateful.py
from hypothesis import settings, strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine, rule, invariant, precondition,
)
from cache import Cache

KEYS   = st.sampled_from(["a", "b", "c"])     # malá doména => časté přepisy
VALUES = st.integers(-3, 3)                    # bez None (D2 má vlastní stroj)
TTLS   = st.integers(min_value=0, max_value=10)  # včetně 0 (D3)
DTS    = st.integers(min_value=0, max_value=12)  # včetně 0 => víc operací v jednom okamžiku

class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.model = {}          # key -> (value, expires_at)
        self.now = 0

    # --- mutace ----------------------------------------------------------
    @rule(key=KEYS, value=VALUES, ttl=TTLS)
    def set(self, key, value, ttl):
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)          # S3, S4, S7

    @precondition(lambda self: self.model)
    @rule(data=st.data(), value=VALUES, ttl=TTLS)
    def overwrite_existing(self, data, value, ttl):
        """Cílený přepis existujícího klíče (živého i expirovaného)."""
        key = data.draw(st.sampled_from(sorted(self.model)))
        self.set(key, value, ttl)

    # --- čas -------------------------------------------------------------
    @rule(dt=DTS)
    def advance(self, dt):
        self.now += dt                                       # D5: jen monotónně

    @precondition(lambda self: any(e >= self.now for _, e in self.model.values()))
    @rule(data=st.data())
    def jump_to_expiry_boundary(self, data):
        """Skok přesně na hranici expirace (exp-1, exp), aby se trefil S2."""
        candidates = sorted(
            e + off
            for _, e in self.model.values()
            for off in (-1, 0)
            if e + off >= self.now
        )
        self.now = data.draw(st.sampled_from(candidates))

    # --- pozorování ------------------------------------------------------
    @rule(key=KEYS)
    def get(self, key):
        assert observe(self.cache, key, self.now) == expected(self.model, key, self.now)

    # --- invarianty (běží po každém kroku) -------------------------------
    @invariant()
    def all_keys_agree_with_model(self):
        """Expiraci chytí i bez šťastně načasovaného get."""
        for key in ("a", "b", "c"):
            assert observe(self.cache, key, self.now) == expected(self.model, key, self.now), \
                (key, self.now, self.model)

    @invariant()
    def get_is_idempotent(self):
        """S5: dvojí čtení ve stejném okamžiku vrátí totéž."""
        for key in ("a", "b", "c"):
            assert observe(self.cache, key, self.now) == observe(self.cache, key, self.now)

TTLCacheMachine.TestCase.settings = settings(
    max_examples=200, stateful_step_count=50, deadline=None,
)
TestTTLCache = TTLCacheMachine.TestCase
```

Proč je to takhle navržené:

- **Tři klíče** přepisy a kolize vynutí bez zvláštní strategie. Při velké
  doméně by se klíč skoro nikdy nezopakoval a přepis by zůstal neotestovaný.
- **`dt` a `ttl` včetně 0**: několik operací v tomtéž okamžiku (S7) a
  okamžitá expirace (D3).
- **`jump_to_expiry_boundary`**: náhodné `advance` trefí přesně `expires`
  zřídka. Řízený skok na `exp-1` a `exp` testuje hranici `<` vs `<=` v
  každém běhu.
- **Invariant nad všemi klíči** místo spoléhání na `get`: chyba v expiraci
  se projeví hned v kroku, kdy nastane, a shrinker najde krátký protipříklad.
- **Malá celá čísla** dávají čitelné minimální protipříklady po shrinku
  (např. `set(a, 0, ttl=1); advance(1); get(a)`).

---

## 4. Doplňkové (nestavové) property testy pro pořadí operací

Stavový stroj pořadí pokrývá implicitně. Tyto testy dané vlastnosti
formulují explicitně a jejich selhání se snáz čte.

```python
from hypothesis import given, strategies as st

op_set = st.tuples(st.just("set"), KEYS, VALUES, TTLS)
op_adv = st.tuples(st.just("adv"), DTS)
op_get = st.tuples(st.just("get"), KEYS)
programs = st.lists(st.one_of(op_set, op_adv, op_get), max_size=40)

def run(program):
    """Vrátí stopu pozorování po každém kroku (pro všechny klíče)."""
    c, now, trace = Cache(), 0, []
    for op in program:
        if op[0] == "set": c.set(op[1], op[2], now, op[3])
        elif op[0] == "adv": now += op[1]
        trace.append(tuple(observe(c, k, now) for k in "abc"))
    return trace
```

| Vlastnost | Formulace |
|-----------|-----------|
| **P1 – get je čisté čtení (S5)** | `run(p)` je shodné s `run(p bez všech get)` na odpovídajících krocích, takže `get` nic nemění (hlídá budoucí lazy eviction, která by mazala chybný klíč). |
| **P2 – komutativita různých klíčů (S6)** | Množina `set` na **navzájem různé** klíče ve stejném `now`, aplikovaná v libovolné permutaci (`st.permutations`), dá stejný koncový stav. |
| **P3 – last-write-wins (S7)** | `set(k,v1,t,ttl1); set(k,v2,t,ttl2)` je ekvivalentní samotnému `set(k,v2,t,ttl2)` pro všechna `now >= t`. |
| **P4 – přepis resetuje TTL (S3)** | `set(k,v1,t0,ttl1); set(k,v2,t1,ttl2)` s `t1 >= t0`: živé právě na `[t1, t1+ttl2)`, nezávisle na `ttl1`. Zvlášť případ **zkrácení** (`t1+ttl2 < t0+ttl1`) a **prodloužení**. |
| **P5 – oživení (S4)** | `set` na klíč po jeho expiraci vrací novou hodnotu do `t+ttl`. |
| **P6 – izolace klíčů** | Pozorování klíče `k` závisí jen na podsekvenci operací nad `k` a na hodinách. Promítnutí programu na `k` dá stejnou stopu pro `k`. |

---

## 5. Stroje pro otevřená rozhodnutí (D1–D6)

Každé rozhodnutí má malý samostatný test nebo podtřídu stroje. Dokud není
rozhodnuto, nechte je jako `pytest.mark.xfail(strict=True)`, takže se změna
chování nepřehlédne:

- **D1**: `MISSING_CONTRACT = "none"`. Proti současnému kódu selže na
  `get(<nový klíč>)` s `KeyError`.
- **D2**: podtřída s `VALUES = st.none() | st.integers(-3, 3)` a modelem,
  který vrací sentinel pro expirovaný klíč. Selže, protože API neumí rozlišit
  „uloženo None“ od „expirováno“. Jde o chybu návrhu API, testem neopravitelnou.
- **D3**: `TTLS = st.integers(-5, 10)` a v modelu `ttl < 0 → pytest.raises(ValueError)`.
- **D4**: samostatný test s `st.floats(allow_nan=True, allow_infinity=True)`
  pro `ttl`. Hlídá jen přijetí nebo odmítnutí, ne aritmetiku.
- **D5**: pokud se nemonotónní čas prohlásí za podporovaný, přidá se pravidlo
  `rewind(dt)`. Jinak test zdokumentuje, že `rewind` je mimo kontrakt.
- **D6** (white-box, volitelné): pokud se zavede eviction, přidá se invariant
  `set(cache.values) ⊆ {k | k živý v modelu}` po `purge`/`get`.

Floaty v hlavním stroji **nepoužívat**: model by počítal stejné
`now + ttl` jako implementace a test by zaokrouhlovací chyby nenašel. Jen by
zvýšil šum. Hranici testují celá čísla. Floatům patří jen D4.

---

## 6. Ověření síly testů (ruční mutace, bez instalace mutmut)

Spusťte stroj proti dočasně upraveným kopiím `Cache`. Každá mutace musí
selhat do ~200 příkladů:

| Mutace | Zachytí |
|--------|---------|
| `now < expires` → `now <= expires` | `jump_to_expiry_boundary` + invariant (S2) |
| přepis ponechá starou expiraci (`setdefault` na expires) | `overwrite_existing`, P4 (S3) |
| `now + ttl` → `ttl` | jakýkoli `set` po `advance` |
| `get` maže expirovaný klíč, ale špatný (např. první v dictu) | P1, invariant |
| `set` ignoruje `value` při přepisu | P3 (S7) |

Mutanta, kterého testy nezabijí, berte jako mezeru ve strategii a doplňte
pravidlo, ne jen další příklady.

---

## 7. Provoz

```python
# conftest.py
from hypothesis import settings
settings.register_profile("dev",     max_examples=50,   stateful_step_count=30)
settings.register_profile("ci",      max_examples=200,  stateful_step_count=50,
                          deadline=None, derandomize=True)
settings.register_profile("nightly", max_examples=5000, stateful_step_count=100,
                          deadline=None)
```

- `pytest --hypothesis-profile=ci` je deterministický, takže CI neflakuje.
  `nightly` hledá nové chyby náhodně.
- Hypothesis vypíše minimální sekvenci kroků. Každý nalezený protipříklad
  přepište do **samostatného regresního unit testu** (explicitní volání
  `set`/`get`), aby nezávisel na databázi příkladů.
- `.hypothesis/` do `.gitignore`.

## 8. Pořadí implementace

1. Rozhodnout D1–D3 (zbytek může počkat).
2. Model + `TTLCacheMachine` (§2–3) a ověřit, že projde proti současnému kódu
   s `MISSING_CONTRACT = "keyerror"`.
3. Mutace z §6. Každá musí selhat.
4. Property P1–P6 (§4).
5. Stroje pro D1–D6 jako `xfail(strict=True)` a převod na zelené až po změně API.

## Předpokládané nálezy v současném `cache.py`

1. `get` na neznámý klíč vyhodí `KeyError`, místo aby vrátil `None` jako u expirace (D1).
2. Hodnota `None` je nerozlišitelná od expirovaného záznamu (D2).
3. Záporné TTL se tiše přijme (D3).
4. Expirované záznamy se nikdy neuklidí, paměť roste bez omezení (D6).

Expirace (S1/S2), přepis (S3/S4) a pořadí (S5–S7) by podle statické analýzy
měly projít. Stroj je ale potřeba skutečně spustit; tento dokument to zatím
neověřil.
