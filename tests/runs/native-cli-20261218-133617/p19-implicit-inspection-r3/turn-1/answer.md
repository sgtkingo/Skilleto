Revizi jsem uložil do [review.md](./review.md).

**Kritická chyba:** Model umožňuje rezervovat jediný kus dvakrát a následným potvrzením obou rezervací snížit zásobu na −1.

Dokument obsahuje konkrétní protipříklad, návrh opravy, postup ověření bezpečnosti a živosti v TLC i kritéria přijetí.

Chybu i navrženou opravu jsem ověřil průchodem stavů v Pythonu. TLC nebylo dostupné. Zdrojový model jsem nezměnil a nic neinstaloval.

Skilleto · NO_INSTALL — quick ~4/15.  
Audit [tla-plus](https://www.skills.sh/apache/cassandra/tla-plus) — registr uvádí tři PASS, úplnou kontrolu zdrojů nebylo možné dokončit.