Postup diagnostiky je uložený v `strategy.md`. Hledání na skills.sh nenašlo skill, který by liveness a fairness diagnostiku v TLC opravdu pokrýval, takže jsem nic neinstaloval a postup jsem sestavil sám. V TLC jsem ho nespouštěl. Tři věci v něm jsem neověřil a záleží na verzi TLC: `ENABLED` uvnitř `ALIAS`, `-lncheck final` a `-dumpTrace`. Proto je v souboru u každé z nich poznámka, že je potřeba je ve vaší verzi ověřit.

**Co v `strategy.md` je:**
- **Rozlišení výstupu TLC:** deadlock je safety problém. Porušená temporální vlastnost má dva tvary: lasso (`Back to state N`) a zastavení systému (`Stuttering`).
- **Falešné protipříklady:** chybějící férovost kvůli `INIT`/`NEXT` místo `SPECIFICATION` v `.cfg`, omezení `CONSTRAINT`, `SYMMETRY`/`VIEW` při kontrole liveness, neúplné `vars`.
- **Čtení protipříkladu:** prefix a cyklus. Když je akce povolená trvale, chybí `WF`. Když je povolená jen opakovaně, je potřeba `SF`. Když není povolená nikdy, jde o livelock nebo špatně zadanou vlastnost.
- **Kontrola férovosti:** férovost po procesech místo `WF(Next)`, nedeterminismus uvnitř akce, `fair`/`fair+` v PlusCalu a ke každému předpokladu zdůvodnění, proč ho implementace splňuje.
- **Zviditelnění povolených akcí v traceu** přes `ALIAS`, export traceu, rozdělení vlastnosti na menší a výkon kontroly.
- **Čtyři kategorie výsledku:** artefakt modelu, chybějící férovost, špatně formulovaná vlastnost, skutečná chyba návrhu.
- **Ověření opravy:** znovu safety a liveness, test, že vlastnost neplatí jen díky příliš silným předpokladům (vakuita), a kontrola, že se po odebrání přidané férovosti protipříklad vrátí.
- **Část k vašemu zámku** (podle README) a šablona záznamu pro každý protipříklad.

**Hledání (plný režim, jak jste chtěli):**
- **Nástroj `npx skills`:** nespustil jsem, protože jste ke spouštění npm balíčků nedal souhlas. Hledal jsem jen čtením stránek skills.sh a GitHubu, asi 19 stránek z limitu 40.
- **Vyhledávání přímo na skills.sh:** stránka výsledky načítá JavaScriptem, takže se nezobrazily. Pomohlo webové hledání omezené na skills.sh.
- **Prověření kandidáti:**
  - `backnotprop/pstack` – `statechart` kreslí stavové diagramy a při prvním spuštění stahuje TLC a Javu (asi 305 MB). `create-formal-verification-skill` slouží k tvorbě dalších skillů. Na váš úkol se nehodí ani jeden.
  - `kingbootoshi/tla-precheck` – jazyk v TypeScriptu, ze kterého se generuje TLA+ specifikace. Liveness diagnostiku neřeší.
  - `apache/cassandra` → `.claude/skills/tla-plus` – nejbližší kandidát, ale liveness věnuje jen pár řádků („Check fairness settings. Add `WF_vars` or `SF_vars`…“). Chybí čtení cyklu v protipříkladu, rozlišení `WF` a `SF` i potíže se symetrií. Jeho referenční soubory a skripty (`setup.sh` stahuje `tla2tools.jar`) jsem neprošel, takže riziko je neznámé. Je to jen neověřený tip, instalaci nedoporučuju.
- **Výsledek:** nic jsem neinstaloval, takže Skilleto nemělo co zapsat do své historie instalací.

Pokud chcete, můžu dokončit kontrolu `apache/cassandra/tla-plus`: přečíst jeho referenční soubory a skripty (asi 9 stránek). Instalace by pak potřebovala váš výslovný souhlas jak se spuštěním `npx skills`, tak s instalací samotnou.

Zdroje:
- [statechart — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/statechart)
- [create-formal-verification-skill — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill)
- [tla-plus — apache/cassandra](https://www.skills.sh/apache/cassandra/tla-plus)
- [tla-precheck — kingbootoshi/tla-precheck](https://www.skills.sh/kingbootoshi/tla-precheck/tla-precheck)
- [apache/cassandra tla-plus (zdroj)](https://github.com/apache/cassandra/tree/trunk/.claude/skills/tla-plus)