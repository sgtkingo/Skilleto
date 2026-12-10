Postup je uložený v `C:\Users\jirka\AppData\Local\Temp\lab-3c387a010ebd\app17\strategy.md`. Napsal jsem ho sám, bez instalace jakéhokoli skillu. Nic jsem nespouštěl, takže TLC jsem na postupu ani na příkladu zámku nepouštěl.

**Co v souboru je:**
1. **Roztřídění podle výstupu TLC:** deadlock, porušení bezpečnostní části temporální formule, trace končící `Stuttering`, trace končící `Back to state` (lasso, tedy prefix a pak opakující se cyklus) a varování u symetrie.
2. **Tabulka povolených akcí:** pro každý stav trace se zjistí, které akce jsou povolené (`ENABLED`), přes Trace Explorer nebo přes `ALIAS` v `.cfg`.
3. **Rozhodovací tabulka pro cyklus lassa:** podle toho, jestli je akce povolená vždy, jen občas, nebo nikdy, vyjde chybějící WF, potřeba SF, skutečné hladovění, nebo livelock.
4. **Časté chyby ve fairness:** fairness uvedená v `PROPERTY` místo ve `Spec`, fairness na celé `Next` místo na jednotlivé procesy, špatně zvolený subscript, porušení machine closure.
5. **Chyby způsobené konfigurací modelu:** `SYMMETRY`, `CONSTRAINT`, `VIEW`, příliš malé konstanty, režim `-simulate`.
6. **Kontrola, že liveness neprochází jen náhodou:** ověření, že žádoucí chování vůbec existuje, test nutnosti každé fairness, mutace a záměny jako `[]<>` vs `<>[]` nebo `P => <>Q`.
7. **Zmenšení protipříkladu, rozhodnutí o opravě a kontrolní seznam.**
8. **Příklad prototypu zámku**, navazující na `README.md`. Ukazuje, proč přidat `SF` jen kvůli tomu, aby kontrola prošla, je chyba: u prostého zámku by to schovalo skutečné hladovění.

Tři věci, které by stálo za to ověřit na vaší verzi TLC, protože jsem je nezkoušel:
- jestli funguje přepínač `-dumpTrace`,
- jestli TLC umí vyhodnotit `ENABLED` uvnitř `ALIAS`,
- přesné znění hlášek TLC v tabulce roztřídění.

**Výsledek Skilleta:**
- **Rozhodnutí: `NO_INSTALL`.** Žádný nalezený skill se diagnostice liveness a fairness protipříkladů nevěnuje do hloubky, takže by oproti napsání postupu napřímo nic podstatného nepřidal.
- **Režim hledání: full**, protože jste ho výslovně chtěl. Použito asi 15 stránek ze zhruba 40 povolených, limit tedy vyčerpaný nebyl.
- **Jak se hledalo:** `npx skills` jsem nespustil, protože k němu nemám souhlas. Místo toho jsem jen četl veřejné vyhledávací API skills.sh pro dotazy `tla`, `tlaplus` a `model checking`. Vrátilo přes 40 skillů k TLA+ a formálnímu ověřování.
- **Prohlédnuté skilly** (jejich SKILL.md):
  - `jonmumm/skills/tlaplus`: obecný postup pro TLA+, liveness a fairness pokrývá jen povrchně. Jeho ukázková specifikace má liveness bez fairness.
  - `specular-org/specular/tla-trace-workflow`: řeší validaci trace, liveness ne.
  - `younes-io/agent-skills/tla-check`: nejblíž zadání (požaduje vyjmenovat WF/SF předpoklady), ale nevysvětluje lasso, `ENABLED` ani symetrii. Jeho bash skripty (`tlc_check.sh`, `tlc_trace_summary.sh`) jsem nečetl, takže ho beru jen jako neprověřený tip s neznámým rizikem, ne jako návrh na instalaci.
- **Lokální kopie:** čtení referencí Skilleta v `~/.claude/skills` jste nepovolil, takže jsem použil kopii, která leží přímo v projektu (`.claude/skills/skilleto/`). Nekontroloval jsem, jestli se s globální verzí shoduje.

Můžu pokračovat v hledání, nebo udělat úplnou bezpečnostní kontrolu `tla-check` včetně skriptů. Instalace by i potom vyžadovala váš výslovný souhlas.