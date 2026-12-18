Strategii jsem zapsal do `strategy.md`. Nic jsem neinstaloval ani nespouštěl. Zkusil jsem jen zjistit, jestli je v prostředí pytest nebo Hypothesis, ale příkaz vyžadoval schválení, takže jsem to nezkoušel znovu. Proto strategie počítá jen se standardní knihovnou (`unittest` + `random`). Převod na Hypothesis, pokud ho máte nainstalovaný, je popsaný jako volitelná sekce.

**Co strategie obsahuje:**

- **Sekvence operací:** testovaný kód se porovnává s referenčním modelem, který si pamatuje všechny zápisy a odpověď počítá z nich. Je napsaný jinak než `cache.py`, takže by neopakoval jeho chyby. Klíčů je jen pár, aby se často přepisovaly, a každá hodnota je jiná, takže se pozná, když se vrátí stará. Pokryté je i přepsání klíče, které expiraci prodlouží nebo zkrátí.
- **Hranice expirace:** čas se generuje tak, že ve 40 % případů skočí přesně na `expires - 1`, `expires` nebo `expires + 1` některé živé položky. Čistě náhodný čas by přesnou hranici trefil jen zřídka. Hranice se navíc kontroluje přímo, nejen přes model, aby se našla i chyba `<` vs `<=`, kterou by model a kód mohly mít stejně. Zvlášť se testuje nulové a záporné TTL a samostatná sada s floaty.
- **Zmenšování chybových případů:** vlastní shrinker zkouší mazat celé bloky operací, potom zjednodušuje jednotlivé hodnoty a nakonec výsledek převede do jednotného tvaru. Čas se ukládá jako přírůstek od předchozí operace, takže hodiny nikdy nejdou zpět ani po zmenšení. Při mazání operace se zkouší i varianta, která zachová absolutní časy, jinak by se ztrácely hraniční případy. Zmenšené případy se ukládají jako regresní testy.
- **Kontrola samotných testů:** testy se spustí proti 8 úmyslně pokaženým verzím `Cache`. Každou musí odhalit a zmenšit na nejvýš 4 operace, jinak jsou generátory slabé.

**Co strategie najde už v současném kódu.** Tohle jsou nejasnosti ve specifikaci a v sekci 7 je nechávám k rozhodnutí vám:

- `get` neexistujícího klíče vyhodí `KeyError` místo `None`.
- Uloženou hodnotu `None` nejde odlišit od expirované položky.
- Expirované položky se nikdy nemažou, takže paměť roste bez omezení.
- Když čas jde zpět, expirovaná položka znovu vrací hodnotu.
- U velkých časů ve floatech se kladné TTL ztratí: `1e16 + 1 == 1e16`, takže položka expiruje okamžitě.