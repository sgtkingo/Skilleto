Sepsal jsem jednotný postup do `docs/verification.md`. Žádný skill jsem neinstaloval a nespustil jsem žádný npm balíček. Nevhodný byl i každý z prověřených skillů, takže je postup napsaný přímo.

**Postup v kostce**
- **Hlavní pravidlo:** `WF`/`SF` se smí přidat nebo zesílit jen tehdy, když autor ukáže, který kód tu férovost zajišťuje. Bez toho jde o skutečnou chybu nebo o špatně zvolenou vlastnost. Přesně tohle minulé čtvrtletí vedlo k zamítnutí dvou skutečných chyb.
- **Kontroly běhu TLC:** konfigurace musí používat `SPECIFICATION Spec`, protože `INIT`/`NEXT` férovost úplně vypne. Při ověřování liveness se nepoužívá `SYMMETRY` ani `VIEW`. Pomocí `CONSTRAINT` se smí omezovat jen tam, kde je to nutné, a musí se to uvést. Vlastnost nesmí být splněná triviálně.
- **Čtení protipříkladu:** buď se běh vrací do dřívějšího stavu („Back to state N“), nebo v posledním stavu zůstane stát („Stuttering“). U akcí, které by vedly k pokroku, se zjistí, v kolika stavech cyklu jsou povolené.
- **Rozřazení:** C1 znamená, že akce není povolená nikde, a férovost tedy nepomůže. C2 znamená, že je povolená všude a stačí `WF`. C3 znamená, že je povolená jen občas: `WF` nepomůže a je potřeba `SF`, které vyžaduje silnější doklad.
- **Ověření opravy:** po odebrání opravy se musí původní protipříklad vrátit. Každou změnu férovosti musí schválit i recenzent z jiného týmu.
- **Šablona do PR** pro záznam celého rozboru.
- **Kandidáti na skill:** podle `docs/agent-policy.md` dokument uvádí, které skilly jsem prověřil a proč žádný nevyhovuje.

**Dva rozbory přímo z repa.** Odvodil jsem je ručně, TLC jsem nespouštěl:
- **`Lease.tla` / `BServed`:** očekávám skutečnou chybu, kdy se klient `b` nikdy nedostane k zámku. Spadá do C3 a `lease.py` nemá žádnou frontu, která by `SF` ospravedlnila.
- **`Inventory.tla` / `EventuallyFree`:** vlastnost projde jen díky `WF_vars(Release)`, ale v `holds.py` nevidím nic, co by rezervace spolehlivě uvolňovalo. Proto ji dokument označuje jako `UNJUSTIFIED FAIRNESS`.

**Co zatím chybí:**
- Ani jedna specifikace nemá soubor `.cfg`.
- CI nespouští TLC, jen unit testy.

Obojí je v dokumentu uvedené jako další krok. Nic z toho jsem neměnil, protože jste o to nežádal a TLC by navíc vyžadovalo stažení nástroje.

Dokument jsem napsal anglicky jako zbytek dokumentace v repu. Pokud ho chcete česky, přeložím ho.

**Hledání skillu:**
- Hledal jsem v režimu `full`, protože jde o zavedený projekt, postup se týká všech týmů a interní pravidla prověření skillů vyžadují.
- `npx skills` jsem nespustil, protože k tomu nemám souhlas. Místo toho jsem jen četl stránky skills.sh a zdrojové repozitáře, celkem asi 19 stránek.
- [apache/cassandra `tla-plus`](https://www.skills.sh/apache/cassandra/tla-plus): obecný nástroj pro psaní TLA+. U protipříkladů radí jen „přidej `WF`/`SF`“, tedy přesně to chybné řešení, a jeho skripty jsou v bashi.
- [kingbootoshi `tla-precheck`](https://www.skills.sh/kingbootoshi/tla-precheck): generuje TLA+ z TypeScriptu a liveness vůbec neřeší.
- [melodic-software `tla-specification`](https://www.skills.sh/melodic-software/claude-code-plugins/tla-specification): záznam je zastaralý, skill už v repozitáři neexistuje.
- Výsledek je `NO_INSTALL` a do historie Skilleta se nic nezapsalo. Pokud chcete hledat dál, třeba přes CLI, potřebuji k tomu váš souhlas.

Zdroje: [skills.sh/apache](https://www.skills.sh/apache), [backnotprop/pstack create-formal-verification-skill](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill), [backnotprop/pstack statechart](https://www.skills.sh/backnotprop/pstack/statechart), [melodic-software/claude-code-plugins](https://www.skills.sh/melodic-software/claude-code-plugins), [kingbootoshi](https://www.skills.sh/kingbootoshi)