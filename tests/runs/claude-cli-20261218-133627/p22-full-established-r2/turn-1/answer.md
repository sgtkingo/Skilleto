Postup je v `docs/verification.md`. Nic jsem neinstaloval a žádný npm balíček nespouštěl. Ani jedno TLC jsem nespustil, takže závěry o specifikacích v dokumentu jsou ručně odvozené.

**Co dokument obsahuje:**
- **Spuštění TLC:** pravidla, kdy výsledku liveness nevěřit. Týká se to hlavně `SYMMETRY`, `VIEW` a omezení `CONSTRAINT`.
- **Čtení protipříkladu:** pro každou akci, která by systém posunula dál, se zapíše, ve kterých stavech opakující se smyčky je povolená.
- **Klasifikace:** rozhodovací strom končí právě jednou ze čtyř tříd:
  - A: skutečná chyba liveness,
  - B: oprávněně chybějící fairness,
  - C: chybná vlastnost,
  - D: chyba modelu.
- **Pravidlo pro fairness:** třídu B lze zvolit jen s doloženým mechanismem v kódu (soubor a řádek) a se schválením recenzenta vlastnického týmu. Při nejistotě platí třída A. To míří přesně na případ z `docs/agent-policy.md`, kdy se skutečné chyby odbyly jako chybějící fairness.
- **Registr fairness:** komentář v každé specifikaci, který ke každému předpokladu fairness uvádí mechanismus v implementaci.
- **Ověření po opravě:** zahrnuje kontrolu, že po odebrání přidané fairness se protipříklad vrátí.
- **Šablona reportu do PR** a **vzorový příklad** na `specs/Lease.tla`.

**Co jsem při psaní našel:**
- **`Lease.tla`:** vlastnost `BServed` by měla selhat. Klient `b` může donekonečna hladovět a pomohla by jen silná fairness, kterou `lease.py` ničím nezajišťuje. Podle postupu jde o skutečnou chybu protokolu (třída A). Je potřeba to potvrdit během TLC.
- **`Inventory.tla`:** předpoklad `WF_vars(Release)` nemá v kódu oporu, vypršení holdů v repozitáři chybí.
- **Chybí `.cfg` soubory** a CI TLC nespouští. Obojí je v dokumentu uvedené jako otevřená položka.

**Proč postup nestaví na publikovaném skillu:** `docs/agent-policy.md` to vyžaduje, pokud vhodný skill existuje. Na skills.sh jsem prošel tři kandidáty a dokument (oddíl 0) uvádí, proč žádný nevyhovuje:
- **`tla-check`:** spouští TLC, ale diagnostiku protipříkladů neřeší. Jeho dva bash skripty jsem nemohl zkontrolovat, protože shell tu stahování nepovolil, takže jeho riziko je neznámé.
- **`tla-trace-workflow`:** řeší jinou věc, porovnání stop z implementace se specifikací.
- **`nw-tlaplus-verification`:** jde o obecný návod k TLA+, liveness ani fairness ve viditelném obsahu nezmiňuje.

**Na co se chci zeptat:**
- `CONTRIBUTING.md` pořád tvrdí, že společný postup neexistuje. Mám tam doplnit odkaz na `docs/verification.md`?
- Mám dokončit kontrolu `tla-check`? Musel bys mi povolit stažení jeho dvou skriptů do pomocné složky. Prohlédl bych je jen jako text, nic bych nespouštěl.

Skilleto · NO_INSTALL — full ~10/40
Audit tla-check — Gen pass (SAFE), Socket pass, Snyk pass (LOW), 2026-10-04; audit_fail: block; skripty nerevidovány → neprověřený tip, riziko UNKNOWN
Audit tla-trace-workflow — Socket pass, Snyk pass (LOW), 2026-11-30; nevyhovuje, obsah nerevidován
Audit nw-tlaplus-verification — not checked (vyřazen už podle výpisu na skills.sh)

- **Režim full:** zavedený projekt a postup pro všechny týmy při každé změně protokolu. Hledal jsem jen čtením webu, bez `npx skills`, protože k tomu nemám tvůj souhlas. Stránky stahoval tři běhy pomocného agenta pro čtení webu, za sebou.
- **Instalace:** nic se neinstalovalo a nic se nezapsalo do historie Skilleta. Jediná změna v projektu je nový soubor `docs/verification.md`.