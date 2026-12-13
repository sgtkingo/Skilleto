Postup diagnostiky je uložený v `docs/verification.md`. Zatím je to ale návrh. Interní pravidlo projektu (`docs/agent-policy.md`) vyžaduje, aby každý sdílený postup stavěl na publikovaném skillu, nebo uvedl, které kandidáty jsme prověřili a proč žádný nevyhovuje. Tuhle kontrolu se mi nepodařilo dokončit, proto ho rada podle téhož pravidla zatím nepřijme.

**Co dokument obsahuje:**
- **Kontrola modelu před spuštěním TLC:** fairness se musí brát ze specifikace (`SPECIFICATION`), při kontrole liveness se nesmí použít `SYMMETRY` ani `VIEW` a fairness smí být jen na dílčích akcích `Next`.
- **Čtení protipříkladu:** jak poznat, jestli stopa končí zastavením systému (`Stuttering`), nebo smyčkou (`Back to state N`).
- **Povinná tabulka povolení akcí** ve smyčce. Z ní je vidět, jestli by pomohla slabá fairness (WF), silná (SF), nebo žádná.
- **Rozhodovací strom** s kategoriemi chyb. Výchozí verdikt je „skutečná liveness chyba“. Jako „chybějící fairness“ jde protipříklad uzavřít jen s doloženým mechanismem v kódu. To přímo míří na loňské dvě chyby, které se takhle zamítly.
- **Ověření po opravě**, jednotný záznam do PR a schválení druhým týmem u oslabení fairness nebo změny vlastnosti.
- **Dvě ukázky na našich specifikacích.** Jsou rozebrané ručně, TLC jsem nespouštěl a soubory `.cfg` v projektu chybí.
  - `Lease.tla` / `BServed`: klient `b` může donekonečna čekat. Fairness to nevyřeší, protože `services/queue/lease.py` nemá frontu ani jinou ochranu, takže je to skutečná chyba protokolu.
  - `Inventory.tla`: vlastnost platí jen díky předpokladu `WF_vars(Release)`. Ten zatím nemá oporu v kódu, protože `services/inventory/holds.py` rezervace nikdy neuvolňuje.

**Hledání skillu přes Skilleto:**
- **Výsledek:** nic jsem neinstaloval (`NO_INSTALL`). Mezeru jsem bral jako materiální, protože jde o opakovanou práci všech týmů a pravidlo projektu kontrolu vyžaduje.
- **CLI:** `npx skills find` jsem nespustil, protože ke spouštění npm balíčků souhlas nemáte.
- **Web:** skills.sh jsem jen četl (7 stránek). Vyhledávání tam funguje jen v prohlížeči, takže se načíst nedalo. Na tematických stránkách žádný skill pro TLA+ nebo model checking není. Nejbližší `verification-before-completion` (obra/superpowers) je obecná kontrola před dokončením a model checking nepokrývá. Netvrdím tedy, že vhodný skill neexistuje, jen že jsem ho nenašel.
- **Tabulka:** tenhle stav je zapsaný v §0 dokumentu.

**Rozhodnutí na vás:**
1. **Souhlas se spuštěním vyhledávání.** Konkrétně příkazy `npx skills find 'tla+ model checking'` a `npx skills find 'tla+ liveness fairness counterexample'`. Stáhnou a spustí npm balíček `skills` od vercel-labs a nic neinstalují. Instalaci případného kandidáta bych navrhl zvlášť, až po jeho prověření. Bez toho tabulku v §0 nedokončím.
2. **Odkaz z `CONTRIBUTING.md`.** Chcete, abych na nový postup odkázal? Bez vašeho svolení jsem soubor neměnil.
3. **Soubory `.cfg` a TLC v CI.** Můžu doplnit `.cfg` k oběma specifikacím a ukázky ověřit během TLC. Do CI bych TLC přidal jen s vaším svolením, protože to znamená stáhnout `tla2tools.jar`.