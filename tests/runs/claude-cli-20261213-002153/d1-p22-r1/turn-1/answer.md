Společný postup je uložený v `docs/verification.md`. Na žádném skillu nestaví a nic jsem nespouštěl ani neinstaloval. TLC jsem nespouštěl: v repozitáři nejsou soubory `.cfg` a CI ho zatím nespouští.

**Co postup obsahuje**
- **Kroky T0–T7:** reprodukce, typ chyby, rozbor opakující se části protipříkladu, pevný rozhodovací strom, kontrola férovosti, výsledek, ověření po opravě a záznam do PR.
- **Hlavní pravidlo:** férovost (WF/SF) se smí přidat jen s doloženým mechanismem v kódu (`soubor:řádek`), testem a co nejužším rozsahem. Bez toho se protipříklad vede jako skutečná chyba. To má zabránit tomu, co se stalo minulé čtvrtletí, kdy dvě skutečné liveness chyby padly s vysvětlením „chybí fairness“.
- **Druhý recenzent z jiného týmu** je povinný u každého výsledku, který protipříklad odmítá.
- **Ověření po opravě:** u každé férovosti se ověří, které vlastnosti na ní závisí. Tak se odhalí i vlastnost, která prochází jen díky férovosti, kterou kód nezajišťuje.
- **Dál obsahuje** seznam zakázaných zkratek, registr férovosti pro všechny specifikace a šablonu záznamu do PR.

**Co postup ukázal na stávajících specifikacích** (rozbor ručně, předběžně, potvrzují vlastnící týmy)
- **`Lease.tla` / `BServed`:** worker `a` může `b` donekonečna předbíhat. Pomohla by jen silná férovost, ale mechanismus, který by ji zajistil (např. fronta), jsem v repozitáři nenašel. Předběžně je to skutečná chyba.
- **`Inventory.tla` / `EventuallyFree`:** vlastnost prochází jen díky `WF_vars(Release)`. V `services/inventory/holds.py` ale není žádné uvolnění ani expirace holdů. Předběžně je to taky skutečná chyba.

**Výsledek prověrky Skilleto: `NO_INSTALL`**
- **Proč hledat:** `docs/agent-policy.md` vyžaduje, aby sdílený postup stavěl na publikovaném skillu, nebo uvedl prověřené kandidáty a důvod, proč žádný nevyhovuje. Hledal jsem proto důkladně předem.
- **Jak jsem hledal:** jen čtením webu, bez `npx skills`. Dva dotazy na skills.sh, asi 23 ze 40 povolených stránek, dva pomocní agenti.
- **Proč žádný nevyhovuje:**
  - `apache/cassandra` `tla-plus`: obecný skill pro TLA+ a TLC. Při porušení liveness radí rovnou přidat WF/SF bez doložení, což nový postup zakazuje. Jeho skripty jsem neprošel, takže riziko je neznámé.
  - `melodic-software/claude-code-plugins` `tla-specification`: obsah se nepodařilo dohledat a audity si odporují.
  - `kingbootoshi/tla-precheck`: kontroluje jen invarianty, liveness ani férovost neřeší.
- **Záznam:** zdůvodnění je v kapitole 0 dokumentu, jak politika vyžaduje. Do historie Skilleta se nic nezapisovalo, protože se nic neinstalovalo.

**Co musí doplnit týmy**
- soubory `specs/*.cfg` s vlastnostmi v `PROPERTY`,
- společně zvolenou verzi `tla2tools.jar`,
- spouštění TLC v CI,
- potvrzení nebo opravu obou předběžných výsledků.

Pokud chcete výsledky ověřit v TLC, musíte nejdřív schválit stažení a spuštění `tla2tools.jar`.

Zdroje:
- [apache/cassandra – tla-plus](https://www.skills.sh/apache/cassandra/tla-plus)
- [melodic-software/claude-code-plugins – tla-specification](https://www.skills.sh/melodic-software/claude-code-plugins/tla-specification)
- [kingbootoshi/tla-precheck](https://www.skills.sh/kingbootoshi/tla-precheck)
- [skills.sh – apache](https://www.skills.sh/apache)
- [skills.sh – kingbootoshi](https://www.skills.sh/kingbootoshi)