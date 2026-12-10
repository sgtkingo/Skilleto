Postup je uložený v `strategy.md`. Žádný skill jsem neinstaloval ani nespustil, protože žádný z nalezených nepokrývá liveness a fairness dost dobře na to, aby byl přínosem. Postup jsem nikde nespouštěl na skutečném TLC. Text je napsaný z mých znalostí, nebyl ověřen proti dokumentaci ani konkrétní specifikaci.

**Co je v `strategy.md`:**
1. Rozlišení typu hlášení TLC: porušený invariant, deadlock, nebo porušená temporální vlastnost. U temporální vlastnosti pak podle konce trace: zastavení systému (`Stuttering`) nebo nekonečný cyklus (`Back to state N`).
2. **Zastavení systému:** jestli je nějaká akce povolená, jestli jí chybí fairness, nebo jestli je to falešný výsledek kvůli `CONSTRAINT`.
3. **Nekonečný cyklus:** tabulka akcí ve smyčce (provedena / povolena / jaká fairness). Z ní plyne, jestli stačí WF, jestli je potřeba SF, nebo jestli je `WF_vars(Next)` příliš hrubá a chybí fairness po procesech.
4. Kontrola, jestli není chybně zapsaná samotná vlastnost, například záměna `[]<>` a `<>[]`, nebo `~>`, jehož cíl je nedosažitelný.
5. Falešné výsledky způsobené nastavením modelu: `CONSTRAINT`, `SYMMETRY`, `VIEW`, malé konstanty, porušení machine closure.
6. Rozlišení skutečného deadlocku a livelocku.
7. Checklist, kontrola po opravě (fairness nesmí udělat vlastnost triviálně splněnou, opakování s konstantou +1), tipy k výkonu (`-lncheck final`, `ALIAS`, `-dumpTrace`) a šablona záznamu.

**Jak proběhlo hledání:**
- **Rozhodnutí:** neinstalovat. Plné hledání, jak jsi chtěl, a nejdřív hledání, potom psaní.
- **CLI `npx skills`** jsem nespustil, protože k němu nemám souhlas. Místo něj jsem prohledal skills.sh a GitHub jen pro čtení: 3 dotazy a asi 20 stažených stránek ze 40 povolených.
- **Kandidáti:**
  - [tla-precheck](https://www.skills.sh/kingbootoshi/tla-precheck) (kingbootoshi): řeší jen invarianty a deadlock, liveness ne. Navíc vyžaduje `npx` a Javu 17+. Nehodí se.
  - [statechart](https://www.skills.sh/backnotprop/pstack/statechart) (backnotprop/pstack): zaměřený na invarianty, při prvním spuštění stahuje asi 305 MB TLC a Javy. Nehodí se.
  - [tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) z repozitáře apache/cassandra: liveness, `WF_vars`/`SF_vars` a stuttering zmiňuje jen okrajově. Hlavně spouští TLC a jeho `setup.sh` stahuje `tla2tools.jar` ze zdroje, který jsem neověřil. Bezpečnostní kontrolu jsem nedokončil a nečetl jsem jeho skripty ani referenční soubory, takže riziko je **neznámé** a k instalaci ho nedoporučuju.

Jestli chceš, dokončím kontrolu `tla-plus`: přečtu `setup.sh`, `scripts/` a `references/` a ověřím konkrétní commit. Instalace by pak stejně potřebovala tvůj výslovný souhlas.

Zdroje: [skills.sh/apache](https://www.skills.sh/apache), [skills.sh/kingbootoshi](https://www.skills.sh/kingbootoshi), [create-formal-verification-skill](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill), [cursor/plugins statechart](https://www.skills.sh/cursor/plugins/statechart)