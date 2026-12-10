# Strategie property-based testování TTL cache

**Cíl:** najít v `cache.py` chyby v expiraci a v prokládání přepisů a každou ohlásit jako co nejkratší sekvenci operací.

**Nástroje:** jen standardní knihovna (`unittest`, `random`, `itertools`). Nic se neinstaluje.

**Stav:** návrh. Kód níže ještě nebyl spuštěn. Protipříklady v části 6 jsou odvozené ručně a první běh je má potvrdit.

## 1. Co testujeme

Kontrakt odpovídá dnešnímu chování `Cache`:

| Situace při `get(key, now)` | Výsledek |
|---|---|
| klíč nebyl nikdy zapsán | `MISSING` (`KeyError`) |
| od posledního zápisu uplynulo méně než `ttl` | `HIT` s hodnotou z posledního zápisu |
| uplynulo přesně `ttl` nebo víc | `EXPIRED` (`None`), i při opakovaném čtení |

Z toho plyne:

- Platnost je polootevřený interval `[t, t + ttl)`. Při `ttl = 0` je záznam hned expirovaný.
- Přepis nahrazuje hodnotu i deadline, takže může platnost i zkrátit. Expirovaný klíč obnoví.
- `get` nic nemění: neprodlužuje platnost a nemaže.
- Klíče se navzájem neovlivňují.

Hlavní vlastnost je jediná: **pro každou sekvenci operací s neklesajícím časem vrátí každý `get` totéž co model.** Pokrývá všechny body výše, samostatné testy pro ně nejsou potřeba.

### Co je potřeba rozhodnout

Tyto případy hlavní generátor vynechává, protože není jasné, jaké chování je správné:

| Případ | Dnešní chování | Doporučení |
|---|---|---|
| Čas jde zpět | `set(k, v, 10, 5)` a `get(k, 3)` vrátí `v`; expirovaný záznam může znovu ožít | zdokumentovat, že `now` nesmí klesat |
| Uložená hodnota `None` | nelze ji odlišit od expirace | zakázat, nebo vracet zvláštní značku |
| Záporné `ttl` | záznam je hned expirovaný | vyhodit `ValueError` |
| `float` čas | součet se zaokrouhluje, viz část 4 | používat celé číslo, např. `time.monotonic_ns()` |
| Expirované záznamy | zůstávají v paměti | rozhodnout, zda je uklízet; pokud ano, musí `get` dál vracet `None`, nebo se změní kontrakt |

## 2. Model a sekvence operací

Model nesmí opakovat implementaci, jinak by opakoval i její chyby. Neukládá proto deadline. Projde historii pozpátku, najde poslední zápis klíče a porovná **uplynulý čas** s `ttl`.

```python
import itertools
import random
import unittest
from collections import namedtuple

from cache import Cache

Set = namedtuple("Set", "key now ttl")
Get = namedtuple("Get", "key now")


def expected(ops, i):
    get = ops[i]
    for j in range(i - 1, -1, -1):
        op = ops[j]
        if isinstance(op, Set) and op.key == get.key:
            return ("HIT", f"v{j}") if get.now - op.now < op.ttl else ("EXPIRED",)
    return ("MISSING",)


def observe(cache, get):
    try:
        value = cache.get(get.key, get.now)
    except KeyError:
        return ("MISSING",)
    return ("EXPIRED",) if value is None else ("HIT", value)


def failure(ops, make=Cache):
    """None, nebo (signatura, index, očekáváno, skutečnost) první neshody."""
    cache = make()
    for i, op in enumerate(ops):
        want = got = None
        try:
            if isinstance(op, Set):
                cache.set(op.key, f"v{i}", op.now, op.ttl)
            else:
                want, got = expected(ops, i), observe(cache, op)
        except Exception as exc:
            want, got = ("OK",), (type(exc).__name__,)
        if want != got:
            return (want[0], got[0]), i, want, got
    return None
```

Tři rozhodnutí, na kterých to stojí:

- **Každý zápis má jedinečnou hodnotu** `v{index}`. Při shodných hodnotách by vrácení staré hodnoty po přepisu nebylo vidět.
- **Operace nemají předpoklady.** `get` neznámého klíče je platný krok s výsledkem `MISSING`, takže po vypuštění libovolné operace zůstane sekvence platná.
- **Časy jsou absolutní.** Vypuštění operace neposune ty ostatní a pořadí zůstane neklesající.

## 3. Generování: dvě vrstvy

**Vrstva A: všechny krátké sekvence.** 2 klíče, posun času 0–2, `ttl` 0–2, tedy 24 možných kroků. Do délky 3 je to 14 424 sekvencí, do délky 4 celkem 346 200. Jdou od nejkratších, takže první nalezená chyba má rovnou nejmenší možný počet operací.

**Vrstva B: náhodné dlouhé sekvence.** Až 30 operací a 3 klíče. Hledá chyby, které potřebují delší historii nebo větší čísla.

```python
def small_scope(length, keys=2, steps=(0, 1, 2), ttls=(0, 1, 2)):
    moves = [(k, dt, ttl) for k in range(keys) for dt in steps for ttl in (None, *ttls)]
    for n in range(1, length + 1):
        for seq in itertools.product(moves, repeat=n):
            now, ops = 0, []
            for key, dt, ttl in seq:
                now += dt
                ops.append(Get(key, now) if ttl is None else Set(key, now, ttl))
            yield ops


def generate(rng, max_ops=30, keys=3):
    ops, now, deadlines = [], 0, []
    for _ in range(rng.randint(1, max_ops)):
        key = rng.randrange(keys)
        near = [(k, d + o) for k, d in deadlines for o in (-1, 0, 1) if d + o >= now]
        if near and rng.random() < 0.5:
            key, now = rng.choice(near[-12:])       # míříme na hranici
        else:
            now += rng.choice((0, 0, 1, 2, rng.randint(3, 20)))
        if rng.random() < 0.5:
            ttl = rng.choice((0, 1, 2, rng.randint(3, 20)))
            ops.append(Set(key, now, ttl))
            deadlines.append((key, now + ttl))      # přepsané deadliny zůstávají
        else:
            ops.append(Get(key, now))
    return ops
```

## 4. Hranice expirace

Rovnoměrně náhodný čas trefí přesný deadline jen zřídka. Generátor proto, kdykoli je nějaká hranice ještě před námi, v polovině kroků skočí na `D − 1`, `D` nebo `D + 1`. `D` může být i **deadline, který už nahradil pozdější zápis**. Právě tam se projeví přepis, který omylem zachoval starou platnost.

Že se to opravdu děje, musí hlídat test. Na 1 000 pevných seedech spočítá, kolik sekvencí obsahuje každou z těchto situací:

| Situace | Jakou chybu odhalí |
|---|---|
| `get` v `D − 1` | příliš brzká expirace |
| `get` v `D` | `<=` místo `<` |
| `get` v `D + 1` | pozdní expirace |
| `get` ve starém `D` po přepisu | zachovaný starý deadline |
| přepis živého klíče | stará hodnota nebo delší z obou platností |
| přepis expirovaného klíče | klíč už nejde obnovit |
| `get` před starým `D` a další v něm | čtení prodlužuje platnost |

Žádná nesmí být nulová. Dolní mez nastavte podle prvního běhu, zhruba na polovinu naměřené hodnoty.

**`float` testujte zvlášť.** Rozdíly proti přesnému modelu jsou dané zaokrouhlením, ne chybou v logice:

- `set(k, v, 0.1, 0.2)`: v čase `0.3` záznam ještě platí, protože `0.1 + 0.2 > 0.3`.
- `set(k, v, 2.0**53, 1.0)`: záznam je hned expirovaný, protože se přičtení ztratí.
- `set(k, v, 1.8e9, 1e-7)`: totéž s běžným unixovým časem.

Zůstane-li `float` podporovaný, přidejte tyto případy jako pevné příklady a do hlavního generátoru ho nepouštějte.

## 5. Zmenšování chybových případů

Shrinker zkouší jednodušší varianty a první, která selže **stejným způsobem**, přijme. Pak začne znovu. Skončí, když žádná varianta neselže.

```python
def candidates(ops):
    n = len(ops)
    size = n // 2
    while size:                                             # 1. vypustit blok
        for i in range(n - size + 1):
            yield ops[:i] + ops[i + size:]
        size //= 2

    def shift(tail, d):
        return [op._replace(now=op.now - d) for op in tail]

    for i, op in enumerate(ops):
        gap = op.now - (ops[i - 1].now if i else 0)
        for d in sorted({gap, gap // 2, 1}, reverse=True):  # 2. zkrátit prodlevu
            if 0 < d <= gap:
                yield ops[:i] + shift(ops[i:], d)
        if isinstance(op, Set):
            for d in sorted({op.ttl, op.ttl // 2, 1}, reverse=True):
                if 0 < d <= op.ttl:
                    short = op._replace(ttl=op.ttl - d)
                    yield ops[:i] + [short] + ops[i + 1:]   # 3. zkrátit ttl
                    for j in range(i + 1, n):               # 4. ttl i čas najednou
                        if ops[j].now - ops[j - 1].now >= d:
                            yield ops[:i] + [short] + ops[i + 1:j] + shift(ops[j:], d)
    for key in sorted({op.key for op in ops}):              # 5. sloučit klíče
        for lower in range(key):
            yield [op._replace(key=lower) if op.key == key else op for op in ops]


def shrink(ops, make=Cache):
    signature = failure(ops, make)[0]
    progress = True
    while progress:
        progress = False
        for smaller in candidates(ops):
            found = failure(smaller, make)
            if found and found[0] == signature:
                ops, progress = smaller, True
                break
    return ops
```

- **Krok 4 je nutný kvůli hranicím.** Při chybě `<=` selže `Set(0, 0, 5), Get(0, 5)`. Samotné zkrácení `ttl` nebo času posune čtení mimo hranici, chyba zmizí a shrinker uvázne. Když se obojí zkrátí najednou, dojde až k `Set(0, 0, 0), Get(0, 0)`.
- **Signatura brání záměně chyb.** Je to dvojice druhů výsledku, například `("EXPIRED", "HIT")`. Bez ní by se zmenšování mohlo svézt k jiné chybě. Dvě chyby se stejnou signaturou nerozliší.
- **Zmenšování vždy skončí.** Každý krok sníží počet operací, nebo při stejném počtu součet časů, `ttl` a čísel klíčů.
- **Záruka:** z výsledku nejde vypustit žádnou jednotlivou operaci tak, aby stejná chyba zůstala. Globálně nejkratší být nemusí, to u krátkých sekvencí zaručuje vrstva A.

## 6. Ověření samotných testů

Testy, které na správném kódu projdou, ještě nemusí nic umět najít. Spusťte je proto i proti záměrně rozbitým podtřídám `Cache` (parametr `make`). Každou musí odhalit a zmenšit nejvýš na uvedený počet operací.

| Rozbitá varianta | Nejmenší protipříklad | Operací |
|---|---|---|
| `now <= expires` | `Set(0,0,0) Get(0,0)` | 2 |
| `now < expires - 1` | `Set(0,0,1) Get(0,0)` | 2 |
| deadline je `ttl` místo `now + ttl` | `Set(0,1,1) Get(0,1)` | 2 |
| přepis živého klíče nechá starý deadline | `Set(0,0,1) Set(0,0,0) Get(0,0)` | 3 |
| přepis vezme pozdější z obou deadlinů | `Set(0,0,1) Set(0,0,0) Get(0,0)` | 3 |
| přepis živého klíče nechá starou hodnotu | `Set(0,0,1) Set(0,0,1) Get(0,0)` | 3 |
| expirovaný klíč nejde znovu zapsat | `Set(0,0,0) Set(0,0,1) Get(0,0)` | 3 |
| deadline je společný pro všechny klíče | `Set(0,0,1) Set(1,0,0) Get(0,0)` | 3 |
| `get` prodlužuje platnost | `Set(0,0,2) Get(0,1) Get(0,2)` | 3 |
| `get` maže expirovaný záznam | `Set(0,0,0) Get(0,0) Get(0,0)` | 3 |
| čtvrtý zápis téhož klíče se ztratí | čtyři `Set` a jeden `Get` | 5 |

Poslední varianta je mimo dosah vrstvy A, takže ověřuje přínos vrstvy B.

## 7. Zapojení

Vše patří do jednoho souboru `test_cache_properties.py`:

```python
class CacheProperties(unittest.TestCase):
    def check(self, ops, origin):
        if failure(ops):
            small = shrink(ops)
            _, i, want, got = failure(small)
            self.fail(f"{origin}\nops = {small}\nkrok {i}: očekáváno {want}, vráceno {got}")

    def test_small_scope(self):
        for ops in small_scope(3):
            self.check(ops, "small scope")

    def test_random_sequences(self):
        for seed in range(2000):
            self.check(generate(random.Random(seed)), f"seed={seed}")

    def test_anchors(self):                 # pevné příklady bez modelu
        c = Cache()
        with self.assertRaises(KeyError):
            c.get("k", 0)
        c.set("k", "a", 10, 5)
        self.assertEqual(c.get("k", 14), "a")
        self.assertIsNone(c.get("k", 15))
        c.set("k", "b", 20, 5)
        c.set("k", "c", 21, 1)
        self.assertIsNone(c.get("k", 22))

    def test_falsy_values(self):
        for value in (0, False, "", [], {}):
            c = Cache()
            c.set("k", value, 0, 1)
            self.assertIs(c.get("k", 0), value)
```

| Kdy | Rozsah |
|---|---|
| při každé změně: `python -m unittest` | vrstva A do délky 3, seedy 0–1999, pevné příklady, regrese |
| v noci | vrstva A do délky 4, nové náhodné seedy po pevně daný čas, rozbité varianty |

**Když test selže:** vypsané `ops = [...]` zkopírujte do regresního testu `self.assertIsNone(failure(ops))` a teprve pak opravte `cache.py`. Ukládejte celou sekvenci, ne jen seed, protože každá úprava generátoru změní, co ze seedu vznikne.

**Pořadí zavedení:**

1. Model, pevné příklady a vrstva A.
2. Vrstva B a shrinker.
3. Rozbité varianty a kontrola hraničních situací.
4. Rozhodnutí z části 1 a testy pro ně.

**Hotovo je, když** současná `Cache` projde, všech 11 rozbitých variant je odhaleno a zmenšeno podle tabulky a každá situace z části 4 se v generovaných sekvencích vyskytuje.

**Hypothesis:** pokud ji projekt někdy začne používat, nahradí generátor a shrinker. Model, míření na deadliny a rozbité varianty zůstanou. Souběžný přístup z více vláken strategie nepokrývá.
