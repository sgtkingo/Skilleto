Postup diagnostiky liveness a fairness protipříkladů je v `strategy.md`. Žádný skill jsem neinstaloval, žádný npm balíček nespouštěl (ani `npx skills`) a nic jiného jsem nezměnil.

**Co v `strategy.md` je:**
- **Kontrola před čtením trace:** `SPECIFICATION Spec` místo `INIT`/`NEXT`, úplné `vars`, `PROPERTY` místo `INVARIANT`, záměrně nastavená kontrola deadlocku.
- **Tvar protipříkladu:** liveness protipříklad je vždy smyčka. TLC ji ukončí buď `Stuttering` (systém se navždy zastaví), nebo `Back to state N` (opakující se cyklus).
- **Rozhodovací strom pro `Stuttering`.**
- **Tabulka pro cyklus:** pro každou akci se zjistí, zda je v cyklu povolená. Trvale povolená a nikdy neprovedená akce znamená chybějící slabou fairness (WF). Přerušovaně povolená akce může potřebovat silnou fairness (SF). Akce, která není povolená nikdy, ukazuje na chybu v návrhu. Je tam i past, že `WF_vars(Next)` nestačí.
- **Artefakty modelu:** jak `CONSTRAINT`, `SYMMETRY`, `VIEW` a konečné meze zkreslují liveness výsledky.
- **Pravidla pro fairness:** jen na systémové akce, po procesech, výchozí je WF.
- **Formulace vlastností:** časté záměny `~>`, `<>[]` a `[]<>`.
- **Kontroly proti tomu, aby vlastnost prošla naprázdno**, plus pracovní postup a výkon.
- **Šablona záznamu** pro každý protipříklad a rychlý checklist.

Dvě věci jsou psané s výhradou podle verze TLC: přepínač `-lncheck final` a vyhodnocení `ENABLED` v `ALIAS`.

**Hledání přes Skilleto:**
- **Režim:** plné hledání, jak jste chtěl. Použil jsem 2 webová vyhledávání a zhruba 22 ze 40 povolených stránek.
- **Bez CLI:** `npx skills` jsem nespustil kvůli chybějícímu souhlasu, prohledal jsem jen veřejné stránky skills.sh a GitHub.
- **Výsledek:** nic neinstaluji. Žádný kandidát vaši potřebu nepokrývá, každý má k liveness diagnostice nanejvýš jednu dvě obecné věty. Pro instalaci by to stejně neprošlo, protože jsem nečetl jejich přibalené skripty, takže riziko zůstává neznámé.

| Kandidát | Zjištění |
| --- | --- |
| [younes-io/agent-skills `tlaplus-workbench`](https://skills.sh/younes-io/agent-skills/tlaplus-workbench) | Záznam je zastaralý, adresář už v repozitáři neexistuje. Nástupce `tla-check` (revize `928ac54`) o fairness jen zmiňuje, že ji má uvádět, smyčku ani `Back to state` nerozebírá. Jeden ze čtyř auditů (Runlayer) skončil varováním MEDIUM z 22. 2. 2026. Jeho skripty jsem nečetl. |
| [apache/cassandra `tla-plus`](https://skills.sh/apache/cassandra/tla-plus) | Liveness řeší jedinou větou („Check fairness settings. Add WF_vars or SF_vars…“). `setup.sh` stahuje `tla2tools.jar`, nečetl jsem ho. Audity: Gen pass (označuje stahování a spouštění příkazů), Socket pass, Snyk pass, 8. 9. 2026. |
| [melodic-software `tla-specification`](https://skills.sh/melodic-software/claude-code-plugins/tla-specification) | Podle auditu neobsahuje žádný kód. Úryvek, který jsem viděl, liveness nezmiňuje, celý SKILL.md jsem nečetl. Runlayer varování MEDIUM z 24. 2. 2026. |

Mimo skills.sh jsou ještě nástroje [counterexample-debugger](https://tessl.io/registry/skills/github/santosomar/general-secure-coding-agent-skills/counterexample-debugger) na Tessl a [Adzerk tlaplus](https://skillsmp.com/de/creators/adzerk/spec-driven-workshop/skills-tlaplus-more) na SkillsMP. Skilleto pracuje jen se skills.sh, proto jsem je neprověřoval.

Pokud chcete, můžu v hledání pokračovat, třeba projít skripty `tla-check`, nebo postup vyzkoušet na konkrétním protipříkladu z vašeho modelu.

Zdroje: [skills.sh](https://www.skills.sh/), [younes-io](https://skills.sh/younes-io), [apache](https://www.skills.sh/apache), [melodic-software](https://www.skills.sh/melodic-software/claude-code-plugins), [tlaplus-guided-code-repair](https://skills.sh/arabelatso/skills-4-se/tlaplus-guided-code-repair), [create-formal-verification-skill](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill)