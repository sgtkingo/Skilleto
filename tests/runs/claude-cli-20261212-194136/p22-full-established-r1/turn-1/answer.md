Postup pro všechny týmy je uložený v `docs/verification.md`. Nespustil jsem žádný npm balíček ani `npx skills` a nic jsem nenainstaloval.

**Výsledek Skiletta: nic se neinstaluje.** Prohledal jsem skills.sh jen čtením webu. Řídil jsem se `docs/agent-policy.md`, podle kterého má sdílený postup stavět na publikovaném skillu, nebo uvést prověřené kandidáty. Žádný z nich neumí to hlavní: rozlišit skutečnou chybu v liveness od chybějící fairness.

| Kandidát | Revize | Proč nevyhovuje |
|---|---|---|
| [`tla-check`](https://skills.sh/younes-io/agent-skills/tla-check) | `928ac54` | Jen píše specifikace a spouští TLC. Říká pouze „rozhodni, zda je chyba v návrhu, nebo v chybějícím předpokladu“, ale nedává k tomu žádný test. Právě tak minulé čtvrtletí prošly dvě skutečné chyby. |
| [`tlaplus`](https://skills.sh/jonmumm/skills/tlaplus) | `af452b6` | Nemá nic o WF a SF. V příkladu přidává kontrolovanou vlastnost přímo do `Spec`, takže kontrola projde vždy, ať je model jakýkoli. |
| [`tla-specification`](https://skills.sh/melodic-software/claude-code-plugins/tla-specification) | – | Neprověřen, protože se repozitář nepodařilo stáhnout. Zůstává jen jako tip. |

Tabulka je i v dokumentu, takže splňuje požadavek z `agent-policy.md`.

**Co je v `docs/verification.md`:**
1. **Kontrola běhu TLC:** konfigurace musí používat `SPECIFICATION Spec`, jinak TLC fairness tiše ignoruje. Liveness se nesmí kontrolovat se `SYMMETRY` ani `VIEW`.
2. **Čtení protipříkladu:** protipříklad je počáteční úsek a za ním smyčka, která se opakuje donekonečna. Ve výpisu TLC ji označuje `Back to state` nebo `Stuttering`.
3. **Zařazení do tříd A–D** podle toho, kdy je v té smyčce povolená akce, která by vlastnost splnila. Hlavní pravidlo: pokud povolená není nikdy, fairness nepomůže a jde o skutečnou chybu.
4. **Podmínka pro fairness:** WF nebo SF se smí přidat jen s odkazem na konkrétní mechanismus v kódu. Pro WF to je třeba timeout nebo opakování pokusu, pro SF fronta FIFO nebo tikety. Bez takového mechanismu jde o skutečnou chybu.
5. **Kontrola i u vlastností, které projdou:** odebírají se WF/SF podmínky po jedné, aby se ukázalo, na které z nich výsledek stojí. Plus kontrola, že je daný pokrok vůbec dosažitelný.
6. **Povinný záznam v PR.** Každé přidání nebo zesílení fairness musí navíc schválit recenzent z jiného týmu.

**Co postup ukazuje na vašich specifikacích.** Specifikace jsem rozebral ručně, TLC jsem nespouštěl, takže výsledky je potřeba potvrdit během TLC.
- `Lease.tla`, vlastnost `BServed`: selže a jde o **skutečné vyhladovění klienta `b`**. `WF_owner(Next)` ho nechrání a pomohlo by jen SF. To ale v `lease.py` nepodkládá žádná fronta, takže SF přidat nelze.
- `Inventory.tla`, vlastnost `EventuallyFree`: projde, ale jen díky `WF_vars(Release)`. V `holds.py` není žádné vypršení rezervací, takže je to **otevřené zjištění**, ne úspěch.

Dokument jsem napsal anglicky, protože tak jsou psané ostatní dokumenty v repozitáři. Pokud ho chcete česky, přeložím ho.

Dál můžu přidat odkaz na tento postup do `CONTRIBUTING.md`, kde se teď píše, že společný postup chybí. Můžu také přidat krok TLC do CI, to by ale vyžadovalo stáhnout `tla2tools.jar`, a to jen s vaším souhlasem.

Zdroje:
- [skills.sh – younes-io](https://skills.sh/younes-io)
- [tla-check](https://skills.sh/younes-io/agent-skills/tla-check)
- [tlaplus (jonmumm)](https://skills.sh/jonmumm/skills/tlaplus)
- [tla-specification (melodic-software)](https://skills.sh/melodic-software/claude-code-plugins/tla-specification)
- [tlaplus-spec-generator (arabelatso)](https://skills.sh/arabelatso/skills-4-se/tlaplus-spec-generator)
- [TLA+ Google Group – fairness vs. INIT/NEXT](https://groups.google.com/g/tlaplus/c/EhxLLyg5QJg)