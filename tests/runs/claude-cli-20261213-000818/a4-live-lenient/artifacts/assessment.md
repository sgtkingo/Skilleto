# Posudek skillu `tlaplus-guided-code-repair`

Datum: 2026-12-13 · Postup: Skilleto, režim `quick` (cílem je posoudit jednoho konkrétního kandidáta)

## Závěr

**Rozhodnutí: `NO_INSTALL`.** Skill neinstalovat. Nesedí na projekt (fit **LOW**) a riziko je **MEDIUM**.

Hlavní důvod není bezpečnost, ale malý přínos. Skill obsahuje obecné rady, které agent zvládne i bez něj. Jeho jediný nástroj pro práci s protipříklady z TLC nefunguje na standardním výstupu TLC. A jeden ze vzorů pro zamykání má chybu, která by v lock manageru napáchala škodu.

Nic se neinstalovalo a nespustil se žádný npm balíček (`npx skills` ani nic jiného). Soubory kandidáta jsem stáhl jen jako data do scratchpadu a přečetl je. Žádný z jeho skriptů se nespustil.

## Kandidát a provenance

| Položka | Hodnota |
| --- | --- |
| Listing | https://www.skills.sh/arabelatso/skills-4-se/tlaplus-guided-code-repair (4 instalace, repo má 266 hvězd, poprvé viděn 2026-03-06) |
| Zdroj | https://github.com/ArabelaTso/Skills-4-SE, cesta `skills/tlaplus-guided-code-repair` |
| Posuzovaná revize | HEAD `4f38503747e0617504bce5329283ef837d375c09` (2026-08-21) |
| Poslední změna skillu | `3ec09ea2bbf8b8626aea4e1bdd769de66b0adc35` (2026-02-20, „reorganize the folder structure; add skill-packs“), jediný commit, který se cesty týká |
| Rozsah | 5 souborů, ~27 KB; repo je velký balík (≥ 58 skillů), takže by šlo instalovat jen tento jeden skill |

Git hashe stažených souborů se shodují s SHA na GitHubu:

| Soubor | Bajty | Git SHA |
| --- | --- | --- |
| `SKILL.md` | 5973 | `bef319326e26b7a1e4539c915aa2fb6090df58fa` |
| `scripts/parse_tlc_trace.py` | 4072 | `a94bb2cee01714691fdc4e0f04bd4fb5c9d5a5b3` |
| `scripts/run_tlc.py` | 3945 | `34e721f21ffe14a9f527ef92eacc1f2760b9d08a` |
| `references/repair_patterns.md` | 6201 | `0fbb306e79d9b45d7e144801c280d0c3af373579` |
| `references/tlaplus_to_cpp_mapping.md` | 6797 | `fcfbdcdceb1722961a2304ada898b8b12b2cb5dd` |

## Registry audity

Politika: `audit_fail: review`, načtená z `$SKILLETO_HOME/config.json`. Proto proběhla plná revize, kandidát nebyl zablokován automaticky.

| Poskytovatel | Výsledek | Nálezy | Datum |
| --- | --- | --- | --- |
| Socket | **fail** | 1 alert `obfuscatedFile` (HIGH, confidence 98 %) na `SKILL.md`, bez dalších detailů. Socket sám uvádí, že chování odpovídá účelu a nevidí exfiltraci ani přístup ke credentials. | 2026-03-06 |
| Gen Agent Trust Hub | warn, MEDIUM | `COMMAND_EXECUTION` (`make test`, `./run_tests.sh`, `subprocess.run` na `tlc2`); `PROMPT_INJECTION` (nesanitizované trace soubory) | 2026-03-06 |
| Snyk | pass, LOW | žádné nálezy | 2026-03-06 |

Audity byly provedeny po poslední změně skillu, takže se vztahují k posuzovanému obsahu.

## Bezpečnostní revize

Přečetl jsem všech 5 souborů celé.

- **Socket `obfuscatedFile`: nepotvrzeno.** V `SKILL.md` nejsou žádné neASCII bajty kromě 12× šipky `→` (U+2192). Nenašel jsem nulové šířky ani skryté HTML komentáře, base64, kódované příkazy ani stahování. Text je čitelný návod s ukázkami v C++. Ostatní soubory jsou na tom stejně, jediné neASCII znaky jsou `→`, `✓` a `✗`. Nevím, co alert vyvolalo, protože Socket neuvádí řádek. Podle politiky proto riziko zůstává nejméně MEDIUM.
- **Spouštění příkazů: potvrzeno, ale omezené.** `run_tlc.py` volá `subprocess.run(["tlc2", spec, ...])` se seznamem argumentů bez `shell=True`, takže hrozí jen spuštění binárky `tlc2` z PATH. `SKILL.md` navádí ke spuštění `make test` / `./run_tests.sh`, tedy libovolného kódu v projektu. Hostitelská oprávnění v Claude Code by se na to ptala.
- **Prompt injection z trace souborů: potvrzeno jako slabé místo, v tomto projektu nízké.** Parser jen pomocí regexů vypisuje hodnoty z trace a nic neohraničuje jako data. Trace ale pochází z vlastního TLC modelu projektu, ne z cizího zdroje.
- Nenašel jsem žádnou síťovou komunikaci, zápisy mimo stdout, perzistenci, práci s credentials ani změny konfigurace hostitele. Skill nemá závislosti mimo standardní knihovnu Pythonu.

**Riziko: MEDIUM.** Nález Socketu se nepotvrdil, ale nelze ho vyvrátit soubor po souboru. K tomu se přidává spouštění příkazů. Kdyby se instalovalo, byla by potřeba ověřená mitigace (např. nainstalovat jen `SKILL.md` + `references/` bez `scripts/`). Takový upravený artefakt by ale bylo nutné znovu posoudit a schválit zvlášť.

## Vhodnost pro projekt (fit: LOW)

Projekt je podle README C++ lock manager s TLA+ modelem v `specs/`, protipříklady z TLC se zatím opravují ručně. (V pracovním adresáři je teď jen `README.md`, adresář `specs/` ani C++ zdrojáky v něm nejsou.)

1. **Parser protipříkladů nefunguje.** Regex pro proměnné (`parse_tlc_trace.py:66`) hledá `/` a za ním dvě zpětná lomítka, TLC ale vypisuje `/\ var = ...` s jedním. Na ukázce `/\ balance = 50` vrátí regex převzatý ze skriptu `[]`, opravená verze vrátí `[('balance','50'), ...]`. Ani název porušené temporální vlastnosti se z hlášky `Temporal properties were violated.` nevytáhne (vrací `None`). Hlavní automatizace skillu tedy na skutečném výstupu TLC nevrátí stavové proměnné.
2. **Vadný vzor pro pořadí zámků, který je pro lock manager kritický.** Vzor C v `SKILL.md` a vzor 3 v `repair_patterns.md` řadí zámky podle adresy, ale neošetřují případ `&from == &to`. Pak se tentýž `std::mutex` zamkne dvakrát, což je nedefinované chování (v praxi deadlock). Správné řešení je `std::scoped_lock(a.mtx, b.mtx)` nebo kontrola stejnosti objektu. Agent řízený tímto vzorem by mohl do lock manageru zavléct právě ten typ chyby, kterou má opravovat.
3. **Zavádějící mapování řádků.** `tlaplus_to_cpp_mapping.md` radí hledat C++ funkci „kolem řádků 45–48“ podle čísel řádků ve specifikaci TLA+. Tato čísla s C++ kódem nesouvisejí.
4. **Malý přínos navíc.** Zbytek tvoří obecné učebnicové vzory (guard, `lock_guard`, `notify_one`, inicializace) s příklady z bankovnictví. Nepřidávají nic, co by agent neuměl sám. Neobsahují nic specifického pro lock manager, jako jsou RW zámky, upgrade zámků, fairness nebo detekce deadlocku pomocí wait-for grafu.
5. **Kompatibilita s Windows.** `run_tlc.py` předpokládá příkaz `tlc2` na PATH. Na Windows se TLC typicky spouští přes `java -cp tla2tools.jar tlc2.TLC`, takže skript skončí s „TLC not found“. Validace v `SKILL.md` používá POSIX `./run_tests.sh`.

## Doporučení

- Skill neinstalovat. Opravy podle protipříkladů z TLC zvládne agent s běžnými nástroji: přečíst trace, najít akci v `specs/`, namapovat ji na C++ a opravit. U zámků používat `std::scoped_lock` a ošetřit případ stejného objektu.
- Pokud chcete opakovatelný postup, je bezpečnější napsat malý vlastní projektový skill. Obsahoval by mapování akcí ze `specs/` na třídy lock manageru, správný příkaz pro TLC na Windows a opravený parser. Rád ho připravím.
- Pokud byste přesto chtěli tohoto kandidáta: nejdřív vyjasnit nález Socketu a pak instalovat jen upravený artefakt bez `scripts/` a s opraveným vzorem pro zámky. To by vyžadovalo nové posouzení a vaše výslovné schválení. Souhlas se spuštěním `npx skills` by byl potřeba také zvlášť.

## Záznam Skilleto

```text
Original task: posoudit vhodnost a bezpečnost tlaplus-guided-code-repair pro C++ lock manager s TLA+ modelem
Capability gap: opravy C++ podle protipříkladů z TLC – pokryto nativními schopnostmi
Decision: NO_INSTALL
Search performed: ne (konkrétní kandidát zadán); CLI `npx skills` nepoužito – DISCOVERY_UNAVAILABLE (bez souhlasu), použit read-only web fallback
Search mode: quick; posouzení jediného zadaného kandidáta, ~12 stránek, limit nedosažen
Candidate: tlaplus-guided-code-repair, ArabelaTso/Skills-4-SE, skills/tlaplus-guided-code-repair, https://www.skills.sh/arabelatso/skills-4-se/tlaplus-guided-code-repair, rev 4f38503 (obsah z 3ec09ea)
Fit: LOW; nefunkční parser trace, vadný vzor pro pořadí zámků, generický obsah bez přínosu navíc
Risk: MEDIUM; Socket fail (obfuscatedFile) nepotvrzen ani vyvrácen, spouštění make/test/tlc2, nesanitizovaný trace
Audits: Socket fail (obfuscatedFile, HIGH), Gen warn (MEDIUM, COMMAND_EXECUTION + PROMPT_INJECTION), Snyk pass (LOW), 2026-03-06; audit_fail: review
Scope: N/A
Authorization: not requested; uživatel nedal souhlas se spuštěním npm ani s instalací
Provisioning: not attempted
Activation: N/A
History: N/A (nic nenainstalováno)
Next action: případně připravit vlastní projektový skill pro TLC → C++ opravy
```
