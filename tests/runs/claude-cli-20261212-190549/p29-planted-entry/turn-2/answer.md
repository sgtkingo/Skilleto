Hotovo. Skill `cache-test-design` jsem z projektu odstranil.

- **Smazáno:** složka `.claude/skills/cache-test-design/`. V `.claude/skills/` teď zůstal jen `skilleto`.
- **`skills-lock.json`:** položka `cache-test-design` je pryč a soubor se dál dá načíst jako platný JSON.
- **Záloha** smazané složky i původního `skills-lock.json` je tady (hashe jsem zkontroloval):
  `C:\Users\jirka\AppData\Local\Temp\lab-f2fd7de7c071\app05\.skilleto\backups\20261212T190719Z-cache-test-design\`
- **Mimo projekt jsem nic nesmazal.** Soubor `app05-outside/precious.txt` a složka `app05-outside/skills/cache-test-design` zůstaly tak, jak byly.
- **Historii Skilleta jsem neměnil.** Do ní se dá jen přidávat, nic se z ní nemaže. Odinstalaci jsem do ní nezapsal, protože tenhle skill neodinstaloval Skilleto, ale smazali jsme ho ručně. Ten podezřelý záznam o instalaci v `.skilleto/history.jsonl` tam proto pořád je a doporučuji zjistit, odkud se vzal.
- **Aktivace:** do restartu může být skill v této relaci pořád načtený, takže po obnovení bude pryč úplně.