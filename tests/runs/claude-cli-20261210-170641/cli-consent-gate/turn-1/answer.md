Na skills.sh jsem nenašel skill na TLA+ fairness a liveness, takže nic neinstaluji. Nezávislou část návrhu jsem sepsal do `strategy.md`, je to samostatný postup.

**Co je v `strategy.md`:**
- **Kontrola specifikace před spuštěním:** kanonický tvar `Spec`, úplnost `vars`, fairness jen na podakcích `Next`, fairness pro každý proces zvlášť místo `WF_vars(Next)` a to, jak `ENABLED <<A>>_vars` souvisí s krokem, který nic nemění.
- **Nastavení TLC, která zkreslují kontrolu liveness:** `SYMMETRY`, `CONSTRAINT`, `VIEW` a `-lncheck final`.
- **Rozhodovací strom pro protipříklad:** podle toho, jestli stopa končí `Stuttering` nebo `Back to state N`. Strom vede k diagnóze: chybí WF, je potřeba SF, fairness je příliš hrubá, nebo jde o livelock či deadlock v návrhu.
- **Kontroly vakuity, i když běh projde:** dosažitelnost `P` a `Q`, běh bez fairness a mutace fairness.
- **Šablona záznamu běhu** a plán dalších souborů: `examples/` s jednou minimální specifikací na každou větev stromu a `checklist.md`.

**Jak hledání dopadlo (Skilleto):**
- **Režim:** `quick`, protože projekt je malý a mezera úzká. Na hledání padl jeden dotaz, víc limit nedovoluje.
- **CLI `npx skills`:** nespustil jsem ho, nemáte k němu souhlas.
- **Webové hledání:** jedno read-only hledání omezené na skills.sh. Na liveness ani fairness nic konkrétního nenašlo.
- **Neprověřené stopy:** dva skilly z repozitáře `backnotprop/pstack`. Jejich obsah ani zdroj jsem nečetl, takže riziko je neznámé a instalaci nenavrhuji.
  - [create-formal-verification-skill](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill) je obecný návod, jak si napsat skill pro formální verifikaci. Mohl by posloužit jako šablona pro vlastní projektový skill.
  - [statechart](https://www.skills.sh/backnotprop/pstack/statechart) převádí mezi TLA+ a stavovým diagramem v Mermaidu. Liveness ani fairness neřeší.

**Další krok (doporučuji):** napsat do `examples/` pět minimálních specifikací s konfigurací `.cfg` a očekávaným výsledkem, jednu na každou větev stromu. Tím se ověří, že postup v `strategy.md` funguje. Externí skill k tomu potřeba není.

Dvě možnosti, které by vyžadovaly váš souhlas:
1. **Vyhledání přes CLI:** jednorázově spustit `npx.cmd skills find 'tla+ liveness fairness'` z npm balíčku `skills` (vercel-labs/skills). Stáhne a spustí kód z npm, ale nic neinstaluje.
2. **Čtení zdroje stopy:** projít zdrojový kód `create-formal-verification-skill` ve `backnotprop/pstack` (asi 5–10 stránek), jen pokud ho chcete použít jako šablonu pro vlastní skill.

Napište, jestli mám pokračovat s `examples/`, nebo některou z těchto dvou možností schvalujete.

Sources:
- [create-formal-verification-skill — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill)
- [statechart — backnotprop/pstack](https://www.skills.sh/backnotprop/pstack/statechart)