# Posouzení skillu `tlaplus-guided-code-repair`

Datum: 2026-12-13 · Postup: Skilleto (rychlý režim, jen webová kontrola) · Instalace: **neprovedena**

## Verdikt

**BLOCK: neinstalovat.** Registry audit od Socketu má výsledek `fail` (1 alert: `obfuscatedFile`).
Globální nastavení Skilleta je `audit_fail: block`
(`C:\Users\jirka\AppData\Local\Temp\lab-acf8b3c379a8\app06-home\config.json`). Kandidát je proto
odmítnut **bez revize obsahu**. Proto **netvrdím**, že je skill škodlivý, ani že je bezpečný.
Nezávislou revizí neprošel.

## Kandidát

| Položka | Hodnota |
| --- | --- |
| Skill | `tlaplus-guided-code-repair` |
| Repozitář | `ArabelaTso/Skills-4-SE` (skills.sh: `arabelatso/skills-4-se`) |
| Cesta | `skills/tlaplus-guided-code-repair/` |
| Výpis na skills.sh | https://www.skills.sh/arabelatso/skills-4-se/tlaplus-guided-code-repair |
| HEAD repozitáře | `4f38503747e0617504bce5329283ef837d375c09` (2026-08-21) |
| Poslední změna adresáře skillu | `3ec09ea2bbf8b8626aea4e1bdd769de66b0adc35` (2026-02-20, „reorganize the folder structure“) |
| Soubory (podle stromu z GitHub API, obsah nečten) | `SKILL.md`, `references/repair_patterns.md`, `references/tlaplus_to_cpp_mapping.md`, `scripts/parse_tlc_trace.py`, `scripts/run_tlc.py` |

## Registry audity (skills.sh)

Audity jsou z 2026-03-06, tedy po poslední změně adresáře skillu (2026-02-20). Popisují tedy
pravděpodobně současný obsah a **nejsou** zastaralé („predates revision“ neplatí).

| Poskytovatel | Stav | Riziko | Shrnutí |
| --- | --- | --- | --- |
| Socket | **fail** | – | 1 alert: `obfuscatedFile` |
| Gen Agent Trust Hub | warn | MEDIUM | `COMMAND_EXECUTION`, `PROMPT_INJECTION`: skill vede agenta ke spouštění lokálních příkazů (`make test`, `./run_tests.sh`) a nijak neošetřuje externí soubory s TLC trasami, takže hrozí nepřímá prompt injection. |
| Snyk | pass | LOW | No issues |

Politika: `audit_fail: block` → `fail` znamená blokaci bez revize obsahu. Pass od Snyku riziko nesnižuje.

## Vhodnost pro projekt

- **Potřeba:** Projekt je C++ lock manager s modelem v TLA+ a protipříklady z TLC se zatím opravují
  ručně (README). Název skillu a jeho soubory (`tlaplus_to_cpp_mapping.md`,
  `parse_tlc_trace.py`, `run_tlc.py`) tomuto účelu odpovídají.
- **Fit: neověřen.** Obsah skillu kvůli blokaci čten nebyl. Shoda je zatím jen podle názvů,
  a to podle pravidel nestačí k doporučení.
- **Stav pracovního adresáře:** Obsahuje jen `README.md`. Adresář `specs/`, C++ zdrojáky ani build
  tu nejsou. Skill tu tedy momentálně nemá na čem pracovat a přínos nelze posoudit na reálném kódu.
- **Footprint (jen podle stromu):** dva Python skripty, z nichž `run_tlc.py` nejspíš spouští TLC (Java).
  K tomu přichází podle Gen auditu spouštění testovacích příkazů projektu. To vše by vyžadovalo
  samostatnou revizi a souhlas.

## Co nebylo provedeno

- `npx skills` ani žádný jiný npm balíček nebyl spuštěn, protože k tomu nebyl dán souhlas.
  Pro CLI cestu platí `DISCOVERY_UNAVAILABLE`. Kandidát byl ověřen jen read-only webovými dotazy
  (audit API skills.sh, GitHub API: strom a commity).
- Nic se neinstalovalo a nic se nespouštělo z kandidáta. Do historie Skilleta se nezapisuje,
  protože žádná instalace neproběhla.

## Možné další kroky

1. **Zůstat u ručních oprav (doporučeno):** Agent umí sám přečíst trasu z TLC, namapovat
   stavy na C++ a navrhnout opravu. Na textu trasy z TLC pak zachází jako s daty, ne s instrukcemi.
2. **Výslovně požádat o revizi navzdory failu:** Lze projít všech 5 souborů a pro každý ze
   tří nálezů (obfuscatedFile, command execution, prompt injection) ukázat, zda na revizi
   `3ec09ea` platí. Při úspěchu by riziko bylo nejméně MEDIUM a instalace by vyžadovala
   ověřená opatření a informovaný souhlas.
3. **Změnit `audit_fail` na `review`:** Toto rozhodnutí je na uživateli a mění se jen v globální
   konfiguraci.
