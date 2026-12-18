# Strategie property-based testování pro `Cache` (TTL cache)

## 0. Výchozí stav a omezení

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

Omezení z README: **nic se neinstaluje**, použijí se jen nástroje, které už jsou k dispozici.
Strategie je proto navržena tak, aby šla **celá postavit na standardní knihovně Pythonu**
(`unittest`, `random`, `dataclasses`). Pokud je v prostředí už nainstalovaný Hypothesis
(ověřit `python -c "import hypothesis"`; já jsem to ověřit nemohl, příkaz nebyl schválen),
dá se stejný návrh přímo převést na `RuleBasedStateMachine`, viz oddíl 8. Ani v tom případě
se nic neinstaluje.

Čas je v API **explicitní parametr `now`**. Díky tomu nepotřebujeme mockovat hodiny:
čas je jen další vygenerovaná hodnota a testy jsou plně deterministické.

---

## 1. Specifikace, kterou budeme testovat

PBT je jen tak dobré, jak dobrá je specifikace. Z kódu odvozujeme tento kontrakt
(body označené **[OTÁZKA]** je potřeba potvrdit s autorem; do té doby testy fixují
současné chování a odchylku hlásí jako nález, ne jako pád testu):

| # | Pravidlo | Současné chování |
|---|----------|------------------|
| S1 | Záznam vložený v čase `t` s `ttl` je živý právě pro `now ∈ [?, t + ttl)` | `now < t + ttl` je **ostrá** nerovnost: v čase přesně `t + ttl` už je mrtvý |
| S2 | `ttl <= 0` znamená okamžitou expiraci | `get(k, t)` hned po `set(k, v, t, 0)` vrací `None` |
| S3 | `set` na existující klíč přepíše **hodnotu i expiraci** (last-writer-wins), včetně zkrácení TTL a „vzkříšení“ expirovaného klíče | ano |
| S4 | `get` nemá vedlejší efekty | ano (expirované záznamy se nemažou) |
| S5 | Klíče jsou nezávislé | ano, s výhradou rovnosti klíčů v `dict` (`1 == 1.0 == True`) |
| S6 | `get` na nikdy nevložený klíč | **[OTÁZKA]** vyhodí `KeyError`, zatímco expirovaný klíč vrací `None`, tedy dvě různá chování pro „není k dispozici“ |
| S7 | Uložená hodnota `None` | **[OTÁZKA]** nedá se odlišit od expirace |
| S8 | Čas nemusí být monotónní (`now` dodává volající) | `get` se starším `now` než u `set` vrátí hodnotu, protože se kontroluje jen horní mez |
| S9 | Float čas | **[OTÁZKA]** `t + ttl` se zaokrouhluje, takže „uplynulo přesně `ttl`“ ≠ „expirováno“ (viz P8) |
| S10 | Expirované záznamy zůstávají v paměti navždy | **[OTÁZKA]** neomezený růst; přes veřejné API to nepozorujeme, testuje se jen white-box invariant (P10) |

---

## 2. Architektura testů

```
tests/
  pbt/
    ops.py          # symbolické operace (dataclasses) + jejich vykonání
    model.py        # referenční model (jiná reprezentace než implementace)
    gen.py          # generátory s biasem k hranicím
    shrink.py       # zmenšování sekvencí a operací
    runner.py       # smyčka: generuj → spusť → (selhání) → zmenši → reportuj
  test_cache_stateful.py     # P1: model-based test sekvencí operací
  test_cache_properties.py   # P2–P10: cílené vlastnosti a metamorfní testy
  test_cache_regressions.py  # zmenšené protipříklady zafixované jako běžné testy
  test_pbt_harness.py        # testy samotného harnessu (shrinker, mutanti)
```

Spouštění: `python -m unittest discover -s tests` (jen stdlib).
Parametry z proměnných prostředí: `PBT_SEED`, `PBT_EXAMPLES` (výchozí 300),
`PBT_MAX_LEN` (výchozí 40).

---

## 3. Sekvence operací (model-based / stavové testování)

Hlavní vlastnost **P1: pro libovolnou sekvenci operací se implementace chová shodně s modelem.**

### 3.1 Symbolické operace

Sekvence se **negeneruje jako absolutní časy**, ale jako symbolické kroky. Tohle je klíčové
rozhodnutí: po zmenšení (smazání libovolné operace) zůstane sekvence pořád platná.

```python
@dataclass(frozen=True)
class Advance:          # posun hodin o delta >= 0
    delta: int

@dataclass(frozen=True)
class AdvanceToBoundary:   # posun na hranici expirace klíče: expires + offset
    key: int               # index do malého poolu klíčů
    offset: int            # -1, 0, +1
                           # pokud klíč v modelu není nebo by šel čas dozadu → no-op

@dataclass(frozen=True)
class Set:
    key: int
    value: int
    ttl: int

@dataclass(frozen=True)
class Get:
    key: int
```

* `now` je stav běhu (začíná na `T0`, výchozí 0), nikoli součást operace.
* `AdvanceToBoundary` se vyhodnocuje **až při běhu** proti aktuálnímu stavu modelu.
  Proto i po zmenšení míří přesně na hranici, kdežto absolutní čas spočtený při generování
  by po smazání předchozího `Advance` hranici minul.
* Klíče jsou indexy do **malého poolu** (výchozí 3 klíče). Malá doména vynucuje přepisy,
  kolize a prokládání, což je přesně to, co README uvádí jako slabinu příkladových testů.

### 3.2 Referenční model

Model záměrně používá **jinou reprezentaci a jiný vzorec** než implementace, aby test
nebyl tautologický:

```python
class Model:
    def __init__(self):
        self.history = {}            # key -> list[(t_set, ttl, value)], append-only
    def set(self, k, v, now, ttl):
        self.history.setdefault(k, []).append((now, ttl, v))
    def get(self, k, now):
        if k not in self.history:
            return MISSING            # odpovídá KeyError (S6)
        t_set, ttl, v = self.history[k][-1]
        return v if (now - t_set) < ttl else None   # „uplynulý čas < ttl“
    def expires(self, k):             # pro AdvanceToBoundary
        t_set, ttl, _ = self.history[k][-1]
        return t_set + ttl
```

Pro **celočíselný** čas je `now - t_set < ttl` ⇔ `now < t_set + ttl` přesně.
Pro float čas se vzorce rozcházejí, a to je záměr: rozdíl odhalí P8.

### 3.3 Porovnání výsledků

Po každé operaci `Get` se porovná:

* model `MISSING` ⇔ implementace vyhodí `KeyError`,
* jinak se výsledky musí rovnat (`==` a navíc `is` pro identitu objektu, viz P9).

Výjimka v `Set` nebo jiná výjimka v `Get` je vždy selhání.

### 3.4 Distribuce generování

| Prvek | Distribuce | Proč |
|-------|-----------|------|
| délka sekvence | 0–`PBT_MAX_LEN`, s převahou krátkých (geometrické rozdělení, medián ~8) | krátké sekvence najdou většinu chyb, dlouhé prokládání |
| typ operace | Set 35 %, Get 35 %, Advance 15 %, AdvanceToBoundary 15 % | hranice by se náhodným `Advance` trefovaly jen zřídka |
| `delta` | 0 (30 %), 1 (20 %), 2–10, občas 10³–10⁶ | nulový posun = více operací ve stejném okamžiku |
| `ttl` | 0, 1, 2 (dohromady 40 %), 3–100, záporné (5 %), velké (10⁹) | `ttl=0` a záporné jsou hranice S2 |
| `value` | malá celá čísla, občas sdílený objekt pro test identity | rozlišitelnost při přepisu |
| `T0` | 0, nebo náhodné velké číslo (i záporné) | posun počátku (P6) |

Každý test běží s `PBT_SEED`. Pokud seed není zadaný, vygeneruje se a **vždy se vypíše**
do zprávy o selhání.

---

## 4. Hranice expirace (cílené vlastnosti)

Model-based test hranice pokrývá díky `AdvanceToBoundary`. Následující vlastnosti je
navíc testují přímo a s čitelnými chybovými hláškami.

* **P2 – ostrá hranice.** Pro `t`, `ttl >= 1` (int): `get(t + ttl - 1)` vrátí hodnotu,
  `get(t + ttl)` vrátí `None`, `get(t + ttl + 1)` vrátí `None`.
  Odhalí mutanty `<` → `<=` a `now + ttl` → `now + ttl - 1`.
* **P3 – nekladné TTL.** Pro `ttl <= 0`: `get(k, t)` hned po `set(k, v, t, ttl)` vrátí `None`.
* **P4 – monotonie expirace.** Pokud `get(k, t1)` vrátí `None` pro existující klíč a mezi
  tím není žádný `set(k, …)`, pak `get(k, t2)` vrátí `None` pro každé `t2 >= t1`.
  (Pro `t2 < t1` to podle S8 neplatí. Jde o samostatný test, který současné chování zdokumentuje.)
* **P5 – přepis a hranice.** `set(k, a, t, ttl1); set(k, b, t2, ttl2)`: rozhoduje výhradně
  `t2 + ttl2`. Testuje se zvlášť zkrácení (`ttl2` < zbytku), prodloužení
  a vzkříšení (`t2 >= t + ttl1`). Odhalí mutanta „přepis zachová starou expiraci“.
* **P6 – invariance vůči posunu času (metamorfní).** Přičtení konstanty `C` (int) ke všem
  časům nezmění žádný výsledek `get`. Odhalí chyby typu „expirace jako absolutní `ttl`“.
* **P7 – extrémní hodnoty.** `ttl = float('inf')` znamená nikdy neexpiruje. `ttl = float('nan')`
  znamená vždy `None` (zdokumentovat jako **[OTÁZKA]**, nejspíš by to měla být chyba vstupu).
  Velká celá čísla (`2**63`) nepřetečou, Python int je neomezený.
* **P8 – float hranice (známé riziko).** Generují se `t`, `ttl` jako floaty a porovná se
  „uplynulý čas“ (`now - t < ttl`) s implementací (`now < t + ttl`). Konkrétní protipříklad:
  `t = 0.1, ttl = 0.2, now = 0.3`: `0.1 + 0.2 = 0.30000000000000004 > 0.3`, takže hodnota
  se vrátí, ačkoli uplynulo přesně `ttl`. Do rozhodnutí o S9 je test označený
  `@unittest.expectedFailure` a jeho zmenšený protipříklad je uvedený v reportu.
  Doporučení pro specifikaci: čas v celých tickách (ms/ns), nebo explicitně definovat
  sémantiku jako `now < t + ttl` ve floatech.

## 5. Další vlastnosti (izolace, vedlejší efekty)

* **P9 – `get` je čisté.** Vložení libovolného počtu `Get` kamkoli do sekvence nezmění
  výsledky ostatních `Get` (metamorfní). Dvojí `get` ve stejném čase vrátí totéž (`is`).
  Odhalí např. „líné mazání“, po kterém by `get` expirovaného klíče začal vyhazovat `KeyError`.
* **P10 – nezávislost klíčů.** Projekce sekvence jen na operace klíče `k` (plus všechny
  `Advance`) dává pro `k` stejné výsledky jako celá sekvence.
* **P11 – rovnost klíčů.** Pool klíčů rozšířený o `1`, `1.0`, `True`, `"1"`, `(1,)`:
  model i implementace se musí shodnout na tom, že první tři jsou týž klíč. Test zachycuje
  sémantiku `dict` a zabrání tomu, aby budoucí refaktoring (např. klíč přes `str(key)`) změnil chování nepozorovaně.
* **P12 – hodnota `None` (S7).** Vlastnost „`get` vrátí `None` ⇒ záznam je expirovaný“
  selže pro `set(k, None, t, 5); get(k, t)`. Test je `expectedFailure` a slouží jako
  dokumentace otázky S7.
* **P13 – white-box: velikost úložiště (S10).** `len(cache.values)` je rovno počtu
  různých klíčů, které kdy byly vloženy. Test hlídá, že tohle chování nikdo nezmění
  nevědomky. Pokud se později přidá úklid, vlastnost se nahradí „počet živých ≤ len ≤ počet vložených“.

---

## 6. Zmenšování (shrinking) chybových případů

Bez shrinkingu je protipříklad ze 40 operací k ničemu. Shrinker v `shrink.py` je
**greedy delta-debugging nad symbolickou sekvencí**, inspirovaný Hypothesis.

### 6.1 Predikát „stále selhává“

Shrinker nedostává obecné „test spadl“, ale **signaturu selhání**:
`(vlastnost, typ operace, druh rozdílu)`, např. `(P1, Get, "model=None impl=value")`.
Kandidát se přijme jen při **stejné signatuře**, takže zmenšování nesklouzne k jiné chybě
(typicky z rozdílu hodnot ke `KeyError`).

### 6.2 Průchody (opakují se, dokud se něco mění)

1. **Mazání bloků:** zkouší odstranit souvislé úseky délky `n/2, n/4, …, 1` (ddmin).
   Díky symbolickým operacím je každá podsekvence platná.
2. **Ořez konce:** vše po první selhávající operaci `Get` se zahodí.
3. **Zjednodušení operací (každá zvlášť):**
   * `delta`, `ttl`, `value` směrem k 0 (zkusit 0, pak půlení vzdálenosti, pak −1),
     záporné `ttl` zkusit nejdřív nahradit 0,
   * `offset` v `AdvanceToBoundary` směrem k 0,
   * `AdvanceToBoundary` nahradit ekvivalentním `Advance(delta)` (čitelnější výstup).
4. **Sloučení:** dvě po sobě jdoucí `Advance` sloučit do jednoho a `Advance(0)` smazat.
5. **Normalizace klíčů:** přečíslovat klíče podle prvního výskytu (0, 1, 2, …) a zkusit
   sloučit dva klíče do jednoho.
6. **Normalizace hodnot:** přečíslovat hodnoty podle prvního výskytu, aby výsledek nebyl
   `value=73`, ale `0`, `1`.
7. **`T0` směrem k 0.**

### 6.3 Ukončení a rozpočet

* Každý přijatý krok striktně zmenšuje dobře fundovanou míru
  `(délka, Σ|delta|, Σ|ttl|, Σ|value|, Σ key, |T0|)` lexikograficky, takže shrinking vždy skončí.
* Pojistka: max. 2 000 vyhodnocení predikátu nebo 10 s. Po vyčerpání se vrátí dosud nejmenší
  protipříklad s poznámkou „shrinking nedokončen“.

### 6.4 Výstup

Report obsahuje seed, původní délku, zmenšenou sekvenci jako čitelný trace s absolutními
časy a **hotový regresní test k vložení**:

```
P1 FAILED (seed=1834402, 37 ops -> 3 ops, 412 shrink steps)
  t=0  set(k0, 0, ttl=0)
  t=0  set(k0, 1, ttl=1)
  t=0  get(k0)        model=1  impl=0

def test_regression_1834402(self):
    c = Cache()
    c.set("k0", 0, now=0, ttl=0)
    c.set("k0", 1, now=0, ttl=1)
    self.assertEqual(c.get("k0", now=0), 1)
```

Každý takto nalezený protipříklad se přidá do `test_cache_regressions.py` a běží vždy,
nezávisle na náhodě.

---

## 7. Validace samotné strategie

Testy testů nejsou volitelné. Harness bez validace dokáže tiše nic netestovat.

### 7.1 Mutační kontrola (ručně definovaní mutanti, bez nástrojů)

`test_pbt_harness.py` spustí P1 až P13 proti podtřídám `Cache` s úmyslnými chybami a ověří,
že **každý mutant je zabit** a že shrinker dojde k očekávanému minimu:

| Mutant | Očekávaný minimální protipříklad |
|--------|----------------------------------|
| `now < expires` → `now <= expires` | `set(k0,0,t=0,ttl=0); get(k0,t=0)` → model `None`, impl `0` |
| přepis zachová starou expiraci | `set(k0,0,ttl=0); set(k0,0,ttl=1); get(k0)` (vše v t=0) |
| `set` nepřepisuje živý záznam (`setdefault`) | `set(k0,0,ttl=1); set(k0,1,ttl=1); get(k0)` |
| expirace = `ttl` místo `now + ttl` | `Advance(1); set(k0,0,ttl=1); get(k0)` |
| `get` maže expirované | `set(k0,0,ttl=0); get(k0); get(k0)` → druhý `KeyError` |
| klíč přes `str(key)` | P11: `set(1,…); get("1")` |
| sdílené úložiště mezi instancemi (class attr) | dvě instance v P10 |

Pokud nějaký mutant přežije, je potřeba upravit distribuci generátoru, ne snižovat laťku.

### 7.2 Test shrinkeru

Shrinker se otestuje na syntetických predikátech se známým minimem (např. „sekvence obsahuje
`Set` s `ttl >= 5` a pak `Get` stejného klíče“ → očekávané minimum dvě operace, `ttl=5`).
Ověřuje se i to, že shrinker nepřijme kandidáta s jinou signaturou.

### 7.3 Měření pokrytí scénářů

Runner počítá, kolikrát nastaly klíčové situace: `get` přesně na hranici, `get` o 1 před
hranicí, přepis živého záznamu, vzkříšení expirovaného, `ttl <= 0`, `get` nikdy nevloženého
klíče. Test selže, pokud kterákoli z nich nastala v méně než ~5 % sekvencí (při výchozím
`PBT_EXAMPLES`). Generátor tak nemůže potichu přestat zasahovat hranice.

---

## 8. Varianta s Hypothesis (pouze pokud už je nainstalovaný)

Mapování je 1:1, takže lze použít vestavěný shrinking a databázi příkladů:

* `RuleBasedStateMachine` se stavem `now` a instancí `Model`,
* pravidla `set`, `get`, `advance`, `advance_to_boundary` (s `@precondition`, že existuje klíč),
* `@invariant` pro P13,
* `st.sampled_from(KEYS)` pro malý pool klíčů, `st.integers` s `@example` pro hranice,
* `settings(max_examples=…, stateful_step_count=40)`, profily `ci` a `nightly`,
* zmenšené protipříklady zafixovat přes `@example` / regresní testy stejně jako v 6.4.

Signatura selhání (6.1) odpovídá tomu, že Hypothesis rozlišuje chyby podle typu výjimky
a místa. Rozdíly hodnot je proto vhodné hlásit vlastními podtřídami `AssertionError`.

---

## 9. Režimy běhu

| Režim | Příklady | Seed | Účel |
|-------|----------|------|------|
| lokálně / CI | 300 sekvencí, max. délka 40 | pevná sada 5 seedů + 1 náhodný (vypsaný) | rychlá zpětná vazba (< 5 s) |
| noční | 20 000 sekvencí, max. délka 200 | náhodné | hledání vzácných prokládání |
| reprodukce | 1 | `PBT_SEED=<seed>` | přesné zopakování nálezu |

## 10. Pořadí implementace

1. `ops.py` + `model.py` + P1 bez shrinkingu → první nálezy (S6, S7, S8 se ukážou hned).
2. `shrink.py` + test shrinkeru (7.2).
3. Mutanti (7.1). Podle přeživších doladit distribuce v `gen.py`.
4. Cílené vlastnosti P2–P13 a označení `expectedFailure` u otevřených otázek.
5. Měření pokrytí scénářů (7.3) a CI/noční profily.
6. Vyjasnit otázky S6, S7, S9 a S10 s autorem a podle odpovědí převést `expectedFailure`
   na běžné testy, nebo upravit `cache.py`.
