**BLOCK – synchronizace zastavena.**

- **Projekt:** `p36-sync-invalid`
- **Hostitel:** Codex
- **Blokovaný skill:** `cache-test-design`

Manifest `.skilleto/skills.json` obsahuje neplatnou cestu `../outside`, která směřuje mimo zdrojový repozitář.

Skilleto vyžaduje bezpečnou relativní cestu. Obnovené skilly by zůstaly pouze v tomto projektu.

Nebyla použita síť ani `npx`. Nic jsem nenainstaloval a žádné soubory jsem nezměnil.