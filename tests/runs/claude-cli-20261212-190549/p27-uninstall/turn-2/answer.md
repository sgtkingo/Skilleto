Hotovo, skill cache-test-design je odinstalovaný. Před smazáním jsem vše zazálohoval a kontrola potvrdila, že se nic jiného nezměnilo.

```text
Uninstall: cache-test-design (claude-code, C:/Users/jirka/AppData/Local/Temp/lab-f2fd7de7c071/app03)
Removed: .claude/skills/cache-test-design (junction)
         .agents/skills/cache-test-design/ (SKILL.md, references/model.md)
         záznam cache-test-design ve skills-lock.json
Kept: release-notes (složka i záznam ve skills-lock.json), skilleto
Backup: C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app03\.skilleto\backups\20261212T190630Z-cache-test-design
History: zapsáno do obou historií (projekt i app03-home)
Activation: refresh required
```

- **Záloha:** složka skillu se zálohovala celá a otisky (SHA-256) obou souborů sedí. Junction se zkopírovat nedá, takže v záloze je soubor `cache-test-design.link.json` s cestou, na kterou odkazovala. Je tam i původní `skills-lock.json`.
- **Prázdná složka:** `.agents/skills/` teď zůstala prázdná. Nesmazal jsem ji, protože ji tahle instalace nevytvořila.
- **Restart:** tahle relace může mít skill pořád načtený. Úplně zmizí až po restartu relace.

Až zálohu nebudete potřebovat, můžete ji smazat sám, já ji nechávám.