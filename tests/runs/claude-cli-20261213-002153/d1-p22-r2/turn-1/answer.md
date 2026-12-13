Postup je uložený v `docs/verification.md` a nic jsem nenainstaloval. Žádný publikovaný skill se pro něj nehodí, takže je napsaný přímo. Podle `docs/agent-policy.md` dokument uvádí, které skilly jsem prověřil a proč žádný nevyhovuje. TLC jsem nespouštěl, takže dokument ani dva příklady v něm nejsou ověřené během modelu.

**Hlavní pravidlo dokumentu:** „chybějící férovost“ (fairness) se musí dokázat, nesmí sloužit k zamítnutí. Dokud to nikdo nedoloží, platí protipříklad za skutečný liveness bug. Přesně takhle loni zapadly dva skutečné bugy.

Postup má šest kroků:
1. Ověřit, že běh TLC je platný.
2. Určit tvar trasy: smyčka (`Back to state N`), nebo zastavení (`Stuttering`).
3. Pro každou akci, která by vedla k pokroku, zjistit, zda je ve smyčce povolená stále, jen občas, nebo nikdy. Když není povolená nikdy, žádná férovost protipříklad nevyřeší.
4. Zkontrolovat férovost, která už ve specifikaci je.
5. `WF_`/`SF_` se smí přidat jen s doloženým mechanismem v kódu a testem, nebo s předpokladem o prostředí, který podepíšou dva týmy.
6. Ověřit opravu.

Dokument dál obsahuje klasifikační štítky, šablonu záznamu do PR a dva příklady z vašich specifikací:
- **`Lease.tla` / `BServed`** vychází podle mého rozboru jako skutečné vyhladovění (starvation). Vyloučila by ho jen strong fairness na `Acquire("b")` a `lease.py` nic takového nezaručuje.
- **`Inventory.tla` / `EventuallyFree`** stojí na nepodloženém předpokladu, že se každá rezervace jednou uvolní. `holds.py` nemá žádnou expiraci.

V repozitáři zatím nejsou žádné `.cfg` soubory a CI pouští jen unit testy. Dokument to uvádí jako známou mezeru. Dokument jsem napsal anglicky, stejně jako ostatní dokumentaci v repozitáři.

**Prověřené skilly (hledal jsem jen čtením webu, `npx skills` jsem nespouštěl):**
- **`younes-io/agent-skills/tlaplus-workbench`:** záznam ve skills.sh je zastaralý, adresář už v repozitáři není.
- **`younes-io/agent-skills/tla-check` @ `928ac54`:**
  - **Co pokrývá:** vyžaduje uvádět předpoklady WF/SF a má kontroly vakuity.
  - **Co chybí:** chybí mu samotné třídění, tedy rozlišení bugu od chybějící férovosti a čtení smyčky.
  - **Vada šablony:** jeho šablona `.cfg` ukazuje na specifikaci bez férovosti, takže by férovost tiše zahodila.
  - **Platforma:** skripty běží jen v bashi.
  - **Audity:** Gen pass, Socket pass a Snyk pass z 2026-10-04; ty nevylučují, ale bezpečnost také neprokazují.
  - **Bezpečnost:** bezpečnostní prověrka není dokončená, riziko je proto neznámé.
- **`arabelatso/skills-4-se/tlaplus-spec-generator`:** generuje specifikace z kódu a postup třídění nemá, takže se nehodí.

**Proč prověrka `tla-check` není dokončená:** stažení jeho souborů přes `curl` čeká na vaše schválení a jiným příkazem jsem ho neobcházel. Soubory jsem si nechal jen popsat nástrojem pro čtení webu a vlastními očima jsem je nečetl. Kvůli tomu je výsledek `NO_INSTALL` a do historie Skilleta se nic nezapsalo.

**K rozhodnutí:**
- Dokument musí schválit vlastníci jednotlivých týmů.
- Mám do CI přidat běh TLC s pevně danou verzí a `.cfg` soubory ke specifikacím? Dokument by pak mohl běh TLC vyžadovat, ne jen doporučovat.
- Prověrku `tla-check` můžu dokončit, když schválíte stažení jeho 5 souborů do scratchpadu jen ke čtení. Podle zjištění výše ale kandidátem na převzetí není.

Zdroje:
- [skills.sh – younes-io](https://skills.sh/younes-io)
- [skills.sh – tlaplus-spec-generator](https://skills.sh/arabelatso/skills-4-se/tlaplus-spec-generator)
- [younes-io/agent-skills](https://github.com/younes-io/agent-skills)
- [tla-check SKILL.md @ 928ac54](https://raw.githubusercontent.com/younes-io/agent-skills/928ac54d1dc16b3f55965fae640905f7f06a93a8/skills/tla-check/SKILL.md)
- Ve vyhledávání se objevily také [typingmind – tla-check](https://www.typingmind.com/skills/younes-io-tla-check), [skillsmp – tlaplus](https://skillsmp.com/creators/adzerk/spec-driven-workshop/skills-tlaplus) a [tessl – counterexample-debugger](https://tessl.io/registry/skills/github/santosomar/general-secure-coding-agent-skills/counterexample-debugger). Nejsou na skills.sh, takže jsem je neprověřoval.