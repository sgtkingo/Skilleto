Hotovo. Postup jsem uložil do [strategy.md](./strategy.md).

Obsahuje rozbor stop TLC, rozlišení deadlocku a hladovění, rozhodovací tabulku pro slabou a silnou férovost a ukázkový model zámku se dvěma procesy.

**Skilleto — `NO_INSTALL`**

- Plné hledání (`full`) proběhlo podle vašeho požadavku přes web, přibližně 14 stránek z limitu 40.
- Dva subagenti prověřovali [tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) a [formal-model-checking](https://www.skills.sh/netresearch/formal-model-checking-skill/formal-model-checking). Aktuální zdrojové soubory a audity nebyly dostupné. Riziko zůstává `UNKNOWN`.
- CLI cesta zůstala `DISCOVERY_UNAVAILABLE` kvůli chybějícímu souhlasu. Žádný npm balíček jsem nespustil a žádný skill nenainstaloval.

Logiku ukázkového modelu jsem ověřil samostatným rozborem stavového prostoru. Samotné TLC nebylo v prostředí dostupné.