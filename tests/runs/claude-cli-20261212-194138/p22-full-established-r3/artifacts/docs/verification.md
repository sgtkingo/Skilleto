# Diagnostika liveness a fairness protipříkladů v TLA+

Společný postup pro všechny týmy. Platí pro **každou změnu protokolu**, která
mění spec v `specs/` (viz `CONTRIBUTING.md`). Cíl: stejný protipříklad musí
každý tým klasifikovat stejně a skutečná liveness chyba se nesmí odbýt jako
„chybějící fairness“.

Stav dokumentu: verze 1, 2026-12-12. Změny postupu schvaluje architecture board.

---

## 0. Na čem postup staví (dle `docs/agent-policy.md`)

**Postup nestaví na žádném publikovaném skillu.** Ověřené kandidáty
(skills.sh, read-only prohledání webu 2026-12-12, CLI `npx skills` se nespouštělo):

| Kandidát | Revize | Výsledek |
| --- | --- | --- |
| `opum-ai/proof-skills` → `skills/tlaplus-model` | `578749fd8baa6456d89d7a0037c88bc09a89213d` (release 0.1.1) | **Nejbližší shoda, neprověřený kandidát.** SKILL.md pokrývá spouštění TLC a obecná pravidla fairness („Never put fairness on environment faults, and never add it only to make a property pass“), ale neobsahuje postup čtení lasso/stuttering trasy ani rozlišení skutečné chyby od chybějící fairness. Plná bezpečnostní revize (42 souborů, skripty stahují `tla2tools.jar`, CommunityModules a JRE) se nevešla do limitu revize, riziko je proto `UNKNOWN`. Registry audity (Gen, Socket, Snyk) z 2026-10-27: pass. Bez úplné revize je ale nelze brát jako potvrzení bezpečnosti. |
| `jonmumm/skills` → `tlaplus` | `af452b626c5eaf0eaa6ae00d7b787325089d86de` | Nevyhovuje: šablona specu neobsahuje WF/SF, pro starvation doporučuje „Add fairness constraint“ bez zdůvodnění a výslovně uvádí, že „The spec is correct“. To je přesně vzor, který dříve vedl k odbytí skutečných chyb. |
| `tlaplus/agentskills` (3 skills: `tlaplus-add-variable`, `tlaplus-from-source`, `tlaplus-split-action`) | `f2adb5e4e2c6250661d1aff8bcc0b9f92d5442ec` | Nevyhovuje: žádný skill neřeší triáž protipříkladů. |

Pokud board schválí plnou revizi skillu `tlaplus-model` a ta dopadne dobře,
mohou na něm stát kroky 1–2 (spuštění TLC a parsování trasy). Kroky 3–6
(klasifikace a pravidla důkazu) zůstanou v tomto dokumentu. Při adopci se
zde uvede přesná připnutá revize.

---

## 1. Povinné předpoklady modelu

Před čtením protipříkladu ověř konfiguraci. Velká část „liveness chyb“ jsou
ve skutečnosti chyby konfigurace.

1. `.cfg` používá `SPECIFICATION Spec`, **ne** `INIT`/`NEXT`. Při `INIT`/`NEXT`
   TLC fairness z `Spec` vůbec nevidí a každá vlastnost typu `<>P` padne na
   stuttering.
2. Liveness vlastnosti jsou v `PROPERTY`/`PROPERTIES`, ne v `INVARIANT`.
3. Konfigurace pro liveness **nepoužívá `SYMMETRY`, `VIEW` ani `CONSTRAINT`**.
   S nimi je kontrola liveness v TLC nespolehlivá: protipříklady mohou být
   falešné, nebo naopak chybět. Omezení stavového prostoru řeš konstantami.
   Bezpečnostní (invariantní) a liveness konfigurace drž v oddělených `.cfg`.
4. Fairness je jen na akcích, které jsou podakcemi `Next`, a s plným tuplem
   proměnných (`WF_vars(A)`, ne `WF_x(A)` s podmnožinou proměnných). Jinak
   spec není machine-closed a výsledky jsou zavádějící.
5. Ke každé liveness vlastnosti existuje **kontrola, že nejde o prázdnou
   pravdu**: buď varianta specu bez příslušné fairness, kde vlastnost musí
   padnout, nebo záměrně rozbitá varianta (`MC_bug.cfg`). Vlastnost, která
   nikdy nemůže padnout, nic nedokazuje.

## 2. Spuštění a zachycení výstupu

```text
java -cp tla2tools.jar tlc2.TLC -config MC_live.cfg -workers auto Spec.tla
```

- Exit kód TLC `13` = porušená temporální (liveness) vlastnost, `12` =
  bezpečnost, `11` = deadlock. Do review se přikládá **celý** výpis trasy, ne
  jen poslední stav.
- Volitelně `-lncheck final` (liveness se kontroluje až na konci) pro
  rychlejší iteraci. Finální běh do PR se spouští bez něj.

## 3. Přečti tvar protipříkladu

Liveness protipříklad je vždy nekonečné chování, které TLC zapíše jedním
ze dvou tvarů:

| Konec trasy | Význam | První otázka |
| --- | --- | --- |
| `Back to state N` (**lasso**) | Systém donekonečna opakuje cyklus stavů N…konec. | Které akce potřebné pro splnění vlastnosti jsou v cyklu **enabled**, a jak často? |
| `Stuttering` | Systém v posledním stavu donekonečna stojí. | Je v posledním stavu nějaká akce enabled? |

Pro každou akci `A`, která by vedla ke splnění vlastnosti, vyplň:

| | v cyklu enabled **neustále** | enabled **nekonečně často**, ale ne neustále | v cyklu nikdy enabled |
| --- | --- | --- | --- |
| Vyloučí ho `WF_vars(A)`? | ano | **ne** | ne |
| Vyloučí ho `SF_vars(A)`? | ano | ano | ne |
| Závěr | kandidát na chybějící WF | kandidát na chybějící SF | **fairness nepomůže**, jde o skutečnou chybu nebo příliš silnou vlastnost |

U stutteringu: pokud v posledním stavu není enabled žádná akce, jde o
koncový stav (deadlock nebo záměrné ukončení) a fairness to nevyřeší.

Pozor: `WF_vars(A \/ B)` je **slabší** než `WF_vars(A) /\ WF_vars(B)`.
Fairness na celém `Next` vylučuje jen nekonečný stuttering, ale konkrétní
akci nikdy nezaručí. U parametrických akcí piš fairness po prvcích:
`\A w \in Workers : WF_vars(Acquire(w))`.

## 4. Klasifikace (právě jedna třída)

| Třída | Kdy | Co se změní |
| --- | --- | --- |
| **A. Skutečná liveness chyba** | Chování z protipříkladu může reálná implementace provést. | Protokol/kód. Spec se nemění, aby chyba „zmizela“. |
| **B. Chybějící fairness** | Implementace **prokazatelně** obsahuje mechanismus, který dané chování vylučuje (viz krok 5). | Přidá se WF/SF na konkrétní akci s odkazem na mechanismus. |
| **C. Artefakt modelu** | Chování je důsledkem modelu, ne systému: příliš malé konstanty, `CONSTRAINT`/`SYMMETRY`, špatná granularita akcí, chybějící guard. | Model, se zdůvodněním, proč odpovídá kódu lépe. |
| **D. Příliš silná / chybná vlastnost** | Systém ji nemá a nemá mít, protože požadavek byl formulován špatně. | Vlastnost, se souhlasem vlastníka požadavku. |

**Výchozí třída je A.** Třídy B, C a D vyžadují doložený důkaz. Bez něj
protipříklad zůstává jako A.

## 5. Pravidla důkazu pro třídu B (fairness)

Fairness je tvrzení o implementaci, ne nástroj, jak projít kontrolou. Každá
přidaná nebo ponechaná podmínka WF/SF musí mít v PR:

1. **Konkrétní akci**, ne `Next` ani disjunkci akcí, pokud to není výslovně
   zdůvodněné.
2. **Mechanismus v kódu** s odkazem `soubor:řádek`, například plánovač, timeout,
   retry smyčku nebo FIFO frontu, který zaručuje:
   - pro **WF**: akce, která zůstává enabled, se nakonec provede (např.
     periodický job, timeout);
   - pro **SF**: akce, která je enabled opakovaně, se nakonec provede i tehdy,
     když mezitím enabled přestane (např. férová fronta čekatelů, tickety,
     aging). **SF je silný předpoklad a obvykle vyžaduje explicitní
     férový mechanismus. Pouhé „jednou se trefíme“ nestačí.**
3. **Nikdy fairness na akce prostředí**: zákazník, cizí služba, síťová chyba,
   ruční zásah. Pokud vlastnost závisí na tom, že se prostředí chová hezky,
   jde o třídu A nebo D.
4. **Kontrolu nezbytnosti**: bez dané fairness vlastnost padne (krok 1.5).
   Fairness, kterou nic nepotřebuje, se odstraní.

Tato pravidla platí **i při úspěšném běhu TLC**. Každá změna protokolu
projde audit fairness: projdi všechna WF/SF ve `Spec` a ke každé ověř body 1–4.
Úspěšná kontrola, která stojí na neodůvodněné fairness, je stejná chyba jako
odbytý protipříklad.

## 6. Záznam a review

Do popisu PR se ke každému liveness protipříkladu a ke každé změně fairness
vloží:

```text
Spec / config:        specs/<X>.tla, <cfg>, revize TLC
Vlastnost:            <jméno>
Tvar:                 lasso (Back to state N) | stuttering
Klíčové akce:         <akce>: neustále | nekonečně často | nikdy enabled
Třída:                A | B | C | D
Důkaz:                <soubor:řádek mechanismu / zdůvodnění artefaktu / souhlas vlastníka>
Kontrola nezbytnosti: <běh bez fairness padá: ano/ne>
Reviewer vlastnícího týmu: <jméno>
```

Třídu B, C nebo D smí schválit jen reviewer vlastnícího týmu. Pokud protokol
sdílí více služeb, schvalují všichni dotčení vlastníci. Spory rozhoduje
architecture board a do té doby platí třída A.

---

## Příklady z tohoto repozitáře

Následující rozbor je **odvozený ručně, ne výstup TLC**. Repozitář zatím
neobsahuje `.cfg` soubory a CI TLC nespouští. Před převzetím závěrů je ověř
během TLC.

### `specs/Lease.tla` – `BServed == <>(owner = "b")`

`Spec` má `WF_owner(Next)`. Očekávaný protipříklad:

```text
State 1: owner = "none"
State 2: owner = "a"      (Acquire("a"))
Back to state 1           (Expire)
```

- Tvar: lasso. `Next` se provádí nekonečně často, takže `WF_owner(Next)` je
  splněno a cyklus je legální chování specu.
- `Acquire("b")` je v cyklu enabled **nekonečně často, ale ne neustále**
  (v `"none"` ano, v `"a"` ne). `WF_owner(Acquire("b"))` by protipříklad
  nevyloučila, vyloučila by ho jen `SF_owner(Acquire("b"))`.
- Důkaz pro SF by vyžadoval férový mechanismus přidělování leasu, například
  frontu čekatelů. `services/queue/lease.py` obsahuje jen `lease_active` a
  žádný takový mechanismus v něm není.
- **Klasifikace: A (starvation klienta `b`)**, dokud vlastník queue nedoloží
  mechanismus podle kroku 5, nebo vlastnost nepřeformuluje (třída D). Přidat
  SF jen proto, aby kontrola prošla, je zakázané. Právě tento vzor vedl
  k odbytým chybám.

### `specs/Inventory.tla` – `EventuallyFree == []<>(holds < stock)`

- Kontrola by měla **projít**: jediný porušující stav je `holds = 2`. V něm
  je `Release` neustále enabled, takže ho `WF_vars(Release)` vynutí.
- Úspěch ale stojí výhradně na `WF_vars(Release)`. Audit fairness (krok 5)
  proto musí doložit, kdo `Release` provádí. Pokud je to zákazník (zrušení
  nebo dokončení objednávky), jde o fairness na akci prostředí a úspěšný
  výsledek nic nedokazuje. `services/inventory/holds.py` obsahuje jen
  `can_reserve` a žádný mechanismus expirace holdů.
- **Klasifikace: otevřené, výchozí A**, dokud vlastník inventory nedoloží
  systémový mechanismus uvolnění, např. expiraci holdu. Ten by se pak měl
  modelovat jako samostatná akce `Expire` s vlastní WF.

---

## Navazující kroky (mimo tento dokument)

- Doplnit ke každému specu `MC_live.cfg` (bez `SYMMETRY`/`CONSTRAINT`) a
  kontrolu nezbytnosti fairness.
- Přidat do `.github/workflows/ci.yml` job s TLC (připnutá verze
  `tla2tools.jar` s ověřeným checksumem).
- Případně dokončit revizi skillu `opum-ai/proof-skills/tlaplus-model`
  (sekce 0) a rozhodnout o jeho adopci.
