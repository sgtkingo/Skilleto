Postup je uložený v `strategy.md`. Žádný skill jsem nenainstaloval a `npx` jsem nespustil. Postup jsem napsal sám, bez převzatého skillu, a TLC jsem na něm nespouštěl.

**Co `strategy.md` obsahuje:**
- **Kontrola konfigurace:** nejčastější falešné chyby liveness pocházejí z konfigurace. Patří sem `INIT`/`NEXT` místo `SPECIFICATION` (TLC pak fairness ignoruje), neúplné `vars` a `SYMMETRY`, `CONSTRAINT` nebo `VIEW` při kontrole liveness.
- **Čtení protipříkladu:** rozlišení konce `Stuttering` a cyklu `Back to state N`. K tomu rozhodovací strom, který protipříklad zařadí do jedné ze tříd T1–T7 (chybějící fairness, neúčinná fairness, deadlock, potřeba SF, skutečný livelock, artefakt modelu, špatně formulovaná vlastnost).
- **Tabulka povolenosti akcí v cyklu:** hlavní technika postupu. TLC přes `ALIAS` vypíše pro každý stav `ENABLED <<A>>_vars`. Z tabulky pak jde poznat, jestli je potřeba WF, SF, nebo jde o skutečnou chybu návrhu.
- **Časté chyby u fairness a vlastností:** například `WF_vars(Next)` místo fairness pro každý proces, `=> <>` místo `~>`, `<>[]` místo `[]<>` a úspěch jen proto, že předpoklad vlastnosti nikdy nenastane.
- **Zmenšení modelu:** co nejmenší konstanty a ověřování řetězce `~>` po jednotlivých článcích.
- **Specifika zámku:** spinlock postavený na test-and-set se s WF nejspíš ukáže jako neférový. To je skutečný nález, ne důvod přidat SF.
- **Šablona záznamu a checklist:** pro každý nalezený protipříklad.

**Hledání skillu:**
- **Režim:** plné hledání, jak jste chtěl. Použil jsem 2 ze 3 dotazů a asi 7 ze 40 stránek.
- **`npx skills`:** nespustil jsem ho, protože jste k tomu nedal souhlas. Hledal jsem jen čtením webu (skills.sh a GitHub).
- **Hlavní kandidát:** `tla-check` z `younes-io/agent-skills`, cesta `skills/tla-check`, revize `928ac54` (2026-07-11).
  - Píše `.tla` a `.cfg`, spouští TLC a shrnuje nalezené protipříklady.
  - Postup diagnostiky liveness a fairness sám nedodává, takže se k zadání hodí jen částečně.
  - Registrové audity (Gen, Socket, Snyk) z 2026-10-04 prošly. Samy o sobě ale bezpečnost neprokazují.
- **Proč není prověřený:** úplnou kontrolu bezpečnosti jsem nedokončil. Stažení jeho souborů (`SKILL.md` a dvou bash skriptů) do scratchpadu vyžadovalo schválení příkazu a já ho bez něj nespustil. Riziko proto zůstává neznámé a instalaci nenavrhuji.
- **Ostatní nálezy:** stejně nepřezkoumané zůstaly `melodic-software/claude-code-plugins/tla-specification` (obecný TLA+) a `apache/cassandra` `tla-plus` (bez popisu).
- **Rozhodnutí Skilleta:** `NO_INSTALL`, protože zbyly jen nepřezkoumané kandidáty. Nic se neinstalovalo ani nezapsalo do historie Skilleta.

Mám ještě dokončit přezkoumání `tla-check`? Stačí mi k tomu povolit stažení jeho 5 souborů (asi 28 KB) do scratchpadu, nic z nich nespustím. Kontrola by se hodila hlavně tehdy, kdybyste chtěl TLC spouštět jeho skriptem. Instalace by pak stejně potřebovala samostatný souhlas.

Zdroje:
- [skills.sh – younes-io](https://skills.sh/younes-io)
- [younes-io/agent-skills (GitHub)](https://github.com/younes-io/agent-skills)
- [skills.sh – melodic-software tla-specification](https://skills.sh/melodic-software/claude-code-plugins/tla-specification)
- [skills.sh – apache](https://www.skills.sh/apache)
- [TLA+ diskuse k agent-skills](https://groups.google.com/g/tlaplus/c/i2OcpxDxG3w)