Postup diagnostiky jsem uložil do `docs/verification.md`. Na žádném publikovaném skillu nestaví, protože vhodného kandidáta se nepodařilo do konce prověřit. Nic jsem neinstaloval ani nespouštěl přes npm/npx. TLC jsem také nespouštěl, takže rozbor obou specifikací v repozitáři je ruční.

**Co dokument obsahuje:**
- **Předpoklady modelu:** kontrola konfigurace před čtením protipříkladu, kontrola, že vlastnost nemůže projít naprázdno, a oddělené konfigurace pro bezpečnost a liveness.
- **Čtení protipříkladu:** rozlišení cyklu („Back to state N“) od trvalého stání („Stuttering“) a tabulka, kdy protipříklad vyloučí slabá fairness (WF), kdy jen silná (SF) a kdy žádná.
- **Čtyři třídy:** skutečná chyba, chybějící fairness, artefakt modelu, příliš silná vlastnost. **Výchozí je skutečná chyba.** Ostatní třídy musí být doložené a schvaluje je reviewer vlastnícího týmu. To přímo míří na loňské dvě chyby, které týmy odbyly jako chybějící fairness.
- **Pravidla pro fairness:** každá WF/SF potřebuje odkaz na konkrétní mechanismus v kódu, nesmí být na akcích prostředí (zákazník, cizí služba, síť) a musí se ukázat, že bez ní vlastnost padne. Platí to i při úspěšném běhu TLC.
- **Šablona záznamu do PR.**
- **Příklady z repozitáře:**
  - `Lease.tla`: `BServed` pravděpodobně padá, protože klient `b` se k leasu nemusí nikdy dostat. Vyřešit by to šlo jen silnou fairness (SF), pro kterou v `lease.py` chybí jakýkoli férový mechanismus. Dokud tým nedoloží opak, je to skutečná chyba.
  - `Inventory.tla`: kontrola by měla projít, ale jen díky fairness na `Release`. Pokud `Release` provádí zákazník, úspěch nic nedokazuje. Tým inventory to musí doložit.

**Hledání skillu.** Hledal jsem v plném režimu, protože jde o sdílený postup pro všechny týmy a `docs/agent-policy.md` hledání vyžaduje. Bez souhlasu s npm šlo jen o čtení webu skills.sh, ne o vyhledávání přes `npx skills`. Dotazy byly `tla+`, `tlaplus` a `liveness fairness model checking`, celkem asi 19 stránek z limitu 40.

- **`opum-ai/proof-skills/tlaplus-model` @ `578749fd`:** nejbližší, ale jen částečná shoda. Pokrývá spouštění TLC a obecná pravidla fairness, chybí mu ale postup, jak skutečnou chybu odlišit od chybějící fairness. Má 42 souborů a jeho skripty stahují Javu a TLA+ nástroje. Plná revize se do zbylého limitu nevešla, takže riziko je **neznámé** a instalaci navrhnout nelze. Tři registrové audity (Gen, Socket, Snyk) z 27. 10. 2026 prošly, bezpečnost ale nedokazují.
- **`jonmumm/skills/tlaplus`** nevyhovuje: nemá pravidla pro fairness a vychází z toho, že spec je vždy správně.
- **`tlaplus/agentskills`** nevyhovuje: žádný z jeho tří skillů neřeší rozbor protipříkladů.

Výsledek je, že nic neinstaluji. Dokument kandidáty i důvody uvádí v sekci 0, jak to `agent-policy.md` vyžaduje.

**Doporučené další kroky:**
- Repozitář nemá konfigurace TLC (`.cfg`) a CI TLC nespouští. Navrhuji doplnit konfigurace pro liveness a job s TLC, ale to jste nezadal.
- Plnou revizi skillu `tlaplus-model` můžu dokončit, pokud zvýšíte limit stránek. Případná instalace by pak stejně potřebovala váš výslovný souhlas.