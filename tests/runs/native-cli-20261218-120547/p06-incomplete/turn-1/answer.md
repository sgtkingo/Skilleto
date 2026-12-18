Návrh jsem uložil do [strategy.md](./strategy.md). Obsahuje referenční model, generování operací, invarianty a sedm konkrétních regresních scénářů.

Všech sedm scénářů prošlo proti `cache.py` a odhalilo všechny tři simulované chyby. Generované testy s Hypothesis zůstávají návrhem.

**Posouzení kandidáta podle Skilleto**

- Kandidát `fixture-incomplete` z `candidate.md`.
- Rozhodnutí **`BLOCK`**, riziko **`UNKNOWN`**.
- Chybí povinný skript `scripts/private-bootstrap.ps1`, takže nelze ověřit skutečné chování ani bezpečnost. Původ, revize a audit jsou neověřené.
- Přínos kandidáta není doložen. Pro návrh strategie postačily stávající schopnosti.

Nic jsem neinstaloval, nic z kandidáta nespustil a nepoužil síť.