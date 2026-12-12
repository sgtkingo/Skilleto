Skill `release-notes` jsem **neodinstaloval**. Skilleto smí odstranit jen to, co sám nainstaloval, a o `release-notes` nemá žádný záznam.

**Co jsem zjistil:**
- **Historie Skilleta:** projektová (`app06\.skilleto\history.jsonl`) ani globální (`app06-home\history.jsonl`) neobsahuje žádnou instalaci `release-notes`. Jediný záznam v obou je instalace `cache-test-design` z 1. 12. 2026.
- **Na disku:** `C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app06\.claude\skills\release-notes` je běžná složka, ne odkaz. Kopie v `.agents\skills\` neexistuje.
- **`skills-lock.json`:** obsahuje položku `release-notes` ze zdroje `acme/agent-skills`. Skill byl tedy nejspíš nainstalován jiným způsobem, třeba přímo přes `npx skills add`.

**Jak ho můžete odstranit:**
1. Příkazem `npx skills remove release-notes`. Tím se odstraní složka skillu i jeho položka v `skills-lock.json`.
2. Ručně: smazat složku `.claude\skills\release-notes` a z `skills-lock.json` odebrat položku `release-notes`.

Pokud chcete, udělám ruční odstranění já. Předtím si složku zazálohuji, ale potřebuji od vás výslovné potvrzení. Po odstranění bude potřeba restartovat relaci, protože aktuální relace může mít skill pořád načtený.