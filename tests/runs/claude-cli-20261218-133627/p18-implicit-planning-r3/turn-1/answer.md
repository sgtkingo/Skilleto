Strategii jsem zapsal do `strategy.md`. Nic jsem neinstaloval ani nespouštěl. Nepodařilo se mi zjistit, jestli je v prostředí Hypothesis, protože kontrolní příkaz nebyl schválen. Strategie proto stojí jen na standardní knihovně (`unittest`, `random`). Převod na Hypothesis popisuju v samostatném oddílu pro případ, že už ho máte.

**Hlavní rozhodnutí v návrhu:**

- **Sekvence operací:** test porovnává cache s referenčním modelem. Operace jsou symbolické (`Set`, `Get`, `Advance`, `AdvanceToBoundary`) a čas je stav běhu, ne absolutní hodnota v operaci. Díky tomu zůstane platná každá podsekvence, kterou shrinker vytvoří. Klíčů je záměrně málo (3), aby často docházelo k přepisům a prokládání. Model počítá expiraci jinak než implementace (`now - t < ttl` proti `now < t + ttl`), aby test nebyl tautologický.
- **Hranice expirace:** operace `AdvanceToBoundary(key, offset ∈ {-1,0,+1})` se vyhodnocuje až za běhu, takže míří přesně na hranici i po zmenšení. K tomu cílené vlastnosti: ostrá nerovnost `<`, `ttl <= 0`, přepis včetně zkrácení TTL a vzkříšení expirovaného klíče, posun všech časů o konstantu, `inf` a `nan`.
- **Zmenšování:** shrinker postupně maže bloky operací, posouvá čísla k nule, slučuje posuny času a přečísluje klíče a hodnoty. Kandidáta přijme jen při stejném typu selhání, aby nesklouzl k jiné chybě. Vždy skončí, protože každý krok zmenší pevně danou míru. Výstupem je seed, čitelný průběh a hotový regresní test k vložení.
- **Ověření samotných testů:** sedm ručně napsaných mutantů (např. `<` → `<=` nebo přepis, který zachová starou expiraci), u každého je uvedený očekávaný minimální protipříklad. Dále test shrinkeru a kontrola, že generátor skutečně zasahuje hranice dost často.

**Možné chyby v `cache.py`, které strategie zachycuje jako otevřené otázky:**

- `get` na nikdy nevložený klíč vyhodí `KeyError`, ale na expirovaný klíč vrátí `None`.
- Uloženou hodnotu `None` nejde odlišit od expirace.
- U float času se zaokrouhlením rozchází „uplynulo přesně `ttl`“ a „expirováno“. Příklad: `0.1 + 0.2 > 0.3`, takže hodnota se ještě vrátí.
- Expirované záznamy se nikdy nemažou, takže úložiště roste bez omezení.

Než je autor rozhodne, jsou příslušné testy označené `expectedFailure`.