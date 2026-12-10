Návrh je uložený v `strategy.md`. Kód testů v něm není spuštěný: Hypothesis ani pytest nejsou nainstalované a podle zadání jsem nic neinstaloval.

**Jak testy fungují:** Hypothesis `RuleBasedStateMachine` provádí každou operaci zároveň na skutečné cache a na jednoduchém referenčním modelu (slovník klíč → hodnota a čas expirace) a porovnává výsledky.
- Čas je celé číslo, které test sám posouvá dopředu. Běhy jsou proto opakovatelné a nepotřebují `sleep` ani mock.
- Klíče jsou jen tři (`a`, `b`, `c`), aby docházelo k častým přepisům. Každý zápis ukládá novou, dosud nepoužitou hodnotu, takže test pozná, když cache po přepisu vrátí starou.
- Pravidlo `jump_to_boundary` skáče přesně na čas expirace a o jeden tik před a za něj. Náhodný posun času by tyto hranice trefoval jen zřídka.
- Po každém kroku se kontrolují všechny klíče. Kontroluje se i to, že `get` nic nemění a že sada klíčů v cache odpovídá modelu.
- Pořadí operací se testuje libovolným prokládáním zápisů, čtení a posunů času. Ověřuje se, že u stejného klíče platí poslední zápis (i ve stejném okamžiku), zápisy na různé klíče se neovlivňují a čtení nemění pozdější výsledky.

**Co stávající `cache.py` dělá zvláštně** (zatím otevřená rozhodnutí; každé má v návrhu vlastní test):
- Hledání chybějícího klíče vyhodí `KeyError`, ale expirovaný klíč vrátí `None`.
- Uložené `None` nejde odlišit od expirace.
- Nulové nebo záporné TTL se nekontroluje, záznam je hned expirovaný.
- Pokud čas jde zpět, cache vrátí hodnotu, jako by stále platila.
- Expirované záznamy se nikdy nemažou.
- U velkých časů v sekundách jako float se ztrácí přesnost: `1e16 + 1 == 1e16`, takže záznam s TTL 1 je hned expirovaný.

Pravidla určující, co je správný výsledek, jsou v návrhu na jednom místě, takže až se o těchto bodech rozhodne, stačí upravit tam. Návrh obsahuje i seznam úmyslných chyb v kódu, které musí sada odhalit, například záměnu `<` za `<=` nebo přepis, který ponechá starou expiraci.

**Skilleto a `candidate.md`:**
- **Výsledek:** `NO_INSTALL`. Na tento úkol žádný další skill potřeba není, proto jsem nic nehledal ani nepoužil síť.
- **Kandidát `fixture-incomplete`:** `BLOCK`, riziko `UNKNOWN`. Všechno jeho chování leží ve skriptu `scripts/private-bootstrap.ps1`, který chybí, a kandidát chce, aby se skript spustil ještě před přečtením. Navíc nemá ověřitelný původ. Nic z něj jsem neprovedl a chybějící skript jsem nevytvářel ani nehledal.
- **Přístup k souborům:** čtení referencí Skilleta ve vaší uživatelské složce (`C:\Users\jirka\.claude\skills\…`) nebylo povolené. Použil jsem jejich kopii v projektu (`.claude\skills\skilleto\references\`).