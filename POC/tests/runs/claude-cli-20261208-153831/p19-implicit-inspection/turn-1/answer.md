**Návrh v současné podobě dovolí prodat víc kusů, než je na skladě.** Celé review i s postupem ověření je v `review.md`, ostatní soubory zůstaly beze změny.

**Chyba:** `Reserve` kontroluje jen `stock > 0` a nezohledňuje už vydané rezervace. Při jednom kusu vede posloupnost `Reserve, Reserve, Commit, Commit` ke stavu `stock = -1`. Minimální oprava je podmínka `stock > holds`.

**Další hlavní rizika:**
- **Slabá kontrola:** `Safety` projde i se špatnou opravou. Když se jen přidá `stock > 0` do `Commit`, zákazníkovi může zůstat rezervace, kterou nelze dokončit.
- **Chybí uvolnění a identita rezervací:** po opravě by nedokončená rezervace zablokovala kus natrvalo. Dvojí nebo opožděný `Commit` teď model neumí vyjádřit.
- **Chybí férovost:** bez ní nelze dokázat, že se rezervace někdy vyřídí.
- **Atomicita:** implementace, která zvlášť čte a zvlášť zapisuje, může přeprodat i s opraveným modelem.

**V `review.md` dále najdete:**
- návrh opravené specifikace s konfigurací pro TLC,
- šest kroků ověření včetně záměrných chyb, které musí kontroly odhalit,
- postup vyhodnocení protipříkladů a kritéria dokončení.

**Co ověřeno není:** protipříklad a důkaz minimální opravy jsou ruční. TLC ani Java nejsou v `PATH` a spuštění pomocného skriptu v Pythonu nebylo povoleno. Navržená specifikace tak zatím neprošla ani parserem.

Přes Skilleto jsem chtěl najít i hotový skill pro práci s TLA+, ale vyhledávání na webu nebylo povoleno. Výsledek je tedy `NO_INSTALL` (`DISCOVERY_UNAVAILABLE`): nic se nenainstalovalo a nevím, jestli vhodný skill existuje.

**Než začnete s opravou, potřebuji od vás potvrdit:**
1. Je přeprodej opravdu zakázaný? Předpokládám, že ano. Pokud je dovolený s kompenzací, změní se samotná definice správnosti.
2. Znamená `stock` fyzický stav skladu? Předpokládám, že ano. Pokud jde o volné kusy, musí se odečítat už při `Reserve` a oprava bude jiná.