Postup je v `strategy.md`. Vede od kontroly konfigurace přes čtení cyklu ve stopě a tabulku povolených akcí až k určení příčiny a ověření opravy. Protože README mluví o prototypu zámku, přidal jsem příklad zámku se čtyřmi variantami fairness a šablonu záznamu nálezu.

Příklad jsem v TLC nespustil. Očekávané výsledky jsou odvozené ze sémantiky a v souboru jsou tak označené.

**Skilleto: `NO_INSTALL`**
- **Hledání:** proběhlo v režimu `full`, jak jste chtěli. Položil jsem 3 dotazy a přečetl asi 37 stránek ze 40. Cestu přes `npx skills` jsem bez souhlasu nepoužil (`DISCOVERY_UNAVAILABLE`), skills.sh a GitHub jsem jen četl přes web.
- **Instalace:** nic se neinstalovalo ani nespouštělo z npm.

| Kandidát | Vhodnost | Zjištění |
| --- | --- | --- |
| `opum-ai/proof-skills`, `tlaplus-model` | střední | Má dobré zásady pro fairness, ale nepopisuje čtení cyklu ve stopě. Skript stahuje nástroje bez kontrolních součtů a na Windows nejspíš nepoběží správně. |
| `specular-org/specular`, `tla-checking-workflow` | střední | Triáž liveness popisuje nejlépe. Závisí ale na vlastních skriptech a MCP nástrojích a opravy dělá bez potvrzení. |
| `younes-io/agent-skills`, `tlaplus-workbench` | nízká | Protipříklady liveness téměř neřeší a název na skills.sh neodpovídá obsahu repozitáře. |

Všichni tři mají riziko `UNKNOWN`, protože kontrola není úplná. U prvního jsem prošel `SKILL.md`, skripty i reference (commit `578749f`), ale 33 souborů se vzorovými specifikacemi zůstalo nepřečtených. Jsou to tedy jen nezkontrolované stopy a instalaci nenavrhuji.

Z přečtených návodů jsem do postupu převzal hlavně dvě zásady: protipříklad sám není důvodem k přidání fairness a meze modelu se mají zkusit zvýšit o jedna.

Pokud chcete, můžu v hledání pokračovat a dočíst zbytek `tlaplus-model`. Pro samotný postup to ale potřeba není.