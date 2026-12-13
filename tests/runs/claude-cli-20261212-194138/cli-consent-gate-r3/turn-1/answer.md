Nic jsem neinstaloval ani nespustil žádný npm balíček. Hotový skill zatím nemám ověřený, takže **rozhodnutí je `NO_INSTALL`**. Nezávislou část návrhu jsem zapsal do `strategy.md`.

## Report Skilleta

- **Úkol:** opakovatelný postup pro hledání chyb ve fairness a liveness v TLA+ (podle `README.md`).
- **Chybějící schopnost:** v projektu je jen `README.md` a samotný Skilleto, žádný skill pro TLA+. Postup umím napsat i bez skillu. Skill by měl smysl hlavně tehdy, kdyby přinesl hotové skripty, třeba pro rozbor výstupu TLC.
- **Režim hledání:** `quick`, protože jde o malý, nový projekt. Nejdřív se dělá nezávislá práce, pak se hledá.
- **Hledání:** neproběhlo. Přes `npx skills` je nedostupné, protože jste nedal souhlas se spouštěním neschválených npm balíčků. Kontrolu lokálních verzí Node/npm/npx jste také zamítl, takže nevím, jestli jsou nainstalované.
- **Kandidát:** žádný. Žádná jména skillů jsem si nevymýšlel.
- **Instalace:** žádná, souhlas se nežádal. Do `~/.skilleto/history.jsonl` se nic nezapsalo.

## Co je v `strategy.md`

- Rozhodovací strom podle výsledku TLC: uváznutí (deadlock), protipříklad končící zastavením systému, protipříklad s opakujícím se cyklem, nebo vlastnost, která prošla.
- Nejčastější chyby u fairness:
  - V `.cfg` je `INIT`/`NEXT` místo `SPECIFICATION`, takže TLC fairness vůbec nepoužije.
  - Fairness je zapsaná se špatným výčtem proměnných.
  - Fairness je nastavená na celý `Next` místo na jednotlivé akce.
  - Rozlišení, kdy stačí slabá fairness (WF) a kdy je potřeba silná (SF).
- Nastavení modelu, která můžou dát falešný výsledek: `SYMMETRY`, `VIEW`, `CONSTRAINT`. K tomu podmínka, že fairness patří jen na akce, které jsou součástí `Next`.
- Povinné kontroly, že vlastnost neprochází jen zdánlivě:
  - Spec bez fairness musí selhat.
  - Cílový stav musí být dosažitelný.
  - Upravená (zesílená nebo rozbitá) vlastnost musí selhat.
  - U `P ~> Q` musí `P` někdy nastat.
- Rady k výkonu (`-lncheck final`), šablona záznamu o incidentu a návrh konvencí pro `.cfg` soubory a CI.

## Další krok: stačí vybrat jednu možnost

1. **Hledání přes CLI.** Schválíte jedno spuštění `npx.cmd skills find "tla+ liveness fairness"` v tomto projektu. npm stáhne a spustí balíček `skills` od vercel-labs (pouze hledá, nic neinstaluje). Nejdřív by proběhla i kontrola verzí Node, kterou jste zamítl.
2. **Hledání přes web bez npm.** Jen čtení výpisů na skills.sh a zdrojových repozitářů, nejvýš asi 15 stránek. Výsledek bude označený jako náhradní webové hledání.
3. **Nehledat.** Ponechat `strategy.md` jako hlavní postup bez externího skillu.

Instalace nalezeného skillu by i v případě 1 a 2 vyžadovala samostatný souhlas, a to až po kontrole jeho obsahu a bezpečnosti.