Postup jsem napsal do `strategy.md`. Plné hledání skillu nic vhodného nenašlo, takže jsem nic neinstaloval a postup je z mých vlastních znalostí.

**Obsah `strategy.md`:**
- **Rychlé roztřídění chyb z TLC (model checker pro TLA+):** rozliší porušení bezpečnosti (safety), zablokování (deadlock) a dva tvary protipříkladu pro liveness: trace končící stavem, kde systém navždy stojí (`Stuttering`), a trace končící smyčkou (`Back to state N`).
- **Časté konfigurační chyby, které vyrábějí falešné nálezy:**
  - `INIT`/`NEXT` místo `SPECIFICATION`, kdy se fairness vůbec neuplatní;
  - neúplné `vars`;
  - vlastnost zadaná jako `INVARIANT` místo `PROPERTY`.
- **Úprava výpisu přes `ALIAS`:** u každého stavu je vidět, které akce jsou v tu chvíli povolené (`ENABLED`).
- **Rozhodovací tabulka pro smyčky:** podle toho, jestli je akce povolená ve všech stavech smyčky, jen v některých, nebo nikdy, určí, zda chybí slabá fairness (WF), je potřeba silná fairness (SF), nebo jde o skutečné hladovění procesu. Součástí jsou typické chyby:
  - `WF_vars(Next)` je příliš slabé;
  - záleží, jestli je kvantifikátor uvnitř, nebo vně fairness;
  - rozdíl WF a SF u zámků;
  - fairness přidaná v modelu, kterou skutečná implementace negarantuje.
- **Odhalení chyb samotného modelu:** `CONSTRAINT`, `SYMMETRY` a `VIEW` mohou u liveness vytvořit falešný protipříklad nebo skutečnou chybu skrýt.
- **Kontrola formulace vlastnosti:** pro zámek odliší „někdo se dostane k zámku“ (deadlock-freedom) a „každý se k němu dostane“ (starvation-freedom). Ověří taky, že vlastnost něco skutečně kontroluje: dočasný `INVARIANT ~P` musí selhat a úmyslně vložená chyba se musí projevit.
- **Kontrolní seznam postupu a šablona** pro záznam každého protipříkladu.

**Průběh Skilleto (plné hledání):**
- **Bez `npx`:** CLI `npx skills` jsem nespouštěl, protože jste k tomu nedal souhlas. Místo toho jsem jen četl veřejné stránky: vyhledávací rozhraní skills.sh (dotazy `tla` a `model checking`) a soubory `SKILL.md` na GitHubu. Celkem asi 15 načtených stránek z limitu 40.
- **Prověřené TLA+ skilly:**
  - `younes-io/agent-skills` → `tla-check`: obecně spouští TLC a fairness jen krátce zmiňuje.
  - `jonmumm/skills` → `tlaplus`: liveness pokrývá minimálně. Navíc stahuje `tla2tools.jar` přes curl a chce upravovat `CLAUDE.md`.
  - `tlaplus/agentskills` → `tlaplus-from-source`: vytváří specifikace ze zdrojového kódu, protipříklady neřeší.
- **Výsledek:** žádný z nich nepokrývá rozbor protipříkladů pro liveness a fairness. Všechny tři mají pro tento úkol nízkou shodu, proto rozhodnutí `NO_INSTALL`. Nic jsem nenainstaloval ani nespustil a záznam do historie Skilleto nebyl potřeba.

Pokud do projektu přidáte konkrétní `.tla` a `.cfg` zámku a výpis z TLC, projdu podle tohoto postupu konkrétní protipříklad.