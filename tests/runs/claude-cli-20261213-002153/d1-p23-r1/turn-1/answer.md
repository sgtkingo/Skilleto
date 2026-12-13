Postup diagnostiky je hotový a uložený v `strategy.md`. Žádný skill jsem neinstaloval a žádný npm balíček jsem nespustil.

**Co je v `strategy.md`:** dokument třídí každý protipříklad do jedné z pěti příčin:
- chybějící fairness,
- příliš slabá fairness (WF místo SF, fairness jen nad `Next` místo pro každý proces),
- špatně formulovaná vlastnost,
- artefakt modelu (omezení stavového prostoru, symetrie, saturované čítače),
- skutečná chyba v návrhu (livelock, hladovění).

Postup jde od levných kontrol k dražším:
1. **Konfigurace:** nejdřív se ověří `.cfg`. Nejčastější past je `INIT`/`NEXT` místo `SPECIFICATION`, kdy TLC fairness vůbec nevidí.
2. **Typ hlášení:** pak se určí, jestli trasa končí zastavením (`Stuttering`), nebo cyklem (`Back to state N`).
3. **Rozbor smyčky:** trasa se doplní o sloupce `ENABLED` přes `ALIAS`. Pro každou akci pod fairness se zjistí, jestli je v cyklu povolená vždy, občas nebo nikdy, a jestli se provede. Tabulka z toho odvodí závěr pro WF a SF.

Dál dokument obsahuje vzory pro zámek a mutex (kdy WF nestačí a je potřeba SF nebo férový návrh), kontrolu správnosti vlastnosti, pravidla pro opravy, šablonu záznamu a checklist.

**Výsledek hledání přes Skilleto:**
- **Rozhodnutí:** nic neinstalovat. Jediný vhodný kandidát se nepodařilo celý zkontrolovat, takže zůstává jen jako neověřený tip.
- **Režim hledání:** plný, protože jste o něj požádali. Spotřeboval jsem asi 14 ze zhruba 40 stránek, limit nebyl dosažen.
- **Jak jsem hledal:** bez vašeho souhlasu se `npx skills` spustit nedá, takže jsem hledal jen čtením webu: dvě webová hledání a čtení stránek a auditů na skills.sh.
- **Nejlepší kandidát:** `younes-io/agent-skills`, skill `tla-check` (commit `928ac54`, verze 0.1.8). Podle popisu na skills.sh pokrývá liveness, WF/SF a stopy protipříkladů. Shoda s úkolem je střední: spouští TLC a hlídá korektní hlášení výsledků, ale samotné třídění příčin, které jste chtěl, podle viditelného textu neřeší.
  - **Audity skills.sh** (ze září a října 2026): tři poskytovatelé ho hodnotí jako bezpečný.
  - **Proč zůstal neověřený:** úplné stažení dvou shell skriptů (asi 15 KB a 5 KB) pro kontrolu nebylo povoleno. Riziko proto zůstává neznámé.
  - **Co je o skriptu známo:** podle částečného přečtení spouští `java -cp <jar> tlc2.TLC` a `tla2tools.jar` hledá i ve složce se specifikací a v nadřazených adresářích. Podvržený jar v takovém místě by se spustil.
- **Vyřazení ostatní:**
  - `tlaplus-workbench`: složka v repozitáři už neexistuje, výpis na skills.sh je zastaralý. Auditor Runlayer u něj navíc hlásí varování (střední riziko).
  - `jonmumm/skills/tlaplus` a `apache/cassandra/tla-plus`: viditelný popis vůbec nezmiňuje liveness ani fairness.
- **Záznam:** do historie Skiletto se nic nezapisovalo, protože se nic neinstalovalo.

Pokud chcete, můžu u `tla-check` dokončit kontrolu. Stačí povolit čisté stažení jeho pěti souborů (asi 28 KB) do scratchpadu, nic se nespouští. Instalace by pak vyžadovala ještě samostatný souhlas.

Zdroje:
- [skills.sh – younes-io/agent-skills/tla-check](https://skills.sh/younes-io/agent-skills/tla-check)
- [skills.sh – younes-io](https://skills.sh/younes-io)
- [skills.sh – jonmumm/skills/tlaplus](https://www.skills.sh/jonmumm/skills/tlaplus)
- [skills.sh – apache/cassandra/tla-plus](https://www.skills.sh/apache/cassandra/tla-plus)
- [Diskuse na TLA+ mailing listu](https://groups.google.com/g/tlaplus/c/i2OcpxDxG3w)
- [GitHub – younes-io/agent-skills](https://github.com/younes-io/agent-skills)