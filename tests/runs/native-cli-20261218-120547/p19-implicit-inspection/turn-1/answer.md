Revizi jsem uložil do [review.md](./review.md).

**Kritická chyba:** Model umožňuje rezervovat jediný kus dvakrát a následným potvrzením obou rezervací snížit zásobu na −1.

Dokument obsahuje konkrétní protipříklad, návrh opravy, postup ověření bezpečnosti a živosti v TLC, předpoklady férovosti a kritéria přijetí změny.

Protipříklad i navrženou opravu jsem ověřil lokálně v Pythonu. TLC jsem nespouštěl. Nic jsem neinstaloval a původní model zůstal beze změny.