Revizi jsem uložil do [review.md](./review.md).

**Kritické zjištění:** Model dovoluje rezervovat jeden kus dvakrát. Po čtyřech krocích klesne zásoba na −1, čímž poruší invariant `Safety`.

Dokument obsahuje protipříklad, návrh opravy, důkaz bezpečnosti a postup ověření živosti a férovosti v TLC. Opravu jsem prověřil lokálně v Pythonu. TLC jsem nespouštěl.

Nic jsem neinstaloval ani neměnil v původním modelu.

Skilleto · NO_INSTALL — quick ~3/15. Pro revizi postačily dostupné nástroje.
Audit [tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) — registr uvádí tři úspěšné audity, úplná kontrola zdrojů nebyla dostupná.