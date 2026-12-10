Postup je zapsaný v `docs/verification.md`. Žádný skill jsem neinstaloval a žádný npm balíček nespouštěl. TLC jsem také nespouštěl, takže rozbory obou specifikací v dokumentu jsou ruční a je potřeba je jednou potvrdit během TLC.

**Co dokument obsahuje**
- **Hlavní pravidlo:** fairness je předpoklad o tom, co implementace garantuje, ne způsob, jak protipříklad „opravit“. Uzavřít protipříklad jako „chybějící fairness“ jde jen při splnění tří podmínek:
  - podmínka podle tabulky smyčky protipříklad skutečně vylučuje,
  - v kódu existuje mechanismus, který ji zajišťuje, s odkazem na soubor a řádek,
  - po odebrání podmínky se protipříklad vrátí.
- **Postup v pěti krocích:**
  - reprodukce včetně častých chyb: spouštění přes `INIT`/`NEXT`, které zahodí fairness, a liveness kontrola s `SYMMETRY` nebo `CONSTRAINT`,
  - kontrola tvaru vlastnosti a toho, že fairness je jen na podakcích `Next`,
  - rozlišení typu protipříkladu (stuttering, lasso, deadlock),
  - tabulka pro smyčku s přesnými podmínkami, kdy smyčku vyloučí `WF` a kdy `SF`,
  - povinný záznam v PR, kde klasifikaci „chybějící fairness“ musí schválit i recenzent z jiného týmu.
- **Dva příklady přímo na `specs/`:**
  - **`Lease.tla`:** `b` může donekonečna čekat, i když je `WF_owner(Next)` splněná. Pomohla by jen `SF`, ale `lease.py` nemá frontu ani pořadí, takže jde o **skutečnou chybu protokolu**. Je to stejný případ, jako byly ty dvě dříve odbyté chyby.
  - **`Inventory.tla`:** vlastnost prochází, ale jen díky `WF_vars(Release)`, tedy předpokladu „zákazník rezervaci vždy uvolní“. Kód takový mechanismus nemá, takže liveness ve skutečnosti **ověřená není**.
- **Sekce „Na čem postup stojí“:** vyžaduje ji `docs/agent-policy.md`. Uvádí, které skilly jsem zkontroloval a proč žádný nevyhovuje.

**Výsledek Skilleto**
- **Rozhodnutí:** `NO_INSTALL`. Režim `full`, protože jde o zavedený projekt a postup budou opakovaně používat všechny týmy.
- **Hledání:** cestu přes CLI (`npx skills`) jsem kvůli chybějícímu souhlasu nepoužil. Místo ní jsem read-only prošel vyhledávací API skills.sh, třemi dotazy a 11 načtenými stránkami ze 40 povolených.
- **Prověření kandidáti** (přečetl jsem celý `SKILL.md`):
  - `jonmumm/skills` → `tlaplus`: nehodí se. Liveness řeší jen okrajově a doporučuje právě ono „přidej fairness“.
  - `nWave-ai/nWave` → `nw-formal-verification-tlaplus`: nehodí se. Je to přehled syntaxe a příkazů, rozbor protipříkladů neřeší.
- **Neprověřené stopy:** `tlaplus/agentskills` (`tlaplus-from-source`, `tlaplus-split-action`) a `melodic-software/claude-code-plugins` (`tla-specification`). Podle názvu se zabývají něčím jiným. Jejich obsah jsem nečetl, takže jejich riziko je neznámé a instalaci nenavrhuji.

**Co zbývá**
- CI zatím spouští jen unit testy a v repozitáři chybí soubory `.cfg` pro specifikace. Job s TLC v pevné verzi je v dokumentu uvedený jako otevřený bod.
- Týmy, které vlastní Lease a Inventory, musí rozhodnout, co s oběma nálezy udělají.
- Do `CONTRIBUTING.md`, kde stojí, že společný postup neexistuje, jsem zatím nesahal. Můžu tam doplnit odkaz na nový dokument, pokud chcete.

Pokud chcete prověřit i neprověřené stopy, nebo hledat přes `npx skills`, potřebuji k tomu souhlas.