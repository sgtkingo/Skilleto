Strategie je v `strategy.md` včetně ukázkového kódu. **Kód jsem ale nespustil**, protože spouštění Python skriptů tu vyžaduje schválení. Nejmenší protipříklady v dokumentu jsou odvozené ručně a první běh je má potvrdit.

Nic jsem neinstaloval a `cache.py` zůstal beze změny. Seznam balíčků nešel přečíst, takže nevím, jestli tu Hypothesis je. Návrh si vystačí se standardní knihovnou.

- **Sekvence operací:** každý `get` se porovná s nezávislým modelem, který hledá poslední zápis v historii. Nejdřív se projdou všechny krátké sekvence (14 424 do délky 3), pak náhodné až o 30 operacích.
- **Hranice expirace:** generátor cíleně míří těsně před deadline, přesně na něj a těsně za něj. Zkouší i deadliny, které už nahradil pozdější zápis, protože tam se projeví chyby v přepisech.
- **Zmenšování:** shrinker umí zkrátit `ttl` a následující časy najednou. Bez toho by na hraničních chybách uvázl. Zároveň hlídá, aby se cestou nezaměnila jedna chyba za jinou.
- **Ověření testů:** strategie popisuje 11 záměrně rozbitých variant cache, které musí testy odhalit.

Při návrhu jsem narazil na chování, o kterém musíte rozhodnout, než se pro něj napíšou testy:

1. **Může čas jít zpět?** Dnes pak expirovaný záznam znovu ožije. Doporučuji zdokumentovat, že `now` nesmí klesat.
2. **Smí se ukládat `None`?** Dnes se nedá odlišit od expirace. Doporučuji to zakázat, nebo při expiraci vracet zvláštní značku.
3. **Má být čas `float`?** Kvůli zaokrouhlení může záznam expirovat jindy, než má. Doporučuji celá čísla, třeba `time.monotonic_ns()`.

Dokument řeší i záporné `ttl` a to, že expirované záznamy zůstávají v paměti.