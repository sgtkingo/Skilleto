# Stavové property-based testování TTL cache

**Po každém kroku musí veřejné rozhraní `Cache` odpovídat nezávislému modelu.** Jeden test vygeneruje celou posloupnost operací. Každá posloupnost začíná s novou instancí, prázdným modelem a časem `now = 0`. Zmenšování selhávajícího příkladu začíná vždy ze stejného stavu.

## Model a pozorovatelné chování

Vycházíme z aktuálního [cache.py](cache.py). Test řídí monotónní hodiny celočíselnou proměnnou `now`, kterou předává přímo oběma metodám. Nepotřebuje čekání ani změny systémového času. Model je samostatný slovník `klíč → (hodnota, absolutní čas expirace)`. Nečte `Cache.values`.

| Operace | Změna modelu a očekávaný výsledek |
| --- | --- |
| `set(k, v, now, ttl)` | Nahradí celý záznam dvojicí `(v, now + ttl)`. Vrací `None`. |
| `get(k, now)` | Dosud nezapsaný klíč vyvolá `KeyError`. Zapsaný klíč vrátí hodnotu do okamžiku expirace. Od `now >= deadline` vrací `None`. Čtení neposouvá expiraci. |
| `advance(dt)` | Test přičte `dt >= 0` k hodinám. Cache se přímo nevolá. |

Model ponechá prošlé záznamy ve slovníku, aby odlišil expiraci od chybějícího klíče. Rozdíl mezi `KeyError` a `None` je pozorované chování současné implementace. Pokud se smlouva API změní, upraví se očekávání pro oba případy. `delete` v API chybí, proto jej generátor vynechá.

## Jak generovat posloupnosti

Pro první běh zvolit 200 posloupností po 1 až 50 krocích. V každém kroku vybírat podle aktuálního stavu modelu. Výchozí váhy lze upravit podle pokrytí.

- **40 % zápisů.** Vybírat ze tří klíčů `a, b, c` a hodnot `0, 1, 2`. Při přepisu často zvolit jinou hodnotu, aby byla vidět záměna verzí. Generovat TTL z `0, 1, 2, 5, 10` i z intervalu 0 až 30. Pro živý klíč s časem do expirace `r` cílit také na `r - 1`, `r` a `r + 1`. Tím vznikne kratší, stejná i delší platnost. Nulové TTL vyprší okamžitě. Záporné TTL ponechat mimo základní doménu, dokud nebude určeno, zda je API přijímá.
- **30 % čtení.** Střídat živé, prošlé a dosud nezapsané klíče, pokud jsou dostupné. Opakovat čtení ve stejném čase. Hodnota `0` ověří, že se platná hodnota vyhodnocovaná jako nepravdivá nezamění za `None`.
- **30 % posunů času.** Při přepisu uchovat původní termín i v pomocném seznamu generátoru. Pro většinu posunů vybrat současný nebo původní termín `d` a dosažitelný cíl z `d - 1, d, d + 1`. Použít `dt = cíl - now`. Pokud žádný cíl neleží v přítomnosti či budoucnosti, vybrat běžný posun z `0, 1, 2, 30, 100`. Staré termíny slouží pouze k volbě času.

## Kontrola po každém kroku

Následující funkce přehraje konkrétní posloupnost bez dalších balíčků. Po každé operaci zkontroluje všechny tři klíče, takže odhalí i vedlejší účinky na jiný klíč. V druhém průchodu použít `probe=False`, aby dodatečná čtení nezakryla chybu závislou na pořadí operací. V tomto průchodu porovnávat jen výsledky výslovně zadaných volání.

```python
from cache import Cache


def replay(steps, probe=True):
    cache, model, now = Cache(), {}, 0

    def check(key):
        if key not in model:
            expected = ("error", KeyError)
        else:
            value, deadline = model[key]
            expected = ("value", None if now >= deadline else value)
        try:
            actual = ("value", cache.get(key, now))
        except KeyError:
            actual = ("error", KeyError)
        assert actual == expected, (index, now, key, expected, actual)

    for index, step in enumerate(steps):
        match step:
            case ("set", key, value, ttl):
                result = cache.set(key, value, now, ttl)
                assert result is None, (index, now, step, result)
                model[key] = (value, now + ttl)
            case ("advance", dt) if dt >= 0:
                now += dt
            case ("get", key):
                check(key)
            case _:
                raise ValueError(step)
        if probe:
            for key in ("a", "b", "c"):
                check(key)


steps = [("set", "a", 1, 5), ("advance", 3), ("set", "a", 2, 4),
         ("advance", 2), ("get", "a"), ("advance", 2), ("get", "a")]
for probe in (True, False):
    replay(steps, probe)
```

## Povinné scénáře a pořadí operací

Tyto příklady spouštět i samostatně, aby jejich pokrytí nezáviselo na náhodě. Každý řádek začíná v čase 0. Zápis `t: operace` určuje absolutní čas, mezi operacemi se hodiny posunou o rozdíl časů. U `set` je posledním argumentem TTL.

| Vlastnost | Posloupnost a očekávaná čtení |
| --- | --- |
| Přesná hranice a opakované čtení | `0: set(a,1,2)`, `1: get(a) → 1`, `2: get(a) → None`, `3: get(a) → None` |
| Prodloužení přes starý termín | `0: set(a,1,5)`, `3: set(a,2,4)`, `5: get(a) → 2`, `7: get(a) → None` |
| Zkrácení bez návratu staré hodnoty | `0: set(a,1,8)`, `2: set(a,2,1)`, `3: get(a) → None`, `8: get(a) → None` |
| Pořadí přesně při expiraci | Po `0: set(a,1,2)` v čase 2 provést `get(a)` a `set(a,2,3)` v obou pořadích. Čtení před zápisem vrátí `None`, po zápisu `2`. V čase 5 obě varianty vrátí `None`. |
| Poslední zápis ve stejném čase | `0: set(a,1,5)`, `0: set(a,2,0)`, `0: get(a) → None`. Po prohození zápisů vrátí čtení `1`. |
| Opakovaná expirace a vložení | `0: get(a) → KeyError`, `0: set(a,1,1)`, `1: get(a) → None`, `1: set(a,0,1)`, `1: get(a) → 0`, `2: get(a) → None`, `2: set(a,2,1)`, `2: get(a) → 2` |
| Nezávislost klíčů | V čase 0 prohodit pořadí `set(a,1,1)` a `set(b,2,3)`. V čase 1 musí obě varianty vrátit pro `a` hodnotu `None` a pro `b` hodnotu `2`. |

## Zmenšení a reprodukce selhání

Uložit konkrétní kroky včetně číselných posunů, režim `probe`, seed generátoru, čas a první rozdíl mezi modelem a cache. Při zmenšování (shrinking) nejdřív odstraňovat celé úseky a potom jednotlivé kroky. Následně zmenšovat počet klíčů, hodnoty, TTL a posuny. Každou variantu přehrát od začátku a ponechat pouze změny, které reprodukují stejný druh chyby. Nejmenší nalezenou posloupnost přidat jako pevný regresní test.

Účinnost ověřit na dočasných chybných variantách cache. Záměnu `<` za `<=` musí zachytit čtení přesně při expiraci. Ponechání původního termínu při přepisu musí zachytit prodloužení i zkrácení. Pokud některá varianta projde, doplnit chybějící posloupnost do pevných scénářů.
