# Strategie property-based testování pro `Cache` (TTL cache)

## 0. Výchozí stav a omezení

Testovaný kód (`cache.py`):

```python
class Cache:
    def set(self, key, value, now, ttl):   # uloží (value, now + ttl)
    def get(self, key, now):               # value, když now < expires, jinak None
```

Pozorované chování, ze kterého strategie vychází:

| Situace | Chování |
|---|---|
| `get` klíče, který nikdy nebyl nastaven | vyhodí `KeyError` (nevrací `None`) |
| `now == expires` | **expirováno** (porovnání je ostré `<`) |
| `ttl == 0` nebo `ttl < 0` | položka je expirovaná hned |
| přepsání klíče | poslední zápis vyhrává, TTL se počítá znovu od `now` nového zápisu |
| expirovaná položka | zůstává v `self.values` navždy (žádné mazání) |
| čas jde zpět | expirovaná položka zase „ožije“ |
| uložená hodnota `None` | nedá se odlišit od expirace |

**Omezení:** nic se neinstaluje. Strategie je proto postavená tak, aby šla celá
napsat **jen ze standardní knihovny** (`unittest` + `random`) s vlastním
generátorem a vlastním zmenšováním (shrinkerem). Pokud je v prostředí už
nainstalovaný Hypothesis, popisuje sekce 8, jak stejné vlastnosti převést na něj.
Je to volitelné, nic jiného na tom nezávisí.

---

## 1. Cíle

1. **Sekvence operací:** najít chyby, které se projeví až při prokládání
   `set` / `get` / posunu času přes více klíčů. Typicky jde o přepsání, prodloužení
   nebo zkrácení TTL a vrácení staré hodnoty.
2. **Hranice expirace:** systematicky trefovat `expires - 1`, `expires`, `expires + 1`,
   a to i u `ttl ∈ {0, 1}`, záporného TTL a u floatů, kde se zaokrouhluje.
3. **Zmenšování chybových případů:** každé selhání zredukovat na minimální,
   čitelnou a deterministicky reprodukovatelnou sekvenci a uložit ji jako
   regresní test.

---

## 2. Referenční model (oracle)

Model nemá kopírovat implementaci (slovník `key -> (value, expires)`), protože
pak by opakoval i její chyby. Použije se **model založený na historii**:

```python
class HistoryModel:
    """Pamatuje si všechny zápisy, odpověď počítá z historie."""
    def __init__(self):
        self.log = []                       # [(key, value, set_now, ttl), ...]

    def set(self, key, value, now, ttl):
        self.log.append((key, value, now, ttl))

    def get(self, key, now):
        for k, v, t, ttl in reversed(self.log):
            if k == key:                    # rozhoduje jen poslední zápis klíče
                return v if now < t + ttl else None
        raise KeyError(key)
```

Model je záměrně jednoduchý a pomalý (O(n) na `get`), aby se dal snadno
ověřit čtením. Spec-rozhodnutí v něm (ostré `<`, `KeyError`) jsou na jednom
místě a pojmenovaná. Pokud se specifikace změní (např. `get` chybějícího klíče
má vracet `None`), mění se jen model a testy zůstanou.

---

## 3. Generátory

### 3.1 Reprezentace sekvence

Operace se generují jako seznam záznamů s **relativním časem** (`dt ≥ 0`), ne
absolutním:

```python
Set(dt, key, value, ttl)
Get(dt, key)
```

Absolutní `now` je kumulativní součet `dt`. Výhody:

- monotónnost hodin platí automaticky, i během zmenšování,
- zmenšování `dt → 0` přirozeně vede k „vše ve stejném okamžiku“,
- smazání operace z prostředku sekvence neporuší pořadí času.

### 3.2 Klíče: malý pool, aby docházelo ke kolizím

- Pool 1–4 klíčů (`"a"`, `"b"`, `"c"`, `"d"`), velikost poolu se losuje pro každou sekvenci.
- Malý pool vynutí přepisy, a tím interleavingy, které příkladové testy nepokrývají.
- Doplňkový generátor klíčů pro izolaci: `0`, `False`, `0.0`, `""`, `None`,
  `(1,)`. Pozor: `0 == False == 0.0` sdílí v dictu stejný slot. Tento případ je
  dobré mít v testu výslovně, aby jeho chování bylo zdokumentované.

### 3.3 Hodnoty: unikátní

- Každý `Set` dostane unikátní hodnotu (počítadlo `0, 1, 2, …`). Pak se pozná,
  *která* stará hodnota se vrátila. To je důležité pro chyby typu „vrací
  přepsanou hodnotu“.
- Samostatná malá sada s hodnotou `None` a falsy hodnotami (`0`, `""`, `[]`)
  pro dokumentaci nejednoznačnosti `None` vs. expirace.

### 3.4 TTL: rozdělení zaměřené na hranice

| Pravděpodobnost | TTL |
|---|---|
| 20 % | `0` |
| 20 % | `1` |
| 40 % | `2..10` |
| 10 % | `11..10_000` |
| 10 % | záporné `-10..-1` (jen v sadě „negative TTL“, viz 4.9) |

### 3.5 Čas: generátor, který ví o expiracích (klíčová část)

Náhodné celé `dt` trefí přesně `now == expires` jen zřídka. Proto se `dt`
pro každou operaci vybírá takto:

| Pravděpodobnost | `dt` |
|---|---|
| 30 % | `0` (víc operací ve stejném okamžiku) |
| 15 % | `1` |
| 15 % | náhodně `2..20` |
| **40 %** | **cílený skok:** vyber náhodný živý `expires` `e` z modelu a nastav `now` na `e - 1`, `e` nebo `e + 1`, pokud je to ≥ aktuální `now` |

Díky cíleným skokům projde každá sekvence hranicí expirace s vysokou
pravděpodobností. Vynucený je i přechod přes hranici u přepsaného klíče: čas
mezi starou a novou expirací.

### 3.6 Délka a mix operací

- Délka sekvence: 1–60 operací, rozdělení zešikmené ke krátkým (krátké
  sekvence najdou chybu rychle, dlouhé zachytí řídké interleavingy).
- Poměr: `Set` 45 %, `Get` 55 %. `Get` se v 80 % případů ptá na klíč, který
  už byl nastaven, ve 20 % na libovolný klíč z poolu (pokrytí `KeyError`).

### 3.7 Floaty: samostatná sada

Celočíselný čas je výchozí, protože s ním jsou hranice přesné a minimální
případy čitelné. Floaty mají vlastní sadu:

- `now` z `{0.1, 0.2, 0.3, 1e15, 2**53, 1e16, 1e300}`, `ttl` z `{0.1, 0.2, 1, 1e-9}`
- speciální hodnoty `inf`, `-inf`, `nan` (dokumentují, že `nan` znamená vždy `None`)

Očekávaný nález: pro `now = 1e16, ttl = 1` platí `now + ttl == now`, takže
položka s kladným TTL je **okamžitě expirovaná**. Tuto sadu je potřeba
ohodnotit proti explicitní specifikaci (viz sekce 7), ne jen proti modelu,
protože model počítá `t + ttl` stejně a chybu by nezachytil.

---

## 4. Vlastnosti (properties)

Každá vlastnost má ID, které se objeví v hlášení selhání.

### Sekvenční (stavové)

**P1 – Ekvivalence s modelem.** Pro libovolnou sekvenci platí: každé `Get` vrátí
totéž co `HistoryModel`, nebo obojí vyhodí `KeyError`. Hlavní vlastnost,
pokrývá většinu ostatních.

**P2 – Read-your-write.** `set(k, v, t, ttl)` s `t + ttl > t`, hned po něm
`get(k, t)` vrátí `v`.

**P3 – Poslední zápis vyhrává, včetně TTL.** Po `set(k, v1, t1, ttl1)` a
`set(k, v2, t2, ttl2)` (`t2 ≥ t1`) nikdy nevrátí `get(k, ·)` hodnotu `v1`.
Expirace se řídí jen `t2 + ttl2`. Pokrývá dva směry:
- *prodloužení:* `t2 + ttl2 > t1 + ttl1`, `get` v čase mezi oběma expiracemi vrátí `v2`,
- *zkrácení:* `t2 + ttl2 < t1 + ttl1`, `get` v čase mezi nimi vrátí `None` (ne `v1`, ne `v2`).

**P4 – Izolace klíčů.** Vlož do sekvence pro klíč `a` libovolné operace na
`b ≠ a`. Výsledky všech `get(a, ·)` se nezmění. Testuje se metamorficky:
sekvence se spustí s vloženými operacemi i bez nich a výsledky se porovnají.

**P5 – `get` nemění stav.** Snímek `cache.values` před a po `get` je shodný.
Opakované `get(k, t)` vrací stejný výsledek. Metamorficky: vložení libovolných
`Get` do sekvence nezmění výsledky ostatních operací.

### Hranice expirace

**P6 – Přesná hranice (celá čísla).** Pro každý `Set(k, v, t, ttl)` bez
pozdějšího přepisu `k` platí:
- `get(k, t + ttl - 1) == v`, pokud `ttl ≥ 1`,
- `get(k, t + ttl) is None`,
- `get(k, t + ttl + 1) is None`.

Vlastnost se ověřuje přímo, ne jen skrze model. Kdyby se model a implementace
shodně spletly v `<` vs `<=`, P1 by chybu nenašla.

**P7 – Monotónnost expirace.** Při neklesajícím čase a bez dalšího `set` na `k`:
jakmile `get(k, t)` vrátí `None`, vrací `None` pro všechna `t' ≥ t`.

**P8 – Nulové TTL.** `ttl == 0` znamená, že hodnota není čitelná nikdy, ani ve
stejném okamžiku.

**P9 – Záporné TTL** (samostatná sada). Hodnota není čitelná v žádném `now ≥ t`.

### Kontrakt, který se jen zaznamenává (pinning)

Tyto testy fixují *současné* chování. Při změně specifikace mají selhat
hlasitě, ne potichu:

**P10 – Chybějící klíč.** `get` klíče, který nebyl nikdy nastaven, vyhodí `KeyError`.

**P11 – Žádná evikce.** `len(cache.values) == počet různých klíčů, které kdy byly nastaveny`.
Dokumentuje, že paměť roste i s expirovanými položkami.

**P12 – Návrat v čase** (sada s nemonotónními hodinami). `get(k, t_dřív)` po
expiraci znovu vrátí hodnotu. Zaznamená se, že cache předpokládá monotónní hodiny.

---

## 5. Zmenšování chybových případů (shrinking)

Bez Hypothesis se použije vlastní deterministický shrinker. Vstupem je
selhávající sekvence a predikát `fails(seq) -> bool`. Predikát musí selhat
**na stejné vlastnosti a stejným typem chyby**, aby se shrinker nestočil
k jiné, nesouvisející chybě.

### 5.1 Postup (opakuje se, dokud dochází ke zlepšení, nebo do limitu ~5000 vyhodnocení)

1. **Ořez konce.** Zahoď vše za první selhávající `Get`.
2. **Mazání operací (ddmin).** Zkoušej mazat bloky o velikosti `n/2, n/4, …, 1`.
   Při mazání operace se zkoušejí dvě varianty:
   - (a) `dt` smazané operace zmizí, pozdější časy se posunou dřív,
   - (b) `dt` smazané operace se přičte k následující, absolutní časy zůstanou.

   Varianta (b) je nutná, jinak by mazání rozbíjelo hraniční případy, které
   závisí na přesném absolutním čase.
3. **Zjednodušení polí** u každé operace, vždy směrem k „menšímu“:
   - `dt`: `0`, pak půlení, pak `-1`,
   - `ttl`: `0`, `1`, půlení, u záporných směrem k `-1`,
   - `key`: přejmenování na první klíč poolu (`"a"`), pak sloučení klíčů,
   - `value`: přečíslování na `0, 1, 2…` podle pořadí výskytu (hodnoty zůstanou
     unikátní, aby bylo ve výpisu poznat, která se vrátila).
4. **Normalizace času.** Posuň celou sekvenci tak, aby první `now` bylo `0`.
5. **Kanonizace.** Seřaď klíče a hodnoty podle prvního výskytu. Dvě různá
   selhání se stejnou příčinou pak dají textově stejný minimální případ, a to
   pomáhá deduplikaci.

Pořadí kandidátů je deterministické, takže stejné semínko dá vždy stejný
minimální případ.

### 5.2 Očekávaný výsledek zmenšení

Například pro mutanta, který při přepisu ponechává starou expiraci, by měl
shrinker skončit u ~3 operací:

```
FAIL P1 (seed=1834477, case #212, shrunk 41 → 3 ops, 187 evaluations)
  t=0  set('a', 0, ttl=1)
  t=0  set('a', 1, ttl=2)
  t=1  get('a') -> actual None, expected 1
Reproduce: PBT_SEED=1834477 PBT_CASE=212 python -m unittest tests.test_cache_pbt
```

### 5.3 Regresní korpus

Každý zmenšený případ se uloží jako řádek v `tests/pbt_regressions.json` (nebo
jako explicitní `unittest` metoda) a před náhodnými případy se vždy spustí
jako první. Nalezená chyba tak zůstane pokrytá, i když ji náhodné generování
příště nevylosuje.

---

## 6. Běh, determinismus a rozpočet

- **Semínko:** z `PBT_SEED` (env), jinak náhodné. Vždy se vypíše při selhání.
  Každý případ má vlastní odvozené semínko (`seed + case_index`), takže jde
  reprodukovat jediný případ bez opakování celé série.
- **Rozpočet:**
  - lokálně / v CI: 300 sekvencí × max. 60 operací + všechny regresní případy (řádově sekundy),
  - noční / ruční „deep“ běh: `PBT_CASES=20000`, náhodné semínko.
- **Spuštění:** jen standardní knihovna, `python -m unittest discover -s tests`.

### Navrhovaná struktura

```
tests/
  pbt/
    model.py        # HistoryModel
    gen.py          # generátory operací, TTL, času (vč. cíleného skoku na hranice)
    shrink.py       # ddmin + zjednodušení polí + kanonizace
    runner.py       # smyčka: generuj → spusť → při chybě zmenši → nahlas
  test_cache_pbt.py         # P1–P9 (sekvenční a hraniční vlastnosti)
  test_cache_contract.py    # P10–P12 + float sada (pinning)
  test_pbt_selfcheck.py     # mutační kontrola, viz níže
  pbt_regressions.json
```

### Kontrola kvality samotné strategie (mutační test)

Aby bylo jisté, že testy opravdu najdou chyby, spustí se proti sadě ručně
napsaných mutantů `Cache`. Každý mutant musí být odhalen a zmenšen na
≤ 4 operace:

| Mutant | Kterou vlastnost čekáme jako první |
|---|---|
| `now < expires` → `now <= expires` | P6, P8 |
| `now + ttl` → `now + ttl - 1` / `+ 1` | P6 |
| přepis ignorován (`setdefault`) | P1, P3 |
| přepis ponechá starou expiraci | P3 (prodloužení) |
| přepis ponechá max(stará, nová) expirace | P3 (zkrácení) |
| `get` smaže položku po prvním čtení | P5 |
| `get` chybějícího klíče vrací `None` | P10 |
| sdílený stav mezi klíči (např. jedna globální expirace) | P4 |

Pokud některého mutanta sada nezachytí, generátor je slabý (typicky chybí
cílené skoky na hranici nebo malý pool klíčů) a je potřeba ho upravit dřív,
než se strategii začne věřit.

---

## 7. Otevřené otázky ke specifikaci

Strategie tyto případy **odhalí a zdokumentuje**, ale nerozhoduje o nich.
Patří vlastníkovi API:

1. Má `get` chybějícího klíče vracet `None`, nebo vyhazovat `KeyError`?
2. Jak odlišit uloženou hodnotu `None` od expirace (sentinel, `default=`)?
3. Mají se expirované položky mazat? (Dnes paměť roste bez omezení, P11.)
4. Platí `ttl ≤ 0` jako „neukládat“, nebo jako chyba (`ValueError`)?
5. Velké floaty: `1e16 + 1 == 1e16`, takže kladné TTL může znamenat okamžitou
   expiraci. Má API vyžadovat celočíselný / monotónní čas (`time.monotonic_ns`)?
6. Má cache garantovat chování při nemonotónních hodinách (P12)?

Až padnou rozhodnutí, upraví se `HistoryModel` a pinning testy P10–P12.
Vlastnosti P1–P9 zůstanou beze změny.

---

## 8. Volitelně: převod na Hypothesis (jen pokud už je nainstalovaný)

Pokud `import hypothesis` v prostředí projde, vlastní generátor a shrinker se
dají nahradit:

- `RuleBasedStateMachine` s pravidly `set_(key, ttl)`, `get_(key)`, `advance(dt)`
  a s `Bundle` pro živé expirace. Pravidlo `advance_to_boundary` odpovídá
  cílenému skoku ze sekce 3.5.
- `@invariant()` pro P5 a P11. P1 se kontroluje v každém `get_` proti `HistoryModel`.
- `@example(...)` pro pevné hraniční případy (`ttl=0`, `ttl=1`, `now == expires`).
- Zmenšování zajistí Hypothesis sám. Regresní korpus nahradí jeho databáze
  příkladů plus explicitní `@example` pro důležité nálezy.

Vlastnosti, model i mutační kontrola zůstávají stejné. Mění se jen engine.
