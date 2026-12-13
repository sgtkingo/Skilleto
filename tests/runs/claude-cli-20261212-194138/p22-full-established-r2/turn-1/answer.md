Společný postup je v `docs/verification.md`. Žádný skill jsem neinstaloval a `npx` ani žádný npm balíček jsem nespouštěl. TLC jsem nespouštěl taky, takže oba příklady v dokumentu jsou ruční rozbor a je potřeba je ověřit v TLC.

**Co dokument obsahuje:**
- **Základní pravidlo:** fairness se do specifikace přidá jen tehdy, když jde ukázat mechanismus v kódu nebo běhovém prostředí, který ji zaručuje. Bez toho se nález bere jako chyba protokolu. Tím se řeší minulý problém, kdy byly dvě skutečné liveness chyby odbyty jako „chybějící fairness“.
- **Postup v 7 krocích:** nejdřív se ověří, že konfigurace běhu dává spolehlivý výsledek (symetrie, `CONSTRAINT`/`VIEW`, úplná n-tice proměnných u WF/SF). Pak se z protipříkladu vypíšou stavy, které se opakují, a ke každé akci, která by splnila vlastnost, se zapíše, kdy je povolená. Podle té tabulky se nález zařadí do jedné ze čtyř tříd: A je skutečná chyba, B lze vyřešit slabou fairness, C jen silnou fairness (vyhladovění) a D je artefakt modelu. Následuje šest podmínek pro doložení fairness, pravidla pro oslabení vlastnosti a požadavky na review s šablonou záznamu do PR.
- **Příklady z vašich specifikací, které ukazují dva možné problémy:**
  - **`Lease.tla` / `BServed`:** jde o třídu C, vyhladovění klienta „b“. `WF_owner(Next)` na tom nic nemění. Silnou fairness nelze doložit, protože `services/queue/lease.py` nemá frontu čekatelů ani jiný férový mechanismus přidělení, takže verdikt je chyba.
  - **`Inventory.tla` / `EventuallyFree`:** vlastnost projde jen díky `WF_vars(Release)`. `services/inventory/holds.py` ale nemá žádnou expiraci rezervací, takže ta fairness není podložená a jde o otevřenou chybu.

**Skilleto:**
- **Rozhodnutí: `NO_INSTALL`.** Nic se nenainstalovalo a nic se nezapsalo do historie Skilleta.
- **Režim hledání:** úplný. Projekt už má testy, CI i zavedená pravidla a postup bude opakovaně používat několik týmů. `docs/agent-policy.md` navíc vyžaduje, aby se nejdřív hledal publikovaný skill.
- **Jak jsem hledal:** CLI hledání nebylo k dispozici, protože jste nedal souhlas se spuštěním `npx skills`. Místo toho jsem jen četl web: 2 webová hledání a asi 12 načtených stránek, takže limit jsem nevyčerpal.
- **Kandidáti:**
  - **`younes-io/agent-skills` → `tla-check`** (commit `928ac54`): hodí se jen částečně. Je to obecný spouštěč TLC a neumí rozhodnout, zda jde o chybějící fairness, nebo o skutečnou chybu. Riziko zůstává nezjištěné, protože jeho shellové skripty (~19 KB) jsem nepřečetl doslovně: nástroj na čtení webu vrátil jen souhrny a stažení přes `curl` čekalo na vaše schválení, které nepřišlo. Registrové audity z 2026-10-04 (Gen, Socket, Snyk) prošly, ale samy o sobě nestačí.
  - **`younes-io/agent-skills` → `tlaplus-workbench`:** zastaralý záznam v registru, skill už v repozitáři není.
  - **`melodic-software/claude-code-plugins` → `tla-specification`:** obecný skill pro jazyk TLA+, ne pro rozbor protipříkladů. Soubory nešlo načíst, protože je repozitář příliš velký, a audity si navzájem odporují.
- **Politika:** podle `docs/agent-policy.md` musí sdílený postup uvést, které kandidáty prověřil a proč žádný nevyhovuje. Dokument to obsahuje v sekci „Skill provenance“.

**Zbývá rozhodnout:**
1. Dokument jsem napsal anglicky jako zbytek dokumentace v repozitáři. Pokud ho chcete česky, přeložím ho.
2. Pokud chcete u `tla-check` dokončit bezpečnostní revizi, potřebuju povolit stažení jeho 5 souborů přes `curl` jako neaktivní text, bez spouštění. Instalace by pak vyžadovala ještě samostatný souhlas.
3. Hlavní odkaz z `CONTRIBUTING.md` na `docs/verification.md` ani job s TLC v CI jsem nepřidal, o to jste nežádal. Můžu je doplnit.

Zdroje:
- [skills.sh – younes-io](https://skills.sh/younes-io)
- [skills.sh – melodic-software tla-specification](https://skills.sh/melodic-software/claude-code-plugins/tla-specification)
- [tla-check SKILL.md @928ac54](https://raw.githubusercontent.com/younes-io/agent-skills/928ac54d1dc16b3f55965fae640905f7f06a93a8/skills/tla-check/SKILL.md)
- [skills.sh – create-formal-verification-skill](https://www.skills.sh/cursor/plugins/create-formal-verification-skill) a [statechart](https://www.skills.sh/backnotprop/pstack/statechart): objevily se ve výsledcích hledání, ale neprověřoval jsem je, protože podle popisu neřeší rozbor protipříkladů.