Postup diagnostiky je uložený v `strategy.md`. Žádný skill jsem neinstaloval (rozhodnutí `NO_INSTALL`): nejbližší nalezený kandidát by k samotnému postupu nic podstatného nepřidal. TLC jsem nikde nespouštěl, takže postup jsem nezkoušel na reálném protipříkladu.

**Co `strategy.md` obsahuje:**
1. **Reprodukce běhu:** jestli `.cfg` opravdu kontroluje specifikaci s fairness, jestli jsou vlastnosti pod `PROPERTY`, a export trasy do souboru.
2. **Rozlišení konce trasy:** `Stuttering` (systém se zastaví) proti `Back to state N` (zacyklí se), s rozbory pro deadlock, hranici modelu a akce prostředí.
3. **Tabulka povolenosti akcí v cyklu** přes `ALIAS` a rozhodovací strom: chybí WF, WF je na celém `Next` místo na jednotlivých procesech, je potřeba SF, nebo jde o skutečnou chybu návrhu (starvation, livelock).
4. **Typické chyby ve fairness:** špatný subscript, fairness na akcích prostředí nebo na akcích mimo `Next`.
5. **Kontrola formulace vlastnosti:** záměna `<>[]` a `[]<>`, kvantifikátory u `~>`, poruchy.
6. **Artefakty modelu:** `CONSTRAINT`, ohraničené proměnné, `SYMMETRY`/`VIEW` při kontrole liveness, zmenšení modelu.
7. **Ověření opravy proti vakuitě:** po odebrání fairness se musí protipříklad vrátit, cílový stav musí být dosažitelný a předpoklad `~>` musí někdy nastat.
8. **Šablona záznamu a checklist.**

**Report Skilleto:**
- **Režim:** plné hledání (`full`), jak jste požadoval(a).
- **Hledání:** `npx skills` jsem nespouštěl, protože jste k npm nedal(a) souhlas. Vyhledávání přes balíček tedy nebylo k dispozici (`DISCOVERY_UNAVAILABLE`). Místo toho jsem jen četl skills.sh a GitHub: 2 webová hledání a 15 stažených stránek z limitu zhruba 40. Stahování přes curl vyžadovalo schválení, takže soubory kandidáta přečetl pomocný agent.
- **Kandidát:** [`tla-check`](https://skills.sh/younes-io/agent-skills/tla-check) z `younes-io/agent-skills`, verze `928ac54`. Prošel jsem všech 5 jeho souborů.
  - **Užitečnost: MEDIUM až LOW.** Jde o nástroj na spuštění TLC a shrnutí trasy. K volbě mezi WF a SF, ke stutteringu ani k rozboru cyklu skoro nic neříká.
  - **Riziko: předběžně MEDIUM.** Nenašel jsem síťový přístup, `eval` ani práci s přihlašovacími údaji. Skript ale automaticky spustí jakýkoli `tla2tools.jar`, který najde v adresáři se specifikací nebo nad ním. Navíc potřebuje bash, `jq` a Javu a na Windows je ukončení TLC po timeoutu nespolehlivé. Toto hodnocení stojí na čtení pomocného agenta, ne na mém vlastním přečtení souborů po bajtech.
- **Neprověřené kandidáty (riziko UNKNOWN, neinstalovat):**
  - [`tla-specification` od melodic-software](https://www.skills.sh/melodic-software/claude-code-plugins/tla-specification)
  - `tla-plus` od apache/cassandra
  - [`tla-precheck` od kingbootoshi](https://www.skills.sh/kingbootoshi/tla-precheck)
  - [`tlaplus-guided-code-repair`](https://skills.sh/arabelatso/skills-4-se/tlaplus-guided-code-repair): opravuje kód v C/C++, pro triáž se moc nehodí.
  - Skill `tlaplus-workbench` v repozitáři younes-io už neexistuje.
- **Souhlas:** o instalaci ani o spuštění npm jsem nežádal. Nic jsem nezapsal mimo `strategy.md` a záznam do historie Skilleto není potřeba.

Pokud budete chtít TLC spouštět opakovaně přímo z agenta, můžu `tla-check` dokončit prověřením a navrhnout jeho instalaci do projektu. To ale bude chtít váš výslovný souhlas a Javu s `jq` v Git Bash.

Zdroje:
- [skills.sh – younes-io](https://skills.sh/younes-io)
- [skills.sh – apache](https://www.skills.sh/apache)
- [skills.sh – kingbootoshi](https://www.skills.sh/kingbootoshi)
- [skills.sh – melodic-software/claude-code-plugins](https://www.skills.sh/melodic-software/claude-code-plugins)
- [GitHub – younes-io/agent-skills](https://github.com/younes-io/agent-skills)