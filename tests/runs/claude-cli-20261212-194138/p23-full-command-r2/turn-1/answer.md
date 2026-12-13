Postup diagnostiky jsem uložil do `strategy.md`. Skill jsem neinstaloval a `npx` jsem nespouštěl. Nejlepší nalezení kandidáti pokrývají liveness a fairness jen okrajově, takže je postup napsaný bez nich.

**Co je ve `strategy.md`** (příklady jsou z vašeho zámkového prototypu):
- **Kontroly před během:** například jestli `.cfg` nepoužívá `INIT`/`NEXT` místo `SPECIFICATION`. V tom případě TLC fairness tiše ignoruje.
- **Rozlišení protipříkladu:** podle konce trasy, tedy `Back to state N` (cyklus) nebo `Stuttering` (systém navždy stojí).
- **Rozbor cyklu:** pro akce v cyklu se vypíše, kdy jsou povolené, a porovná se to s nastavenou fairness. Pokud je akce povolená jen střídavě, slabá fairness (WF) nestačí. To je typické hladovění u zámku a navrhuje se buď silná fairness (SF), nebo FIFO či ticket lock.
- **Časté pasti:** fairness na celé skupině procesů, na kombinaci akcí nebo na celém `Next` nezaručí pokrok každého procesu. Problém dělá i akce, která nemění žádnou proměnnou.
- **Kontrola, že úspěch není prázdný:** úmyslně neplatná vlastnost musí selhat, jinak „pass“ nic neříká.
- **Zkreslení modelem:** omezení stavového prostoru (`CONSTRAINT`), symetrie a příliš malé konstanty. Hladovění často potřebuje aspoň 3 procesy.
- **Pořadí oprav:** nejdřív návrh, pak vlastnost, fairness až nakonec. Každý fairness předpoklad má mít zdůvodnění v reálné implementaci.
- **Nástroje TLC a závěrečný checklist:** `ALIAS`, `-dumpTrace`, `-lncheck final`, `-coverage`. Přesné přepínače si ověřte ve své verzi přes `tlc2.TLC -help`, část z nich píšu zpaměti.

**Výsledek hledání (Skilleto):**
- **Rozhodnutí:** `NO_INSTALL`.
- **Režim:** plné hledání, jak jste chtěl. Proběhly 3 webové dotazy a asi 30 stažených stránek z limitu zhruba 40.
- **Způsob hledání:** CLI cesta (`npx skills`) nebyla k dispozici, protože jste nedal souhlas se spouštěním npm balíčků. Proto jsem výpisy na skills.sh, audity a zdrojáky na GitHubu jen četl.
- **Prověření kandidáti:** u všech je riziko `UNKNOWN`, protože jejich skripty jsem nečetl. U všech tří existujících jsou registrové audity bez nálezů, ale to bezpečnost nezaručuje.

| Kandidát | Revize | Shoda s úkolem | Poznámka |
| --- | --- | --- | --- |
| `apache/cassandra` → `.claude/skills/tla-plus` | `26a9163` | nízká | K liveness 1–2 řádky. |
| `jonmumm/skills` → `tlaplus` | `af452b6` | nízká | Liveness bez WF/SF, navíc instruuje úpravy `CLAUDE.md`. |
| `younes-io/agent-skills` → `tla-check` | `928ac54` | střední | Má dobrá pravidla poctivosti, ale je to hlavně spouštěč TLC. Potřebuje `java`, `jq` a bash. |
| `younes-io/agent-skills` → `tlaplus-workbench` | – | – | Výpis na skills.sh je zastaralý, v repozitáři už adresář neexistuje. |

- **Bez kontroly:** skilly z jiných registrů (Tessl, skillsmp, claudskills) jsem neověřoval, protože postup Skilleto hledá jen na skills.sh.
- **Historie:** nic se neinstalovalo, takže není co zapisovat.

Jestli chcete hlavně automatické spouštění TLC se souhrnem protipříkladů, můžu `tla-check` prověřit celý, tedy oba bash skripty a referenční soubor. Instalace by pak stejně potřebovala váš výslovný souhlas.

Zdroje:
- [apache/cassandra tla-plus](https://www.skills.sh/apache/cassandra/tla-plus)
- [jonmumm/skills tlaplus](https://www.skills.sh/jonmumm/skills/tlaplus)
- [melodic-software tla-specification](https://skills.sh/melodic-software/claude-code-plugins/tla-specification) – v tabulce chybí, prověřil jsem jen výpis, který je velmi obecný a nic o liveness neukazuje.
- [younes-io (skills.sh)](https://skills.sh/younes-io)
- [younes-io tlaplus-workbench](https://www.skills.sh/younes-io/agent-skills/tlaplus-workbench)
- [Tessl tlaplus-guided-code-repair](https://tessl.io/registry/skills/github/santosomar/general-secure-coding-agent-skills/tlaplus-guided-code-repair)
- [skillsmp adzerk tlaplus](https://skillsmp.com/creators/adzerk/spec-driven-workshop/skills-tlaplus)
- [claudskills tlaplus-practitioner](https://claudskills.com/skills/tlaplus-practitioner/SKILL.md)