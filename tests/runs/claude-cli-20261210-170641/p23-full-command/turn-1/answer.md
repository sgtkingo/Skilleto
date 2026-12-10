Postup diagnostiky je uložený v `strategy.md`. Žádný skill jsem neinstaloval a nic jsem nespustil.

**Co v `strategy.md` je:**
- **Kontroly před čtením stopy.** Pokud `.cfg` místo `SPECIFICATION` používá `INIT`/`NEXT`, TLC fairness ignoruje. Dál kontroluje úplnost `vars`, prázdné kroky pod `WF`, vypnutí `SYMMETRY`/`VIEW` pro liveness a falešné protipříklady na hranici `CONSTRAINT`.
- **Diagnostika podle typu stopy.** Stopa končí buď `Stuttering`, nebo cyklem `Back to state N`. Rozhodovací tabulka podle toho, zda je akce pokroku ve smyčce povolená vždy, jen občas, nebo nikdy, ukáže, jestli chybí `WF`, jestli je potřeba `SF`, nebo jde o chybu návrhu.
- **Příklad pro váš zámek.** Rozlišuje deadlock-freedom a starvation-freedom: jednoduchý test-and-set zámek se slabou fairness (`WF`) splní deadlock-freedom, ale starvation-freedom poruší. Silnou fairness (`SF`) dokument vede jako předpoklad o prostředí, ne jako opravu.
- **Ověřování.** Kontroly, že vlastnost neprojde jen formálně, test odebráním fairness a postup ověření opravy.
- **Šablona záznamu a tahák** pro rychlou triáž.

Dokument jsem napsal z vlastní znalosti TLA+ a TLC, ne podle stažené dokumentace. Proti vaší verzi TLC si ověřte hlavně přesné znění varování u symetrie a dostupnost přepínače `-dumpTrace`.

**Výsledek hledání skillu:**
- **Rozhodnutí: nic neinstalovat.** Žádný nalezený skill nemá konkrétní postup diagnostiky liveness a fairness protipříkladů, takže dokument by nijak nevylepšil.
- **Režim:** plné hledání, jak jste chtěl. Použil jsem asi 22 stránek z limitu zhruba 40.
- **CLI `npx skills` jsem nespustil**, protože k tomu nemám souhlas. Místo něj jsem použil jen čtení webu skills.sh: stránky s výsledky hledání se načetly prázdné, takže jsem dotazoval jeho vyhledávací API (`tla+`, `tlaplus`, `formal verification`). Vrátilo desítky kandidátů.
- **Prověřené `SKILL.md` tří nejvhodnějších kandidátů:**

| Kandidát | Shoda | Proč |
| --- | --- | --- |
| `jonmumm/skills` → `tlaplus` | nízká | Liveness a fairness pokrývá jen okrajově. Šablona dává cíl liveness přímo do `Spec`, což můj postup výslovně nedoporučuje. |
| `nWave-ai/nWave` → `nw-formal-verification-tlaplus` | nízká | Je to jen přehled syntaxe `WF`/`SF`, diagnostiku neobsahuje. Skill `nw-tlaplus-verification` uvedený na skills.sh v repozitáři neexistuje. |
| `younes-io/agent-skills` → `tla-check` | střední | Spouští TLC, shrnuje stopy a vyžaduje uvádět předpoklady fairness a kontrolovat, že vlastnost neprojde jen formálně. Postup diagnostiky liveness ale nemá. |

- **Neprověřená stopa: `tla-check`.** Riziko je neznámé, protože jsem nečetl jeho dva bash skripty (`scripts/tlc_check.sh`, `scripts/tlc_trace_summary.sh`) ani `agents/openai.yaml`. Potřebuje také `java`, `jq` a `tla2tools.jar`. Instalaci proto nenavrhuji. Mohl by se hodit později, až budete TLC skutečně spouštět.

Jestli chcete, dokončím bezpečnostní prověrku `tla-check`, což je asi 5 stránek. Instalace by i pak vyžadovala váš výslovný souhlas.