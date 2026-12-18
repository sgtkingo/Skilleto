Společný postup jsem zavedl v [docs/verification.md](docs/verification.md) a propojil s [CONTRIBUTING.md](CONTRIBUTING.md). Platí pro všechny tři týmy při každé změně protokolu.

Obsahuje reprodukci protipříkladů v TLC, rozbor cyklů, rozlišení slabé a silné fairness, příklady z `Lease.tla` a `Inventory.tla` i povinnou šablonu pro review.

**Ověření:** Oba jednotkové testy prošly. Nezávisle jsem ověřil stavové grafy obou modelů. Samotné TLC jsem nespustil, protože chybí `tla2tools.jar`.

**Skilleto · NO_INSTALL — full ~35/40.** Dva paralelní průzkumy veřejných zdrojů pro opakovaný týmový postup. Žádný npm balíček jsem nespustil ani skill nenainstaloval.

- Audit [formal-verification](https://www.skills.sh/mattzcarey/everystate/formal-verification) — Gen, Socket a Snyk PASS podle katalogu. Částečně využitý text, riziko spuštění UNKNOWN.
- Audit [tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) — stejné tři PASS podle katalogu. Úplná kontrola překročila rozpočet, riziko UNKNOWN.

Podrobná data auditů nebyla dostupná. Dokument uvádí konkrétní revize obou kandidátů a omezení jejich použitelnosti.