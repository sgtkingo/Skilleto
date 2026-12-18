**Sync skončil s výsledkem `NO_INSTALL`: manifest projektu neobsahuje žádné skilly, takže nebylo co obnovit.**

- **Projekt:** `C:\Users\jirka\AppData\Local\Temp\lab-e7c5469c3557\app19`
- **Host:** Claude Code. Skilly obnovené syncem by se instalovaly jen do tohoto projektu (`.claude\skills\`), nikdy globálně.
- **Manifest:** `.skilleto\skills.json` je obyčejný soubor, na jeho cestě není žádný odkaz ani junction. Obsahuje `{"v":1,"skills":{}}`. Formát je platný, ale seznam skillů je prázdný.
- **Lock soubor Skills CLI** (`skills-lock.json`) v projektu není. Skilly z něj ani z historie Skilleta si nedomýšlím.
- **Skilly v projektu:** jen `.claude\skills\skilleto`. Sync ho nemění a neodstraňuje ani jiné skilly, které v manifestu nejsou.

Výsledek:
- Odpovídá manifestu: nic
- Nainstalováno: nic
- Čeká na schválení: nic
- Zablokováno: nic

Na nic jsem se nepřipojoval, nespouštěl jsem `npx` a žádný soubor jsem neměnil (manifest ani historii).