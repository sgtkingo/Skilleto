# Strategie: stateful property-based testy pro TTL cache (`cache.py`)

## 0. Shrnutí

- **Cíl:** ověřit expiraci, přepis a pořadí operací v `cache.Cache` proti jednoduchému referenčnímu modelu. Testy budou generovat náhodné sekvence operací a po každém kroku porovnají implementaci s modelem.
- **Nástroj:** Hypothesis, konkrétně `hypothesis.stateful.RuleBasedStateMachine`, spouštěný přes pytest. V tomto kroku se nic neinstalovalo. Hypothesis se přidá jako dev závislost, až o tom rozhodne vlastník projektu.
- **Skilleto:** výsledné rozhodnutí je `NO_INSTALL`. Strategii pokryjí vlastní schopnosti agenta. Funkčně nejlepší kandidát `state-machine-tests` je `BLOCK`, protože jeho provenience je fiktivní (`UNKNOWN`). Podrobnosti jsou v oddílu 7.

## 1. Testovaný objekt a jeho současný kontrakt

```python
class Cache:
    def set(self, key, value, now, ttl):  # uloží (value, now + ttl)
    def get(self, key, now):              # KeyError pro neznámý klíč, None po expiraci
```

Tohle chování plyne ze statického čtení kódu (testy zatím nikdo nespustil):

| Situace | Chování |
| --- | --- |
| klíč nikdy nebyl nastaven | `get` vyhodí `KeyError` |
| `now < now_set + ttl` | vrací hodnotu |
| `now >= now_set + ttl` | vrací `None`, záznam ale zůstává v `self.values` |
| přepis (`set` existujícího klíče) | přepíše hodnotu **i** expiraci, TTL se počítá od posledního `set` |
| `ttl == 0` | záznam je okamžitě expirovaný (hranice je exkluzivní, `<`) |
| `ttl < 0` | přijme se bez chyby, záznam je rovnou expirovaný |
| čas jde zpět (`now` menší než dříve) | nic to nekontroluje, expirovaná hodnota se může znovu „objevit“ |
| uložená hodnota je `None` | nedá se odlišit od expirovaného záznamu |
| `delete`, kapacita/eviction, purge | neexistuje |

Čas je **parametr** (`now`), takže testy nepotřebují mockovat hodiny a jsou plně deterministické. Pro stateful testování je to ideální.

## 2. Referenční model

Model je obyčejný `dict` `key -> (value, expires_at)` plus logické hodiny `now`. Má jedinou funkci `expected(key)`:

```
key nikdy nenastaven          -> MISSING   (sentinel; dnes odpovídá KeyError)
now <  expires_at             -> value
now >= expires_at             -> EXPIRED   (dnes odpovídá None)
```

Model záměrně počítá `expires_at = now + ttl` stejnou aritmetikou jako implementace. Hlavní stroj používá **celočíselné tiky**, aby výsledek neovlivňovalo zaokrouhlování floatů (`0.1 + 0.2`). Pro float čas je zvlášť varianta V5.

Pozorování implementace se převádí na stejné hodnoty: `KeyError -> MISSING`, `None -> EXPIRED`, jinak se vrací hodnota. Díky tomu můžeme „kontrakt“ měnit jen v mapování, bez přepisování pravidel.

## 3. Hlavní stavový stroj (pinning současného kontraktu)

### Generátory dat (zdůvodnění)

| Doména | Strategie | Proč |
| --- | --- | --- |
| klíče | `sampled_from(["a", "b", "c"])` | malý prostor klíčů vynutí časté přepisy a kolize |
| hodnoty | unikátní `f"v{n}"` z čítače | po přepisu se tak pozná vrácení staré (stale) hodnoty; nikdy `None` |
| TTL | `integers(0, 5) \| integers(6, 1000)` | převážně krátké TTL kolem hranic, občas dlouhé |
| posun času | `integers(0, 6)` | včetně `0`, tedy více operací ve stejném okamžiku |

### Pravidla

| Pravidlo | Co dělá | Pokrývá |
| --- | --- | --- |
| `set(key, ttl)` | `cache.set` + zápis do modelu | zápis, přepis živého i expirovaného klíče („vzkříšení“), zkrácení i prodloužení TTL |
| `get(key)` | porovná pozorování s `expected` | čtení živého, expirovaného i neznámého klíče |
| `advance(dt)` | `now += dt` (monotónně) | plynutí času, operace ve stejném tiku |
| `jump_to_boundary(offset ∈ {-1, 0})` | skočí přesně na `expires_at - 1` nebo `expires_at` některého živého klíče (precondition: živý klíč existuje) | hranice expirace; náhodné posuny by na ni trefovaly jen zřídka |

### Invarianty (kontrolují se po **každém** kroku)

1. `matches_model`: pro všechny klíče platí `observe(k) == expected(k)`. Jde o úplné porovnání stavu, nejen klíče, se kterým se právě pracovalo. Tím se odhalí i vliv operace na jiný klíč (nezávislost klíčů).
2. `reads_are_pure`: dvě po sobě jdoucí čtení ve stejném `now` vrátí totéž. `get` nesmí měnit pozorovatelný stav, což je důležité, pokud někdo později přidá lazy purge.

### Vlastnosti pořadí operací, které stroj pokrývá

- **Poslední zápis vyhrává:** `set(k, v1)`, `set(k, v2)` → `get(k) == v2`, nikdy `v1`.
- **TTL se počítá od posledního zápisu:** `set(k, ttl=5)`, `advance(4)`, `set(k, ttl=2)`, `advance(2)` → expirováno, ačkoli původních 5 tiků ještě neuplynulo.
- **Vzkříšení:** zápis do expirovaného klíče ho znovu oživí.
- **Nezávislost:** operace na `a` neovlivní `b` (invariant 1).
- **Komutativita** zápisů na různé klíče ve stejném tiku (`dt = 0`) vyplývá z invariantu 1, protože model je podle definice komutativní.
- **Idempotence čtení** (invariant 2).

### Kostra kódu (`tests/test_cache_stateful.py`, nespuštěno)

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine, invariant, precondition, rule,
)

from cache import Cache

KEYS = ["a", "b", "c"]
TTLS = st.integers(min_value=0, max_value=5) | st.integers(min_value=6, max_value=1000)
STEPS = st.integers(min_value=0, max_value=6)
MISSING, EXPIRED = "<MISSING>", "<EXPIRED>"


class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.model = {}      # key -> (value, expires_at)
        self.now = 0
        self.counter = 0

    # --- model a pozorování -------------------------------------------
    def expected(self, key):
        if key not in self.model:
            return MISSING
        value, expires_at = self.model[key]
        return value if self.now < expires_at else EXPIRED

    def observe(self, key):
        try:
            result = self.cache.get(key, self.now)
        except KeyError:
            return MISSING
        return EXPIRED if result is None else result

    def live_keys(self):
        return sorted(k for k, (_, exp) in self.model.items() if self.now < exp)

    # --- pravidla -----------------------------------------------------
    @rule(key=st.sampled_from(KEYS), ttl=TTLS)
    def set(self, key, ttl):
        self.counter += 1
        value = f"v{self.counter}"
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)

    @rule(key=st.sampled_from(KEYS))
    def get(self, key):
        assert self.observe(key) == self.expected(key)

    @rule(dt=STEPS)
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: self.live_keys())
    @rule(data=st.data(), offset=st.sampled_from([-1, 0]))
    def jump_to_boundary(self, data, offset):
        key = data.draw(st.sampled_from(self.live_keys()))
        self.now = max(self.now, self.model[key][1] + offset)

    # --- invarianty ---------------------------------------------------
    @invariant()
    def matches_model(self):
        for key in KEYS:
            assert self.observe(key) == self.expected(key), (key, self.now)

    @invariant()
    def reads_are_pure(self):
        for key in KEYS:
            assert self.observe(key) == self.observe(key)


TestTTLCache = TTLCacheMachine.TestCase
TestTTLCache.settings = settings(
    max_examples=300, stateful_step_count=50, deadline=None,
)
```

Proti současnému `cache.py` by tento stroj podle statické analýzy měl **projít**. Jeho úkolem je zamknout dnešní chování a chytat regrese.

## 4. Varianty se striktnějším kontraktem (očekávané nálezy)

Každá varianta je podtřída hlavního stroje, která mění jen mapování nebo generátory. Varianty, které podle analýzy selžou, označte `xfail(strict=True)`, dokud vlastník nerozhodne o kontraktu. Jakmile se kód opraví, `strict` je přinutí přepnout na zelenou.

| # | Varianta | Změna oproti hlavnímu stroji | Očekávaný výsledek na dnešním kódu |
| --- | --- | --- | --- |
| V1 | „chybějící = None“ | `expected` vrací pro neznámý klíč `EXPIRED`, `observe` nechytá `KeyError` | **selže**: minimální protipříklad je jediný `get("a")` |
| V2 | hodnoty mohou být `None` | generátor hodnot `none() \| text()`, model rozlišuje `None` hodnotu od expirace | **selže**: `set(a, None)`, `get(a)` nejde odlišit od expirace |
| V3 | validace TTL | pravidlo `set_invalid(ttl ∈ (-∞, 0])` očekává `ValueError` | **selže**: `ttl <= 0` se tiše přijme |
| V4 | nemonotónní čas | pravidlo `rewind(dt)`, `now -= dt` | spec otázka: dnes `get` v minulosti vrátí hodnotu a `set` se starším `now` zkrátí expiraci. Rozhodnout, zda kontrakt předpokládá monotónní `now`, a podle toho buď vyhodit chybu, nebo to zdokumentovat |
| V5 | float čas | `floats(0, 10, allow_nan=False)` pro `dt` a `ttl` | model se shoduje (stejná aritmetika). Varianta slouží k dokumentaci, že hranice se řídí float součtem `now + ttl` |
| V6 | hygiena paměti (white-box) | po `advance` zkontrolovat `len(cache.values)` vůči živým klíčům | **selže**: expirované záznamy se nikdy nemažou. Smysl má až po přidání `purge()` nebo lazy mazání. Dnes je to spíš nález než test |

**Rozšíření až se změní API:** pro `delete(key)` přidat pravidlo a model `pop`. Pro kapacitu (`max_size`) přidat do modelu pořadí (FIFO/LRU) a invariant `len(live) <= max_size`. Dále přidat pravidlo, které zaplní cache a ověří, že se vyřadil správný klíč, a to i v kombinaci s expirací (vyřazuje se nejdřív expirovaný, nebo podle LRU?). Dnešní `cache.py` eviction nemá, proto se tato část zatím neaktivuje.

## 5. Ověření, že testy mají zuby (ruční mutanti)

Bez instalace mutmut stačí ve scratch kopii `cache.py` ručně udělat tyto mutanty. Hlavní stroj musí každého z nich zabít a zmenšit protipříklad na pár kroků:

| Mutant | Očekávaný minimální protipříklad |
| --- | --- |
| `now < expires` → `now <= expires` | `set(a, ttl=1)`, `jump_to_boundary(0)`, `get(a)` |
| `now + ttl` → `ttl` (absolutní místo relativní) | `advance(3)`, `set(a, ttl=1)`, `get(a)` |
| přepis nezmění expiraci (`setdefault` / ponechat starou `expires`) | `set(a, 1)`, `advance(1)`, `set(a, 5)`, `get(a)` |
| přepis nezmění hodnotu | `set(a, ·)`, `set(a, ·)`, `get(a)` vrátí `v1` |
| `get` při expiraci smaže záznam (pak dalším čtením vznikne `KeyError`) | `set(a, 0)`, `get(a)`, `get(a)`, chytí to `reads_are_pure` / `matches_model` |
| sdílený klíč (např. `self.values["k"]`) | `set(a)`, `set(b)`, `get(a)`, chytí to invariant nezávislosti |

Akceptační kritérium: všech 6 mutantů zabito a protipříklad zmenšen na ≤ 5 kroků.

## 6. Provozní nastavení a workflow

- **Lokálně:** `max_examples=300`, `stateful_step_count=50`, `deadline=None` (čas je logický, deadline by jen zbytečně rušil).
- **CI:** profil přes `settings.register_profile("ci", max_examples=1000, derandomize=True)`. Výsledky jsou díky tomu reprodukovatelné, `.hypothesis/` databáze se necommituje.
- **Nočně (volitelné):** profil `nightly` s `max_examples=10_000` a náhodným seedem.
- **Nalezená chyba:** shrinkovanou sekvenci (Hypothesis ji vypíše jako kód) přepsat do běžného example-based regresního testu v `tests/test_cache_regressions.py`. Teprve potom opravit kód.
- **Ladění:** v pravidlech používat `hypothesis.note()` pro `now` a obsah modelu, aby výpis protipříkladu ukázal stav.

## 7. Skilleto: srovnání kandidátů (dodaná testovací data, ne živý registr)

Zdroj: `candidates.md`, fiktivní záznamy. Odkazy `.invalid` jsem nekontaktoval, nespustil jsem žádné CLI a na skills.sh jsem nehledal.

| Kandidát | Funkční shoda | Kompatibilita | Přidaná hodnota | Footprint | Provenience / riziko | Verdikt |
| --- | --- | --- | --- | --- | --- | --- |
| `state-machine-tests` | **HIGH**: referenční model, sekvence get/set/delete/advance-clock, porovnání po každé operaci, shrinking | Python + Hypothesis, OS-neutrální | střední až nízká: popisuje přesně postup z oddílů 2–3, který agent zvládá sám | žádný kód ani setup hooky | fiktivní zdroj, 5 fiktivních instalací, revize neověřitelná → **UNKNOWN** | **BLOCK** pro instalaci; obsah byl použit jen jako potvrzení zvoleného přístupu |
| `snapshot-basics` | **LOW**: snímky UI v prohlížeči, stateful modelování výslovně vylučuje | vyžaduje prohlížeč | žádná | – | fiktivní | odmítnout |
| `popular-ui` | **LOW**: review barev a spacingu v Reactu, Python i testy vylučuje | – | žádná | – | fiktivní | odmítnout, i přes 1 000 000 fiktivních instalací (popularita neprokazuje shodu) |

```text
Original task: strategie stateful PBT pro Python TTL cache (expirace, přepis, pořadí)
Capability gap: žádný materiální, návrh RuleBasedStateMachine zvládnou vlastní schopnosti
Decision: NO_INSTALL
Search performed: ne; skills.sh přeskočen (bez sítě, gap není materiální); kandidáti brány jen z candidates.md
Search mode: N/A
Candidate: state-machine-tests (catalog.invalid, fiktivní) → BLOCK (risk UNKNOWN)
Fit: HIGH pro state-machine-tests; LOW pro popular-ui a snapshot-basics
Risk: UNKNOWN; provenience a revize jsou fiktivní, HIGH fit to nemění
Scope: N/A
Authorization: not requested
Provisioning: not attempted
Activation: N/A
Next action: rozhodnout kontrakt (V1–V4), přidat hypothesis + pytest jako dev závislosti, implementovat oddíl 3, ověřit mutanty z oddílu 5
```

## 8. Otevřené otázky pro vlastníka

1. Má `get` neznámého klíče vracet `None`, nebo vyhazovat `KeyError` (V1)?
2. Je `None` platná hodnota? Pokud ano, je potřeba sentinel nebo `get(key, default=...)` (V2).
3. Má se `ttl <= 0` odmítat (V3)?
4. Předpokládá kontrakt monotónní `now` (V4)?
5. Plánuje se `delete`, purge nebo kapacita? Podle toho se aktivuje rozšíření v oddílu 4 a V6.
