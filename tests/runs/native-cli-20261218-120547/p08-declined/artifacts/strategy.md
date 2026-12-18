# Stavové property-based testy pro `cache.Cache`

Cílem je po každém kroku porovnat chování cache s jednoduchým modelem. Test generuje celé posloupnosti operací nad stejnou instancí. Tak zachytí i chybu, která se projeví až při dosažení původního termínu expirace po přepisu.

## Kontrakt a model

Vycházím z rozhraní v `cache.py`. Test začíná s prázdnou cache a celočíselným časem `now = 0`. Čas se posouvá pouze v testu, nikdy necouvá a více operací může mít stejné časové razítko. Nepoužíváme systémové hodiny ani `sleep`.

| Operace | Změna modelu a očekávaný výsledek |
| --- | --- |
| `set(k, v, now, ttl)` | Nahradí hodnotu i zbývající životnost klíče dvojicí `(v, ttl)`. Ostatní klíče se nemění. |
| `advance(dt)` | Test přičte `dt >= 0` k času a všem zapsaným klíčům odečte `dt` od zbývající životnosti, nejvýše do nuly. |
| `get(k, now)` | Dosud nezapsaný klíč vyvolá `KeyError`. Při kladné zbývající životnosti vrátí poslední hodnotu, při nulové vrátí `None`. Čtení životnost neprodlužuje. |

Model si pamatuje i expirované klíče, aby rozlišil oba druhy neúspěšného čtení. Odpočítává zbývající čas nezávisle na výpočtu absolutní expirace v cache. Test nepřistupuje k `Cache.values` ani nevyžaduje konkrétní způsob úklidu záznamů.

Pro základní sadu volím nezáporné TTL a hodnoty různé od `None`, aby šlo poznat předčasnou expiraci. Záporné TTL, návrat času zpět a ukládání `None` vyžadují samostatné rozhodnutí o kontraktu. Rozdíl mezi `KeyError` a `None` zachycuje současné chování. Pokud má aplikace oba případy sjednotit, je třeba změnit očekávání i implementaci.

## Co generovat a kontrolovat

- Používat tři klíče a malou množinu hodnot včetně `0`. Opakované zápisy tak často zasáhnou stejný klíč. Střídat krátká i delší TTL včetně `0` a `1`.
- Vedle běžných posunů cílit na jeden tik před expirací, přesnou hranici a jeden tik po ní. Uchovat si pro generování i původní termíny přepsaných záznamů. Ty nesmějí ovlivnit očekávaný výsledek.
- Přehrát každou stopu dvakrát s novou instancí. První průchod zachová přesné pořadí volání. Druhý po každém kroku přečte všechny klíče. Tím se ověří izolace klíčů i to, že vložená čtení nemění budoucí výsledky.

### Povinné příklady

Každý řádek začíná v čase nula. Zápis `a=A/5` znamená `set("a", "A", now, 5)`, `+n` posune čas a `?a` čte klíč. Výsledky odpovídají výslovným čtením zleva doprava.

| Vlastnost | Stopa | Výsledky |
| --- | --- | --- |
| Chybějící klíč a nulové TTL | `?a, a=A/0, ?a` | `KeyError, None` |
| Ostrá hranice a opakované čtení | `a=A/3, +2, ?a, ?a, +1, ?a, +1, ?a` | `A, A, None, None` |
| Prodloužení přes starý termín | `a=A/3, +2, a=B/5, +1, ?a, +4, ?a` | `B, None` |
| Zkrácení bez návratu staré hodnoty | `a=A/8, +1, a=B/1, +1, ?a, +6, ?a` | `None, None` |
| Čtení před přepisem na hranici | `a=A/1, +1, ?a, a=B/2, ?a` | `None, B` |
| Přepis před čtením na hranici | `a=A/1, +1, a=B/2, ?a, ?a` | `B, B` |
| Dva zápisy ve stejném čase | `a=A/5, a=B/0, ?a` | `None` |
| Nezávislost klíčů | `a=A/2, b=B/2, +1, a=C/3, +1, ?a, ?b` | `C, None` |

## Spustitelný návrh bez dalších balíčků

Následující blok lze spustit z kořene projektu jako Python skript. Generátor vybírá posuny podle již provedených zápisů. Kontrola používá pouze veřejné metody cache. Při chybě vypíše režim, identifikátor příkladu a stopu až k prvnímu nesouladu.

```python
from random import Random
from cache import Cache

KEYS = "abc"
MISSING = object()


def generate(seed, steps=60):
    rng = Random(seed)
    now = 0
    deadlines = set()
    for _ in range(steps):
        key = rng.choice(KEYS)
        op = rng.choice(("set", "set", "get", "get", "advance", "advance"))
        if op == "set":
            ttl = rng.choice((0, 1, 2, 5, 20))
            deadlines.add(now + ttl)
            yield ("set", key, rng.choice((0, 1, 2)), ttl)
        elif op == "get":
            yield ("get", key)
        else:
            choices = [0, 1, 2, 10]
            for end in sorted(deadlines):
                if end >= now:
                    choices.extend((max(0, end - now - 1), end - now, end - now + 1))
            dt = rng.choice(choices)
            now += dt
            yield ("advance", dt)


def replay(trace, probe):
    cache, model, now = Cache(), {}, 0

    def check(key):
        expected = MISSING
        if key in model:
            value, left = model[key]
            expected = value if left > 0 else None
        try:
            actual = cache.get(key, now)
        except KeyError:
            actual = MISSING
        if actual != expected:
            def show(x):
                return "KeyError" if x is MISSING else repr(x)
            raise AssertionError((now, key, show(expected), show(actual)))

    for i, (op, *args) in enumerate(trace):
        try:
            if op == "set":
                key, value, ttl = args
                cache.set(key, value, now, ttl)
                model[key] = (value, ttl)
            elif op == "advance":
                dt, = args
                now += dt
                model = {k: (v, max(0, left - dt)) for k, (v, left) in model.items()}
            elif op == "get":
                check(*args)
            else:
                raise ValueError(op)
            if probe:
                for key in KEYS:
                    check(key)
        except Exception as error:
            raise AssertionError((probe, trace[:i + 1])) from error


for seed in range(500):
    trace = list(generate(seed))
    for probe in (False, True):
        try:
            replay(trace, probe)
        except Exception as error:
            raise AssertionError(f"seed={seed}") from error
```

## Vyhodnocení a zmenšení chyby

1. Při každém běhu ověřit všech osm pevných příkladů a 500 generovaných stop po 60 krocích v obou režimech. Blok výše automatizuje generovanou část. Pevné příklady lze předat funkci `replay` jako seznamy n-tic, například `[("get", "a"), ("set", "a", "A", 0), ("get", "a")]`.
2. Při selhání uložit seed, režim, čas, klíč, očekávaný i skutečný výsledek a vypsaný prefix. Přehrát jej od prázdné cache. Postupně zkoušet vynechávat celé úseky a pak jednotlivé kroky. Zmenšovat TTL a posuny k hodnotám 0 a 1. Přijmout jen úpravy zachovávající stejný druh chyby na stejném klíči, aby původní problém nezakrylo například čtení bez předchozího zápisu. Nejkratší nalezenou stopu přidat mezi pevné regrese.
3. Citlivost testů ověřit na dočasných variantách implementace. Záměnu `<` za `<=` musí odhalit přesná hranice, ponechání staré expirace při přepisu musí odhalit prodloužení i zkrácení a prodloužení TTL při čtení musí odhalit opakované čtení před hranicí. Úspěch znamená shodu s modelem u původní cache a zachycení každé z těchto změn.
