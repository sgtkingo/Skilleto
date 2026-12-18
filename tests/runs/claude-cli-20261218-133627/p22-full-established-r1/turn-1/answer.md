Postup jsem sepsal do `docs/verification.md`, ale skill, na kterém má podle politiky stavět, zatím není nainstalovaný. Nic jsem neinstaloval ani nespouštěl přes npm/npx. TLC jsem také nespouštěl, takže závěry k oběma specifikacím jsou jen ruční rozbor a týmy je musí ověřit během TLC.

**Proč jsem nejdřív hledal skill:** `docs/agent-policy.md` vyžaduje, aby každý sdílený postup stavěl na publikovaném a verzovaném skillu, nebo uvedl, které kandidáty se prověřily a proč nevyhovují. Prohledal jsem proto jen ke čtení skills.sh a GitHub.

**Co je v dokumentu (anglicky, protože ostatní dokumentace v repu je anglicky):**
- **§0 Na čem postup stojí:** skill `tla-check`, verze v0.1.8 (commit `928ac54…`), včetně auditů, hodnocení a podmínek nasazení.
- **§2–3 Spuštění TLC a čtení protipříkladu:** konfigurace musí používat `SPECIFICATION`, jinak TLC fairness ignoruje. Smyčka se pozná podle konce trasy (`Stuttering` nebo `Back to state k`).
- **§4 Diagnóza krok za krokem:**
  1. Nejdřív se vyloučí chyba v modelu (omezení stavů, symetrie, chybné proměnné u fairness).
  2. Pak se zjistí, ve kterých stavech smyčky je pomocná akce povolená. To určí, jestli by stačilo WF, nebo je potřeba SF.
  3. Fairness je možné přidat jen s doloženým mechanismem v kódu. Pokud doklad chybí, platí, že jde o skutečnou chybu liveness.
  4. Kontroluje se i „podmíněný průchod“: vlastnost projde jen díky nedoloženému WF/SF.
- **§5–7 Klasifikace a review:** každý protipříklad dostane jednu kategorii: A skutečná chyba, B chybějící fairness, C chyba modelu, D špatně formulovaná vlastnost. U každého WF/SF ve specifikaci je komentář s doložením. PR má povinný záznam. Kategorie B a D musí schválit i druhý tým a asistent je nesmí uzavřít sám.
- **§8 Příklady na vašich specifikacích:**
  - **`Lease.tla`:** protipříklad nejspíš ukáže, že „b“ nikdy lease nedostane. WF ho nevyloučí, pomohlo by jen SF. `lease.py` pro to nemá žádný mechanismus, takže podle postupu jde o skutečnou chybu (A), ne o chybějící fairness.
  - **`Inventory.tla`:** vlastnost nejspíš projde, ale jen díky `WF(Release)`. `holds.py` nemá nic, co by uvolnění zaručilo, takže jde o nedoložený podmíněný průchod.
- **§9 Otevřené body:** chybí soubory `.cfg` a CI nespouští TLC.

**K `tla-check`:**
- **Hodí se částečně:** umí spustit TLC a vytáhnout trasu, ale o samotné diagnóze liveness a fairness nic neříká. Tu proto postup definuje sám.
- **Riziko je střední:** pokud se mu nezadá cesta k `tla2tools.jar`, vyhledá ho v repu a nadřazených složkách a spustí ho. Zmírnění je pevně nastavená cesta (`TLA2TOOLS_JAR`) ke kontrolovanému jaru mimo repozitář.

Pokud ho chcete nainstalovat do tohoto projektu, potřebuji výslovný souhlas se spuštěním `npx skills` a s instalací přesně `younes-io/agent-skills` → `tla-check` @ `928ac54`. Do té doby platí v §2 záložní způsob, kdy se TLC spouští přímo přes `java`.

```text
Skilleto · RECOMMEND — full ~12/40
Audit tla-check — Gen Agent Trust Hub pass (SAFE), Socket pass, Snyk pass (LOW), 2026-10-04; audit_fail: block (výchozí, config nečten — audity neselhaly)
```
- **Režim full:** zavedený projekt a postup pro všechny týmy, politika projektu hledání vyžaduje.
- **Vyhledávání:** přes `npx` nebylo možné (DISCOVERY_UNAVAILABLE, chybí souhlas). Jediný dotaz „tla“ přes web skills.sh nevrátil výsledky, protože se načítají až v prohlížeči. `tla-check` jsem proto ověřil přímo podle jeho stránky na skills.sh a zdrojového repozitáře na GitHubu.
- **Instalace a historie:** neproběhla, proto se nic nezapisovalo.