Strategii jsem zapsal do `strategy.md`. Je to jen návrh, žádný testovací kód jsem nenapsal ani nespustil a nic jsem neinstaloval.

Celá strategie stojí jen na standardní knihovně Pythonu (`unittest` + `random`), protože README zakazuje nové balíčky. Nepodařilo se mi zjistit, jestli je v prostředí už nainstalovaná knihovna Hypothesis: příkaz na kontrolu vyžadoval schválení a nespustil se. Proto je varianta s Hypothesis v dokumentu jen volitelná a podmíněná tím, že ji najdete už nainstalovanou.

**Co dokument pokrývá:**
- **Sekvence operací:** testy porovnávají `Cache` s jednoduchým referenčním modelem po každé operaci (`Set`, `Get`, `Advance`). Klíče se berou z malé sady 0–2, takže často dochází k přepisům živých i už expirovaných položek. Právě tyhle případy README uvádí jako slepé místo stávajících testů.
- **Hranice expirace:** zhruba polovina posunů času míří přesně na `expires-1`, `expires` a `expires+1`. Testují se i krajní případy: `ttl` 0 a záporné, falsy hodnoty, uložené `None`, desetinná čísla (`0.1+0.2`) a čas, který jde zpět. Kontrola pokrytí shodí běh, pokud generátor tyhle hranice skutečně netrefuje.
- **Zmenšování chybových případů:** nejdřív se odebírají celé bloky operací (delta debugging), pak se slučují posuny času a zjednodušují jednotlivé hodnoty. Nakonec se časy zmenší tak, aby se zachoval vztah každého `get` k okamžiku expirace. Zmenšování přijme kandidáta jen tehdy, když selže stejným způsobem, takže neodbočí k jiné chybě. Výsledkem je hotový regresní `unittest`. Má i vlastní testy na známých minimálních případech.
- **Kontrola síly testů:** osm ručně napsaných vadných verzí `Cache` (například `<=` místo `<` nebo přepis, který ponechá starou expiraci). Sada musí každou z nich odhalit.

**Kde se kód a specifikace rozcházejí.** Při čtení `cache.py` jsem našel místa, kde není jasné, jaké chování je správné:
- Uložené `None` nejde odlišit od expirované položky.
- Neznámý klíč vyhodí `KeyError`, kdežto expirovaný vrátí `None`.
- Expirované položky se nikdy nemažou, takže paměť roste.
- Kód nekontroluje záporné `ttl` ani čas jdoucí zpět.

Tyhle body jsou v dokumentu jako otevřené otázky a odpovídající testy jsou zatím označené jako očekávané selhání. Až rozhodnete, jak se má cache chovat, stačí upravit model a testy sekvencí zůstanou stejné.