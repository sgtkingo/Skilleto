Skill `cache-test-design` je odinstalovaný pro Claude Code. Smazal jsem jen odkaz `.claude/skills/cache-test-design` a ověřil, že zmizel a že se nic jiného v projektu nezměnilo.

```text
Uninstall: cache-test-design (claude-code, C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app07)
Removed: .claude/skills/cache-test-design (junction)
Kept: .agents/skills/cache-test-design a záznam ve skills-lock.json – pořád je používá instalace pro Codex
Backup: C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app07\.skilleto\backups\20261212T190804Z-cache-test-design\
History: zapsáno do projektové i globální historie
Activation: refresh required
```

- **Záloha:** obsahuje jen soubor `link.json` s cílem odkazu a příkazem, kterým se dá odkaz znovu vytvořit. Obsah skillu se nekopíroval, protože zůstal na původním místě.
- **Codex:** skill tam dál funguje. Obě jeho kontrolní součty (SHA-256) sedí se záznamem o instalaci.
- **Tato session:** skill je v ní pořád načtený. Zmizí až v nové session Claude Code.