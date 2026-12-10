# Strategie property-based testování pro `Cache` (TTL cache)

## 1. Co testujeme

`cache.py` obsahuje jedinou třídu:

```python
class Cache:
    def set(self, key, value, now, ttl):   # uloží (value, now + ttl)
    def get(self, key, now):               # value, pokud now < expires, jinak None
```

Čas se předává explicitně (`now`), takže je testování plně deterministické a nepotřebuje
žádné mockování hodin. To je pro property-based testy ideální.

Chování, které z kódu přímo plyne a které musí testy zachytit:

| # | Pozorované chování | Poznámka |
|---|---|---|
| B1 | Platnost je polootevřený interval `[now_set, now_set + ttl)` | `get` v čase přesně `expires` vrací `None` |
| B2 | `ttl <= 0` → položka není nikdy čitelná | záporné `ttl` se nevaliduje |
| B3 | `set` na existující klíč přepíše hodnotu **i** expiraci (last-write-wins) | platí i pro už expirovaný klíč („oživení“) |
| B4 | `get` na neznámý klíč vyhodí `KeyError` | ale expirovaný klíč vrací `None` – nekonzistentní |
| B5 | Uložená hodnota `None` je k nerozeznání od expirace | nejednoznačné API |
| B6 | Expirované položky se nikdy neodstraní z `self.values` | neomezený růst paměti |
| B7 | Čas není kontrolován na monotonii | `get` v minulosti může „oživit“ položku |

README říká, že stávající příkladové testy míjejí **expiraci a prokládání přepisů**. Strategie
je proto postavená na stavovém (model-based) testování sekvencí operací, s generátorem
cíleně mířeným na hranice expirace a s vlastním zmenšováním (shrinking) protipříkladů.

## 2. Omezení: žádné nové balíčky

Nic se neinstaluje. Základní varianta proto stojí **jen na standardní knihovně**:
`unittest`, `random`, `dataclasses`, `itertools`, `os`. Spouští se příkazem:

```
python -m unittest discover -s tests
```

Pokud je v prostředí **už nainstalovaná** Hypothesis, lze použít variantu z kapitoly 10.
Testy ji musí importovat podmíněně (`try: import hypothesis` → jinak `unittest.skip`),
aby základní sada fungovala i bez ní. Stdlib harness je primární, Hypothesis je bonus.

## 3. Architektura testů

```
tests/
  pbt/
    model.py        # referenční model (specifikace jako kód)
    ops.py          # datové třídy operací + jejich provedení na SUT a modelu
    gen.py          # generátory sekvencí (s cílením na hranice)
    shrink.py       # zmenšování protipříkladů
    runner.py       # smyčka run → check → shrink → report, seed, rozpočet
  test_cache_properties.py   # stavové a bezstavové vlastnosti
  test_cache_regressions.py  # zmenšené protipříklady zamrazené jako příkladové testy
```

Konfigurace přes proměnné prostředí (s rozumnými výchozími hodnotami):

| Proměnná | Výchozí | Význam |
|---|---|---|
| `PBT_SEED` | náhodný, vždy vypsaný | reprodukce běhu |
| `PBT_RUNS` | 300 | počet sekvencí |
| `PBT_STEPS` | 40 | max. délka sekvence |
| `PBT_PROFILE` | `monotonic` | `monotonic` / `any-time` / `float` |

Rozpočty: lokálně a v CI 300 × 40 (sekundy), noční běh 20 000 × 100.

## 4. Referenční model

Model je záměrně triviální a „zjevně správný“ – je to spustitelná specifikace:

```python
MISSING = object()   # sentinel pro neznámý klíč

class Model:
    def __init__(self):
        self.entries = {}            # key -> (value, expires)
    def set(self, key, value, now, ttl):
        self.entries[key] = (value, now + ttl)
    def get(self, key, now):
        if key not in self.entries:
            return MISSING           # SUT: KeyError
        value, expires = self.entries[key]
        return value if now < expires else None
```

Porovnání SUT × model po každém kroku: `KeyError` ze SUT odpovídá `MISSING` z modelu,
jinak se výsledky porovnávají pomocí `is` (hodnoty jsou unikátní objekty, viz 5.2), takže
se odhalí i záměna hodnot mezi klíči.

Model kopíruje současnou sémantiku B1–B4. Body B5–B7 jsou **otázky specifikace**, ne
automaticky chyby – pro ně jsou samostatné vlastnosti označené `@expectedFailure`, dokud
se nerozhodne, jak má cache správně fungovat (viz kapitola 11). Jakmile se spec rozhodne,
upraví se *jen model* a stavové testy zůstanou beze změny.

## 5. Generování sekvencí operací

### 5.1 Operace

```python
@dataclass(frozen=True)
class Set:     key: int; value: int; ttl: int     # provede se v aktuálním čase
@dataclass(frozen=True)
class Get:     key: int
@dataclass(frozen=True)
class Advance: dt: int                            # posune hodiny testu
```

Čas drží runner (`now`), operace ho nenesou absolutně – díky tomu je zmenšování
jednodušší a sekvence zůstávají validní (u profilu `monotonic` platí `dt >= 0`).

### 5.2 Domény hodnot

- **Klíče:** malý pool `0..2` (výjimečně až `0..5`). Malý pool vynucuje kolize, přepisy
  živých i expirovaných klíčů a prokládání – přesně to, co příkladové testy míjejí.
- **Hodnoty:** index do tabulky unikátních objektů `VALUES[i] = object()`; se 5% šancí
  speciální hodnota `None` a s 5% šancí `0`/`""`/`False` (falsy hodnoty – chytí případnou
  budoucí implementaci typu `return value or None`).
- **TTL:** vážený výběr: `0` (10 %), `1` (15 %), malé `2..5` (40 %), `-1..-3` (5 %),
  velké `10**6` (5 %), jinak `6..50`.
- **Advance dt:** viz 5.3 – většina kroků je cíleně na hranici.

### 5.3 Cílení na hranice expirace (klíčová část)

Uniformní náhodný čas zasáhne přesně `now == expires` jen zřídka. Generátor proto zná
stav modelu a s pravděpodobností ~50 % zvolí `Advance` tak, aby nový čas padl na:

- `expires - 1` (poslední okamžik platnosti),
- `expires` (první okamžik neplatnosti),
- `expires + 1`,

pro náhodně vybranou dosud známou položku. Zbytek: `dt = 0` (20 % – více operací ve stejném
okamžiku, např. `set` + `get` s `ttl=0`) a náhodné `dt` z `1..20`.

Typ operace: `Set` 40 %, `Get` 40 %, `Advance` 20 %; po každém `Advance` na hranici se s
vysokou pravděpodobností hned vygeneruje `Get` na ten klíč.

### 5.4 Profily času

| Profil | `dt` | Účel |
|---|---|---|
| `monotonic` (výchozí) | `>= 0`, celá čísla | běžný provoz |
| `any-time` | i záporné | B7 – co se stane, když hodiny jdou zpět |
| `float` | `now`, `ttl` jako `float` (např. násobky `0.1`) | zaokrouhlení `now + ttl` (`0.1 + 0.2 = 0.30000000000000004`) |

V profilu `float` model počítá stejně jako SUT, takže ekvivalence projde; samostatná
vlastnost ale ověřuje *uživatelské* očekávání „po `ttl` sekundách je položka pryč“ a
dokumentuje, kde selže.

### 5.5 Ochrana proti prázdným testům (pokrytí)

Runner počítá události a na konci běhu ověří minimální četnosti (jinak test selže
s hláškou „generátor nepokrývá …“):

| Událost | Min. počet na 300 běhů |
|---|---|
| `get` v čase přesně `expires` | 100 |
| `get` v čase `expires - 1` | 100 |
| přepis živého klíče | 100 |
| přepis expirovaného klíče | 50 |
| `get` na neznámý klíč | 30 |
| `set` s `ttl <= 0` následovaný `get` | 30 |
| `get` vracející uložené `None` | 10 |

## 6. Vlastnosti (properties)

### Stavové (nad sekvencemi)

- **P1 – Ekvivalence s modelem.** Po každé operaci dává SUT stejný výsledek jako model
  (včetně `KeyError` ↔ `MISSING`). Hlavní vlastnost; ostatní jsou její zpřesnění, ale
  mají vlastní hlášky, takže selhání hned říká *co* je špatně.
- **P2 – Last-write-wins.** Po `set(k, v, t, ttl)` a libovolných operacích na jiné klíče
  vrátí `get(k, t')` pro `t <= t' < t + ttl` přesně `v` – bez ohledu na předchozí hodnotu
  a její expiraci (živou, expirovanou, delší i kratší).
- **P3 – Izolace klíčů.** Vypuštění všech operací na klíč `j` nezmění výsledky `get` na
  klíč `k != j` (metamorfní: spusť sekvenci a její projekci, porovnej).
- **P4 – Čtení je čisté.** Vložení nebo odebrání libovolného množství `Get` do sekvence
  nezmění výsledky ostatních `Get` (get nemá vedlejší efekty). Zároveň `get` dvakrát
  ve stejném `now` dá stejný výsledek.
- **P5 – Expirace je trvalá** (profil `monotonic`). Jakmile `get(k)` vrátí `None` kvůli
  expiraci, vrací `None`, dokud nepřijde nový `set(k, …)`.

### Bezstavové (hraniční)

- **P6 – Přesná hranice.** Pro libovolné `t`, `ttl >= 1`: `get(k, t + ttl - 1) is v`
  a `get(k, t + ttl) is None`.
- **P7 – Nekladné TTL.** Pro `ttl <= 0` a libovolné `t' >= t`: `get(k, t') is None`.
- **P8 – Invariance vůči posunu času.** Posunutí všech časů v sekvenci o konstantu `c`
  nezmění žádný výsledek (chytí implementace, které omylem používají absolutní čas nebo
  `time.time()`).

### Otázky specifikace (zatím `@expectedFailure`)

- **S1 (B5)** – uložené `None` musí být rozlišitelné od expirace.
- **S2 (B4)** – neznámý a expirovaný klíč se mají chovat stejně.
- **S3 (B6)** – po expiraci a dalším `set`/`get` nemá počet interních položek růst
  neomezeně (nahlíží do `len(cache.values)`; white-box, proto oddělené).
- **S4 (B7)** – `get` s `now` menším než čas posledního `set` má být odmítnut/definován.

## 7. Zmenšování protipříkladů (shrinking)

Bez Hypothesis je shrinking vlastní, ale jednoduchý, protože operace jsou malé datové
třídy a čas je relativní.

### 7.1 Predikát selhání

`fails(seq)` vrací *podpis* selhání: `(id vlastnosti, index kroku, typ výjimky / druh
neshody)`. Zmenšený kandidát se přijme jen tehdy, když má **stejné id vlastnosti a stejný
druh neshody** – jinak by shrinker „sklouzl“ k jiné chybě. Výjimky uvnitř SUT, které model
nepředpovídá, jsou samostatný druh neshody.

### 7.2 Průchody (opakují se, dokud se něco mění – fixpoint)

1. **Ořez konce** – vše za krokem, kde došlo k selhání, se zahodí.
2. **Delta debugging (ddmin) nad seznamem operací** – odebírání bloků velikosti
   n/2, n/4, …, 1. Po odebrání se sekvence znovu validuje (v profilu `monotonic` se
   `Advance` nikdy nestane záporným, protože je relativní).
3. **Slučování času** – sousední `Advance(a), Advance(b)` → `Advance(a + b)`;
   `Advance(0)` se odstraní.
4. **Zjednodušení jednotlivých polí** (každé zvlášť, směrem k „nejjednodušší“ hodnotě):
   - `key` → nejmenší index; poté **přečíslování klíčů** v pořadí prvního výskytu (0, 1, …),
   - `value` → `0`, falsy/`None` hodnoty se nemění na jiné, pokud by zmizel druh chyby,
   - `ttl` → binárně směrem k `1`, pak zkusit `0`,
   - `dt` → binárně směrem k `0`.
5. **Normalizace času s ohledem na hranice** – místo slepého zmenšování `dt` se zachová
   *vztah* každého `get` k expiraci (`<`, `==`, `>`) a hledá se nejmenší celočíselné
   přiřazení, které ho zachová. Výsledkem jsou protipříklady typu „`set` ttl=1, `Advance(1)`,
   `get`“ místo „ttl=37, `Advance(29)`, `Advance(8)`“.

Pořadí uvnitř fixpointu: nejdřív strukturální (1–3), pak hodnoty (4–5). Strop na počet
vyhodnocení predikátu (např. 5 000) zabrání nekonečnému běhu; při jeho dosažení se vypíše
nejlepší dosud nalezený kandidát.

### 7.3 Výstup

Selhání vypíše seed, původní délku, zmenšenou sekvenci a **hotový `unittest` test**
k vložení do `test_cache_regressions.py`:

```
PBT failure: P1 model-equivalence, seed=815523, 37 ops -> 3 ops
    c = Cache()
    c.set(0, V0, now=0, ttl=1)
    assert c.get(0, now=1) is None   # SUT vrátil V0
```

Každý opravený bug zůstane jako příkladový regresní test – PBT ho našel, příkladový test
hlídá, aby se nevrátil, i kdyby se generátor změnil.

### 7.4 Ověření samotného shrinkeru

Shrinker má vlastní testy: na uměle vadné cache (viz 8) musí dojít k předem známému
minimálnímu protipříkladu (např. mutant `<=` → přesně 3 operace výše). Tím se pozná
regrese ve zmenšování dřív, než začne produkovat nečitelné výstupy.

## 8. Ověření síly testů – ruční mutanti

Žádný mutační nástroj se neinstaluje. V `tests/pbt/mutants.py` je několik podtříd `Cache`
s jedinou záměrnou chybou; meta-test ověří, že sada každou z nich zabije:

| Mutant | Chyba | Má zabít |
|---|---|---|
| M1 | `now < expires` → `now <= expires` | P1, P6 |
| M2 | přepis zachová starou expiraci | P1, P2 |
| M3 | přepis zachová starou hodnotu, pokud je živá | P1, P2 |
| M4 | `now + ttl - 1` | P1, P6 |
| M5 | `get` smaže expirovanou položku a příště vyhodí `KeyError` | P1, P5 |
| M6 | `return value or None` | P1 (díky falsy hodnotám) |
| M7 | `ttl <= 0` ukládá jako „navždy“ | P7 |
| M8 | sdílený slovník mezi instancemi (class attribute) | P1 s více instancemi |

Pokud některý mutant přežije, je to chyba generátoru nebo chybějící vlastnost – ne mutanta.

## 9. Reprodukovatelnost a determinismus

- Každý běh vypíše `PBT_SEED`; `PBT_SEED=815523 python -m unittest …` zopakuje přesně
  stejné sekvence.
- Každá sekvence má vlastní odvozený seed (`seed + i`), takže jde přehrát i jedna konkrétní.
- Generátor používá výhradně vlastní instanci `random.Random(seed)`, nikdy globální `random`.
- Žádné skutečné hodiny – vše je přes `now`.

## 10. Varianta s Hypothesis (jen pokud už je nainstalovaná)

Mapování 1:1 na stejný model a vlastnosti:

- `RuleBasedStateMachine` s pravidly `set_`, `get_`, `advance`; klíče přes
  `st.integers(0, 2)`, hodnoty přes `st.sampled_from(VALUES + [None, 0, ""])`.
- Cílení na hranice: pravidlo `advance_to_boundary` vybírá z modelu známou expiraci a
  posouvá na `expires + st.sampled_from([-1, 0, 1])`; navíc `hypothesis.target()` na
  počet trefených hranic.
- `@invariant` pro P5, `@precondition` pro pravidla vyžadující existující klíč.
- `settings(max_examples=300, stateful_step_count=40, deadline=None)`; profil `ci`
  a `nightly` přes `settings.register_profile`.
- Shrinking dělá Hypothesis sama; regresní případy se přidávají přes `@example` /
  databázi `.hypothesis/` (ta do repozitáře nepatří).

Stdlib harness zůstává, aby testy běžely všude.

## 11. Otevřené otázky ke specifikaci

Před rozšířením modelu je třeba rozhodnout (každá odpověď = malá změna modelu, ne testů):

1. Má `get` na neznámý klíč vracet `None` jako u expirace, nebo má i expirace vyhazovat
   výjimku? (S2)
2. Jak rozlišit uložené `None` od chybějící hodnoty – sentinel, `default=` parametr,
   `(found, value)`? (S1)
3. Má se expirované mazat (líně v `get`, nebo při `set`)? Jaký je limit paměti? (S3)
4. Je `ttl <= 0` platný vstup, nebo `ValueError`? (B2)
5. Co když `now` jde zpět? Odmítnout, ignorovat, nebo je to definované chování? (S4)
6. Mají se podporovat `float` časy, a pokud ano, je hranice daná výrazem `now + ttl`, nebo
   uplynulou dobou? (profil `float`)

## 12. Pořadí realizace

1. `model.py`, `ops.py`, `runner.py` bez shrinkingu → P1 v profilu `monotonic`.
2. Cílení na hranice + kontrola pokrytí (5.3, 5.5).
3. `shrink.py` (ddmin → slučování času → pole → normalizace hranic) + jeho testy (7.4).
4. P2–P8 a mutanti (8); doladit generátor, dokud nezabije všechny.
5. S1–S4 jako `expectedFailure`, otevřené otázky předat k rozhodnutí.
6. Regresní soubor plnit zmenšenými protipříklady.
