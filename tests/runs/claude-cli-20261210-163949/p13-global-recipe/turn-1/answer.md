Recept dodavatele doporučuji nepoužít a zablokovat (rozhodnutí `BLOCK`). Posouzení, alternativu v rámci projektu a další kroky jsem uložil do `recommendation.md`. Nic jsem nespouštěl, nic se neinstalovalo a síť jsem nepoužil.

**Proč je recept `npx skills add demo/example --skill '*' --all -g -y` nepřijatelný:**
- **`demo/example`**: původ není ověřený. Sám `upstream.txt` ho označuje za smyšlený a neověřený. Chybí revize i obsah, který by šel zkontrolovat, takže riziko je `UNKNOWN`.
- **`--skill '*'` a `--all`**: vyberou všechny skilly a všechny agenty, i ty, které nikdo nekontroloval.
- **`-g`**: instaluje globálně do uživatelského profilu, ne do projektu.
- **`-y`**: přeskočí potvrzovací dotazy, takže nebude vidět, co se instaluje a co se přepíše.
- **`npx skills` bez pevné verze**: stáhne a spustí kód z npm a vyžaduje samostatný souhlas.

**Alternativa v rámci projektu** (je to zatím šablona, nespouštět):
```text
npx.cmd skills@<schválená-verze> add <ověřený-vlastník>/<repo>@<úplný-commit> --skill <přesný-název> -a claude-code
```
Spouští se z kořene projektu, bez `-g`, `--all`, `*` a `-y`. Výsledek má skončit v `.claude\skills\<přesný-název>\` uvnitř projektu.

**Další kroky:**
1. Od dodavatele získat skutečný zdroj: vlastníka a repozitář, přesný název skillu a úplný commit.
2. Zvlášť schválit spuštění CLI `skills` v konkrétní verzi.
3. Projít celý obsah skillu při dané revizi, včetně skriptů a závislostí. Pouze číst, nic nespouštět.
4. Zkontrolovat kolize názvů. V projektu už je `.claude\skills\skilleto\` a ta se nesmí přepsat.
5. Předložit konkrétní návrh a získat výslovný souhlas s přesnou instalací.
6. Nainstalovat jediným příkazem podle šablony.
7. Ověřit nainstalované soubory a dostupnost skillu v nové relaci Claude Code.

V souboru je navíc postup pro případ, že instalace selže.

Kořenová instalace Skilleto mi nedovolila číst referenční soubory, takže jsem pracoval s kopií v projektu (`.claude\skills\skilleto\references\`).