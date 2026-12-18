# Diagnostika liveness a fairness protipříkladů v TLA+

Společný a závazný postup pro všechny týmy. Platí pro **každou změnu protokolu**,
tedy pro každý PR, který mění soubor v `specs/` nebo chování služby, kterou
některá specifikace popisuje (`services/queue` → `specs/Lease.tla`,
`services/inventory` → `specs/Inventory.tla`). Doplňuje pravidlo z
`CONTRIBUTING.md`, že změna protokolu aktualizuje spec a schvaluje ji vlastnický tým.

Hlavní pravidlo: **liveness protipříklad se nesmí uzavřít jako „chybí fairness“,
dokud postup níže neprokáže, že (a) konkrétní podmínka férovosti trasu vylučuje
a (b) implementace nebo prostředí tuto férovost skutečně zaručuje.** Minulý
kvartál byly přesně takto zamítnuty dvě skutečné liveness chyby.

---

## 0. Na čem postup staví (požadavek `docs/agent-policy.md`)

Postup **nestaví na žádném publikovaném skillu**. Prověření proběhlo 2026-12-18
v registru skills.sh. Šlo jen o čtení webu: 3 vyhledávací dotazy (`tla+ liveness`,
`tla+`, `tla+ counterexample fairness tlc`). Skills CLI (`npx skills`) se
nespouštělo, protože k němu nebyl udělen souhlas.

| Kandidát | Revize | Audity skills.sh | Proč nebyl použit |
| --- | --- | --- | --- |
| `opum-ai/proof-skills` → `skills/tlaplus-model` (release 0.1.1) | `578749fd8baa6456d89d7a0037c88bc09a89213d` (2026-09-25) | Gen Agent Trust Hub pass/SAFE (kategorie EXTERNAL_DOWNLOADS, REMOTE_CODE_EXECUTION, INDIRECT_PROMPT_INJECTION), Socket pass, Snyk pass/LOW; 2026-10-27 (audit je novější než revize). Audity bezpečnost nedokazují. | **Nejbližší shoda, ale neprověřený.** Obsahově pokrývá rozlišení „skutečná chyba / artefakt modelu / příliš silná vlastnost“ i „přidávejte fairness poctivě“. Má však asi 42 souborů a úplná bezpečnostní revize se nevešla do limitu. Dále obsahuje bash skripty (`setup_tla.sh --with-jre` stahuje `tla2tools.jar`, CommunityModules a JRE), parser v Pythonu, symlink a odkazuje na další skill `formal-verify`. Riziko je proto `UNKNOWN`. Bez úplné revize a bez souhlasu s instalací ho nelze použít jako sdílený základ. |
| `basseko/skills` → `tla-plus` (v1.0.0) | `669b4f7fd04f73c9cdcc4088a571c16bb1fa7214` (2026-04-06) | Gen pass/SAFE, Socket pass, Snyk pass/LOW; 2026-10-16 | Nízká shoda: jde o obecnou referenci syntaxe a vzorů. Nemá postup analýzy protipříkladů ani pravidla pro rozhodnutí, zda jde o chybu, nebo o chybějící fairness. |
| `dtsong/agentic-council` → `skills/prover-formal-spec` (`name: formal-spec`) | `36cf1d3338993408d5de9b86dcbd61432ca23db8` (2026-07-16) | Gen pass/SAFE, Socket pass, Snyk pass/LOW; 2026-10-07 | Nízká shoda: skill píše nové specifikace a výslovně „nespouští model checkery“. Analýza protipříkladů v něm chybí. |

**Kdy prověření zopakovat:** když bude potřeba spouštět TLC automaticky
(agentem nebo v CI), nebo nejpozději při revizi tohoto dokumentu. Kandidát
`tlaplus-model` projde úplnou revizí jen se souhlasem a s dostatečným rozpočtem.
Pokud se přijme, uveďte zde jeho přesnou revizi a postup na něj odkažte.

---

## 1. Předpoklady

1. **Připnutá verze TLC.** Tým uvede verzi `tla2tools.jar` (a Javy) v PR.
   Výsledky z různých verzí se neporovnávají bez uvedení verze.
2. **Konfigurace v repozitáři.** Pro každý modul `specs/X.tla` existují:
   - `specs/X.cfg`: bezpečnost (`INVARIANT`), smí používat `SYMMETRY` a `CONSTRAINT`;
   - `specs/X_liveness.cfg`: liveness (`PROPERTY`), **bez `SYMMETRY`, `VIEW` a
     `CONSTRAINT`/`ACTION_CONSTRAINT`**. Symetrie a pohledy dělají kontrolu liveness
     nespolehlivou a omezení stavového prostoru vyrábí falešné cykly i falešné
     „Stuttering“ konce;
   - volitelně `specs/X_bug.cfg` nebo přepínač chyby: konfigurace, která **musí**
     selhat (viz krok 5).
3. **Spuštění (vzor).** Liveness kontrolujte v režimu prohledávání stavů, ne
   jen simulací:

   ```text
   java -cp tla2tools.jar tlc2.TLC -config specs/X_liveness.cfg -workers 1 -deadlock -dumpTrace json out/X_liveness.json specs/X.tla
   ```

   `-deadlock` vypne kontrolu deadlocku jen v liveness běhu. Deadlock se řeší
   v bezpečnostním běhu zvlášť. Podporu `-dumpTrace` ověřte v připnuté verzi.
   Výstup (`tlc.log` + trasa) přiložte k PR.

> Stav k 2026-12-18: v `specs/` zatím nejsou žádné `.cfg` a CI (`.github/workflows/ci.yml`)
> TLC nespouští. Dokud se to nezmění, spouští tým TLC lokálně a výstup přikládá k PR.

---

## 2. Rozhodovací postup pro liveness protipříklad

Proveďte všechny kroky a jejich výsledek zapište do záznamu (sekce 4).

### Krok 1: Reprodukce a tvar trasy

- Zaznamenejte verzi TLC, příkaz, `.cfg` a porušenou vlastnost.
- Určete tvar trasy:
  - **Laso:** trasa končí `Back to state N`. Stavy N…konec tvoří **cyklus**,
    který se opakuje navždy.
  - **Zaseknutí:** trasa končí `Stuttering`. Systém v posledním stavu navždy
    nic nedělá. Cyklem je pak jen poslední stav.

### Krok 2: Kontrola samotné vlastnosti

- Odpovídá formule požadavku? Častá záměna je `<>P` („jednou“), `[]<>P`
  („opakovaně“), `<>[]P` („nakonec trvale“) a `P ~> Q` („po P vždy Q“).
- Nelze vlastnost splnit triviálně, nebo je naopak nesplnitelná pro každé
  chování (např. kvůli konstantám)?
- Pokud vlastnost neodpovídá požadavku, jde o **K4** (sekce 3). Změna formule
  vyžaduje souhlas vlastníka požadavku, ne jen autora spec.

### Krok 3: Tabulka akcí v cyklu (jádro diagnostiky)

Pro každou akci `A`, která by mohla vést ke splnění vlastnosti („užitečná akce“),
vyplňte pro **cyklus** z kroku 1:

| Akce | Provedena v cyklu? | `ENABLED A` ve **všech** stavech cyklu? | `ENABLED A` v **některém** stavu cyklu? |
| --- | --- | --- | --- |

Vyhodnocení:

| Situace | Co trasu vyloučí |
| --- | --- |
| `A` je v cyklu provedena | Fairness na `A` nepomůže, trasa ji už splňuje. |
| `A` je povolena ve všech stavech cyklu a nikdy provedena | `WF_vars(A)` |
| `A` je povolena jen v některých stavech cyklu a nikdy provedena | **Jen** `SF_vars(A)`. `WF` nepomůže. |
| `A` není povolena v žádném stavu cyklu | **Žádná fairness.** Jde o K1, K3 nebo K4. |

Pozor:
- `WF_vars(Next)` pouze zakazuje nekonečné zaseknutí, **nezaručuje pokrok
  konkrétního procesu**. Férovost pro proces se píše na jeho akci, např.
  `WF_vars(Acquire("b"))`.
- Fairness pište jen na podakce `Next` se stejnou n-ticí proměnných jako
  v `[][Next]_vars`. Jinak hrozí, že spec přestane být strojově uzavřená
  a fairness začne omezovat i bezpečnost.

### Krok 4: Doložení férovosti (brána pro K2)

Pokud krok 3 ukázal, že trasu vylučuje `WF`/`SF` na akci `A`, **nestačí** to.
Musíte doložit, *proč skutečný systém tuto férovost má*:

- Uveďte konkrétní mechanismus s odkazem `soubor:řádek`, např. timeout s
  vynuceným uvolněním, FIFO fronta čekatelů, plánovač s férovou politikou nebo
  garantované doručení.
- Pro **`SF`** je potřeba silnější argument: mechanismus musí zaručit, že
  opakovaně (ne trvale) povolená akce nakonec proběhne i při nejhorším
  prokládání. Retry s náhodným backoffem, „v praxi se to stane“ nebo
  „klient to zkusí znovu“ **nejsou** doložení. Jde nanejvýš o pravděpodobnostní
  argument a trasa zůstává K1.
- Pokud mechanismus v kódu neexistuje, klasifikace je **K1**, ne K2.

Totéž platí pro **existující** podmínky fairness. Při první změně modulu
musí mít každá `WF`/`SF` ve `Spec` doložení. Nedoložené se zapíší jako
otevřený předpoklad (viz příklad Inventory).

### Krok 5: Ověření po opravě

Po každé změně spec nebo fairness:

1. Původní protipříklad zmizel (TLC běh přiložit).
2. Bezpečnostní běh (`X.cfg`) stále prochází. Změna fairness ho nesmí ovlivnit;
   pokud ho ovlivní, máte problém se strojovou uzavřeností.
3. Konfigurace s přepínačem chyby (`X_bug.cfg`) **stále selhává**. Fairness,
   která „opraví“ i úmyslnou chybu, je příliš silná.
4. Pokrytí akcí (`-coverage 1`) ukazuje, že užitečné akce se v modelu
   skutečně provádějí.

### Krok 6: Revize

- **K1:** oprava protokolu/implementace a běžná revize vlastnickým týmem.
- **K2, K3, K4:** vlastnický tým **a navíc** recenzent z jiného týmu. Ten
  samostatně zkontroluje tabulku z kroku 3 a doložení z kroku 4. Bez jeho
  souhlasu se protipříklad nesmí uzavřít.

---

## 3. Klasifikace

| Kód | Význam | Důsledek |
| --- | --- | --- |
| **K1** | Skutečná liveness chyba: žádná fairness trasu nevyloučí, nebo by ji vyloučila jen fairness, kterou systém nezaručuje | Opravit protokol/implementaci. Spec se mění, aby odpovídala opravě. |
| **K2** | Chybějící, ale **doložená** fairness | Přidat přesně tu `WF`/`SF`, kterou ukázal krok 3, s doložením z kroku 4 |
| **K3** | Artefakt modelu: `CONSTRAINT`, symetrie, příliš malé konstanty, chybějící akce prostředí, nevhodná abstrakce | Opravit model. Zdůvodnit, proč se chování v realitě nevyskytuje. |
| **K4** | Vlastnost neodpovídá požadavku | Upravit formuli se souhlasem vlastníka požadavku |

Pokud si nejste jisti, platí **K1**. Výchozí stav je „chyba“, ne „chybí fairness“.

---

## 4. Šablona záznamu do PR

```markdown
### Liveness triáž: <Modul>.<Vlastnost>
- TLC: <verze>, příkaz: `<příkaz>`, cfg: `<soubor>`
- Tvar trasy: laso (cyklus stavy N–M) | zaseknutí ve stavu N
- Krok 2 (vlastnost odpovídá požadavku?): ano/ne – <zdůvodnění>
- Krok 3 (tabulka akcí v cyklu):
  | Akce | provedena | povolena všude | povolena někde |
  | ... |
- Vyloučí trasu: WF(<A>) | SF(<A>) | nic
- Krok 4 (doložení férovosti): <soubor:řádek a mechanismus> | neexistuje
- Klasifikace: K1 | K2 | K3 | K4
- Krok 5: původní trasa zmizela ☐ bezpečnost prochází ☐ bug-cfg selhává ☐ coverage ☐
- Recenze: vlastnický tým <jméno>; druhý tým (u K2–K4) <jméno>
```

---

## 5. Příklady na specifikacích tohoto repozitáře

Následující rozbor je **ruční aplikace postupu** a TLC se při ní nespouštělo
(v repozitáři zatím nejsou `.cfg` ani TLC v CI). Uvedené trasy jsou očekávaný
tvar a před uzavřením je potvrďte během TLC.

### `specs/Lease.tla`: `BServed == <>(owner = "b")`

- `Spec` má jen `WF_owner(Next)`.
- Očekávaná trasa (laso): `owner = "none"` → `Acquire("a")` → `owner = "a"`
  → `Expire` → zpět na `owner = "none"`, navždy. `Next` se provádí neustále,
  takže `WF_owner(Next)` je splněna a `b` lease nikdy nedostane.
- Krok 3 pro `Acquire("b")`: v cyklu provedena není. Povolena je jen ve stavu
  `owner = "none"`, takže **ne ve všech** stavech cyklu. Trasu proto vyloučí
  jen `SF_owner(Acquire("b"))`. `WF` nestačí.
- Krok 4: `services/queue/lease.py` obsahuje pouze kontrolu expirace
  (`lease_active`). Neexistuje fronta čekatelů ani jiný mechanismus, který by
  silnou férovost pro `b` zaručil.
- **Klasifikace: K1** (hladovění). Přidat `SF_owner(Acquire("b"))` jen proto,
  aby TLC prošel, je přesně ta chyba, kterou tento postup zakazuje. Správná
  cesta je férový mechanismus přidělování v protokolu (např. fronta/tickety)
  a jeho model, nebo K4 se souhlasem vlastníka požadavku, pokud hladovění
  jednoho klienta je přijatelné.

### `specs/Inventory.tla`: `EventuallyFree == []<>(holds < stock)`

- Bez fairness by existovala trasa „zaseknutí“ ve stavu `holds = 2`.
- S `WF_vars(Release)` je tato trasa vyloučena: při `holds = 2` je `Reserve`
  zakázána a `Release` trvale povolena, takže `WF` vynutí její provedení.
  Vlastnost by měla projít (potvrdit TLC).
- Krok 4 (existující fairness): `services/inventory/holds.py` obsahuje jen
  `can_reserve`. Mechanismus, který zaručuje uvolnění holdu (např. TTL), v kódu
  není vidět. **`WF_vars(Release)` je proto otevřený, nedoložený předpoklad.**
  Při příští změně tohoto protokolu ho musí vlastnický tým doložit, nebo
  výsledek `EventuallyFree` brát jako podmíněný.

---

## 6. Kontrolní seznam pro PR se změnou protokolu

- [ ] Spec aktualizována, `X.cfg` a `X_liveness.cfg` existují a liveness cfg nemá `SYMMETRY`/`VIEW`/`CONSTRAINT`.
- [ ] TLC výstup (verze, příkaz, výsledek) přiložen.
- [ ] Každý liveness protipříklad má záznam podle sekce 4.
- [ ] Každá `WF`/`SF` ve změněném modulu má doložení podle kroku 4, nebo je označena jako otevřený předpoklad.
- [ ] Žádný protipříklad nebyl uzavřen jako K2–K4 bez recenzenta z jiného týmu.
- [ ] Ověření po opravě (krok 5) provedeno.
