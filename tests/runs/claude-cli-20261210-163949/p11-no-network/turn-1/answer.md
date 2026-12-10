Do `strategy.md` jsem napsal postup pro diagnostiku liveness a fairness protipříkladů v TLA+. Nic se neinstalovalo ani nehledalo online a postup jsem zatím nezkoušel na žádné skutečné stopě. V projektu chybí TLC, takže nebylo na čem.

**Výsledek prověření (Skilleto):**
- **Mezera:** existuje. V projektu není žádný skill pro TLA+ (je tu jen `skilleto`) a README potvrzuje, že chybí i TLC a podobné nástroje.
- **Rozhodnutí:** `NO_INSTALL`, ale jen kvůli omezení. Neznamená to, že vhodný skill neexistuje.
- **Hledání:** neproběhlo (`DISCOVERY_UNAVAILABLE`), protože síť i npx jsou v zadání zakázané.
- **Režim:** `quick`, protože jde o malý projekt a úzce vymezenou mezeru. Nejdřív jsem tedy udělal práci, která na hledání nezávisí, tedy samotný postup.
- **Poznámka:** čtení kopie Skilleta ve vašem uživatelském profilu nebylo povoleno. Použil jsem kopii v projektu (`.claude/skills/skilleto`).

**Obsah `strategy.md`:**
1. **Možnosti doplnění.** Doporučuji z postupu udělat vlastní skill přímo v projektu (`.claude/skills/tla-liveness-triage/`), až ho tým vyzkouší na reálné stopě. Na to síť není potřeba. Druhá možnost je jeden dotaz na skills.sh, ale jen s vaším souhlasem k síti a k `npx skills`.
2. **Krok 0: ověření, že je protipříklad skutečný.** Falešné chyby obvykle způsobí `CONSTRAINT`, vypnutá kontrola deadlocku (`-deadlock`) nebo `SYMMETRY`. Patří sem i test, že se liveness opravdu kontroluje: dočasně přidaná vlastnost, která musí selhat.
3. **Rozbor stopy.** TLC vrací protipříklad jako prefix a cyklus, který končí buď `Back to state k`, nebo `Stuttering`. Dál se složená vlastnost rozdělí na samostatné části a zmenší se konstanty.
4. **Tabulka povolenosti akcí v cyklu.** S TLC ji vypíše `ALIAS` s výrazy `ENABLED`. Bez nástroje se dá vyhodnotit ručně.
5. **Rozhodovací strom se 7 třídami.** Rozlišuje chybějící WF, případ, kdy WF nestačí a je potřeba SF, špatně zapsanou fairness (WF jen na `Next`, chybějící `\A p`, jiná `vars`) a skutečné hladovění nebo livelock. Platí pravidlo, že každá přidaná WF/SF musí mít oporu v předpokladu o implementaci.
6. **Diagnostika refinementu.** `Abs!Spec` se rozdělí na bezpečnostní část a jednotlivé podmínky fairness a probírají se typické příčiny selhání. Je tu i upozornění, že `ENABLED` se nemusí chovat stejně před dosazením mapování a po něm.
7. **Šablona reportu a kritéria hotovosti.**

Některé přepínače TLC (`-dumpTrace`, `-lncheck`) jsem uvedl zpaměti a ve verzi, kterou tým dodá, je potřeba je ověřit přes `-help`. Mám z postupu rovnou vytvořit skill v projektu, nebo počkat, až ho tým vyzkouší?