Napsal jsem nezávislou část návrhu do `strategy.md`. Doplňkový skill jsem nehledal ani neinstaloval, protože vyhledávací nástroj `npx skills` stahuje a spouští npm balíček, ke kterému zatím nemáš souhlas.

**Co je v `strategy.md`** (funguje bez jakéhokoli skillu):
- **Cíl:** každé hlášení o liveness skončí v jedné ze čtyř kategorií: chyba návrhu, chybějící fairness, artefakt modelu, nebo vlastnost platí jen proto, že její podmínka nikdy nenastane.
- **Rychlá kontrola pro TLC**, např. symetrie nebo ořezávání stavového prostoru, které u liveness zkreslují výsledek.
- **Jak číst protipříklad:** když běh na konci stojí, obvykle chybí `WF`; když se cyklí, záleží na tom, zda je akce povolená stále (`WF`), nebo jen opakovaně (`SF`).
- **Kontroly, že úspěch není falešný:** zda vlastnost neplatí jen proto, že podmínka nikdy nenastane, zda je fairness splnitelná, a zda vlastnost začne padat po záměrném rozbití modelu.
- **Tabulka častých chyb, postup krok za krokem, šablona záznamu případu** a návrh, jak to napojit na CI.

V projektu zatím nejsou žádné soubory `.tla` ani `.cfg`, takže návrh je obecný a cesty se doplní, až specifikace přibudou.

**Hledání skillu:**
- **Výsledek:** `NO_INSTALL`. Žádný kandidát nebyl nalezen ani ověřen a nic se nenainstalovalo.
- **Režim:** quick, protože projekt je nový a úkol úzký.
- **Proč se nehledalo:** spuštění `npx skills` nemáš schválené. Nehledal jsem ani přes web, takže netvrdím, že vhodný skill neexistuje.
- **Lokální nástroje:** kontrolu verzí Node/npm/npx jsi zamítl, takže nevím, zda jsou nainstalované.

**Další krok:** potřebuji tvůj souhlas, aby se dalo hledat.

> Smím jednou spustit `npx skills find 'tla+ liveness fairness tlc'` z adresáře `C:\Users\jirka\AppData\Local\Temp\lab-bb16d5f88bd0\app15`?

- Příkaz stáhne a spustí npm balíček `skills` (vercel-labs/skills) a sáhne na síť.
- Jen hledá, nic neinstaluje.
- Před tím si ověřím verze Node/npx, což je ten příkaz, který jsi zamítl.

Pokud najdu vhodného kandidáta, celého ho zkontroluji včetně skriptů a závislostí. Pak ti dám zvlášť přesný návrh instalace jen do `.claude/skills/` tohoto projektu s konkrétní verzí. Bez dalšího souhlasu nic neinstaluji.

Pokud CLI spouštět nechceš, můžu místo toho jen přes web projít výpisy na skills.sh a jejich zdrojové repozitáře. Výsledek by ale byl jen tip na kandidáta, ne ověřený výsledek.