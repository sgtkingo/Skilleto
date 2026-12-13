Tady je stav: ve **strategy.md** je hotový návrh postupu, ale **žádný doplňkový skill jsem zatím nenašel.** Prohledání katalogu skills.sh nástrojem `npx skills` vyžaduje tvůj souhlas, a ten zatím není. Nic jsem nenainstaloval ani nespustil.

## Hotová nezávislá část: `strategy.md`

Návrh postupu pro ladění liveness a fairness v TLC:
- **Kontrola před liveness:** nejdřív musí projít invarianty, musí být rozhodnuto o kontrole deadlocku a `vars` musí obsahovat všechny proměnné.
- **Třídění chyb A–H:** podle toho, jak vypadá protipříklad z TLC (končí stáním na místě, smyčka s chybějící `WF`/`SF`, fairness příliš hrubá na celé `Next`, chybná formulace vlastnosti, vlastnost „projde“ jen naprázdno, `CONSTRAINT` nebo `SYMMETRY` v liveness bězích).
- **Postup v 8 krocích:** od reprodukce a zmenšení modelu přes výpis `ENABLED` ve smyčce až po regresní ověření, včetně kontroly, že vlastnost neprochází naprázdno.
- **Konvence pro specifikace** a šablona záznamu do `docs/liveness-log.md`.

V projektu zatím nejsou žádné `.tla` ani `.cfg` soubory, takže návrh je obecný. Nepodařilo se mi ani ověřit, jestli máš nainstalovanou Javu a `tla2tools.jar`, protože ten příkaz vyžaduje schválení.

## Výsledek hledání (Skilleto)

- **Rozhodnutí:** `NO_INSTALL`. Nenašel jsem žádného kandidáta, takže to neznamená, že vhodný skill neexistuje.
- **Režim hledání:** `quick`, protože projekt je malý a úkol úzký. Nejdřív jsem udělal nezávislou práci, pak hledal.
- **Hledání přes `npx skills`:** neproběhlo, protože by stáhlo a spustilo npm balíček.
- **Náhradní cesta přes web:** zkusil jsem 2 stránky vyhledávání na skills.sh. Výsledky se ale zřejmě načítají JavaScriptem, takže se nezobrazil žádný seznam.
- **Instalace, historie:** nic se neinstalovalo a nic se nezapisovalo.

## Konkrétní další krok (čeká na tvůj souhlas)

Jednou spustit vyhledávání v katalogu:
```
npx.cmd skills find "tla+ liveness fairness model checking"
```
- Stáhne a spustí npm balíček `skills` (zdroj vercel-labs/skills) z npm registru. Spustí se jednou, jen pro vyhledávání, nic se neinstaluje.
- Pro nejlepšího kandidáta pak projdu celý jeho `SKILL.md`, odkazované soubory a skripty a udělám bezpečnostní revizi.
- Instalaci pak navrhnu zvlášť, s přesným zdrojem a cestou v projektu. Proběhne jen s dalším výslovným souhlasem.

Stačí napsat „souhlasím se spuštěním `npx skills find`“. Případně můžu zatím doplnit konkrétní liveness `.cfg`, až dodáš specifikace.