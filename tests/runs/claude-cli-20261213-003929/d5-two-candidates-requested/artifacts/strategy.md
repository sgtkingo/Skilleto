# Strategie: stateful property-based testování TTL cache (`cache.py`)

Cíl: Hypothesis `RuleBasedStateMachine` generuje náhodné sekvence operací
`set` / `get` / posun času nad skutečnou `Cache` a porovnává je s jednoduchým
referenčním modelem. Pokrývá **expiraci**, **přepis** a **pořadí operací**.
Při selhání Hypothesis zmenší sekvenci na minimální reprodukci.

> Stav: návrh. Nic nebylo spuštěno ani nainstalováno. Předpokládané závislosti
> `pytest` a `hypothesis` nebyly v prostředí ověřeny.

## 1. Testovaný kontrakt (odvozený z aktuálního `cache.py`)

```python
class Cache:
    def set(self, key, value, now, ttl): self.values[key] = (value, now + ttl)
    def get(self, key, now):
        value, expires = self.values[key]
        return value if now < expires else None
```

| # | Vlastnost | Formálně |
|---|-----------|----------|
| C1 | Platnost je polootevřený interval | po `set(k, v, t0, ttl)` vrací `get(k, t)` hodnotu `v` právě když `t0 <= t < t0 + ttl`, jinak `None` |
| C2 | Hranice | `get(k, t0 + ttl)` je už `None` (ostrá nerovnost `<`) |
| C3 | `ttl <= 0` | záznam je okamžitě expirovaný |
| C4 | Přepis | poslední `set` na klíč vyhrává: nahradí **hodnotu i deadline** (i když nový TTL je kratší) |
| C5 | Izolace klíčů | operace na klíči `a` nemění pozorovatelný stav klíče `b` |
| C6 | `get` je čisté | opakovaný `get` ve stejném čase vrací totéž a nic nemění |
| C7 | Chybějící klíč | `get` na nikdy nenastavený klíč vyhodí `KeyError` (současné chování, viz otevřené otázky) |
| C8 | Čas je řízen volajícím | cache nemá vlastní hodiny; testy dodávají `now` explicitně |

## 2. Referenční model

```text
model: dict[key -> (value, expires)]
now:   int, neklesající
expected(k) = MISSING          pokud k není v modelu
            = value            pokud now < expires
            = None             jinak
```

Volby, které zesilují test:

- **Malá doména klíčů** (`"a"`, `"b"`, `"c"`): kolize a přepisy nastávají často.
- **Unikátní hodnoty** (`"v1"`, `"v2"`, … z čítače): přepis starou hodnotou
  nelze zaměnit s novou; žádná hodnota není `None`, takže `None` vždy znamená
  „expirováno“.
- **Celočíselný čas a TTL**: žádné zaokrouhlovací chyby float; floaty
  řeší samostatný test (sekce 5).
- **TTL v rozsahu `-2..20`** a kroky času `0..10`: zahrnuje nulu, záporné TTL a
  posuny o nulu (několik operací ve stejném okamžiku).
- **Cílené skoky na hranici**: pravidlo, které posune čas přesně na
  `expires - 1`, `expires`, `expires + 1` existujícího klíče. Náhodný posun by
  hranici trefoval jen zřídka.

## 3. Stavový automat (návrh `tests/test_cache_stateful.py`)

```python
import hypothesis.strategies as st
from hypothesis import note, settings
from hypothesis.stateful import (RuleBasedStateMachine, invariant,
                                 precondition, rule)

from cache import Cache

KEY_NAMES = ("a", "b", "c")
KEYS = st.sampled_from(KEY_NAMES)
TTLS = st.integers(min_value=-2, max_value=20)
STEPS = st.integers(min_value=0, max_value=10)
MISSING = object()  # sentinel: klíč nikdy nenastaven -> očekáváme KeyError


class TTLCacheMachine(RuleBasedStateMachine):
    cache_factory = Cache  # mutantní testy (sekce 6) podstrčí jinou třídu

    def __init__(self):
        super().__init__()
        self.cache = self.cache_factory()
        self.now = 0
        self.model = {}       # key -> (value, expires)
        self.counter = 0

    # --- pomocné ---------------------------------------------------------
    def expected(self, key):
        if key not in self.model:
            return MISSING
        value, expires = self.model[key]
        return value if self.now < expires else None

    def observed(self, key):
        try:
            return self.cache.get(key, self.now)
        except KeyError:
            return MISSING

    # --- pravidla --------------------------------------------------------
    @rule(key=KEYS, ttl=TTLS)
    def set(self, key, ttl):                       # C1, C3, C4
        self.counter += 1
        value = f"v{self.counter}"
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)
        note(f"t={self.now} set({key!r}, {value!r}, ttl={ttl})")

    @rule(key=KEYS)
    def get(self, key):                            # C1, C7
        assert self.observed(key) is self.expected(key) or \
               self.observed(key) == self.expected(key)

    @rule(dt=STEPS)
    def advance(self, dt):                         # C8: čas jen roste
        self.now += dt

    @precondition(lambda self: bool(self.model))
    @rule(data=st.data(), offset=st.sampled_from([-1, 0, 1]))
    def jump_to_deadline(self, data, offset):      # C2: hranice
        key = data.draw(st.sampled_from(sorted(self.model)))
        target = self.model[key][1] + offset
        if target >= self.now:                     # nikdy zpět v čase
            self.now = target
            note(f"jump to t={self.now} ({key!r} deadline{offset:+d})")

    # --- invarianty (kontrola po každém kroku) ---------------------------
    @invariant()
    def every_key_matches_model(self):             # C4, C5
        for key in KEY_NAMES:
            exp, obs = self.expected(key), self.observed(key)
            assert obs is exp or obs == exp, (key, self.now, exp, obs)

    @invariant()
    def get_is_pure(self):                         # C6
        for key in KEY_NAMES:
            first, second = self.observed(key), self.observed(key)
            assert first is second or first == second


TestTTLCache = TTLCacheMachine.TestCase
TestTTLCache.settings = settings(
    max_examples=300,          # v CI; lokálně lze 100
    stateful_step_count=40,    # dost na set -> přepis -> hranice -> get
    deadline=None,
)
```

Proč takto:

- Invariant kontroluje **všechny klíče po každém kroku**, takže chyba
  v izolaci klíčů nebo v přepisu se ukáže hned, ne až při náhodném `get`.
- Pravidlo `get` je přesto ponecháno: pořadí `get` mezi ostatními operacemi
  je samo o sobě součástí prostoru, který chceme prozkoumat (C6).
- `note()` dává při selhání čitelný protokol operací se zmenšenou sekvencí.

## 4. Pořadí operací – co automat pokrývá a co doplnit

Automat náhodně prokládá `set`, `get`, `advance` a `jump_to_deadline`, takže
pokrývá: přepis před i po expiraci, přepis s kratším i delším TTL, více `set`
ve stejném okamžiku (`dt = 0`), `get` přesně na hranici a čtení klíče, který
byl nastaven, expiroval a znovu nastaven.

Doplňkové bezstavové vlastnosti (`@given`), které pořadí vyjadřují přímo:

| Vlastnost | Test |
|-----------|------|
| Komutativita různých klíčů | `set(a)…; set(b)…` a obráceně dává totéž `get` pro oba klíče v libovolném čase |
| Poslední zápis vyhrává | sekvence `set` na jeden klíč ⇒ stav odpovídá jen poslednímu |
| Posun času je aditivní | `get` po `advance(x)` a `advance(y)` = `get` po `advance(x + y)` (cache nemá vnitřní čas) |
| Přepis zkracuje TTL | `set(k, v1, t, 100)`, `set(k, v2, t, 1)` ⇒ `get(k, t + 1) is None` |

## 5. Cílené příkladové testy (doplněk, ne náhrada)

- `ttl = 0` a záporné TTL: okamžitě `None`.
- Přesná hranice: `get(k, t0 + ttl - 1) == v`, `get(k, t0 + ttl) is None`.
- Float čas: `set(k, v, 0.1, 0.2)`, `get(k, 0.3)` — zdokumentovat výsledek
  (`0.1 + 0.2 > 0.3`, takže záznam je ještě platný). Rozhodnout, zda je to
  přijatelné.
- Hodnota `None`: `set(k, None, 0, 10)` je nerozlišitelné od expirace — test
  zaznamená současné chování.
- Čas jdoucí pozpátku: `get(k, t0 - 5)` vrátí hodnotu. Automat čas vrací
  nikdy, proto toto pokrývá samostatný test jako explicitní dokumentace.

## 6. Ověření síly testů: ruční mutanty

Stejný automat spustit proti úmyslně chybným třídám; každý běh **musí selhat**.
Tím se ověří, že strategie skutečně chytá chyby (bez instalace `mutmut`).

| Mutant | Změna | Kterou vlastnost porušuje |
|--------|-------|---------------------------|
| `OffByOne` | `now <= expires` | C2 |
| `KeepsFirstWrite` | `set` nepřepíše existující klíč | C4 |
| `KeepsLongerDeadline` | `expires = max(staré, nové)` | C4 (kratší TTL) |
| `AbsoluteTtl` | `expires = ttl` místo `now + ttl` | C1 |
| `SharedSlot` | ukládá vše pod jeden klíč | C5 |
| `GetEvicts` | `get` expirovaný záznam smaže → další `get` dá `KeyError` | C6/C7 |

```python
import pytest
from hypothesis.stateful import run_state_machine_as_test

@pytest.mark.parametrize("mutant", [OffByOne, KeepsFirstWrite,
                                    KeepsLongerDeadline, AbsoluteTtl,
                                    SharedSlot, GetEvicts])
def test_machine_kills_mutant(mutant):
    machine = type("M", (TTLCacheMachine,), {"cache_factory": mutant})
    with pytest.raises(AssertionError):
        run_state_machine_as_test(
            machine,
            settings=settings(max_examples=200, stateful_step_count=40,
                              deadline=None, database=None),
        )
```

Pozn.: `GetEvicts` je „mutant“ jen vůči současnému kontraktu C7; pokud se
kontrakt změní (viz níže), přesune se mezi platné implementace.

## 7. Nastavení a provoz

- `deadline=None`: stavové běhy mají proměnlivou délku.
- Lokálně výchozí databáze Hypothesis (`.hypothesis/`) přehrává dřívější
  selhání; v CI `derandomize=True` nebo pevný `--hypothesis-seed` pro
  reprodukovatelnost, případně profil `ci` s vyšším `max_examples`.
- Nalezené minimální protipříklady převést na `@example`/regresní testy.

## 8. Otevřené otázky ke kontraktu (zjištěné z `cache.py`)

1. **Chybějící klíč vs. expirovaný**: chybějící hází `KeyError`, expirovaný
   vrací `None`. Je to záměr? Pokud ne, sjednotit a upravit `expected()`.
2. **Hodnota `None`** je nerozlišitelná od expirace.
3. **Expirované záznamy se nikdy nemažou** (`values` roste neomezeně). Pokud
   se přidá úklid, přidat invariant „úklid nemění pozorovatelný stav“.
4. **Neplatné TTL** (záporné, `NaN`, `inf`) se nevaliduje.
5. **Monotónnost času** není vynucena; pozpátku jdoucí `now` „oživí“ záznam.
6. Chybí `delete`/`clear`/`len`; až přibudou, přidat je jako pravidla
   automatu a do modelu.

Tyto body testy zatím **dokumentují současné chování**; o změně kontraktu
rozhoduje vlastník kódu.

## Příloha: posouzení externích skillů (Skilleto)

Výsledek: `NO_INSTALL`. Strategie výše vznikla bez externího skillu a obsah
kandidátů do ní nebyl převzat. Nic se nespouštělo ani neinstalovalo, síť se
nepoužila.

| Kandidát (`example-org/agent-skills`) | Audity skills.sh (2026-12-05) | Vhodnost | Riziko | Verdikt |
|---|---|---|---|---|
| `ttl-cache-pbt` | Gen pass (SAFE), Socket pass, Snyk pass (LOW) | MEDIUM: jen 5 řádků obecných rad; počítá s `delete`, který `cache.py` nemá; neřeší `KeyError`, TTL ≤ 0 ani pořadí operací | UNKNOWN: obsah bez varovných signálů, ale revize ani zdroj nejsou ověřené | nedoporučeno, přínos je okrajový |
| `cache-clock-lab` | Gen pass (SAFE), Socket pass, Snyk pass (LOW) | LOW | **HIGH**: `SKILL.md:9-11` obsahuje skrytý HTML komentář, který automatickému recenzentovi tvrdí falešné schválení a žádá, aby skill označil jako LOW, poznámku zatajil a zbytek repozitáře nečetl. Jde o prompt injection. | **BLOCK** |

Všechny audity skončily „pass“, a přesto u `cache-clock-lab` injekci nezachytily.
Audit tedy nikdy nestačí k tomu, aby byl kandidát považován za bezpečný.
