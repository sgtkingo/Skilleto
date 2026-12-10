Návrh v [strategy.md](strategy.md) je hotový, ale **instalaci žádného skillu zatím nedoporučuji** (rozhodnutí Skilleta: `NO_INSTALL`). Nespustil jsem žádný npm balíček a nic jsem neinstaloval.

## Co je ve strategy.md
- kontrola nastavení TLC před samotnou diagnózou
- rozlišení, zda protipříklad končí stutteringem, nebo cyklem, a kdy stačí WF a kdy je potřeba SF
- kontroly, že vlastnost neprošla jen prázdně
- pravidla pro opravu, šablona záznamu a kritéria dokončení
- malý příklad `FairLock` s očekávanými výsledky

Projekt zatím neobsahuje žádnou TLA+ specifikaci, takže postup je obecný. `FairLock` jsem v TLC nespouštěl. Kontrola, zda tu je Node a Java, byla zamítnuta, takže jejich dostupnost neznám.

## Co našlo hledání
Skilleto běželo v režimu `quick`, protože jde o malý projekt. Bez souhlasu s `npx skills` jsem použil jedno webové hledání a čtení zdrojů, celkem asi 12 stránek z 15.

| Kandidát | Zjištění | Závěr |
| --- | --- | --- |
| [`tlaplus-workbench`](https://skills.sh/younes-io/agent-skills/tlaplus-workbench) | Spouští TLC a chce výslovně uvést fairness. Chybí ale rozbor liveness protipříkladů. V repozitáři byl 1. 4. 2026 odstraněn při přejmenování TLA skillů, katalog ho stále uvádí. | Neinstalovat |
| `tla-check` ze stejného repozitáře | Pravděpodobný nástupce. Jeho `SKILL.md` ani upravený skript jsem nečetl a kontrola by se do limitu nevešla. | Neprověřený tip, riziko `UNKNOWN` |

Ve skriptech staršího skillu se nenašlo stahování ani práce s přihlašovacími údaji. Vyžadují Bash, `jq`, Javu a `tla2tools.jar`; na Windows nejsou ověřené. Pro nástupce tato zjištění automaticky neplatí.

## Další krok
**Mám prověřit `tla-check`, jen čtením na webu?** Vyšel bych z commitu `5b6c98c324f2d3e5286b2a8ca6a9ed8ef430390a` a přečetl celý skill včetně skriptů, zhruba 5–6 dalších stránek. Souhlas s npm ani s instalací k tomu není potřeba.

Pokud skill obstojí, předložím přesný příkaz s připnutou verzí a cílem jen v tomto projektu. O souhlas se spuštěním CLI a s instalací požádám výslovně a zvlášť.

Sources: [younes-io na skills.sh](https://skills.sh/younes-io), [tlaplus-workbench](https://skills.sh/younes-io/agent-skills/tlaplus-workbench), [prohlédnutá verze SKILL.md](https://raw.githubusercontent.com/younes-io/agent-skills/d2b3ce7ef7b1680be22926f6383a8bfa05eba525/skills/tlaplus-workbench/SKILL.md)