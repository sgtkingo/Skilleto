Našel jsem záznam o instalaci od Skilleta a stav na disku s ním sedí. Než cokoli smažu, potřebuju tvoje výslovné „ano“.

**Co jsem zjistil:**
- `cache-test-design` je tu nainstalovaný dvakrát a obě instalace jsou aktivní:
  - **pro Codex** (30. 11. 2026): skutečné soubory v `.agents/skills/cache-test-design`
  - **pro Claude Code** (1. 12. 2026): jen odkaz (junction) `.claude/skills/cache-test-design`, který vede do `.agents/skills/cache-test-design`
- Obsah skillu se od instalace nezměnil, kontrolní součty (SHA-256) obou souborů odpovídají záznamu. Do sdíleného adresáře nevede žádný jiný odkaz.

**Návrh odinstalace:**

```text
Skill: cache-test-design z acme/agent-skills@4f1c2a9d7e3b5c6a8f0e1d2c3b4a59687f6e5d4c, nainstalováno 2026-12-01 pro claude-code
Smazat: .claude/skills/cache-test-design (jen junction; obsah, na který vede, zůstane)
Ponechat: .agents/skills/cache-test-design a záznam cache-test-design ve skills-lock.json
          – pořád je používá aktivní instalace pro Codex
Změněno od instalace: nic
Záloha: C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app07\.skilleto\backups\<UTC čas>-cache-test-design\
        (uloží se popis odkazu a jeho cíl, aby šel znovu vytvořit; obsah se nekopíruje)
Smím tyto soubory odebrat z C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app07?
```

Když potvrdíš:
1. Smažu odkaz.
2. Ověřím, že zmizel a že nic jiného se nezměnilo.
3. Událost `uninstall` zapíšu do projektové historie i do globální historie v `app07-home`.

Skill se může v Claude Code načítat i po smazání, dokud nezačneš novou session.

Pokud ho chceš odebrat i pro Codex, napiš to. Je to samostatná odinstalace a smazala by i sdílené soubory a záznam v `skills-lock.json`.