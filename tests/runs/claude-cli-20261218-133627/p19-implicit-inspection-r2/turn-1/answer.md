Review je hotové a uložené v `review.md`. Nic jsem neinstaloval ani nespouštěl. TLC na projektu není nastavené, takže všechny závěry vycházejí z ručního průchodu stavy modelu. Model je tak malý, že se dá projít celý.

**Hlavní zjištění:** specifikace porušuje svůj vlastní invariant `Safety` (`specs/Reservations.tla:8`). Nejkratší protipříklad má 4 kroky:

| krok | akce | stock | holds |
|---|---|---|---|
| 0 | Init | 1 | 0 |
| 1 | Reserve | 1 | 1 |
| 2 | Reserve | 1 | 2 |
| 3 | Commit | 0 | 1 |
| 4 | Commit | **-1** | 0 |

**Klíčová rizika:**
- **Overbooking:** `Reserve` nesnižuje sklad, takže na jeden kus může být libovolně mnoho rezervací.
- **Záporný sklad:** `Commit` nekontroluje, jestli je kus skladem.
- **Slabý invariant:** podmínka `stock >= 0` nezachytí overbooking. Chybí kontroly typů, přeprodání a zachování počtu kusů.
- **Liveness nejde ověřit:** chybí celková definice chování (`Spec`) a fairness. Rezervaci navíc nejde zrušit a nikdy nevyprší, takže blokuje kus navždy.
- **Nekonečný stavový prostor:** počet rezervací roste bez omezení, takže TLC bez umělého limitu neskončí.
- **Deadlock zakryje chybu:** stav „vyprodáno“ (0, 0) nemá další krok. TLC ho ohlásí jako deadlock už po 2 krocích, tedy dřív než porušení `Safety` ve 4. kroku. Skutečný bug tak snadno unikne.
- **Příliš hrubý model:** rezervace jsou jen čítač, bez klientů. Nejde tak ověřit opakovaný `Commit`, souběh `Commit` a vypršení ani neatomickou rezervaci v kódu.

**Co `review.md` dál obsahuje:**
- náčrt opravené specifikace s klienty, vypršením rezervace, fairness a výslovným koncovým stavem (zatím neověřený nástrojem),
- postup ověření v šesti krocích: negativní test původní verze, bezpečnost a liveness na malých modelech, kontrolní běh bez fairness, kontroly, že model dosáhne zajímavých stavů, postup třídění protipříkladů a volitelně Apalache nebo TLAPS,
- doporučení, jak stejné invarianty testovat přímo v implementaci.

V projektu je k dispozici skill `skilleto`, ale nepoužil jsem ho, protože slouží k instalaci dalších skillů.