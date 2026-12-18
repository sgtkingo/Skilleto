# Stavové testování TTL cache

Testovat veřejné metody třídy `Cache` z `cache.py` pomocí `hypothesis.stateful.RuleBasedStateMachine`. Každý příklad začne s novou cache, prázdnou historií zápisů a časem `now = 0`. Čas řídí test a předává ho přímo metodám. Nepoužívá systémové hodiny ani čekání.

## Co považovat za správný výsledek

Pro klíč rozhoduje **poslední zápis v pořadí volání**, i když proběhl ve stejném čase jako předchozí zápis. Zápis nahradí hodnotu i dobu platnosti. Platnost začíná zápisem a končí přesně v okamžiku `now_zápisu + ttl`. Čtení ji neprodlužuje.

Referenční model uchovává seznam událostí `(klíč, hodnota, čas_zápisu, ttl)`. Při čtení prochází historii odzadu a měří stáří položky. Nečte `Cache.values` ani neukládá vypočtený čas expirace.

```python
def expected(history, key, now):
    for k, value, written, ttl in reversed(history):
        if k == key:
            if now - written >= ttl:
                return ("expired", None)
            return ("hit", value)
    return ("missing", None)
```

Skutečný výsledek `get(key, now)` převést na stejnou dvojici. Pouze `KeyError` znamená `missing`, návratová hodnota `None` znamená `expired`, vše ostatní je `hit`. Jiné výjimky test ukončí chybou. Jde o chování současného kódu. Pokud má i chybějící klíč vracet `None`, je potřeba tento požadavek vyjasnit a změnit očekávání i implementaci.

## Jak generovat operace

Použít klíče `a, b, c` a celočíselné hodnoty od −2 do 2 včetně nuly. Malá množina zvyšuje četnost přepisů. Hodnotu `None` vynechat, protože ji veřejné API nedokáže odlišit od expirace. Základní doménou je neklesající celočíselný čas a nezáporné TTL. Záporné TTL a návrat času vyžadují samostatnou specifikaci.

| Pravidlo | Volba vstupů a přechod |
|---|---|
| Zápis | Vybrat klíč, hodnotu a TTL z `0, 1, 2, 5, 20`. Zavolat `set(key, value, now, ttl)` a přidat událost do historie. |
| Přepis | Pokud historie obsahuje zápis, vybrat již zapsaný klíč, včetně expirovaného. Zvolit jinou hodnotu. Pro zbývající platnost `r = max(0, written + ttl - now)` vybrat nové TTL z `0, max(0, r-1), r, r+1`. Provést stejný postup jako při zápisu. |
| Čtení | Vybrat libovolný klíč, porovnat výsledek s modelem. Čas i historie zůstanou stejné. |
| Posun času | Přičíst k `now` jednu z hodnot `0, 1, 2, 10, 100`. Tento krok sám nevolá žádnou metodu cache. |
| Skok k expiraci | Pro každý zápis včetně přepsaných spočítat konec platnosti `e` a přidat mezi možné cíle `e-1, e, e+1`. Ponechat jen cíle `>= now`, jeden vybrat a nastavit na něj čas. Pokud není žádný přípustný cíl, pravidlo vynechat. |

Pravidla s podmínkou dostupnosti omezit přes `@precondition`. Volby závislé na stavu losovat přes `data.draw(st.sampled_from(...))` ze stabilně seřazených možností. Hypothesis pak může při selhání zkrátit posloupnost i zmenšit vstupy.

## Co kontrolovat po každém kroku

V `@invariant()` dvakrát přečíst každý ze tří klíčů ve stejném čase. Obě čtení musí souhlasit s modelem, včetně stavu před prvním zápisem. Tím se kontroluje i to, že zápis na jeden klíč neovlivní ostatní. Po expiraci musí další čtení vracet `None` až do nového zápisu. Starší hodnota se nesmí znovu objevit.

Protože tyto kontroly samy přidávají čtení, udržovat ještě druhou instanci cache. Na ní provádět jen výslovně vygenerované operace a při každém vygenerovaném čtení i na konci příkladu porovnat výsledky s modelem. Rozdíl mezi instancemi odhalí vliv dodatečných čtení na další operace.

## Pevné regresní scénáře

Každý řádek začíná s prázdnou cache. Zápis `S(a, 1, 5)` znamená hodnotu 1 s TTL 5, `G(a)` čtení a `+n` posun času. Výsledky odpovídají čtením zleva doprava. Tyto případy ověřit samostatně při každém běhu, aby jejich pokrytí nezáviselo na losování.

| Případ | Posloupnost | Očekávaná čtení |
|---|---|---|
| Chybějící klíč a nulové TTL | `G(a), S(a, 1, 0), G(a), G(a)` | `KeyError, None, None` |
| Před hranicí, na ní a po ní | `S(a, 0, 5), +4, G(a), +1, G(a), +1, G(a)` | `0, None, None` |
| Zkrácení bez návratu staré hodnoty | `S(a, 1, 5), +1, S(a, 2, 1), G(a), +1, G(a), +1, G(a)` | `2, None, None` |
| Prodloužení přes původní hranici | `S(a, 1, 2), +1, S(a, 2, 5), +1, G(a), +4, G(a)` | `2, None` |
| Čtení před přepisem na hranici | `S(a, 1, 1), +1, G(a), S(a, 2, 2), G(a)` | `None, 2` |
| Přepis před čtením na hranici | `S(a, 1, 1), +1, S(a, 2, 2), G(a), G(a)` | `2, 2` |
| Dva zápisy ve stejném čase a nezávislý klíč | `S(a, 1, 5), S(b, 0, 2), S(a, 2, 1), G(a), +1, G(a), G(b)` | `2, None, 0` |

## Běh a vyhodnocení

Začít se 100 příklady po nejvýše 50 krocích. Zaznamenávat výskyt čtení přesně na hranici, zkrácení a prodloužení platnosti, přepisu po expiraci a dvou zápisů v témže čase. Pokud některá větev v generovaných příkladech chybí, přidat cílené pravidlo.

Při selhání uložit minimalizovanou posloupnost s časem, klíčem, očekávaným a skutečným výsledkem jako regresní test. Citlivost testů ověřit na dočasných variantách implementace se změnou `<` na `<=`, zachováním původní expirace při přepisu a prodlužováním TTL při čtení. Každou z těchto změn musí sada odhalit.

**Ověření návrhu.** Všech sedm pevných scénářů prošlo proti místnímu `cache.py`. Při samostatném ověření chybných variant v paměti odhalilo šest scénářů posunutou hranici, pět zachování původní expirace a dva obnovení TTL při čtení. Generovaná část s Hypothesis je zatím návrhem.
