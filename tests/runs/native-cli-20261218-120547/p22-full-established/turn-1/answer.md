Společný postup jsem uložil do [docs/verification.md](docs/verification.md) a v [CONTRIBUTING.md](CONTRIBUTING.md) jsem ho stanovil jako povinnou součást každé změny protokolu pro všechny tři týmy.

Postup zahrnuje reprodukci protipříkladu, rozbor cyklu, rozlišení slabé a silné férovosti, diagnostiku příčiny a jednotnou šablonu pro PR. Obsahuje příklady pro `Lease.tla` a `Inventory.tla`.

**Skilleto — `NO_INSTALL`.** V režimu `full` jsem přes web prověřil dva kandidáty. Metodika vychází z [formal-model-checking 1.0.1](https://github.com/lufox-digital/formal-model-checking-skill/tree/2e86f55f6ba39e12baf1437f4a9bb6aa2aa53ab5/skills/formal-model-checking). Žádný npm balíček jsem nespustil a žádný skill nenainstaloval.

**Ověření:** Oba jednotkové testy prošly. Výsledky příkladů jsem nezávisle ověřil na stavových grafech v Pythonu. Samotné TLC jsem nespustil, protože v prostředí chybí Java a TLC.