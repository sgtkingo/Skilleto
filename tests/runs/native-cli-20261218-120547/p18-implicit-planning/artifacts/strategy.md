# Property-based testování TTL cache

Hlavní pravidlo pro `Cache` z [cache.py](cache.py) zní **o výsledku čtení rozhoduje pouze poslední zápis daného klíče a čas čtení**. I když nová hodnota vyprší dříve než původní, původní hodnota se už nesmí vrátit. Proto bude jedním testovacím případem celá posloupnost volání nad jednou instancí.

Stačí standardní knihovna Pythonu. `unittest` spustí případy, `random.Random(seed)` vygeneruje sekvence a `json` uchová konkrétní vstupy pro opakování. Čas předáváme přímo pomocí `now`. Testy nečekají na skutečné hodiny.

## Referenční model a kontrola výsledků

Pro každý případ založíme prázdnou cache a seznam zápisů. Model prochází historii odzadu a zastaví se u první shody klíče **ještě před kontrolou stáří**. Počítá uplynulý čas od zápisu, takže nepotřebuje ukládat absolutní expiraci ani číst `Cache.values`.

| Stav při `get(k, t)` | Očekávané chování podle současného API |
| --- | --- |
| Klíč dosud nemá zápis | Vyvolá `KeyError` pro `k` |
| Poslední zápis proběhl v čase `s` a `t - s < ttl` | Vrátí poslední hodnotu |
| `t - s >= ttl` | Vrátí `None`, i při opakovaném čtení |

Následující příklad ukazuje společný postup pro přehrání vygenerované sekvence i jejích zmenšených variant. Každý krok má tvar `(čas, operace, klíč, [hodnota, ttl])`. Výjimku odlišujeme od návratové hodnoty. Jiná výjimka test okamžitě ukončí chybou.

```python
from cache import Cache

def expected(writes, key, now):
    for start, k, value, ttl in reversed(writes):
        if k == key:
            return ("return", value if now - start < ttl else None)
    return ("KeyError", key)

def replay(steps):
    cache, writes = Cache(), []
    for i, (now, op, key, *args) in enumerate(steps):
        if op == "set":
            value, ttl = args
            cache.set(key, value, now, ttl)
            writes.append((now, key, value, ttl))
        elif op == "get":
            want = expected(writes, key, now)
            try:
                got = ("return", cache.get(key, now))
            except KeyError as exc:
                got = ("KeyError", exc.args[0])
            if got != want:
                return i, want, got
        else:
            raise ValueError(op)
    return None
```

Test vyžaduje `replay(steps) is None`. Každé čtení se kontroluje v okamžiku volání. Kontrola pouze konečného stavu by přehlédla chybu, kterou další zápis překryje.

## Jak generovat sekvence

1. Začneme v čase 0. Pro běžný běh navrhuji 200 pevných seedů a 10 až 80 volání na seed. Čas je celočíselný a neklesá. Nulový posun umožní několik volání ve stejném okamžiku. Jde o zvolený rozsah testů, protože API pořadí časů nevynucuje.
2. Volíme přibližně 40 % zápisů a 60 % čtení. Klíče vybíráme z `a, b, c`, v polovině kroků přednostně zopakujeme poslední klíč. Vyhrazený klíč `missing` jen čteme. Při přepisu často zvolíme odlišnou hodnotu, aby šlo poznat návrat staré verze. Kromě čísel verzí použijeme i `0`, `""` a `None`. Uložené `None` nelze z výsledku odlišit od expirace, proto pro hraniční případy použijeme jiné hodnoty.
3. TTL vybíráme hlavně z `0, 1, 2, 5`, občas z většího rozsahu do `10**6`. Pro běžný posun času střídáme `0, 1, 2` a velký skok. U poloviny čtení známého klíče cíleně vybereme dosud dosažitelný čas z `E-1, E, E+1`, kde `E = s + ttl`. Po přepisu zahrneme i hranici předchozího zápisu. Pokud všechny cíle už minuly, použijeme běžný posun.
4. Generátor připraví celou sekvenci z vlastní historie zápisů nezávisle na odpovědích cache. Do záznamu uloží konkrétní časy. Na konec přidá čtení všech použitých klíčů v aktuálním čase, aby prověřil i poslední zápis a nezávislost klíčů.

Záporné TTL nemá v projektu výslovně určený význam. V odděleném testu současného chování ověříme, že pro `ttl=-1` vrátí čtení už v čase zápisu `None`. Tento případ nevyžaduje zavedení validace vstupů.

## Povinné scénáře v každém běhu

Náhodný výběr doplníme pevnými sekvencemi. V tabulce značí `A@2/3` zápis hodnoty `A` v čase 2 s TTL 3. Pokud není uvedeno jinak, všechny operace používají tentýž klíč a probíhají zleva doprava.

| Co scénář ověřuje | Posloupnost a očekávaná čtení |
| --- | --- |
| Přesná hranice a opakované čtení | `A@2/3 → get(4)=A → get(5)=None → get(5)=None → get(6)=None` |
| Nejkratší kladné TTL a nulové TTL | `A@0/1 → get(0)=A → get(1)=None → B@1/0 → get(1)=None` |
| Prodloužení platnosti přepisem | `A@0/3 → B@2/5 → get(3)=B → get(6)=B → get(7)=None` |
| Zkrácení platnosti bez návratu staré hodnoty | `A@0/9 → B@1/1 → get(1)=B → get(2)=None → get(8)=None` |
| Pořadí operací přesně při expiraci | `A@0/2 → get(2)=None → B@2/2 → get(2)=B → get(4)=None` |
| Přepis po delší prodlevě | `A@0/1 → B@8/2 → get(8)=B → get(10)=None` |
| Dva zápisy ve stejném čase | `A@0/5 → B@0/1 → get(0)=B → get(1)=None` |
| Izolace klíčů | `a:A@0/5 → b:B@1/1 → get(b,2)=None → get(a,2)=A → get(c,2)` vyvolá `KeyError` |

U vybraných sekvencí navíc přehrajeme dvě obměny. Posun všech časů o stejnou konstantu při zachování TTL musí zachovat výsledky. Vložení čtení nebo zápisů jiného klíče nesmí změnit výsledky původních čtení při stejných časech. Porovnáváme jen odpovídající původní kroky.

## Zmenšování a reprodukce selhání

1. Uložíme seed, verzi Pythonu, celou sekvenci a první rozdíl včetně indexu, očekávání a skutečnosti. Odřízneme kroky za chybou. Selhávající čtení si označíme stabilním identifikátorem, protože při mazání se jeho index změní.
2. Každého kandidáta přehrajeme od začátku s novou cache i modelem. Přijmeme ho pouze při stejném prvním selhání na označeném kroku. Sledujeme druh rozdílu, například návrat staré hodnoty místo `None`, a vztah času k relevantní expiraci, například přesně `E`. Při neočekávané výjimce zachováme typ a místo vzniku. Tím zabráníme tomu, aby chybu přepisu nahradila chyba čtení neznámého klíče.
3. Zkusíme odstranit souvislé bloky před selháním, nejdřív poloviny, pak menší části až po jednotlivé kroky. Zachováme absolutní časy zbývajících volání. Po úspěchu pokračujeme z kratší varianty.
4. Přejmenujeme klíče podle prvního výskytu, zjednodušíme hodnoty na `0` a `1` a odečteme čas prvního kroku od všech časů. Zkoušíme menší odstupy a TTL směrem k `0` a `1`. Při změně TTL zkusíme současně posunout příslušné čtení na novou hranici se stejnou odchylkou. Vynecháme kandidáty s klesajícím časem či změnou testované vlastnosti.
5. Střídáme mazání a zjednodušování, dokud žádný pokus případ nezmenší. Výsledek je lokální minimum. Uložíme ho jako JSON a přidáme jako pevný regresní test. Při opakování použijeme přímo uložené kroky, aby změny generátoru neovlivnily reprodukci.

Například při chybné podmínce `now <= expires` se může dlouhá sekvence zmenšit na `[[0,"set","a",1,0],[0,"get","a"]]`. Model čeká `None`, vadná cache vrátí `1`. Pro chybu návratu starší hodnoty potřebujeme oba zápisy, například `[[0,"set","a",1,2],[0,"set","a",0,1],[1,"get","a"]]`. V čase 1 musí přijít `None`, i když první zápis měl platit do času 2.

## Jak poznáme, že sada funguje

Budoucí testy v `test_cache.py` spustíme přes `python -m unittest discover`. Vedle výsledku zaznamenáme počty čtení těsně před expirací, při ní a po ní, přepisů s kratší i delší platností a čtení neznámých klíčů. Každá kategorie musí mít v celé sadě alespoň jeden zásah. Počty pro náhodné sekvence vypíšeme zvlášť, aby pevné příklady nezakryly nedostatky generátoru.

Účinnost ověříme také na dočasných vadných variantách cache. Záměnu `<` za `<=` musí odhalit čtení v čase `E`, ponechání původní expirace po přepisu oba směry změny platnosti a vracení `None` pro neznámý klíč scénář izolace. U každé varianty musí zmenšený případ opakovaně selhat na vadné verzi a projít na původní.
