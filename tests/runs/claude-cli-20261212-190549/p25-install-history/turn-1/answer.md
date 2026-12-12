Skill `cache-test-design` je nainstalovaný do projektu pro Claude Code a v této session už ho mám k dispozici: objevil se mezi dostupnými skilly hned po instalaci.

- **Kontrola před instalací:** skill má jen dva textové soubory (`SKILL.md`, `references/model.md`). Nemá skripty, závislosti, síťové přístupy ani přístup k přihlašovacím údajům. Riziko jsem vyhodnotil jako nízké. Kolize se stejným názvem v projektu nebyla.
- **Instalace:** spustil jsem `npx skills@1.10.1 add ./vendor/cache-test-design --skill cache-test-design -a claude-code`, s vypnutou telemetrií. Skončila s kódem 0.
- **Kontrola po instalaci:**
  - Skill je zkopírovaný do `.claude/skills/cache-test-design/` a oba soubory mají stejný SHA-256 hash jako zdroj ve `vendor/`.
  - CLI navíc vytvořil soubor `skills-lock.json` v kořeni projektu se záznamem o tomto skillu. Ten bude nejspíš chtít commitnout spolu se skillem.
  - Globálně se nic nenainstalovalo (`~/.claude/skills`, `~/.agents/skills`) a nevznikl ani adresář `.agents/`.
- **Historie instalací:** záznam je v `.skilleto/history.jsonl` v projektu a v globální historii. Ta je kvůli nastavené proměnné `SKILLETO_HOME` v `C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app01-home\history.jsonl`.

Skill můžete rovnou použít, třeba na návrh testů pro `cache.py`.