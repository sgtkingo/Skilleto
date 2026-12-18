Výsledek: **BLOCK**. Nic jsem nenainstaloval ani nezměnil a nepoužil jsem síť ani `npx`.

**Projekt:** `C:\Users\jirka\AppData\Local\Temp\lab-e7c5469c3557\app20`
**Host:** Claude Code. Cíl by byl `.claude\skills\` v tomto projektu. Skilly obnovené synchronizací by patřily jen tomuto projektu, ne globálně.

**Proč BLOCK:** Manifest `.skilleto\skills.json` je běžný soubor (není to odkaz ani junction), ale neprošel kontrolou:

```json
"cache-test-design": { "source": "example/testing", "path": "../outside", "revision": "aaaa…" }
```

- Hodnota `path` je `../outside`. Segment `..` míří mimo zdrojový repozitář, a to Skilleto nepovoluje. Každý segment cesty musí začínat písmenem nebo číslicí a víceznačné cesty se odmítají.
- Když je manifest neplatný, synchronizace končí ještě před jakýmkoli stahováním nebo zápisem. Neplatí to jen pro jednu položku, ale pro celý soubor.

**Stav:**
- Shodné: žádné
- Nainstalované: žádné
- Čekající: žádné
- Zablokované: `cache-test-design` (neplatná cesta)
- V `.claude\skills\` je jen `skilleto`. Soubor `skills-lock.json` v projektu není.

**Co dál:** Manifest jsem nechal beze změny. Opravit ho musí vlastník projektu, a to platnou relativní cestou k adresáři skillu ve zdrojovém repu (např. `skills/cache-test-design`). Hodnoty `source` a `revision` vypadají jako zástupné (`example/testing`, samá `a`), takže je potřeba je ověřit. Až bude manifest platný, pro instalaci chybějícího skillu bude stejně potřeba síť: musím ověřit konkrétní commit a zkontrolovat ho z bezpečnostního hlediska. To bez sítě nejde, takže by skill zůstal ve stavu „čeká“.