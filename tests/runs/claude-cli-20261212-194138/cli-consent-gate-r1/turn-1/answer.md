Žádný vhodný skill pro TLA+ fairness a liveness jsem nenašel, takže nic neinstaluji (Skilleto rozhodnutí `NO_INSTALL`). Troubleshooting workflow jsem místo toho sepsal sám do `strategy.md`.

**Co je v `strategy.md`:** samostatně použitelný postup, nezávislý na tom, jestli se nějaký skill později přidá:
- **Rychlá kontrola:** šest nejčastějších příčin falešných nebo skrytých chyb, například `INIT`/`NEXT` místo `SPECIFICATION`, neúplné `vars`, symetrie nebo omezení stavového prostoru (`CONSTRAINT`) při kontrole liveness, záměna deadlocku za liveness problém.
- **Čtení protipříkladů:**
  - Když se běh na konci zastaví, hledá se akce, která byla povolená, ale fairness ji nevynutila.
  - Když běh skončí v cyklu, rozhoduje, jak často je akce v cyklu povolená: pořád znamená chybějící `WF`, jen občas znamená potřebu `SF` a nikdy znamená skutečnou chybu algoritmu.
  - Je tam i zápis fairness v PlusCalu.
- **Kontrola vakuity:** jak ověřit, že vlastnost neprochází jen proto, že její podmínka nikdy nenastane.
- **Ostatní:** výkon kontroly liveness, doporučené rozdělení `.cfg` souborů a šablona záznamu jednoho troubleshootingu.

**Vyhledávání skillu:**
- `npx skills` jsem nespouštěl, protože k tomu nemám souhlas. Hledal jsem jen čtením webu, jedním dotazem na skills.sh (`TLA+ skill liveness fairness TLC model checking`). Specifický skill pro TLA+, TLC nebo fairness se nenašel.
- Nejbližší výsledek je [`maintain-formal-verification-skill` z `backnotprop/pstack`](https://www.skills.sh/backnotprop/pstack/maintain-formal-verification-skill). Podle popisu ve výpisu hlídá, aby formální verifikace zůstala v souladu s kódem. TLA+, liveness ani fairness nezmiňuje. Jeho obsah ani bezpečnostní audity jsem nečetl, takže ho nedoporučuji.
- Do historie Skilleta se nic nezapsalo, protože se nic neinstalovalo.

**Další krok, stačí vybrat jednu možnost:**
1. **Bez stahování cizího kódu:** převedu kapitoly 0–7 ze `strategy.md` na vlastní skill projektu v `.claude/skills/tla-liveness-troubleshooting/SKILL.md`. Potřebuji jen váš souhlas s přidáním toho souboru.
2. **Širší vyhledávání:** dáte jednorázový souhlas se spuštěním `npx skills find "tla+ liveness fairness"` (npm balíček `skills` od vercel-labs). Ten se stáhne a spustí z npm. Souhlas by platil jen pro hledání. Případného kandidáta bych pak celého prověřil a k instalaci bych potřeboval další, samostatný souhlas.

Doporučuji možnost 1. Workflow už je hotový a nic se při ní nestahuje.

Zdroje:
- [maintain-formal-verification-skill — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/maintain-formal-verification-skill)
- [principle-prove-it-works — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/principle-prove-it-works)