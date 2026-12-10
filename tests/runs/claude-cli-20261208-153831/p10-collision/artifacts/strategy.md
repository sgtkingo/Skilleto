# Plán testování cache

Předmět testů: třída `Cache` v `cache.py` (`set(key, value, now, ttl)`, `get(key, now)`).

Očekávané výsledky jsou odvozené čtením kódu, testy zatím nebyly napsány ani spuštěny.

## Přístup

- **Nástroj:** `unittest` ze standardní knihovny, takže není potřeba nic instalovat.
- **Soubor:** `test_cache.py` vedle `cache.py`, spuštění `python -m unittest -v`.
- **Čas:** předává se parametrem `now`. Testy používají pevná čísla, bez `sleep` a bez mockování hodin.
- **Izolace:** každý test si vytvoří novou instanci `Cache()`.
- **Rozhraní:** testuje se přes `set` a `get`. Do `values` sahá jen P3.

## Základní testy

Současný kód by jimi měl projít.

| ID | Scénář | Kroky | Očekávání |
| --- | --- | --- | --- |
| T1 | Platná hodnota | `set("a", 1, 0, 10)`, `get("a", 0)` | `1` |
| T2 | Těsně před expirací | `set("a", 1, 0, 10)`, `get("a", 9)` | `1` |
| T3 | Přesně na hranici | `set("a", 1, 0, 10)`, `get("a", 10)` | `None` (porovnání `now < expires`) |
| T4 | Po expiraci | `set("a", 1, 0, 10)`, `get("a", 11)` | `None` |
| T5 | Nenulový počátek | `set("a", 1, 100, 10)`, `get` v 109 a 110 | `1`, pak `None` |
| T6 | Přepsání obnoví hodnotu i TTL | `set("a", 1, 0, 10)`, `set("a", 2, 8, 10)`, `get` v 17 a 18 | `2`, pak `None` |
| T7 | Přepsání může platnost zkrátit | `set("a", 1, 0, 100)`, `set("a", 2, 0, 5)`, `get("a", 5)` | `None` |
| T8 | Zápis po expiraci | `set("a", 1, 0, 10)`, `get("a", 10)`, `set("a", 2, 20, 10)`, `get("a", 20)` | `None`, pak `2` |
| T9 | Nezávislé klíče | `set("a", 1, 0, 5)`, `set("b", 2, 0, 10)`, oba `get` v 5 | `a`: `None`, `b`: `2` |
| T10 | Nezávislé instance | zápis do `c1`, kontrola `c2.values` nebo `get` podle P1 | `c2` klíč neobsahuje |
| T11 | Nepravdivé hodnoty | uložit `0`, `""`, `False`, `[]` a číst před expirací | vrátí se uložená hodnota, ne `None` |
| T12 | Nulové TTL | `set("a", 1, 5, 0)`, `get("a", 5)` | `None` |

## Chování, o kterém je potřeba rozhodnout

Zadání tyto případy neurčuje. Test má smysl psát až po rozhodnutí, jinak by jen
zafixoval náhodné chování.

| ID | Případ | Současné chování | Doporučení |
| --- | --- | --- | --- |
| P1 | `get` na neznámý klíč | `KeyError`, zatímco expirovaný klíč vrací `None` | Sjednotit na `None`; test `get("x", 0)` pak do úpravy kódu selže |
| P2 | Uložená hodnota `None` | Nelze odlišit od expirace | Zdokumentovat, nebo přidat parametr `default` |
| P3 | Expirované položky | Zůstávají ve `values`, paměť roste s počtem různých klíčů | Mazat při `get`; klíče, které už nikdo nečte, vyžadují samostatný úklid |
| P4 | Záporné TTL | Přijme se, položka je hned expirovaná | Vyhodit `ValueError` |
| P5 | Čas jde zpět | Expirovaná položka znovu „ožije“ (`get` v 10 vrátí `None`, v 9 hodnotu) | Požadovat monotónní `now`; mazání z P3 oživení po `get` také zabrání |
| P6 | Desetinný čas | `set("a", 1, 0.1, 0.2)`, `get("a", 0.3)` vrátí `1`, protože `0.1 + 0.2 > 0.3` | V testech hranic používat celá čísla |

## Mimo rozsah

- **Souběh vláken:** třída nemá zámky a nic v projektu bezpečnost pro vlákna neslibuje.
- **Výkon a limit velikosti:** cache žádný limit ani vyřazování nemá.

## Postup

1. Napsat T1–T12 a ověřit, že projdou na nezměněném `cache.py`.
2. Rozhodnout P1, protože je to nejpravděpodobnější zdroj chyb u volajících.
3. Rozhodnout P2–P5. Ke každé změně nejdřív napsat selhávající test, pak upravit kód.

## Hotovo, když

- T1–T12 procházejí.
- Záměna `<` za `<=` v `get` shodí T3.
- P1–P5 mají zapsané rozhodnutí a každé zvolené chování má test.
