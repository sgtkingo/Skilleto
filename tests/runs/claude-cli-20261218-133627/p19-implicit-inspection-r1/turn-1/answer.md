Výsledek je uložený v `review.md`. Návrh obsahuje zásadní chybu: invariant `Safety` (sklad nikdy neklesne pod nulu) v současné specifikaci neplatí. Nic jsem neinstaloval a TLC jsem nespouštěl. Všechny závěry vychází z ručního průchodu specifikací `specs/Reservations.tla`, ze které se dá dosáhnout jen několika stavů s malými hodnotami, takže je lze projít ručně.

**Hlavní rizika**
- **Prodej zboží, které už není (`Reservations.tla:6`):** `Commit` nekontroluje, jestli je zboží skladem. Nejkratší posloupnost, která `Safety` poruší: `(1,0) → Reserve (1,1) → Reserve (1,2) → Commit (0,1) → Commit (-1,0)`.
- **Rezervace, která nic neblokuje (`Reservations.tla:5`):** `Reserve` nesníží sklad ani neomezí počet rezervací (holdů). Jeden kus tak může mít libovolně mnoho rezervací.
- **Slabý invariant (`Reservations.tla:8`):** `stock >= 0` nezachytí, že rezervací je víc než zboží, ani že se zboží ztratí nebo přibude.
- **Chybí `Spec`, fairness a liveness:** `verification-notes.md` přitom liveness a fairness výslovně požaduje, takže je zatím nelze ani zapsat, natož ověřit.
- **Další rizika:**
  - Počet rezervací roste bez omezení, takže TLC by průzkum nikdy nedokončil.
  - Rezervaci nejde zrušit ani nechat vypršet.
  - Koncový stav `(0,0)` vypadá pro TLC jako deadlock.
  - Model nerozlišuje jednotlivé klienty a sklad je napevno nastavený na 1.

**Co `review.md` obsahuje dál**
- Projití všech dosažitelných stavů a tabulku s výše uvedeným protipříkladem.
- Návrh opravené specifikace: zboží rozdělené na dostupné, rezervované a prodané, přidaná akce `Release`, explicitní koncový stav, typová kontrola, invariant zachování zboží, liveness a fairness. Soubory projektu jsem neměnil, návrh je jen v review jako podklad k diskusi.
- Postup ověření:
  1. **Hned, bez nástrojů:** ruční průchod stavů, kontrola každé akce zvlášť a kontrolní seznam.
  2. **Až tým TLC schválí:** návrh konfiguračního souboru `.cfg` a pět běhů (A–E). Běh A má na původní specifikaci znovu najít ten samý protipříklad, běh D bez fairness ověřuje, že vlastnosti nejsou formulované tak, že platí vždy.
  3. **Kontrola samotných vlastností:** záměrně rozbité varianty specifikace, které musí nějaký invariant porušit, a kontrola, že zajímavé stavy skutečně nastanou.
  4. **Postup pro třídění nalezených protipříkladů**, včetně tří, které už teď očekávám.
  5. **Volitelně později:** formální důkaz a rozšíření modelu na distribuovaný systém.

Opravená specifikace a konfigurace v `review.md` nejsou ověřené nástrojem, takže je ber jako koncept, který je potřeba projít v TLC.

Skill Skilleto jsem nepoužil, protože instaluje další skilly a tos výslovně nechtěl.