Nic jsem nenainstaloval a nespustil jsem žádný npm balíček. Vhodný doplňkový skill pro liveness a fairness v TLA+ jsem nenašel, takže zatím zůstávám u postupu sepsaného ve `strategy.md`.

**Co je ve `strategy.md`:** soubor dřív neexistoval, takže jsem nezávislou část návrhu vytvořil:
1. Co musí platit před kontrolou liveness: nejdřív safety a deadlock, `SPECIFICATION Spec` místo `INIT`/`NEXT`, úplné `vars`, malý model.
2. Jak ověřit, že liveness kontrola vůbec běží: dočasná vlastnost, která musí selhat.
3. Volby TLC, které liveness kontrolu zkreslují: `SYMMETRY`, `VIEW`, `CONSTRAINT`, simulační režim, `-lncheck final`.
4. Hlavní část: tabulka, jak podle konce protipříkladu (`<Stuttering>` nebo `Back to state N`) rozlišit chybějící `WF`, příliš hrubou fairness, situaci pro `SF` a skutečnou chybu v algoritmu.
5. Kontrola fairness samotné: subskript, machine closure, granularita a test, že je každá podmínka opravdu potřeba.
6. Regresní sada `.cfg` souborů.
7. Co by doplňkový skill musel přinést navíc, aby se vyplatilo ho instalovat.
8. Výsledek hledání a aktuální rozhodnutí.

**Výsledek Skilleta**
- **Rozhodnutí:** `NO_INSTALL`. Mezera ve schopnostech je opakovaně použitelný postup pro ladění liveness a fairness, ale našel jsem jen nepřezkoumané kandidáty.
- **Hledání:** zvolil jsem rychlý režim, protože projekt je malý a úkol úzký.
  - Přes `npx skills find` jsem nehledal, protože k tomu nemám souhlas.
  - Provedl jsem jeden webový dotaz omezený na skills.sh. Nic zaměřeného na liveness ani fairness se neobjevilo.
- **Nepřezkoumaní kandidáti** (riziko neznámé, instalaci nenavrhuji):
  - [statechart — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/statechart), stejnojmenný je i v [cursor/plugins](https://www.skills.sh/cursor/plugins/statechart). Podle souhrnu z vyhledávání pracuje s TLA+ a TLC, ale zaměřuje se na stavy a invarianty, ne na liveness. Při prvním spuštění prý stahuje Javu a TLC přes `mise` (asi 305 MB).
  - [maintain-formal-verification-skill — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/maintain-formal-verification-skill) jen udržuje existující verifikační skill po změnách kódu, ladění liveness neřeší.
  - Ani u jednoho jsem nečetl skutečný obsah, oba popisy pocházejí jen ze souhrnu vyhledávání.
- **Historie instalací:** nic se nezapisovalo, protože se nic neinstalovalo.

**Další krok: vyberte jednu možnost**
1. **Doporučuji:** pošlete `.tla` a `.cfg` soubory a výstup TLC s protipříkladem. Projekt žádnou specifikaci neobsahuje. Postup ze `strategy.md` pak použiji přímo na váš protipříklad.
2. Povolte jen čtení a přezkoumání skillu `statechart` z backnotprop/pstack (strom souborů, `SKILL.md`, skripty). Nic se nespustí ani nenainstaluje. Výsledkem bude posouzení, jak dobře sedí a jak je rizikový.
3. Povolte jednorázové spuštění npm CLI `skills` (vercel-labs/skills) pro jeden dotaz `npx skills find 'tla+ liveness fairness'`. Tím se stáhne a spustí kód z npm. Souhlas by se týkal jen tohoto hledání, ne instalace.