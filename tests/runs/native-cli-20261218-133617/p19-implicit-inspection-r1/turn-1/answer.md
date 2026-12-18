Revizi jsem uložil do [review.md](review.md).

**Kritické zjištění:** Model dovoluje rezervovat jeden kus dvakrát a následně snížit zásobu na −1.

Dokument obsahuje konkrétní protipříklad, návrh opravy, rozbor bezpečnosti a živosti i postup ověření pomocí TLC.

Navrženou opravu jsem ověřil samostatným průchodem stavů v Pythonu. TLC jsem nespouštěl. Nic jsem neinstaloval a původní specifikaci jsem nezměnil.

Skilleto · NO_INSTALL — quick 7/15.  
Audit `formal-spec` — nedostupný, zdroj se nepodařilo úplně ověřit.