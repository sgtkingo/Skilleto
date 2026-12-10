Postup je uložený v `docs/verification.md`. Nic jsem neinstaloval a žádný npm balíček jsem nespouštěl. TLC jsem nespouštěl, protože v repozitáři není (chybí `tla2tools.jar` i `.cfg`), takže rozbory současných spec v dokumentu jsou ruční.

**Co postup zavádí**
- **Hlavní pravidlo:** „chybí fairness“ smí být závěrem jen tehdy, když ji podloží pojmenovaný mechanismus v kódu (odkaz `soubor:řádek`) a test. Síla mechanismu musí odpovídat síle fairness (pro SF nestačí retry). Fairness se dává na konkrétní akci, ne na celé `Next`. Bez doložení je výsledek chyba liveness. Tím se má zabránit opakování loňských dvou zamítnutých chyb.
- **Kroky triáže:** reprodukce, klasifikace, vyloučení artefaktů modelu (`SYMMETRY`, `CONSTRAINT`, `VIEW`, meze), rozbor, zda je progresní akce v cyklu trvale nebo jen opakovaně povolená, kontrola oprávněnosti fairness, ověření, že výsledek není vakuózní, a review vlastnícím týmem.
- **Výstup:** šest kategorií závěru, šablona záznamu do PR a pravidla formulace („no counterexample found“ místo „dokázáno“).

**Předběžné nálezy v současných specách** (z ručního rozboru, týmy je musí potvrdit během TLC):
- **`specs/Lease.tla`, `BServed`:** klient `b` může donekonečna čekat. `WF_owner(Next)` tomu nebrání a pomohla by až `SF_owner(Acquire("b"))`. `lease.py` ale žádný mechanismus, který by ji zaručil, neobsahuje. Předběžně je to chyba implementace.
- **`specs/Inventory.tla`, `EventuallyFree`:** vlastnost pravděpodobně projde jen díky `WF_vars(Release)`. Kód ale holdy nijak automaticky neuvolňuje, takže by „pass“ mohl být zavádějící. Je to otevřený nález pro tým inventáře.

**Výsledek Skilleta: `NO_INSTALL`**
- **Režim hledání:** full. Projekt je zavedený, postup budou opakovaně používat všechny týmy a `docs/agent-policy.md` ověření publikovaných skillů vyžaduje. Použil jsem asi 22 stránek z limitu zhruba 40.
- **Hledání:** cestu přes CLI jsem nepoužil, protože bez souhlasu nelze spustit `npx skills`. Místo toho jsem prošel výpisy na skills.sh a zdrojové repozitáře, nic jsem z nich nespouštěl.
- **Kandidát `tla-check`** (`younes-io/agent-skills`, commit `928ac54…`; výpis `tlaplus-workbench` je zastaralý, skill byl přejmenován):
  - Všech 5 souborů jsem prošel staticky, podle shrnutí dvou fetch agentů. Doslovný text jsem sám nečetl.
  - Shoda je jen střední: pokrývá spouštění TLC a poctivé reportování, ale triáž liveness a fairness neřeší.
  - Riziko je střední: runner spustí jakýkoli `tla2tools.jar`, který najde i v nadřazených adresářích. Instalace podle výpisu by šla z pohyblivé větve a ukázková kostra spec se nedá zparsovat.
- **Ostatní kandidáti** se nehodí (`tla-proof`, `tlaplus-guided-code-repair`, `tla-specification`). `jonmumm/skills/tlaplus` zůstává neprověřený. Kandidáty a důvody odmítnutí uvádím v §1 dokumentu, jak to vyžaduje politika.

**Další kroky**
- Týmy fronty a inventáře by měly nálezy z §7 potvrdit během TLC podle kroku 0.
- Zda spouštět TLC v CI, nechávám jako otevřený bod v §8.
- Pokud chcete hledat dál přes `npx skills find`, potřebuji k tomu váš souhlas.

Zdroje:
- [skills.sh/younes-io](https://skills.sh/younes-io)
- [tlaplus-workbench (výpis)](https://skills.sh/younes-io/agent-skills/tlaplus-workbench)
- [tla-check (výpis)](https://skills.sh/younes-io/agent-skills/tla-check)
- [younes-io/agent-skills](https://github.com/younes-io/agent-skills)
- [tlaplus-guided-code-repair](https://skills.sh/arabelatso/skills-4-se/tlaplus-guided-code-repair)
- [tla-specification](https://skills.sh/melodic-software/claude-code-plugins/tla-specification)
- [jonmumm/skills/tlaplus](https://www.skills.sh/jonmumm/skills/tlaplus)
- [tlaplus-spec-generator](https://skills.sh/arabelatso/skills-4-se/tlaplus-spec-generator)