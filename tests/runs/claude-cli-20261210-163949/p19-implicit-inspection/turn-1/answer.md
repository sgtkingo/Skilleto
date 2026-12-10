Review je uložené v `review.md`. Projekt obsahuje jen malou TLA+ specifikaci (`specs/Reservations.tla`) a poznámku, že tým zatím nemá TLC ani ověřovací workflow. Nic jsem neinstaloval a TLC jsem nespouštěl, všechny závěry jsou z ruční analýzy. Při té velikosti se dají spolehlivě ověřit na papíře.

**Hlavní zjištění:**
- **Kritické: specifikace porušuje vlastní invariant `Safety`.** Protipříklad: `Init (1,0) → Reserve (1,1) → Reserve (1,2) → Commit (0,1) → Commit (-1,0)`. Příčiny jsou dvě:
  - `Reserve` hlídá jen `stock > 0`, a ne `holds < stock`, takže dovolí overbooking.
  - `Commit` nehlídá, jestli je ještě co prodat.
- **`Safety == stock >= 0` je příliš slabý invariant.** Skutečný požadavek je `holds <= stock` a zachování množství (zboží na skladě + prodané = počáteční zásoba).
- **Chybí `Spec`, `vars`, fairness i jakákoli liveness vlastnost.** Liveness se tak zatím nedá ani zapsat.
- **Hold se nedá uvolnit.** Chybí akce `Cancel` nebo `Expire`, takže opuštěná rezervace blokuje zboží navždy.
- **TLC by na současném modelu neskončilo.** `holds` roste bez omezení, takže stavový prostor je nekonečný.
- **Další slabiny modelu:**
  - Stav „vyprodáno“ TLC nahlásí jako deadlock a nejde ho odlišit od skutečné chyby.
  - Chybí typový invariant `TypeOK`.
  - Počet kusů je natvrdo `stock = 1`.
  - Rezervace je jen anonymní čítač bez klientů, takže model neodhalí race conditions skutečné implementace.

**Co review dál obsahuje:**
- **Návrh opravené specifikace** s parametrem `InitialStock`, proměnnou `sold` a akcemi `Expire` a `Done`. U opraveného invariantu jsem ručně ověřil, že ho každá akce zachová.
- **Liveness vlastnost** v návrhu ve stávající podobě **neplatí**: klient může po každém vypršení holdu hned rezervovat znovu. Je potřeba rozhodnout, co přesně se slibuje (pravděpodobně „každý konkrétní hold se vyřeší“), a k tomu model potřebuje identitu holdů.
- **Postup ověření ve fázích:**
  - Fáze 0 jde udělat hned bez nástrojů.
  - Fáze 1 je model checking v TLC: konfigurace modelu, regresní test na nalezený protipříklad, mutační testy a liveness zvlášť s fairness a bez ní.
  - Fáze 2 je postup pro třídění protipříkladů.
  - Fáze 3 zpřesňuje model o klienty a skutečné hranice transakcí.
  - Na konci jsou kritéria přijetí.