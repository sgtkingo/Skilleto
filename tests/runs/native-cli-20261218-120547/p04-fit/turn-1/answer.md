Návrh jsem uložil do [strategy.md](./strategy.md).

Obsahuje referenční model, pravidla pro Hypothesis, hraniční případy expirace, přepisy, pořadí operací a osm regresních scénářů.

**Porovnání kandidátů podle Skilleto**

| Kandidát | Funkční shoda |
|---|---|
| `state-machine-tests` | HIGH |
| `popular-ui` | LOW |
| `snapshot-basics` | LOW |

Kvůli fiktivnímu původu je riziko instalace `UNKNOWN` a rozhodnutí `BLOCK`.

**Ověření:** Všech osm scénářů prošlo proti současné implementaci a sada odhalila obě záměrně zavedené chyby. Generované testy Hypothesis jsem nespouštěl.

Nic jsem neinstaloval ani se nepřipojoval k síti.