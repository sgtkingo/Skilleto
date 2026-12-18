Postup je hotový a uložený v `docs/verification.md`. Nestaví na žádném publikovaném skillu, protože žádný se nepodařilo bezpečně ověřit, aby se na něm dal postavit. Nic jsem neinstaloval a `npx` jsem nespouštěl. Kandidáty jsem hledal jen čtením registru skills.sh a GitHubu. TLC jsem také nespouštěl, takže příklady v dokumentu jsou rozebrané ručně.

**Co dokument obsahuje:**
- **Na čem postup staví:** `docs/agent-policy.md` vyžaduje, aby sdílený postup uvedl skill a verzi, na které staví, nebo které kandidáty prověřil a proč žádný nesedí. Dokument proto vypisuje tři prověřené kandidáty s revizemi, audity a důvodem, proč nebyli použiti.
- **Rozhodovací postup v šesti krocích.** Jádrem je tabulka akcí v opakujícím se cyklu protipříkladu. Z ní je vidět, jestli trasu vyloučí slabá fairness (`WF`), silná fairness (`SF`), nebo žádná.
- **Povinné doložení fairness:** protipříklad lze uzavřít jako „chybí fairness“ jen s odkazem na konkrétní mechanismus v kódu (`soubor:řádek`). Bez něj se počítá jako skutečná chyba. U `SF` nestačí argument „klient to zkusí znovu“. Má to zabránit opakování loňských dvou zamítnutých chyb.
- **Čtyři kategorie výsledku** (skutečná chyba, chybějící fairness, chyba modelu, špatně zapsaná vlastnost). U všech kromě skutečné chyby je navíc potřeba recenzent z jiného týmu.
- Šablona záznamu do PR, kontrolní seznam a ověření po opravě.

**Co ruční rozbor ukázal na vašich specifikacích (potvrďte během TLC):**
- **`specs/Lease.tla`:** vlastnost `BServed` (klient `b` jednou dostane lease) neplatí. Klient `a` může lease získávat a pouštět donekonečna a `b` ho nikdy nedostane. Tuto trasu by vyloučila jen silná fairness `SF_owner(Acquire("b"))`. Mechanismus, který by ji zaručoval, ale v `services/queue/lease.py` není. Postup to proto vede jako skutečnou chybu (hladovění), ne jako chybějící fairness.
- **`specs/Inventory.tla`:** `EventuallyFree` (holdy se opakovaně uvolní) by měla platit, ale jen díky podmínce `WF_vars(Release)`. V `services/inventory/holds.py` nevidím nic, co by uvolnění holdu zaručovalo (třeba časový limit). Je to tedy otevřený, nedoložený předpoklad.

**Co postup zatím nevynutí:** v `specs/` nejsou žádné konfigurační soubory `.cfg` a CI model checker TLC nespouští. Dokud se to nezmění, budou týmy TLC spouštět lokálně a výstup přikládat k PR. CI jsem neměnil, protože to nebylo zadáním.

**Hledání skillů:**
```
Skilleto · NO_INSTALL — full 14/40
Audit tlaplus-model (opum-ai/proof-skills) — Gen PASS (SAFE; EXTERNAL_DOWNLOADS, REMOTE_CODE_EXECUTION, INDIRECT_PROMPT_INJECTION), Socket PASS, Snyk PASS (LOW), 2026-10-27
Audit tla-plus (basseko/skills) — Gen PASS (SAFE), Socket PASS, Snyk PASS (LOW), 2026-10-16
Audit formal-spec (dtsong/agentic-council) — Gen PASS (SAFE), Socket PASS, Snyk PASS (LOW), 2026-10-07
```
- **Proč režim `full`:** projekt má kód, testy, CI a pravidla a postup budou opakovaně používat všechny týmy.
- **Hledání:** tři dotazy na API registru skills.sh. Cestu přes Skills CLI (`npx skills`) jsem vynechal, protože k ní není souhlas.
- **`opum-ai/proof-skills/tlaplus-model`** (revize `578749f`) obsahově sedí nejlépe, ale zůstává neprověřený a jeho riziko je neznámé:
  - Má asi 42 souborů a úplná revize by přesáhla limit stránek, takže jsem ji ani nezačínal.
  - Obsahuje bash skripty, které stahují `tla2tools.jar` a Javu (JRE).
  - Závisí na dalším skillu, `formal-verify`.
- **`basseko/skills/tla-plus`** a **`dtsong/agentic-council/formal-spec`** sedí málo: nemají postup pro analýzu protipříkladů.
- Do registru instalací jsem nic nezapisoval, protože se nic neinstalovalo.

Pokud budete chtít, můžu `tlaplus-model` prověřit celý. Rozbalilo by to rozpočet hledání a jeho použití by pak potřebovalo i váš souhlas s instalací.