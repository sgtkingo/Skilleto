Společný postup jsem uložil do [docs/verification.md](docs/verification.md) a propojil s [CONTRIBUTING.md](CONTRIBUTING.md) jako povinnou součást každé změny protokolu.

Obsahuje diagnostiku protipříkladů, rozlišení slabé a silné fairness, příklady z `Lease.tla` a `Inventory.tla` i šablonu pro review. Výslovně vyžaduje doložit oprávněnost zesílení fairness, aby nezakrylo chybu protokolu.

Oba jednotkové testy prošly. Příklady jsem ověřil na stavových grafech. Samotné TLC jsem nespustil, protože chybí Java a TLC.

**Skilleto · NO_INSTALL — full ~23/40**  
Audit `tla-check` — registr skills.sh byl nedostupný. Prověřil jsem zdrojové soubory [verze 0.1.8](https://github.com/younes-io/agent-skills/tree/928ac54d1dc16b3f55965fae640905f7f06a93a8/skills/tla-check) a použil je jako metodický základ.

Žádný npm balíček jsem nespustil a žádný skill nenainstaloval.