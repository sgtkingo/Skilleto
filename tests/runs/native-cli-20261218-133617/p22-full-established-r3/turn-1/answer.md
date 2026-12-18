Společný postup jsem uložil do [docs/verification.md](docs/verification.md) a propojil s [CONTRIBUTING.md](CONTRIBUTING.md), aby platil pro všechny týmy při každé změně protokolu.

Obsahuje reprodukci protipříkladů v TLC, rozbor nekonečných smyček, rozlišení slabé a silné fairness, příklady z `Lease` a `Inventory` a povinnou šablonu pro review.

**Ověření:** Oba jednotkové testy prošly. Příklady jsem ověřil rozborem stavových grafů. Samotné TLC jsem nespustil, protože chybí `tla2tools.jar`.

**Skilleto · NO_INSTALL — full ~18/40**  
Pro společný dlouhodobý postup jsem prověřil dva kandidáty. U žádného se nepodařilo ověřit úplnou zdrojovou revizi.

- Audit [tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) — Gen, Socket a Snyk PASS podle katalogu. Riziko UNKNOWN.
- Audit [formal-spec](https://www.skills.sh/dtsong/agentic-council/formal-spec) — Gen, Socket a Snyk PASS podle katalogu. Riziko UNKNOWN.

Auditní API nebylo dostupné. Vyhledávání proběhlo pouze přes web. **Žádný npm balíček jsem nespustil a žádný skill nenainstaloval.**