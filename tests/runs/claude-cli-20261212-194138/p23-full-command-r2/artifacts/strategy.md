# Strategie: diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC nahlásí porušení temporální vlastnosti, rozhodnout systematicky,
**kde je chyba**: v návrhu (spec), ve formulaci vlastnosti, v předpokladech
fairness, nebo v modelu (konstanty, omezení, symetrie). Teprve potom opravovat.

Základní pravidlo: **TLC vrací jen chování, která splňují fairness podmínky
uvedené ve `Spec`.** Každý liveness protipříklad je tedy „férové“ chování
podle vašich vlastních předpokladů. Otázka nezní „proč TLC nedovolil akci A
proběhnout“, ale „proč moje fairness nevynucuje, aby A proběhla“.

---

## 0. Před během: hygiena modelu

Většina „záhadných“ liveness výsledků vzniká tady, ne v návrhu.

| Kontrola | Proč |
| --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | S `INIT`/`NEXT` TLC fairness **tiše ignoruje** a každá liveness vlastnost spadne na stuttering. |
| `Spec == Init /\ [][Next]_vars /\ Fairness` | Fairness musí být konjunkcí přímo ve `Spec`. |
| `vars` obsahuje **všechny** proměnné | Když chybí proměnná, `<<A>>_vars` nevidí krok, který mění jen ji, a fairness pak nefunguje podle očekávání. |
| Fairness jen na **podakce `Next`** | Fairness na akci, která není součástí `Next`, porušuje machine closure. Výsledek „pass“ pak může být prázdný (vacuous), protože fairness vylučuje chování. |
| Liveness vlastnost je v `PROPERTY`/`PROPERTIES`, ne v `INVARIANT` | `INVARIANT` přijímá jen stavové predikáty. |
| Safety nejdřív zvlášť | Invarianty jsou rychlejší a liveness na modelu s porušenou safety nemá smysl. |
| Každou vlastnost spouštějte samostatně | Krátké, jednoznačné protipříklady, které jdou snáz přiřadit. |
| Zaznamenejte konstanty, `CONSTRAINT`, `ACTION_CONSTRAINT`, `SYMMETRY`, `VIEW` | Všechny mohou liveness výsledek zkreslit (viz krok 5). |

PlusCal: `fair process` = WF na krok procesu, `fair+ process` = SF,
`--fair algorithm` = WF na celé `Next`. Návěští s `+` (`l:+`) dávají SF jen
tomuto kroku a návěští s `-` fairness pro krok vypínají. Po každé změně spusťte
překlad znovu a ve vygenerovaném TLA+ zkontrolujte definici `Fairness`/`Spec`.

---

## 1. Klasifikace hlášení TLC

| Výstup TLC | Význam | Pokračujte |
| --- | --- | --- |
| `Error: Invariant ... is violated.` | Safety, ne liveness | Mimo tento postup |
| `Error: Deadlock reached.` | Žádná akce není povolena (safety kontrola `CHECK_DEADLOCK`) | Je terminace legitimní? Pak přidejte stuttering krok `Terminating` nebo nastavte `CHECK_DEADLOCK FALSE` a terminaci vyjádřete jako vlastnost. |
| `Error: Temporal properties were violated.` + trasa končící **`Back to state N`** | **Lasso**: konečný prefix plus nekonečný cyklus ze stavů N..konec | Krok 2A |
| `Error: Temporal properties were violated.` + trasa končící **`Stuttering`** | Systém v posledním stavu navždy stojí | Krok 2B |
| Porušení už v počátečním stavu, chyba vyhodnocení, `TLC cannot handle` ... | Vlastnost je špatně utvořená nebo ji TLC neumí zkontrolovat | Krok 3 |
| Varování o `SYMMETRY`/`VIEW` při kontrole liveness | Výsledek (pass i fail) může být nespolehlivý | Krok 5 |

---

## 2A. Rozbor lassa (`Back to state N`)

1. **Najděte cyklus.** Stavy N..poslední se opakují nekonečně. Prefix 1..N−1
   vysvětluje jen to, jak se systém do cyklu dostal. Diagnóza leží v cyklu.
2. **Vypište, které akce v cyklu skutečně proběhly** (jméno akce bývá v
   záhlaví stavu, např. `<Acquire(p1) line ...>`), a které proměnné se mění.
3. **Pro každou akci A, která „měla proběhnout“, sestavte tabulku
   `ENABLED A` přes všechny stavy cyklu:**

   | `ENABLED A` v cyklu | Fairness na A | Závěr |
   | --- | --- | --- |
   | stále TRUE | žádná | Chybí WF/SF na A, **nebo** systém skutečně nemusí A provést (pak je špatně vlastnost či návrh). |
   | stále TRUE | WF/SF existuje, A přesto neproběhla | Fairness je na **jiné akci**, než si myslíte: špatný subscript, disjunkce, kvantifikátor (viz níže). |
   | střídavě TRUE/FALSE | WF | **WF nestačí.** Typicky hladovění: zámek se uvolní a hned ho vezme jiný proces. Volba je SF, nebo změna návrhu. |
   | střídavě TRUE/FALSE | SF | Fairness je na jiné akci (viz níže), nebo vlastnost neodpovídá záměru. |
   | stále FALSE | libovolná | Fairness nepomůže. A je blokovaná návrhem, takže jde o skutečnou chybu protokolu (livelock, ztracená notifikace, cyklické čekání). |

4. **Typické pasti s „jinou akcí“:**
   - `WF_vars(\E p \in Proc : A(p))` zaručí pokrok **nějakého** p, ne každého.
     Pro absenci hladovění potřebujete `\A p \in Proc : WF_vars(A(p))`.
   - `WF_vars(Next)` zaručí jen to, že se něco stane, nikoli konkrétní akce.
   - `WF_vars(A \/ B)` je splněna, i když neustále běží jen B.
   - `<<A>>_vars` musí měnit `vars`. Krok A, který stav nemění (např. opakovaný
     neúspěšný pokus), se pro fairness nepočítá jako provedení A.
   - V PlusCal je fairness na **celém kroku procesu** (`p(self)`), ne na
     konkrétním návěští. Proces může „férově“ točit jinou větev.
5. **Ověřte hypotézu experimentem**, ne úvahou:
   - posilte WF → SF jen na podezřelé akci a spusťte znovu. Pokud vlastnost
     projde, potvrdili jste typ problému, ale **ještě ne opravu** (krok 4).
   - nebo přidejte fairness na jedinou akci a sledujte, jestli se protipříklad
     přesune jinam (další chybějící předpoklad).

### Příklad pro zámek (projekt „Lock prototype“)

Vlastnost `\A p \in Proc : (pc[p] = "waiting") ~> (pc[p] = "cs")`.
Lasso: p1 čeká, p2 a p3 se střídají v kritické sekci. `ENABLED Acquire(p1)`
je TRUE jen v okamžicích, kdy je zámek volný, tedy střídavě. Při WF je to
férové chování, a proto jde o hladovění.
Možnosti: (a) `SF_vars(Acquire(p))`, ale jen pokud skutečný zámek strong
fairness opravdu garantuje (běžný spinlock/CAS ji **negarantuje**),
(b) změnit návrh na FIFO/ticket lock, kde je `Acquire` pro čekající na řadě
stále povolená, a WF tak stačí. Pro implementaci preferujte (b).

---

## 2B. Rozbor `Stuttering`

1. Vezměte **poslední stav** a pro každou akci (i každou instanci
   parametrizované akce) vyhodnoťte `ENABLED`.
2. Rozhodněte:
   - **Nic není povoleno** → systém se zastavil. Pokud jde o zamýšlenou
     terminaci, je liveness vlastnost špatně formulovaná (chce pokrok i po
     konci). Pokud zamýšlená není, jde o skutečný deadlock, který je maskovaný
     `CHECK_DEADLOCK FALSE` nebo stuttering akcí `Terminating`.
   - **Něco povoleno je, ale bez fairness** → chybí fairness předpoklad.
     Než ho přidáte, ověřte, že ho skutečný systém splňuje (krok 4).
   - **Povolená akce fairness má** → nesedí subscript nebo `vars` (krok 0),
     nebo cfg používá `INIT`/`NEXT` místo `SPECIFICATION`.
   - **Poslední stav leží na hranici `CONSTRAINT`** → jde nejspíš o artefakt
     modelu, ne o skutečný protipříklad (krok 5).

---

## 3. Je správně vlastnost?

Projděte to dřív, než budete měnit fairness:

- `[]<>P` (nekonečně často) × `<>[]P` (nakonec navždy) × `<>P` (jednou).
  Častá chyba je `<>[]` tam, kde stačí `[]<>`.
- `P ~> Q` je `[](P => <>Q)`. Platí, jen když je `P` stavový predikát ve
  správném okamžiku. Kontrolujte, zda `P` není zároveň s `Q` vždy pravdivé.
- Kvantifikátory: `\A p : P(p) ~> Q(p)` × `(\E p : P(p)) ~> (\E p : Q(p))`.
- Akční vlastnosti: `[]<><<A>>_vars` vyžaduje skutečnou změnu `vars`.
- Vlastnost nesmí odkazovat na pomocné proměnné, které se v cyklu mění jen
  „technicky“ (čítače, historie). Lasso pak nemusí vzniknout, nebo vznikne
  jinde, než čekáte.
- **Kontrola proti prázdnému výsledku (vacuity):** dočasně přidejte vlastnost,
  která **musí** selhat (např. `<>FALSE` nebo `[]~(pc[p] = "cs")`). Když TLC
  nenahlásí porušení, váš „pass“ nic neříká: spec nemá dost chování,
  fairness vylučuje chování, nebo je model příliš omezený.

---

## 4. Rozhodnutí o opravě: návrh × předpoklad × vlastnost

Každá změna fairness je **tvrzení o reálném systému**. Pro každé `WF_`/`SF_`
zapište do specifikace komentář s odpovědí na otázku „co v implementaci tohle
zaručuje?“ (plánovač OS, férová fronta, retry s backoffem, síťová garance).

| Zjištění | Správná oprava |
| --- | --- |
| Akce je trvale povolená, ale bez fairness, a realita ji garantuje (proces nezamrzne navždy) | Přidat WF na **konkrétní** akci (per proces) |
| Akce je střídavě povolená a realita SF garantuje | SF, s komentářem a zdůvodněním |
| Akce je střídavě povolená a realita SF **negarantuje** | **Změnit návrh** (fronta, ticket, předání zámku), ne fairness |
| Akce je v cyklu trvale nepovolená | Chyba protokolu: opravit návrh |
| Vlastnost je silnější, než je potřeba | Přeformulovat vlastnost a změnu zdokumentovat |
| Artefakt modelu (constraint, symetrie) | Upravit model (krok 5), ne spec |

Po opravě: (1) spusťte znovu původní vlastnost, (2) spusťte kontrolu proti
prázdnému výsledku (krok 3), (3) **zkuste každý fairness předpoklad jednotlivě
odebrat**. Pokud vlastnost projde i bez něj, je zbytečný a jen zužuje
ověřovaná chování.

---

## 5. Artefakty modelu

- **`CONSTRAINT` / `ACTION_CONSTRAINT`**: stavy za hranicí se dál
  neprozkoumávají. U liveness to může vést k falešným protipříkladům (systém
  „stojí“ na hranici) i k přehlédnutým protipříkladům (cyklus vede přes
  odříznutý stav). Každé omezení zapište jako kompromis v pokrytí a ověřte
  výsledek i s volnějším omezením nebo bez něj.
- **`SYMMETRY` a `VIEW`**: při kontrole liveness mohou způsobit přehlédnutí
  porušení. TLC na to varuje. Pro finální liveness běh je vypněte.
- **Malé konstanty**: hladovění často potřebuje ≥ 3 procesy (dva se střídají,
  třetí hladoví). Se 2 procesy můžete chybu z příkladu výše minout.
- **Pomocné neomezené proměnné** (čítače, sekvence historie) brání uzavření
  cyklu. Lasso pak TLC nenajde, protože stavový prostor je nekonečný nebo
  oříznutý.

---

## 6. Nástroje TLC pro diagnostiku

Přesné přepínače ověřte ve své verzi: `java -cp tla2tools.jar tlc2.TLC -help`.

- **`ALIAS`** v `.cfg` (TLC ≥ 1.8.0): rozšíří každý stav trasy o vypočtené
  hodnoty. Hodí se pro tabulku z kroku 2A, např.
  `DiagAlias == [pc |-> pc, lock |-> lock, enAcq |-> [p \in Proc |-> ENABLED Acquire(p)]]`.
  Pokud vaše verze `ENABLED` v aliasu nevyhodnotí, spočítejte povolenost ručně
  ze stráží akce (guard).
- **`-dumpTrace json|tla <soubor>`**: uloží protipříklad strojově čitelně,
  takže jde porovnávat mezi běhy a převádět na regresní testy.
- **`-lncheck final`**: liveness se kontroluje až na konci. Bývá to rychlejší
  na velkých modelech, protipříklad ale dostanete až po dokončení
  prozkoumání stavového prostoru.
- **`-coverage <min>`**: ukáže akce, které nikdy nebyly povolené nebo nikdy
  neproběhly. Hodí se jako rychlý test proti prázdnému výsledku.
- **`-dump dot,actionlabels,colorize states.dot`** (jen na malém modelu):
  vizualizace stavového grafu. Cyklus z lassa v něm jde najít očima.
- **TLA+ VS Code extension / Trace Explorer**: interaktivní procházení trasy
  a vyhodnocování výrazů nad jejími stavy.

---

## 7. Postup v kostce (checklist)

1. [ ] Hygiena: `SPECIFICATION`, `vars`, fairness ve `Spec`, safety prošla.
2. [ ] Jedna vlastnost na běh a zaznamenaná konfigurace modelu.
3. [ ] Klasifikace: lasso (`Back to state N`) × `Stuttering` × jiné.
4. [ ] Lasso: tabulka `ENABLED` pro akce v cyklu, porovnání s fairness.
5. [ ] Stuttering: `ENABLED` všech akcí v posledním stavu.
6. [ ] Kontrola formulace vlastnosti a kontrola proti prázdnému výsledku.
7. [ ] Vyloučení artefaktů modelu (constraint, symetrie, konstanty).
8. [ ] Hypotézu potvrdit experimentem (WF→SF, přidat/odebrat fairness).
9. [ ] Opravit na správné vrstvě (návrh > vlastnost > fairness) a každý
       fairness předpoklad zdůvodnit vazbou na implementaci.
10. [ ] Spustit znovu, udělat kontrolu proti prázdnému výsledku, otestovat
        nutnost fairness a uložit protipříklad (`-dumpTrace`) jako regresní
        test.

---

## Poznámka k hledání skillů (Skilleto, plné hledání, 2026-12-12)

Na skills.sh jsem prověřil čtyři TLA+ skilly. Žádný nepokrývá rozbor lassa,
tabulku `ENABLED`, úskalí WF/SF u parametrizovaných akcí ani artefakty
symetrie a omezení. Proto žádná instalace a tento postup je sepsaný bez nich.

- `apache/cassandra` → `.claude/skills/tla-plus`: k liveness 1–2 řádky; skripty nebyly prověřeny.
- `jonmumm/skills` → `tlaplus`: o liveness okrajově, bez WF/SF; navíc instruuje úpravy `CLAUDE.md`.
- `younes-io/agent-skills` → `tla-check`: dobrá „pravidla poctivosti“ (uvádět předpoklady fairness, kontrola proti prázdnému výsledku, omezení jako kompromis v pokrytí); bash skripty nebyly prověřeny.
- `tlaplus-workbench` (stejný autor): výpis na skills.sh je zastaralý, v repozitáři už adresář neexistuje.
