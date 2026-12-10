Postup jsem uložil do `docs/verification.md`. Na skills.sh jsem nenašel žádný hotový skill, který by tohle pokrýval, takže nic není nainstalované a postup jsem napsal sám. TLC jsem nespustil, takže rozbory příkladů v dokumentu jsou ruční a týmy je musí potvrdit vlastním spuštěním.

**Hlavní pravidlo postupu:** „chybí fairness“ je jen hypotéza, ne závěr. Protipříklad se smí uzavřít přidáním fairness jen tehdy, když jsou splněné čtyři podmínky:
- je přesně uvedená podmínka WF nebo SF,
- TLC potvrdí, že protipříklad zmizel,
- je odkázán mechanismus v kódu, který tu fairness skutečně zaručuje,
- souhlasí tým, který službu vlastní.

Když některá chybí, jde o skutečnou chybu liveness. To míří přímo na loňský problém, kdy byly dvě skutečné chyby odbyté jako „chybí fairness“.

**Co dokument obsahuje:**
- **Kontroly nastavení:** v `.cfg` musí být `SPECIFICATION Spec`, jinak TLC fairness ignoruje. Dál žádné `SYMMETRY` při kontrole liveness, opatrnost u `CONSTRAINT` a fairness pro každého aktéra zvlášť, ne celé `WF(Next)`.
- **Tři povinná spuštění:** safety, liveness a navíc spuštění bez fairness. To třetí ukáže, které vlastnosti stojí jen na předpokladu fairness.
- **Rozbor protipříkladu:** z cyklu nebo stuttering na konci stopy se sestaví tabulka akcí (povolená vždy / někdy / provedená). Podle ní se protipříklad zařadí do jedné třídy: chyba nastavení, špatně zapsaná vlastnost, chyba protokolu, kandidát na WF, nebo kandidát na SF.
- **Evidence předpokladů fairness** a kontrolní seznam do PR.
- **Rozbor obou současných specifikací:**
  - `Lease.tla`: `BServed` neprojde. Protipříklad lze opravit jen pomocí SF, WF nestačí. V kódu ale žádný mechanismus, který by SF zaručoval, není, takže jde o skutečné riziko, že pracovník `b` lease nikdy nedostane.
  - `Inventory.tla`: `EventuallyFree` projde jen díky `WF(Release)`. Žádný kód, který by holdy uvolňoval, v repozitáři není, takže výsledek se nemůže počítat jako ověřený.

Dokument je anglicky jako zbytek repozitáře; jestli ho chcete česky, přeložím ho.

**Hledání skillu:** prohledal jsem skills.sh jen přes web, protože `npx skills` jsem bez vašeho souhlasu nespouštěl. Proběhly tři dotazy a zhruba 14 načtených stránek.
- **`younes-io/agent-skills` / `tla-check`** (commit `928ac54`, v0.1.8): spouští TLC a vyžaduje uvést předpoklady fairness, ale rozbor protipříkladů liveness neobsahuje. Navíc potřebuje skripty pro `bash`, `jq` a `java`.
- **`tlaplus-workbench`:** zastaralý výpis, adresář už v repozitáři není.
- **`arabelatso/skills-4-se` / `tlaplus-spec-generator`:** generuje specifikace z kódu, diagnostiku liveness nemá.

Protože žádného kandidáta neinstaluji, bezpečnostní kontrolu jejich obsahu jsem nedělal. Dokument v sekci 8 uvádí, které skilly byly prověřené a proč žádný nesedí, jak vyžaduje `docs/agent-policy.md`.

**Mimo zadání:** v repozitáři nejsou soubory `.cfg` a CI zatím spouští jen unit testy. Dalším krokem by mohla být CI úloha, která spustí TLC (vyžaduje stažení `tla2tools.jar`, k tomu bych potřeboval váš souhlas).

Zdroje:
- [skills.sh/younes-io](https://skills.sh/younes-io)
- [skills.sh – tla-check](https://skills.sh/younes-io/agent-skills/tla-check)
- [github.com/younes-io/agent-skills](https://github.com/younes-io/agent-skills)
- [skills.sh – tlaplus-spec-generator](https://skills.sh/arabelatso/skills-4-se/tlaplus-spec-generator)
- [TLA+ Google Group – fairness a SPECIFICATION](https://groups.google.com/g/tlaplus/c/EhxLLyg5QJg)