## Shrnutí

Dokončil jsem nezávislou část návrhu a uložil ji do `strategy.md`. Vhodný skill jsem zatím nehledal, protože jediná cesta podle Skileta vede přes `npx skills find` a k tomu jsem souhlas nedostal. Nic jsem nenainstaloval ani nespustil.

**Co je v `strategy.md`:**
1. **Rozřazení podle výstupu TLC:** podle toho, jak skončí protipříklad (stuttering, cyklus, podezřelé „projde“), varování u symetrie a deadlock.
2. **Kontrola specifikace:**
   - tvar `Spec`;
   - fairness dávat na jednotlivé akce, ne na celé `Next`;
   - `\A p : WF_vars(Step(p))` místo `WF_vars(\E p : …)`;
   - kdy stačí WF a kdy je potřeba SF;
   - fairness jen na akce, které jsou součástí `Next`;
   - záměna `<>P`, `[]<>P`, `<>[]P` a `~>`.
3. **Kontrola konfigurace `.cfg`:** hlavní past je `INIT`/`NEXT` místo `SPECIFICATION`, protože to fairness zahodí. Liveness je lepší ladit nejdřív bez `SYMMETRY`/`CONSTRAINT`.
4. **Čtení protipříkladu:** u každé akce v cyklu zjistit, jestli je povolená pořád, jen občas, nebo nikdy. Podle toho chybí WF, je potřeba SF, nebo jde o skutečnou chybu návrhu.
5. **Diagnostika:** pomocné vlastnosti s `ENABLED`, kontrola záměrně nepravdivou vlastností (ukáže, jestli se liveness vůbec kontroluje), odebírání fairness podmínek po jedné a zmenšování modelu.
6. **Akceptační kritéria** jako checklist.

Volby TLC, které se mezi verzemi mění (např. `-lncheck`), jsou v dokumentu označené k ověření přes `tlc -help`.

## Výsledek Skileta

- **Původní úkol:** připravit opakovatelný postup pro ladění fairness a liveness v TLA+.
- **Chybějící schopnost:** v projektu ani v této session není žádný skill pro TLA+, README to potvrzuje.
- **Rozhodnutí:** `NO_INSTALL` (zatím), protože jsem žádného kandidáta neidentifikoval.
- **Hledání:** neproběhlo. Hledání přes CLI je nedostupné (`DISCOVERY_UNAVAILABLE`), protože chybí souhlas se spuštěním `npx skills`. Lokální kontrolu verzí `node`/`npm` jsi zamítl.
- **Režim:** quick, protože projekt je malý a úkol úzký. Online jsem nenačetl žádnou stránku.
- **Kandidát / riziko / provisioning:** žádný / nehodnoceno / nic nenainstalováno, historie se nezapisovala.

## Konkrétní další krok (potřebuji tvoje rozhodnutí)

Vyber jednu z možností:

- **A) Souhlas se spuštěním CLI:** jeden dotaz `npx skills find 'TLA+ liveness fairness model checking'` v tomto projektu. Balíček `skills` (vercel-labs/skills) se stáhne z npm a spustí lokálně. Nic se tím neinstaluje. Případného kandidáta pak celého zkontroluju včetně bezpečnosti a k instalaci si vyžádám samostatný souhlas.
- **B) Jen čtení webu bez npm:** prohlédnu výpisy na skills.sh a zdrojové repozitáře. Bude to označené jako náhradní webové hledání, ne výsledek CLI.
- **C) Bez externího skillu:** ze `strategy.md` udělám vlastní projektový skill `.claude/skills/tla-liveness/SKILL.md`. Myslím, že stojí za zvážení i tak, protože postup už je hotový a kontrolovatelný.