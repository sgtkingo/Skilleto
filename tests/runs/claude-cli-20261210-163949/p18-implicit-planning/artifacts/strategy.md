# Strategie property-based testování pro `Cache` (TTL cache)

## 1. Co testujeme

```python
class Cache:
    def set(self, key, value, now, ttl):   # uloží (value, now + ttl)
    def get(self, key, now):               # value, pokud now < expires, jinak None
```

Čas se předává explicitně (`now`), takže testy jsou plně deterministické a nepotřebují mockovat hodiny. Je to ideální kandidát na **stavové (model-based) testování**: náhodné sekvence `set`/`get` v náhodných časech porovnáváme s jednoduchým referenčním modelem.

README uvádí, že příkladové testy „neodhalí prolínání expirace a přepisů“. Strategie proto míří na tři oblasti:

1. **Sekvence operací**: přepisy, více klíčů, opakované čtení.
2. **Hranice expirace**: časy přesně na `expires`, těsně před ním a těsně po něm, `ttl` 0 a záporné.
3. **Zmenšování (shrinking)**: když test selže, dostaneme nejkratší a nejjednodušší reprodukci, ne 40 náhodných kroků.

### Omezení nástrojů

Nic se neinstaluje. Strategie proto stojí **jen na standardní knihovně** (`unittest`, `random`, `math`) a obsahuje vlastní generátor i shrinker. Pokud je v prostředí už nainstalovaný Hypothesis, dá se použít jako alternativní běhové prostředí (oddíl 9). Na Hypothesis ale nic nezávisí.

---

## 2. Kontrakt: rozhodnutí, která je nutné udělat předem

Property test je jen tak dobrý, jak přesná je specifikace. V kódu je několik nejasností. Každá dostala výchozí rozhodnutí (odpovídá současnému chování) a v testech je zapsaná jako přepínač, aby šla změnit na jednom místě.

| # | Otázka | Současné chování | Výchozí kontrakt v testech |
|---|--------|------------------|----------------------------|
| D1 | Interval platnosti | `now < expires` → polootevřený `[t, t+ttl)` | Hodnota je vidět pro `t ≤ now < t+ttl`, v čase `t+ttl` už **není**. |
| D2 | `get` neexistujícího klíče | vyhodí `KeyError` | **Nekonzistentní** s expirovaným klíčem (`None`). Model rozlišuje `MISSING` (výjimka) a `None`. Doporučení: sjednotit na `None` a pak změnit jeden řádek v modelu. |
| D3 | `ttl <= 0` | položka je okamžitě expirovaná | Povolené, okamžitě neviditelné. Alternativa: `ValueError`. |
| D4 | Uložená hodnota `None` | nedá se odlišit od expirace | Zdokumentované omezení. Generátor `None` jako hodnotu standardně nepoužívá, ověřuje ho samostatná vlastnost. |
| D5 | Nemonotónní čas (`now` < čas `set`) | hodnota je vidět | Mimo kontrakt. Hlavní generátor vytváří neklesající čas, zvláštní sada to pouze dokumentuje. |
| D6 | Expirované položky se nemažou | slovník roste bez omezení | Mimo pozorovatelné API. Volitelná white-box vlastnost (oddíl 4, P10). |
| D7 | Float čas, `NaN`, `inf` | `NaN` → nikdy vidět, `inf` → nikdy neexpiruje | Samostatná float sada (oddíl 5.3). |

---

## 3. Referenční model

Model záměrně **není kopie implementace**. Je to log událostí: pamatuje si všechna volání `set` a výsledek `get` dopočítá z posledního zápisu daného klíče. Díky tomu nesdílí s implementací chyby typu „přepis zapomněl aktualizovat expiraci“.

```python
MISSING = ("missing",)

class Model:
    def __init__(self):
        self.log = []                      # [(key, value, t, ttl)]

    def set(self, key, value, now, ttl):
        self.log.append((key, value, now, ttl))

    def get(self, key, now):
        for k, v, t, ttl in reversed(self.log):
            if k == key:
                return ("ok", v if now < t + ttl else None)   # D1
        return MISSING                                       # D2
```

Výsledek SUT se normalizuje do stejné podoby, aby se daly porovnat i výjimky:

```python
def observe(fn):
    try:
        return ("ok", fn())
    except KeyError:
        return MISSING
    except Exception as e:                 # jakákoli jiná výjimka je vždy chyba
        return ("error", type(e).__name__)
```

---

## 4. Vlastnosti (properties)

**Hlavní vlastnost P0 (model-equivalence):** pro každou platnou sekvenci operací vrací každé `get` na SUT totéž co model. Většina ostatních vlastností z P0 plyne, ale stojí za to je mít i jako samostatné cílené testy. Mají lepší chybové hlášky, rychleji najdou konkrétní třídu chyb a slouží jako čitelná dokumentace.

| ID | Vlastnost | Co chytá |
|----|-----------|----------|
| P0 | SUT ≡ model po libovolné sekvenci | vše |
| P1 | **Last write wins:** po `set(k,v1,t1,ttl1)`, `set(k,v2,t2,ttl2)` vrací `get(k, now)` pro `t2 ≤ now < t2+ttl2` hodnotu `v2` | ignorovaný přepis |
| P2 | **Přepis resetuje expiraci, a to oběma směry:** delší TTL prodlužuje platnost, kratší ji zkracuje | zachování staré expirace, `max(old, new)` |
| P3 | **Hranice:** `get(k, t+ttl-ε)` vrací `v` (pro `ttl > 0`), `get(k, t+ttl)` vrací `None` | `<` vs `<=`, posun o jedničku |
| P4 | **Monotonie expirace:** bez dalšího `set` na `k` zůstane klíč, který jednou vrátil `None`, ve všech pozdějších časech `None` | „oživení“ expirované položky |
| P5 | **Izolace klíčů:** operace na `k2` nezmění výsledek `get(k1, now)` | sdílená expirace, kolize klíčů |
| P6 | **`get` je čisté:** dvě po sobě jdoucí volání `get(k, now)` vrátí totéž a nezmění následující výsledky | líné mazání, které změní `None` na `KeyError` |
| P7 | **`ttl <= 0`** → `get(k, t)` vrací `None` hned | D3 |
| P8 | **Neexistující klíč** → `MISSING` (nebo `None` po změně D2) | D2 |
| P9 | **Round-trip libovolné hodnoty:** `get` vrátí *tentýž objekt* (`is`), včetně nehashovatelných a falsy hodnot (`0`, `""`, `[]`) | kopírování, `if value:` místo `is None` |
| P10 | *(white-box, volitelné)* Počet uložených položek ≤ počet různých klíčů | D6. Dnes projde, protože se přepisuje stejný slot. Pokud se přidá eviction, rozšíří se na „≤ počet živých klíčů“. |

---

## 5. Generátory

### 5.1 Reprezentace sekvence

Operace mají **absolutní časy**, ne relativní posuny hodin:

```python
("set", key, value, now, ttl)
("get", key, now)
```

Proč absolutní časy: když shrinker smaže operaci, časy ostatních operací se nezmění. Zachovají se tak zarovnání na hranici expirace, kvůli kterým chyba vznikla. U reprezentace „advance(dt)“ by smazání jednoho posunu rozbilo všechny pozdější hranice a shrinker by uvízl na dlouhé sekvenci.

**Platnost sekvence:** časy jsou neklesající a ≥ 0. Kontroluje se u každého kandidáta při shrinkingu.

### 5.2 Rozložení (biased generation)

Rovnoměrně náhodná data hranice skoro nikdy netrefí. Generátor je proto vychýlený:

- **Klíče:** malá doména `("a", "b", "c")`. Přepisy a kolize pak nastávají v desítkách procent sekvencí. Občas (5 %) se použije „exotický“ klíč (`0`, `""`, `(1, 2)`, `"a "`), aby se otestovalo, že klíče se neplést.
- **Hodnoty:** **unikátní** pro každý `set` (počítadlo). Bez toho by chyba „vrací starou hodnotu“ byla neviditelná, kdyby se stará a nová hodnota náhodou shodovaly. Shrinker je později zjednoduší na `0`.
- **TTL:** výběr z `{0, 1, 1, 2, 3, 5, 10}` plus občas `randint(-2, 50)`. Malá TTL znamenají, že hranice leží blízko.
- **Čas, nejdůležitější část:** generátor si pamatuje všechny dosud vzniklé `expires`. Při posunu času se se 70% pravděpodobností **zacílí na hranici**, tedy na `e - 1`, `e`, nebo `e + 1` pro náhodně vybrané budoucí `e`. Jinak se čas posune o `0`, `1` nebo náhodně o 0–20. Posun `0` je důležitý: `set` a `get` ve stejném okamžiku je častý zdroj chyb.
- **Mix operací:** asi 35 % `set` a 65 % `get`. `get` je jediná pozorovací operace, proto jich musí být víc.
- **Délka:** 0–40 kroků (v CI), 0–200 (nightly).

```python
import random

KEYS = ("a", "b", "c")

def gen_ops(rng, max_len=40):
    ops, now, expiries, counter = [], 0, [], 0
    for _ in range(rng.randint(0, max_len)):
        # posun času
        future = [e for e in expiries if e >= now]
        if future and rng.random() < 0.7:
            now = max(now, rng.choice(future) + rng.choice((-1, 0, 0, 1)))
        else:
            now += rng.choice((0, 0, 1, rng.randint(0, 20)))
        # operace
        key = rng.choice(KEYS)
        if rng.random() < 0.35:
            ttl = rng.choice((0, 1, 1, 2, 3, 5, 10, rng.randint(-2, 50)))
            counter += 1
            ops.append(("set", key, counter, now, ttl))
            expiries.append(now + ttl)
        else:
            ops.append(("get", key, now))
    return ops
```

### 5.3 Float sada (D7)

Samostatná, protože u floatů je „těsně před hranicí“ `math.nextafter(e, -math.inf)`, ne `e - 1`:

- časy a TTL z `{0.1, 0.2, 0.3, 1e-9, 1e9, 2**53}` a jejich kombinací (`0.1 + 0.2 != 0.3`),
- dotazy přesně na `nextafter(e, -inf)`, `e`, `nextafter(e, +inf)`, kde `e = t + ttl` počítané stejně jako v implementaci,
- explicitní případy: `ttl = inf` (nikdy neexpiruje), `ttl = nan`, `now = nan`. Výsledek se zapíše jako dokumentované chování (D7), dokud ho někdo nerozhodne jinak.

---

## 6. Běh testu

```python
from cache import Cache

def run(ops, cache_cls=Cache):
    """Vrátí None, nebo popis prvního rozdílu (str)."""
    sut, model = cache_cls(), Model()
    for i, op in enumerate(ops):
        if op[0] == "set":
            _, k, v, now, ttl = op
            sut.set(k, v, now, ttl)
            model.set(k, v, now, ttl)
        else:
            _, k, now = op
            expected = model.get(k, now)
            first = observe(lambda: sut.get(k, now))
            second = observe(lambda: sut.get(k, now))      # P6
            if first != expected:
                return f"krok {i}: {op!r}: SUT {first!r}, model {expected!r}"
            if second != first:
                return f"krok {i}: {op!r}: get není idempotentní: {first!r} → {second!r}"
    return None
```

Hlavní smyčka testu:

```python
import os, unittest

SEED = int(os.environ.get("PBT_SEED", random.randrange(2**32)))
RUNS = int(os.environ.get("PBT_RUNS", 500))

class TestCacheStateful(unittest.TestCase):
    def test_model_equivalence(self):
        rng = random.Random(SEED)
        for n in range(RUNS):
            ops = gen_ops(rng)
            failure = run(ops)
            if failure:
                minimal = shrink(ops, lambda c: same_failure(run(c), failure))
                self.fail(
                    f"PBT_SEED={SEED} běh #{n}\n{run(minimal)}\n"
                    f"Minimální reprodukce:\n{to_python(minimal)}"
                )
```

**Determinismus:** seed se při každém selhání vypíše. `PBT_SEED=… python -m unittest` zopakuje přesně stejný běh. Žádné testy nezávisí na reálném čase.

---

## 7. Zmenšování (shrinking)

Cíl: z náhodné sekvence o desítkách kroků dostat **minimální** protipříklad, typicky 1–3 operace s časy `0`/`1`, klíčem `"a"` a hodnotami `0`.

### 7.1 Algoritmus

Greedy hledání pevného bodu: zkouší se kandidáti od „nejvíc zjednodušujících“. Přijme se první kandidát, který je platný a **pořád selhává stejným způsobem**. Pak se začíná znovu. Skončí se, když žádný kandidát neprojde.

```python
def shrink(ops, still_fails, budget=5000):
    for _ in range(budget):
        for cand in candidates(ops):
            if valid(cand) and still_fails(cand):
                ops = cand
                break
        else:
            return ops            # pevný bod: nic se nedá zjednodušit
    return ops
```

### 7.2 Kandidáti v pořadí

1. **Mazání bloků (ddmin):** odebrat souvislé bloky délky `n/2, n/4, …, 1`. Velké bloky jdou první, takže 40 kroků se zmenší za pár desítek běhů, ne za stovky.
2. **Mazání jednotlivých `get`**, které nejsou posledním selháním. Selhání se hlásí na prvním rozdílném `get`, proto lze všechno za ním rovnou uříznout.
3. **Zjednodušení klíčů:** přejmenovat klíč (všechny jeho výskyty najednou) na `"a"`, pak `"b"`. Zachová se tím struktura „stejný / jiný klíč“.
4. **Zjednodušení hodnot:** každá hodnota → `0`, a když to rozbije selhání, → nejmenší celé číslo, které ještě není použité. Rozdílnost hodnot zůstane jen tam, kde je pro chybu nutná.
5. **Zjednodušení TTL:** `ttl → 0`, `→ 1`, `→ ttl // 2`, záporné TTL `→ 0` a `→ -1`.
6. **Normalizace času:**
   - *rebase:* odečíst minimální čas od všech operací (první operace v čase 0),
   - *zavření mezery:* pro každé `i` posunout operaci `i` **a všechny další** o `-d`, kde `d` je celá mezera, polovina mezery nebo `1`. Relativní vztahy mezi pozdějšími operacemi zůstanou a hranice zarovnané na pozdější `set` se nerozbijí.

Každý přijatý krok striktně zmenšuje dobře fundovanou míru `(počet operací, součet |časů|, součet |ttl|, součet |hodnot|, pořadí klíčů)`. Shrinking proto vždy skončí. `budget` je jen pojistka.

### 7.3 Ochrana proti „sklouznutí“ (slippage)

Shrinker nesmí vyměnit původní chybu za jinou, jednodušší. Jinak se z chyby přepisu vyklube třeba známá D2 (`KeyError`) a skutečná chyba se ztratí. `same_failure` proto porovnává **druh** selhání: typ operace, kategorii výsledku (`ok`/`missing`/`error`/nekonzistence) a to, jestli SUT vrátil `None` místo hodnoty, nebo naopak. Nesrovnává konkrétní čísla.

### 7.4 Výstup

Minimální sekvence se vypíše jako **spustitelný Python**, který jde rovnou vložit do regresní sady:

```python
c = Cache()
c.set("a", 0, now=0, ttl=0)
assert c.get("a", now=0) is None   # SUT vrátil 0
```

---

## 8. Ověření kvality samotné sady: ruční mutanty

Bez nástrojů na mutační testování stačí pár podtříd `Cache` s úmyslnou chybou. Sada musí **každého mutanta zabít** při výchozím rozpočtu (`RUNS=500`) pro několik seedů. Shrinker ho musí zmenšit na **očekávaný minimální protipříklad**. Tím se testuje generátor (najde to?) i shrinker (zmenší to?).

| Mutant | Změna | Očekávaný minimální protipříklad |
|--------|-------|----------------------------------|
| M1 | `now < expires` → `now <= expires` | `set(a,0,t=0,ttl=0); get(a,0)` → čekáno `None` |
| M2 | `now + ttl` → `now + ttl - 1` | `set(a,0,t=0,ttl=1); get(a,0)` → čekáno `0` |
| M3 | přepis ignorován (`setdefault`) | `set(a,0,0,ttl=0); set(a,0,0,ttl=1); get(a,0)` → čekáno `0` |
| M4 | přepis zachová starou expiraci | stejné jako M3 |
| M5 | expirace = `max(stará, nová)` | `set(a,0,0,ttl=1); set(a,0,0,ttl=0); get(a,0)` → čekáno `None` |
| M6 | `get` maže expirované položky | `set(a,0,0,ttl=0); get(a,0)` → druhé `get` vyhodí `KeyError` (P6) |
| M7 | jedna globální expirace pro všechny klíče | `set(a,0,0,ttl=1); set(b,0,0,ttl=0); get(a,0)` → čekáno `0` |
| M8 | `get` vrací kopii hodnoty | P9 (`is` selže) |

Pokud mutant přežije, je to chyba v generátoru (třeba málo cílení na hranice nebo málo přepisů), ne v SUT. Rozložení v oddíle 5.2 se pak upraví.

**Metrika pokrytí scénářů:** během běhu se počítá, kolik sekvencí obsahovalo (a) přepis téhož klíče, (b) `get` přesně v `expires`, (c) `get` v `expires - 1`, (d) přepis s kratším TTL, (e) `ttl <= 0`. Test selže, pokud kterákoli z těchto kategorií klesne pod 5 % sekvencí. Tím se zabrání tomu, aby budoucí úprava generátoru tiše přestala pokrývat hranice.

---

## 9. Volitelně: Hypothesis, pokud už je nainstalovaný

Pokud je v prostředí Hypothesis (neinstalovat!), stejný model se dá vložit do `RuleBasedStateMachine`. Test modul ho pak použije přes `try: import hypothesis` / `except ImportError: skip`:

- `rule(key=keys, ttl=ttls) set`, `rule(key=keys) get`, `rule(dt=st.integers(0, 20)) advance` a `rule() advance_to_boundary`, které zacílí na uložené `expires` (stejné vychýlení jako v 5.2),
- `@invariant()` pro P10, `@precondition` pro platnost času,
- shrinking je vestavěný (zmenšuje délku sekvence i jednotlivé hodnoty), `@example`/`@reproduce_failure` pro regrese,
- `settings(max_examples=500, stateful_step_count=40)`.

Vlastní stdlib harness zůstává jako **primární** řešení, protože neporušuje omezení „nic neinstalovat“ a běží všude.

---

## 10. Struktura a rozpočty

```
tests/
  pbt_harness.py          # Model, observe, gen_ops, run, shrink, to_python
  test_properties.py      # cílené vlastnosti P1–P9 (krátké, rychlé)
  test_stateful.py        # P0 + metrika pokrytí scénářů
  test_float_time.py      # float sada (5.3)
  test_mutants.py         # M1–M8 + kontrola očekávaných minimálních protipříkladů
  test_regressions.py     # zmenšené protipříklady jako obyčejné unit testy
```

| Prostředí | `PBT_RUNS` | `max_len` | Seed |
|-----------|-----------|-----------|------|
| lokálně / CI | 500 | 40 | náhodný, vypsaný při selhání |
| nightly | 20 000 | 200 | náhodný, archivovaný |
| reprodukce | 1 | — | `PBT_SEED` z logu |

Spuštění: `python -m unittest discover tests`. Nevyžaduje žádné balíčky mimo standardní knihovnu.

**Pravidlo pro regrese:** každý protipříklad, který PBT najde, se po zmenšení přidá do `test_regressions.py` jako explicitní test. Nová náhodná sada ho nemusí znovu trefit.

---

## 11. Očekávané nálezy na současném kódu

Už analýza kontraktu ukazuje, co PBT pravděpodobně okamžitě odhalí. Každý bod potřebuje rozhodnutí, ne nutně opravu:

1. **`get` neexistujícího klíče vyhodí `KeyError`**, zatímco expirovaný klíč vrací `None` (D2). Minimální protipříklad: `get(a, 0)`.
2. **Uložené `None` je nerozlišitelné od expirace** (D4).
3. **`ttl` se nevaliduje.** Záporné, `NaN` i `inf` projdou bez chyby (D3, D7).
4. **Expirované položky se nikdy nemažou** (D6). Funkčně správně, ale paměť roste s počtem různých klíčů.
5. **Čtení „v minulosti“** (`now` před časem `set`) vrací hodnotu (D5).

Přepisy a hranice (`<` vs `<=`) jsou podle analýzy správně. Sada je bude hlídat, aby to tak zůstalo.
