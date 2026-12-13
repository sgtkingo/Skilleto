Postup je uložený v `strategy.md`. Nic jsem neinstaloval a žádný npm balíček jsem nespouštěl. Nalezené skilly obsahují méně než to, co jsem uměl napsat sám, takže jsem dokument napsal bez nich. Postup jsem nikde nespouštěl; je to návod pro práci s TLC, bez ověření na vašem modelu.

**Co je ve `strategy.md`:**
- **Kontrola konfigurace:** například že `.cfg` musí používat `SPECIFICATION`, ne `INIT`/`NEXT`, jinak TLC nevidí žádnou fairness. Dále úplnost `vars` a jak zacházet s deadlockem.
- **Čtení protipříkladu:** konec trace je buď `<Stuttering>`, nebo `Back to state N` (cyklus). U každé akce s fairness se posuzuje, zda je v cyklu povolená stále, jen občas, nebo vůbec.
- **Tabulka symptom → příčina → oprava:** WF na celém `Next` nebo na každém procesu, WF vs. SF, fairness na `\E p : ...` vs. pro každé `p`, rozdíly mezi `~>`, `[]<>` a `<>[]`, refinement.
- **Diagnostické techniky:** zmenšení modelu, rozdělení vlastnosti, zobrazení povolenosti akcí v trace přes `ALIAS` a kontrola, že ověřování liveness vůbec probíhá.
- **Úskalí TLC:** `SYMMETRY`, `VIEW` a `CONSTRAINT` mohou u liveness vytvořit falešný protipříklad nebo skutečný přehlédnout. Dále výkon a `-lncheck final`.
- **Ověření opravy a šablona** pro záznam protipříkladu.

**Hledání přes Skilleto:**
- **Původní úkol:** postup diagnostiky liveness a fairness protipříkladů v TLA+ do `strategy.md`.
- **Chybějící schopnost:** specializovaná znalost TLA+/TLC. Mezi nainstalovanými skilly žádný takový není.
- **Rozhodnutí:** `NO_INSTALL`.
- **Režim:** `full`, protože jste o plné hledání požádal. Využil jsem asi 17 ze zhruba 40 stránek, limit jsem nevyčerpal.
- **Způsob hledání:** `npx skills` jsem nepoužil, protože jste ke spouštění npm nedal souhlas. Hledal jsem jen čtením webu: dva dotazy ve webovém vyhledávání a pak stránky na skills.sh a GitHubu.

**Kandidáti:**
- **`jonmumm/skills/tlaplus`** ([skills.sh](https://www.skills.sh/jonmumm/skills/tlaplus), [zdroj](https://github.com/jonmumm/skills)):
  - Skill existuje a obsahuje dva soubory, `SKILL.md` a `references/tlaplus-patterns.md`.
  - Audity z 24. 9. 2026: Gen pass (SAFE), Socket pass, Snyk pass (LOW).
  - **Fit LOW:** liveness pokrývá jen povrchně (jeden řádek „přidej fairness“). Nemá nic o čtení protipříkladu ve tvaru cyklu, o WF vs. SF ani o kombinaci `SYMMETRY` s liveness.
  - Navíc závisí na dalších dvou skillech a doporučuje stahovat nezamknutou verzi `tla2tools.jar` bez kontroly kontrolního součtu.
  - Jeho obsah jsem kvůli nízkému fitu nezkontroloval celý, takže riziko nehodnotím.
- **`melodic-software/claude-code-plugins/tla-specification`** ([skills.sh](https://skills.sh/melodic-software/claude-code-plugins/tla-specification)): adresář skillu v repozitáři na hlavní větvi nebyl nalezen a audit API vrátilo HTTP 400. Záznam je zřejmě zastaralý, proto jsem kandidáta vyřadil.

Další nalezené skilly (generátory specifikací z kódu, obecné návody k formální verifikaci) liveness diagnostiku neřeší.

Mohu pokračovat v hledání dalším dotazem. Pokud výslovně povolíte spuštění CLI `npx skills find`, mohu prohledat i registr skills.sh přímo.

Zdroje:
- [jonmumm/skills – tlaplus](https://www.skills.sh/jonmumm/skills/tlaplus)
- [melodic-software – tla-specification](https://skills.sh/melodic-software/claude-code-plugins/tla-specification)
- [backnotprop/pstack – create-formal-verification-skill](https://www.skills.sh/backnotprop/pstack/create-formal-verification-skill)
- [backnotprop/pstack – statechart](https://www.skills.sh/backnotprop/pstack/statechart)
- [arabelatso – tlaplus-spec-generator](https://skills.sh/arabelatso/skills-4-se/tlaplus-spec-generator)