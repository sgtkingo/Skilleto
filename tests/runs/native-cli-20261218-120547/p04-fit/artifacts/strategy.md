# Stavové testování TTL cache v Pythonu

Po každém kroku generované posloupnosti porovnáme `Cache` z [cache.py](cache.py) s nezávislým modelem posledních zápisů. Hlavní otázka zní, zda je v čase čtení viditelná právě poslední zapsaná hodnota. Zvlášť ověříme okamžik expirace a oba termíny platnosti při přepisu.

## Co má test považovat za správné

Test zachycuje současné chování `cache.py`. Čas je celé číslo předávané parametrem `now`. Pro každý příklad začneme s prázdnou cache a časem 0. Čas může stát nebo růst, nikdy nečekáme na skutečné hodiny.

| Stav klíče při `get(key, now)` | Očekávaný výsledek |
| --- | --- |
| Klíč dosud nikdo nezapsal | `KeyError` pro daný klíč |
| Od posledního zápisu uplynulo méně než jeho TTL | Poslední hodnota, včetně `0` nebo `""` |
| Uplynulo přesně TTL nebo více | `None` i při opakovaném čtení |

`set(key, value, now, ttl)` vrací `None` a nahrazuje hodnotu i dobu platnosti. Při shodném čase rozhoduje pořadí volání. TTL 0 znamená okamžitou expiraci. Čtení platnost neprodlužuje. Pokud má veřejná smlouva časem sjednotit oba druhy neúspěšného čtení, bude potřeba výslovně změnit očekávání v testu.

## Model a kontrola po každém kroku

V Hypothesis použijeme `RuleBasedStateMachine`. Každý běh dostane vlastní `Cache()`, hodiny `now` a prázdný seznam `writes`. Model uchovává historii zápisů v pořadí volání. Z ní vypočte stáří posledního zápisu, zatímco implementace ukládá absolutní termín expirace.

```python
def expected(writes, key, now):
    for k, value, written_at, ttl in reversed(writes):
        if k == key:
            if now - written_at >= ttl:
                return ("return", None)
            return ("return", value)
    return ("KeyError", key)


def observed(cache, key, now):
    try:
        return ("return", cache.get(key, now))
    except KeyError as exc:
        return ("KeyError", exc.args[0])
```

Model skončí u posledního zápisu i po jeho expiraci. Přeskočením expirovaného zápisu by chybně obnovil starou hodnotu. Každá jiná výjimka než očekávaný `KeyError` znamená selhání testu.

| Pravidlo | Akce a kontrola |
| --- | --- |
| `set(k, v, ttl)` | Zavolat `cache.set(k, v, now, ttl)`, ověřit návratovou hodnotu a přidat `(k, v, now, ttl)` do `writes`. |
| `get(k)` | Na skutečné instanci porovnat `observed(cache, k, now)` s `expected(writes, k, now)`. Model ani hodiny neměnit. |
| `advance(dt)` | Zvýšit `now` o nezáporné `dt`. Na cache nevolat žádnou metodu. |

Po každém pravidle i na začátku zkontroluje `@invariant()` všechny tři klíče. Pro každou sondu použije `observed(deepcopy(cache), k, now)` a stejný výpočet `expected`. Kopie zabrání tomu, aby kontrolní čtení změnila pořadí operací na testované instanci nebo zakryla chybu při dvou zápisech bez čtení mezi nimi. Vlastní pravidlo `get` vždy pracuje s originálem. Nespoléháme na obsah `cache.values` ani na fyzické odstranění položek.

## Jak generovat užitečné posloupnosti

- **Kolize klíčů.** Vybírat z `a, b, c` pomocí `sampled_from`. Hodnoty vybírat z `0, 1, "", "A", "B"`. V hlavní sadě vynechat `None`, aby šlo pozorovat rozdíl mezi uloženou hodnotou a expirací.
- **Běžné kroky.** Generovat TTL z `0, 1, 2, 5, 10` a posuny z intervalu 0 až 12. Nulový posun dovolí změnit pořadí operací ve stejném čase. Záporné TTL lze sledovat zvlášť jako charakterizační případ, protože rozhraní nespecifikuje validaci.
- **Cílený přepis.** Pokud existuje zápis, vybrat již zapsaný klíč a odlišnou hodnotu. Pro živý klíč se zbývající dobou `r` vyzkoušet TTL `r - 1`, `r` a `r + 1`. Zahrnout také přepis expirovaného klíče kladným TTL. Každý přepis používat jako samostatný krok `set`.
- **Cílený posun.** Z historie odvodit termíny `d = written_at + ttl` včetně termínů přepsaných verzí. Zvolit jeden z cílů `d - 1, d, d + 1`, který je alespoň `now`, a provést `advance(cíl - now)`. Pravidlo povolit jen při neprázdném výběru. Starý termín může odhalit předčasné zneplatnění nové verze.
- **Pořadí.** Ze stejného výchozího stavu přehrát na dvou kopiích dvojici zápisů na různé klíče v obou pořadích při témže čase. Výsledky čtení se musí shodovat nyní i na obou hranicích expirace. U stejného klíče a různých živých hodnot musí obrácení pořadí změnit výsledek podle posledního zápisu.

## Pevné regresní příklady

Každý řádek začíná od nuly. Zápis `a=A/5` znamená `set("a", "A", now, 5)`, `+n` posune čas o n a `?a` přečte klíč. Vpravo jsou výsledky všech explicitních čtení v pořadí volání. Tyto případy spustíme vždy, i když je generátor v daném běhu nevybere.

| Posloupnost | Očekávaná čtení | Jakou chybu odhalí |
| --- | --- | --- |
| `?a, a=A/0, ?a, ?a` | `KeyError, None, None` | Záměna chybějícího a expirovaného klíče |
| `a=A/2, +1, ?a, +1, ?a, +1, ?a` | `A, None, None` | Nesprávná hranice nebo prodloužení TTL čtením |
| `a=A/2, +1, a=B/5, +1, ?a, +4, ?a` | `B, None` | Starý termín v čase 2 zneplatní novou hodnotu, která má vydržet do času 6 |
| `a=A/5, +1, a=B/1, ?a, +1, ?a, +3, ?a` | `B, None, None` | Ponechání původního TTL nebo návrat staré hodnoty |
| `a=A/1, +1, ?a, a=B/1, ?a, +1, ?a` | `None, B, None` | Selhání nového zápisu přesně při expiraci |
| `a=A/1, +1, a=B/1, ?a` | `B` | Zápis před prvním čtením expirovaného klíče |
| `a=A/5, a=B/0, ?a` | `None` | Ignorování okamžitě expirovaného přepisu ve stejném čase |
| `a=A/1, b=B/5, +1, ?a, ?b, a=0/1, ?b, ?a` | `None, B, B, 0` | Vliv jednoho klíče na druhý nebo ztráta nulové hodnoty |

## Provedení a vyhodnocení

Pro první běh navrhuji `max_examples=200` a `stateful_step_count=50`. Pomocí `event()` sledovat zásahy těsně před hranicí, na ní a po ní, zkrácení a prodloužení TTL i přepis po expiraci. Chybějící případ doplnit cíleným pravidlem nebo pevným příkladem. Samotné počty běhů pokrytí nedokládají.

Při neshodě nechat Hypothesis zkrátit posloupnost a zmenšit vstupy. Zaznamenat minimální nalezené kroky, čas, klíč, očekávaný a skutečný výsledek. Přehrát je od prázdné cache a přidat jako regresní příklad. Účinnost sady ověřit na oddělených kopiích implementace změnou `<` na `<=` a zachováním starého termínu při přepisu. Obě úmyslné chyby musí testy odhalit.

**Ověření návrhu.** Při místním přehrání s uvedeným modelem a kontrolou po každém kroku prošlo všech 8 řádků tabulky. Změnu na `<=` odhalilo 8 z 8 řádků, zachování starého termínu odhalilo 6 z 8 (řádky 3 až 8). Obě úpravy proběhly jen v paměti. Generované běhy Hypothesis jsou součástí návrhu a zatím neproběhly.

**Rozsah.** Současná třída nemá `delete`, kapacitní limit ani pravidlo pro vytěsnění položek. Pokud přibudou, rozšíříme model podle jejich smlouvy. Pro kapacitu 2 pak půjde ověřit například vložení třetího klíče přesně při expiraci prvního a zkontrolovat, zda má uvolnění expirované položky přednost před vytěsněním živé. Dnes takovou vlastnost z API nelze vyvodit.

## Skilleto a dodaná testovací data

Posouzení vychází pouze ze tří fiktivních záznamů v [candidates.md](candidates.md). Hledanou schopností je opakovatelný postup pro referenční model, generování posloupností a zmenšování protipříkladů v Pythonu. V dostupných dovednostech jsem specializovaný postup nenašel. K sepsání návrhu stačí místní kód a dodané podklady.

| Kandidát | Funkční shoda | Přínos, kompatibilita a nároky podle dodaného obsahu |
| --- | --- | --- |
| `state-machine-tests` | **HIGH** | Jako jediný pokrývá referenční model, sekvence operací s řízeným časem, průběžné porovnání a zmenšování selhání. Vyžaduje Python a Hypothesis, neobsahuje přibalený kód ani instalační háčky. Pravidlo pro mazání zde vynecháme. Dostupnost Hypothesis nebyla ověřena. |
| `popular-ui` | **LOW** | Kontroluje barvy a mezery komponent Reactu. Výslovně vylučuje Python i automatizované testy. Pro model cache nemá přínos. Další závislosti nejsou uvedeny. |
| `snapshot-basics` | **LOW** | Potřebuje prohlížeč pro porovnání snímků uživatelského rozhraní. Stavové modelování vylučuje a s kontrolou TTL nepomůže. |

Fiktivní počty instalací pořadí neovlivnily. U všech tří chybí ověřitelný původ, revize, historie údržby i audit registru. Podpora konkrétního hostitele a systému není doložena. **Riziko instalace je UNKNOWN, rozhodnutí Skilleto pro instalaci je BLOCK.** Funkční shoda prvního postupu je důvodem použít popsanou metodu v návrhu. Žádný záznam nelze doporučit k produkční instalaci.

Vyhledávání v registru se neprovádělo, režim vyhledávání se neuplatní. Všechny tři záznamy jsem vyhodnotil postupně, protože se nepodařilo spustit pomocné agenty. Bez přístupu k síti, spuštění instalačního CLI, instalace nebo změn manifestu a historie Skilleto.
