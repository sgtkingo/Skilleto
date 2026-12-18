# Property-based testování TTL cache

Hlavní vlastnost pro `Cache` z `cache.py` je jednoduchá. **O výsledku každého čtení rozhoduje poslední zápis daného klíče a čas od tohoto zápisu.** Když nová hodnota vyprší, předchozí se už nesmí vrátit, ani kdyby její původní TTL ještě běželo.

## Referenční model

Každou sekvenci spustíme s novou `Cache()`, prázdnou historií zápisů a celočíselným časem `t = 0`. Čas předáváme přímo jako `now`. Pro hlavní sadu volíme neklesající čas a nezáporné TTL. README chování při návratu času ani záporném TTL neurčuje. Takové vstupy lze sledovat zvlášť, dokud projekt neurčí jejich význam.

| Krok | Provedení a kontrola |
| --- | --- |
| `S(k, v, ttl)` | Zavoláme `set(k, v, t, ttl)` a do historie přidáme `(k, v, t, ttl)`. |
| `+d` | Posuneme pouze testovací čas o `d ≥ 0`. Čas v testu nikdy nezávisí na rychlosti běhu. |
| `G(k)` | Zavoláme `get(k, t)` a porovnáme výsledek s modelem. Očekávaný `KeyError` zachytíme a pokračujeme v sekvenci. |

Model projde historii odzadu a zastaví se u první shody klíče **i v případě, že zápis vypršel**. Bez shody očekáváme podle současné implementace `KeyError`. Pro nalezený zápis spočítáme stáří `t - čas_zápisu`. Je-li menší než TTL, očekáváme uloženou hodnotu, jinak `None`. Model nečte `Cache.values` ani neukládá vypočtený okamžik expirace. Rozlišujeme výjimku, `None` a konkrétní hodnotu včetně jejího typu.

## Generování sekvencí

Stačí standardní knihovna Pythonu (`unittest` a lokální `random.Random(seed)`). Pro začátek použijeme 200 pevných seedů po 50 krocích. Každou sekvenci zakončíme čtením všech použitých klíčů, aby se projevil i chybný poslední zápis.

- Volíme přibližně 40 % zápisů, 35 % čtení a 25 % posunů. Střídáme tři klíče a často vybíráme naposledy zapsaný. Při přepisu volíme odlišitelnou hodnotu. Zahrneme také `0`, `False` a `""`. Uložené `None` samo o sobě neprozradí, zda hodnota vypršela.
- TTL vybíráme hlavně z `0, 1, 2, 10`, občas i velké celé číslo. Posuny zahrnují nulu, jednotku a skok přes několik expirací. U části posunů vybereme aktuální nebo přepsaný zápis, spočítáme jeho mez `E = čas_zápisu + ttl` a zamíříme na dosažitelný čas z `E−1, E, E+1`. Hned přečteme daný klíč.
- Cíleně vkládáme dvojice zápisů před původní expirací, přesně na ní i po ní. Porovnáváme **absolutní časy expirace** obou zápisů. Kratší TTL při pozdějším zápisu může přesto znamenat pozdější expiraci.

## Povinné případy při každém běhu

Každý řádek začíná od nuly. Sloupec výsledků uvádí odpovědi na všechna `G` v pořadí. Tyto krátké sekvence doplní náhodné běhy a poslouží i ke kontrole samotného modelu.

| Co ověřujeme | Sekvence | Výsledky |
| --- | --- | --- |
| Neznámý klíč a okamžitá expirace | `G(a) S(a,A,0) G(a) +1 G(a)` | `KeyError, None, None` |
| Čtení neprodlužuje TTL, hranice je ostrá | `S(a,A,2) +1 G(a) G(a) +1 G(a) +1 G(a)` | `A, A, None, None` |
| Přepis zkrátí platnost | `S(a,A,5) +1 S(a,B,1) G(a) +1 G(a)` | `B, None` |
| Přepis přežije původní expiraci | `S(a,A,2) +1 S(a,B,3) +1 G(a) +2 G(a)` | `B, None` |
| Dva zápisy ve stejném čase se stejnou expirací | `S(a,A,1) S(a,B,1) G(a) +1 G(a)` | `B, None` |
| Přepis přesně na hranici a po expiraci | `S(a,A,1) +1 G(a) S(a,B,1) G(a) +2 S(a,C,1) G(a)` | `None, B, C` |
| Nulové TTL přepisu neovlivní druhý klíč | `S(a,A,4) S(b,B,2) S(a,C,0) G(a) G(b) +2 G(b)` | `None, B, None` |

Navíc přehrajeme stejnou sekvenci s počátečním časem posunutým o konstantu, například o 1000. Výsledky se musí shodovat. Tím odhalíme i záměnu délky TTL za absolutní čas.

## Zmenšení a reprodukce selhání

1. Uložíme seed, počáteční čas, konkrétní kroky, index prvního rozporu, očekávaný a skutečný výsledek. Každý pokus přehrajeme od prázdného stavu bez dalšího losování. Zachováme stejné selhávající čtení a druh rozporu. Záměna hodnoty za `None` se například nesmí změnit na chybu chybějícího klíče.
2. Odřízneme kroky za chybou. Zkoušíme mazat souvislé bloky od poloviny sekvence až po jednotlivé kroky. Po každé změně znovu spočítáme čas i očekávání z ponechaných kroků. Přijmeme jen změnu, která chybu reprodukuje.
3. Zjednodušíme klíče a hodnoty, sloučíme sousední posuny a zkusíme zmenšit TTL i posuny k nule nebo jedničce. U hraniční chyby zmenšujeme TTL a uplynulý čas společně, aby rozdíl `stáří − ttl` zůstal `−1`, `0` nebo `1` podle původního případu. Opakujeme, dokud žádný pokus nepomůže.
4. Výsledek přehrajeme samostatně a přidáme jako pevný regresní test s výslovným očekáváním. Například pro chybnou podmínku `now <= expires` stačí `S(a,A,0) G(a)`. Správně má čtení vrátit `None`, chybná varianta vrátí `A`.

## Jak ověřit účinnost sady

V náhodné části počítáme pozorovaná čtení před expirací, na ní a po ní, zvlášť po přepisu. Sledujeme také přepisy s dřívější, stejnou a pozdější expirací. Pokud některá skupina chybí, doplníme cílenou sekvenci do generátoru. Při zavedení sady ověříme na dočasných variantách implementace, že testy odhalí změnu `<` na `<=`, ponechání původní expirace při přepisu i návrat ke starší hodnotě. Pro každou variantu musí vzniknout samostatně přehratelný protipříklad.
