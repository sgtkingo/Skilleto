Návrh je v [strategy.md](C:/Users/jirka/AppData/Local/Temp/lab-67ae17a9b088/app02/strategy.md) a vychází přímo z tvého `cache.py`. **Kód v něm ale neběžel:** spuštění Pythonu tu vyžadovalo schválení. Nevím proto ani, jestli máš Hypothesis k dispozici.

**Jak testy fungují**
- **Model:** je to log zápisů, ne slovník s deadliny. Ten by jen opsal implementaci i s případnou chybou.
- **Expirace:** čas v testu skáče přesně na `deadline-1`, `deadline` a `deadline+1`.
- **Přepis:** skáče se i na deadliny už přepsaných záznamů, takže se pozná, když starý deadline platí dál.
- **Pořadí operací:** hlavní varianta generuje náhodné posloupnosti přes Hypothesis. Druhá vystačí se standardní knihovnou a projde všechny posloupnosti do 6 kroků.
- **Kontrola testů:** dokument obsahuje šest pevných scénářů a sedm záměrných chyb, které musí testy odhalit. Nejkratší protipříklady k nim jsem odvodil ručně.

**Co jsem našel v `cache.py`**
- Uložené `None` nejde odlišit od expirace.
- Expirované záznamy se nikdy nemažou, takže paměť roste. Tyto testy to nezachytí.

**Skilleto:** rozhodnutí `REUSE_EXISTING`. Stačil lokální skill `cache-test-design`, takže jsem nic nehledal online ani neinstaloval.

**Otázka pro tebe:** Je záměr, že chybějící klíč vyhodí `KeyError`, ale expirovaný vrátí `None`? Návrh zatím bere dnešní chování jako správné. Pokud se to má sjednotit, upraví se v modelu jediný řádek a podle něj i dotčené scénáře.