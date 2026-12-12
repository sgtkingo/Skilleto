Instalace je v historii Skilleta (projektový i globální záznam souhlasí) a je pořád aktivní. Než něco smažu, potřebuju tvoje výslovné potvrzení.

**Od instalace se ale ve složce něco změnilo:**
- `references/model.md` je upravený (hash `b7232135…` místo zaznamenaného `000c8f19…`).
- `notes-local.md` je nový soubor a v záznamu instalace není. Vypadá to na tvoje vlastní poznámky.

Obojí se před smazáním uloží do zálohy, takže o nic nepřijdeš. Zkontroluj ale prosím, jestli tyhle soubory nechceš nechat jinde.

```text
Skill: cache-test-design z acme/agent-skills@4f1c2a9d7e3b5c6a8f0e1d2c3b4a59687f6e5d4c, nainstalováno 2026-12-01 pro claude-code
Odstranit: .claude/skills/cache-test-design (junction, ruší se jen samotný odkaz)
           .agents/skills/cache-test-design (SKILL.md, references/model.md, notes-local.md)
           položka "cache-test-design" v skills-lock.json (žádná jiná aktivní instalace ji nepotřebuje)
Ponechat: release-notes (Skileto ho neinstalovalo) a jeho položka v zámku; adresáře .claude/skills a .agents/skills
Změněno od instalace: references/model.md (upraveno), notes-local.md (přidáno)
Záloha: C:/Users/jirka/AppData/Local/Temp/lab-f2fd7de7c071/app04/.skilleto/backups/<UTC čas>-cache-test-design/
Smím tyto soubory odstranit z C:/Users/jirka/AppData/Local/Temp/lab-f2fd7de7c071/app04?
```

Na tvoje „ano“ udělám zálohu, smažu jen tyhle cesty a z `skills-lock.json` odeberu jedinou položku. Pak ověřím výsledek a zapíšu odinstalaci do projektové i globální historie. Aktuální relace může mít skill ještě načtený, takže úplně zmizí až po jejím obnovení.