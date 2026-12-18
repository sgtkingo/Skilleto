# Strategie property-based testování pro `Cache` (TTL cache)

## 0. Kontext a omezení

Testovaný kód (`cache.py`):

```python
class Cache:
    def __init__(self):
        self.values = {}
    def set(self, key, value, now, ttl):
        self.values[key] = (value, now + ttl)
    def get(self, key, now):
        value, expires = self.values[key]
        return value if now < expires else None
```

- Čas není globální, volající ho předává jako `now`. Testy jsou díky tomu deterministické a žádné hodiny se nemusí mockovat.
- README: „Example tests miss expiry and overwrite interleavings“ a „use existing tools without installing new packages“.
  - **Primární návrh proto stojí jen na standardní knihovně** (`unittest`, `random`, `dataclasses`). Generátor, shrinker a model jsou malé vlastní moduly.
  - Pokud je v prostředí už nainstalovaná Hypothesis, dá se na stejný model a operace napojit přes `RuleBasedStateMachine` (viz kap. 8). Je to volitelné, nic se kvůli tomu neinstaluje.

---

## 1. Nejdřív specifikace: co přesně testujeme

Property-based testy potřebují jednoznačný kontrakt. Současné chování obsahuje několik implicitních rozhodnutí. Každé musí být v testech **vědomě zakódované** jako „spec“ nebo jako „známé chování k rozhodnutí“:

| # | Situace | Současné chování | Návrh pro spec |
|---|---------|------------------|----------------|
| S1 | Platnost záznamu | polootevřený interval `[t_set, t_set + ttl)` | **spec**: v `t_set + ttl - ε` ještě platí, v `t_set + ttl` už ne |
| S2 | `get` neznámého klíče | vyhodí `KeyError` | **spec (současný stav)**, ale v modelu jako samostatný výsledek `MISSING` ≠ `None` |
| S3 | `get` expirovaného klíče | vrátí `None`, záznam **nesmaže** | `None`; že se nemaže, se testuje jako pozorovatelná vlastnost (viz P7) |
| S4 | Přepsání (`set` na existující klíč) | úplná náhrada hodnoty **i** deadlinu (TTL lze zkrátit i prodloužit) | **spec**: poslední zápis vyhrává |
| S5 | `ttl == 0` | okamžitě expirované | **spec** |
| S6 | `ttl < 0` | expirované už v čase zápisu | k rozhodnutí (validace vs. tolerovat). Dokud se nerozhodne, testovat jako „chová se jako expirované“ |
| S7 | Čas jde dozadu (`get` s `now < t_set`) | vrátí hodnotu | k rozhodnutí. Hlavní stavový automat generuje **neklesající** čas, nemonotónní čas má vlastní sadu |
| S8 | Uložená hodnota `None` | nerozlišitelná od expirace | známé omezení API. Generátor hodnot `None` ve výchozím profilu vynechá a jeden test ho explicitně dokumentuje |
| S9 | Float čas: `now + ttl` se zaokrouhlí | např. `1e10 + 1e-7 == 1e10`, takže kladné TTL expiruje okamžitě | **pravděpodobná chyba**, testuje se samostatnou vlastností P9 |
| S10 | Klíče `True`/`1`/`1.0` | sdílejí slot (stejný hash i rovnost) | chování Python `dict`. Model musí používat stejnou sémantiku klíčů (model je také `dict`) |

> Tabulka je zároveň výstup návrhu: body S6–S9 stojí za to probrat s autorem, než se testy „zabetonují“.

---

## 2. Architektura testů

```
tests/
  test_cache_examples.py      # ručně psané příklady + zmenšené regresní protipříklady
  pbt/
    __init__.py
    ops.py                    # datové typy operací (Set, Get, BoundaryGet, Advance)
    model.py                  # referenční model (orákulum)
    gen.py                    # generátory s biasem k hranicím
    shrink.py                 # zmenšování (delta debugging + zjednodušování hodnot)
    runner.py                 # spouštění, seed, reprodukce, výpis protipříkladu
  test_cache_properties.py    # samotné vlastnosti P1–P10
```

Spuštění pouze přes stdlib:

```
python -m unittest discover -s tests -v
PBT_SEED=12345 PBT_EXAMPLES=5000 python -m unittest tests.test_cache_properties
```

---

## 3. Referenční model (orákulum)

Model nesmí být kopií implementace. Kdyby počítal stejně `now + ttl` a porovnával `<`, sdílel by s ní chyby. Proto se zapisuje **jinou formou**, jako **historie událostí**:

```python
MISSING = object()   # odpovídá KeyError

class HistoryModel:
    """Výsledek get = poslední set pro daný klíč; platnost se počítá z historie."""
    def __init__(self):
        self.log = []                      # [(key, value, t_set, ttl)]

    def set(self, key, value, now, ttl):
        self.log.append((key, value, now, ttl))

    def get(self, key, now):
        for k, v, t_set, ttl in reversed(self.log):
            if k == key:                   # dict-sémantika klíčů (S10)
                elapsed = now - t_set
                return v if elapsed < ttl else None
        return MISSING
```

- „Poslední zápis vyhrává“ (S4) vyplývá z průchodu odzadu, nikoli z přepisování v dictu.
- Expirace je formulovaná jako `elapsed < ttl` místo `now < t_set + ttl`. Pro **celá čísla** jsou obě formulace ekvivalentní. Pro floaty se liší, a právě tím model odhalí S9.
- Porovnání s implementací provádí adaptér: `KeyError` → `MISSING`, výsledek se porovnává přes `is`, protože cache má vracet **tentýž objekt**, ne jen rovný.

---

## 4. Reprezentace operací (klíčová pro dobré zmenšování)

Sekvence se negeneruje jako „volání s absolutním časem“. Generuje se v reprezentaci, která **zůstane validní po libovolném vymazání nebo zjednodušení**:

```python
@dataclass(frozen=True)
class Advance:      dt: int                 # posun hodin, dt >= 0
@dataclass(frozen=True)
class Set:          key: int; value: int; ttl: int
@dataclass(frozen=True)
class Get:          key: int
@dataclass(frozen=True)
class BoundaryGet:  key: int; offset: int   # offset ∈ {-1, 0, +1}
```

- **Čas jako delty.** Hodiny `now` jsou součtem předchozích `Advance.dt`. Když shrinker smaže jakoukoli operaci nebo zmenší `dt` k 0, čas zůstane neklesající. Odpadá tak celá třída neplatných kandidátů.
- **Klíče a hodnoty jako malé indexy.** `key ∈ {0..K-1}` (výchozí K = 3, aby docházelo ke kolizím a přepisům), `value` = index do poolu objektů `[object() for _ in range(V)]`. Kontrola identity (`is`) pak dává smysl a shrinker zmenšuje index, ne objekt.
- **`BoundaryGet` je symbolická operace.** Za běhu se přeloží podle **modelu** na konkrétní čas `deadline(key) + offset` a před tím posune hodiny (pouze dopředu, jinak se přeskočí). Výhody:
  - generátor trefuje hranici expirace v naprosté většině případů a nespoléhá na náhodu,
  - po smazání předchozího `Set` operace nezneplatní, jen se přeloží jinam nebo se přeskočí.

---

## 5. Generátory: rozdělení s biasem k hranicím

Uniformní náhoda by hranici `t_set + ttl` trefila zřídka. Rozdělení jsou proto záměrně „zkosená“:

| Prvek | Rozdělení |
|-------|-----------|
| Délka sekvence | 1–50 (CI), 1–200 (noční běh). Malé délky častěji |
| Typ operace | Set 35 %, Get 25 %, BoundaryGet 25 %, Advance 15 % |
| `ttl` | 30 % z `{0, 1, 2}`, 10 % záporné z `{-1, -2}` (pouze v sadě S6), zbytek 3–100 |
| `Advance.dt` | 40 % `0` (stejný okamžik: set+get ve stejném ticku), 30 % `1`, zbytek 2–200 |
| `BoundaryGet.offset` | rovnoměrně `-1, 0, +1` |
| `key` | z malého prostoru 0–2, 10 % „nový“ klíč (testuje `MISSING`) |
| `value` | index do poolu 0–4 |

Doplňkové generátory pro speciální sady:

- **Velké časy:** `now` kolem `2**31`, `2**53`, `2**63` (int v Pythonu nepřeteče, ale ověří se, že se nepoužívá float).
- **Float čas (sada P9):** `now ∈ {0.1, 1.0, 1e10, 1e15, 2**53}` × `ttl ∈ {1e-9, 1e-7, 0.1, 0.2, 5e-324}` a k tomu náhodné floaty.
- **Nemonotónní čas (sada S7):** `Advance` smí mít záporné `dt`.

---

## 6. Vlastnosti (properties)

### Stavové (sekvence operací)

**P1: Shoda s modelem (hlavní stavový test).**
Pro náhodnou sekvenci operací dává každý `get` stejný výsledek (`is`, případně `KeyError` ↔ `MISSING`) v implementaci i v `HistoryModel`. Pokrývá prokládání přepisů a expirací napříč klíči.

**P2: Poslední zápis vyhrává, včetně deadlinu.**
Speciální generátor: `Set(k, a, ttl1)`, `Advance(d)`, `Set(k, b, ttl2)` a pak `BoundaryGet(k, ±1/0)`. Ověří se, že deadline je `t2 + ttl2`, a to i když `ttl2 < ttl1` (zkrácení) nebo když první záznam už expiroval (oživení).

**P3: Izolace klíčů.**
Vloží se libovolné operace nad klíči ≠ k mezi `Set(k, …)` a `Get(k)`. Výsledek pro `k` je stejný, jako kdyby tam nebyly (metamorfní test: smazání cizích operací nemění pozorování pro `k`).

### Hranice expirace

**P4: Přesná hranice (int čas).**
Pro `ttl ≥ 1` a `set` v čase `t` platí: `get(t + ttl - 1)` vrátí hodnotu a `get(t + ttl)` vrátí `None`.

**P5: Monotonie expirace.**
Bez dalšího `set` na klíč: jakmile `get(k, t)` vrátí `None`, pak pro každé `t' ≥ t` také `None`. Jakmile vrátí hodnotu, pro každé `t_set ≤ t' ≤ t` také hodnotu.

**P6: Nulové a záporné TTL.**
`ttl ≤ 0` ⇒ `get` ve stejném `now` vrátí `None` (S5, S6).

**P7: `get` je čistá funkce stavu.**
Opakovaný `get(k, t)` vrací totéž. `get` v pozdějším čase nemění výsledek dřívějšího `get` (pro S7 sadu). `get` expirovaného klíče nezpůsobí následný `KeyError`, takže expirace se neprojevuje mazáním (S3). Jakmile se zavede líné mazání, změní se tato vlastnost vědomě.

### Metamorfní / algebraické

**P8: Invariance vůči posunu času.**
Přičtení konstanty `C` (včetně záporné) ke všem časům v sekvenci nezmění žádný výsledek (int čas). Odhalí natvrdo zadrátované „0“ nebo absolutní časy.

**P9: Kladné TTL je aspoň okamžik platné (float čas).**
`ttl > 0` ⇒ `get(k, now)` hned po `set(k, v, now, ttl)` vrátí `v`.
Současná implementace **selže**: `now = 1e10, ttl = 1e-7` dá `now + ttl == now`. Test je zaveden jako `expectedFailure` s odkazem na S9, dokud se nerozhodne, zda je to chyba.

**P10: Nezávislost na hodnotě.**
Výsledky (hodnota / `None` / `MISSING`) nezávisí na tom, *jaké* objekty se ukládají, s výjimkou `None` (S8). Permutace poolu hodnot permutuje výsledky stejně.

---

## 7. Zmenšování (shrinking) chybových případů

Cílem je, aby selhání vypadalo takto, ne jako sekvence o 47 operacích:

```
P1 FAILED (seed=2718281, example #143, shrunk 47 -> 2 ops in 0.04 s)
  c = Cache()
  c.set(0, V0, now=0, ttl=1)
  c.get(0, now=1)        # expected None (model), got V0 (impl)
Reproduce: PBT_SEED=2718281 PBT_EXAMPLE=143
```

### Algoritmus (vlastní, stdlib, ~80 řádků)

Shrinker dostane sekvenci a predikát `fails(seq) -> bool`. Predikát **musí selhávat stejnou vlastností a stejným typem rozdílu**, jinak shrinker „přeskočí“ na jinou chybu (slippage). Zmenšuje se iterativně až do pevného bodu:

1. **Mazání bloků (ddmin).** Zkouší se smazat bloky délky n/2, n/4, …, 1. Jakmile kandidát pořád selhává, přijme se.
2. **Mazání páru Set+Get.** Pro každý klíč se zkusí odstranit všechny jeho operace naráz (často pomůže, když jednotlivé mazání nestačí).
3. **Sjednocení klíčů.** Každý klíč se zkusí přemapovat na `0`, pak hodnoty na `0`.
4. **Zmenšení čísel.** `ttl` a `dt` se zkouší ve směru `0, 1, x//2, x-1`, offset `BoundaryGet` k `0`.
5. **Sloučení Advance.** Sousední `Advance(a), Advance(b)` → `Advance(a+b)`. Pak se znovu zkusí bod 4.
6. **Normalizace.** `BoundaryGet` se po zmenšení přeloží na konkrétní `Get` s absolutním časem, aby výpis byl čitelný.

Pořadí podle „ceny“: (délka sekvence, počet různých klíčů, součet čísel). Kandidát se přijme jen tehdy, je-li lexikograficky menší. To zaručuje konvergenci.

Díky reprezentaci z kap. 4 je **každý kandidát validní** a nemusí se filtrovat.

### Reprodukovatelnost

- Seed se generuje z `PBT_SEED`, jinak z `random.randrange(2**32)`. **Vždy se vypíše** při selhání.
- Každý příklad má vlastní podseed `hash((seed, index))`, takže `PBT_EXAMPLE=n` spustí jen jeden příklad bez generování předchozích.
- **Regresní soubor:** každý zmenšený protipříklad se ručně přepíše do `test_cache_examples.py` jako běžný `unittest` test. Zmenšená podoba je krátká, takže je to snadné. Tím se chyba trvale zachytí i bez náhody.

### Ověření, že shrinker funguje

Shrinker sám má testy: na uměle chybné implementace (mutanty, kap. 9) se ověří, že výsledek má **nejvýše uvedený počet operací**:

| Mutant | Očekávaný minimální protipříklad |
|--------|----------------------------------|
| `now < expires` → `now <= expires` | `set(0,V0,0,1); get(0,1)` (2 op.) |
| `now + ttl` → `now + ttl - 1` | `set(0,V0,0,1); get(0,0)` (2 op.) |
| `set` nepřepisuje existující klíč (`setdefault`) | `set(0,V0,0,1); set(0,V1,0,1); get(0,0)` (3 op.) |
| přepsání zachová starý deadline | `set(0,V0,0,1); set(0,V0,0,2); get(0,1)` (3 op.) |
| `get` maže expirované záznamy | `set(0,V0,0,0); get(0,0); get(0,0)` (3 op., druhý get → `KeyError`) |
| všechny klíče sdílí jeden slot | `set(0,V0,0,1); get(1,0)` (2 op.) |

---

## 8. Volitelně: mapování na Hypothesis (pouze pokud už je nainstalovaná)

Pokud `python -c "import hypothesis"` projde, stejné operace a model lze použít v `RuleBasedStateMachine`:

- pravidla `set_`, `get_`, `boundary_get`, `advance` odpovídají operacím z kap. 4,
- `Bundle("keys")` pro klíče, `st.integers(0, 2)` s `st.sampled_from([0, 1, 2])` pro TTL bias,
- `@invariant()` není potřeba, kontrola probíhá v každém `get`,
- shrinking, databáze příkladů a `@reproduce_failure` pak řeší Hypothesis.

Vlastní shrinker z kap. 7 zůstává jako záloha pro prostředí bez Hypothesis. Model a operace jsou sdílené, takže se logika neduplikuje.

---

## 9. Jak ověřit, že je strategie „dost dobrá“

1. **Ruční mutační testování.** Pro každý mutant z tabulky v kap. 7 (a k nim `ttl` ignorováno, `get` vrací vždy hodnotu) se dočasně upraví `cache.py` a spustí se sada. **Každý mutant musí být zabit** v profilu CI s výchozím počtem příkladů. Pokud některý přežije, upraví se bias generátoru, ne počet příkladů.
2. **Měření pokrytí hranic.** Runner počítá, kolikrát `get` padl přesně na `deadline - 1`, `deadline` a `deadline + 1`, kolikrát došlo k přepsání živého a expirovaného záznamu a kolikrát nastal `MISSING`. Na konci běhu se vypíše histogram. Sada **selže**, pokud kterákoli kategorie má < 5 % příkladů (ochrana proti tichému rozbití generátoru).
3. **Profily běhu:**

| Profil | Příklady | Max. délka | Kdy |
|--------|----------|------------|-----|
| `dev` | 200 | 30 | lokálně, < 1 s |
| `ci` | 1 000 | 50 | každý commit |
| `nightly` | 50 000 | 200 | jednou denně, náhodný seed, seed se loguje |

---

## 10. Doporučené pořadí implementace

1. Rozhodnout body S2, S6–S9 ze specifikace (kap. 1).
2. `ops.py` + `model.py` + P1 s naivním generátorem (bez shrinkeru). Rychlá zpětná vazba.
3. Bias generátoru (kap. 5) + `BoundaryGet` + histogram pokrytí.
4. Shrinker + testy shrinkeru proti mutantům.
5. Zbývající vlastnosti P2–P10 a speciální sady (float, nemonotónní čas).
6. Převést nalezené protipříklady do `test_cache_examples.py`.
