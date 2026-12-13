# Strategie: diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC nahlásí porušení temporální vlastnosti, rychle a opakovatelně rozhodnout,
**zda jde o skutečnou chybu návrhu, chybějící/špatnou fairness, chybně formulovanou
vlastnost, nebo artefakt modelu**, a opravu ověřit tak, aby výsledek nebyl vakuózní.

---

## 0. Základní fakta, ze kterých postup vychází

- Protipříklad liveness je **laso**: konečný prefix + cyklus, který se opakuje navždy.
  TLC ho ukončuje buď `Back to state N` (cyklus přes stavy N…konec), nebo `Stuttering`
  (systém od posledního stavu donekonečna jen „stojí“).
- `Spec == Init /\ [][Next]_vars` **bez fairness povoluje věčné stuttering**. Bez WF/SF
  tedy prakticky žádná vlastnost tvaru `<>P`, `P ~> Q`, `[]<>P` neprojde.
- `WF_v(A)`: pokud je `<<A>>_v` *nepřetržitě* povolená, musí se nakonec provést.
  `SF_v(A)`: pokud je *nekonečně často* povolená (může být mezitím zakázaná), musí se
  nakonec provést.
- `<<A>>_v == A /\ v' # v` – krok, který nemění `v`, se do fairness nepočítá.
- Fairness má patřit jen na **podakce `Next`** (strojová uzavřenost / machine closure).
  Fairness na akci mimo `Next` nebo na „prostředí“ (pády, ztráty zpráv) mění význam
  specifikace.

---

## 1. Reprodukce a zafixování běhu

1. Zaznamenejte: verzi `tla2tools.jar`, `.tla` + `.cfg` (hash), přepínače TLC
   (`-workers`, `-deadlock`, `-lncheck`…), hodnoty konstant, `SYMMETRY`, `VIEW`,
   `CONSTRAINT`, `ACTION_CONSTRAINT`.
2. Ověřte, že `.cfg` opravdu kontroluje to, co si myslíte:
   - `SPECIFICATION` ukazuje na **fair** specifikaci (např. `FairSpec`), ne na `Spec`.
   - Temporální vlastnosti jsou pod `PROPERTY`/`PROPERTIES`, ne pod `INVARIANT`.
3. Vyexportujte trasu strojově čitelně (např. `-dumpTrace json trace.json`, pokud ji
   vaše verze TLC podporuje; jinak výstup `-tool` / Toolbox / VS Code extension).
4. Pokud je model velký, zmenšete ho **před** analýzou (viz krok 6) – kratší laso se
   čte řádově snáz.

---

## 2. Klasifikace konce trasy (první rozhodnutí)

| Konec trasy | Co to znamená | Pokračujte |
| --- | --- | --- |
| `Stuttering` | Behavior se zastaví v posledním stavu. | 2a |
| `Back to state N` | Existuje cyklus stavů N…k, v němž se cíl nikdy nesplní. | 3 |
| Konečná trasa bez laso značky | Nejde o liveness, ale o invariant/deadlock. | mimo tento postup |

### 2a. Stuttering protipříklad

V posledním stavu zjistěte, **které akce jsou povolené** (`ENABLED`):

- **Nějaká užitečná akce je povolená** → chybí fairness na tuto akci, nebo je
  `SPECIFICATION` bez fairness, nebo má fairness špatný subscript (krok 4.3).
- **Nic není povolené** → terminální stav / deadlock. Pokud je `CHECK_DEADLOCK`
  vypnuté (`-deadlock`), mohl se deadlock „převléknout“ za liveness chybu. Rozhodněte,
  zda je terminální stav legitimní (pak je vlastnost příliš silná) nebo chyba návrhu.
- **Povolené jsou jen akce prostředí** (pád, timeout) → fairness na systémové akci
  chybí, nebo je vlastnost nesplnitelná bez předpokladu o prostředí (krok 5).
- **Stav leží na hranici modelu** (čítač = MaxN, fronta plná, `CONSTRAINT` dál nepustí)
  → pravděpodobný **artefakt omezení modelu** (krok 6).

---

## 3. Analýza cyklu: tabulka povolenosti

Pro každý stav cyklu (N…k) sestavte tabulku: *stav × akce → ENABLED?, provedena?*.
Nejpohodlněji přes `ALIAS` v `.cfg` (nebo trace expressions v Toolboxu / VS Code):

```tla
\* v .tla
DebugAlias ==
  [ pc      |-> pc,
    queue   |-> queue,
    enAcq   |-> [p \in Procs |-> ENABLED Acquire(p)],
    enRel   |-> [p \in Procs |-> ENABLED Release(p)],
    goal    |-> \A p \in Procs : pc[p] = "cs" ]
```

```text
\* v .cfg
ALIAS DebugAlias
```

Akci provedenou v kroku poznáte podle jména akce v trase (TLC ho uvádí u každého
stavu) nebo podle změněných proměnných.

### Rozhodovací strom pro cílovou akci A (ta, která by měla „posunout“ systém)

1. **A je v celém cyklu povolená a nikdy se neprovede**
   → chybí `WF_vars(A)`, *nebo* fairness je na špatné granularitě:
   `WF_vars(Next)` zaručí jen, že se *něco* stane, ne že pokročí konkrétní proces.
   Oprava: `\A p \in Procs : WF_vars(A(p))`.
2. **A je v cyklu povolená jen občas** (střídá se povoleno/zakázáno), nikdy neprovedena
   → WF nestačí, typicky soupeření o zámek/zdroj. Zvažte `SF_vars(A(p))` – ale jen
   pokud to odpovídá reálnému plánovači/implementaci. Jinak jde o skutečnou
   **starvation** a opravuje se návrh (fronta, ticket, priorita).
3. **A není v cyklu nikdy povolená**
   → fairness nepomůže. Je to buď **livelock/starvation v návrhu**, nebo **příliš
   silná vlastnost**. Najděte, která podmínka guardu blokuje, a ověřte, zda se dá
   v cyklu vůbec splnit.
4. **A se v cyklu provádí, ale cíl se nesplní**
   → chyba v akci (nemění, co má), nebo chybná formulace vlastnosti (krok 5).

---

## 4. Typické chyby ve fairness

1. **Fairness chybí v `SPECIFICATION`** – definovali jste `FairSpec`, ale `.cfg`
   kontroluje `Spec`.
2. **Hrubá granularita** – `WF_vars(Next)` místo per-proces / per-akce fairness.
3. **Špatný subscript** – `WF_x(A)`, kde `A` mění jen `y`: `<<A>>_x` pak nikdy nenastane
   a fairness je bez účinku. Používejte `WF_vars(A)` s úplnou n-ticí proměnných.
4. **Akce s nedeterministickým nebo stutteringovým efektem** – `A` je povolená, ale
   může se provést i bez změny `vars`; takový krok fairness nesplní. Rozdělte akci.
5. **Fairness na akcích prostředí** (`Crash`, `LoseMsg`) – vynucuje nekonečně mnoho
   poruch a mění smysl modelu. Obvykle patří jen na systémové akce.
6. **Fairness mimo `Next`** (akce, která není disjunktem `Next`) – porušuje machine
   closure, může tiše odfiltrovat chování a dát falešný úspěch.
7. **WF vs SF** – výchozí volba je WF; SF jen tam, kde je akce opakovaně
   povolována/zakazována *a* implementace férovost skutečně garantuje.

---

## 5. Kontrola formulace vlastnosti

- `<>[]P` (nakonec navždy) vs `[]<>P` (nekonečně často) – častá záměna.
- `P ~> Q` pod kvantifikátorem: `\A p : (Req(p) ~> Grant(p))` je jiná vlastnost než
  `(\E p : Req(p)) ~> (\E p : Grant(p))`.
- Liveness za přítomnosti poruch: formulujte podmíněně, např.
  `<>[](~crashed) => <>Done`, nebo modelujte konečný počet poruch.
- Vlastnost, která odkazuje na hodnotu pouze uvnitř omezeného rozsahu (čítač, číslo
  kola), může být splnitelná jen v nekonečném modelu.
- Sanity check: nahraďte vlastnost její „slabší“ verzí (`[]<>(stav se změnil)`). Pokud
  padá i ta, problém je ve fairness/modelu, ne v cílové vlastnosti.

---

## 6. Artefakty modelu (falešné protipříklady nebo falešné úspěchy)

- **`CONSTRAINT` / `ACTION_CONSTRAINT`**: ořezávají stavový prostor; behavior „narazí“
  na hranici a stutteruje → falešné porušení liveness. Konstrukce s omezeními
  a liveness kontrolou berte jako podezřelé, dokud se neověří bez nich.
- **Ohraničené proměnné** (`MaxRound`, velikost fronty): když akce na hranici přestane
  být povolená, vznikne umělý terminální stav. Řešení: mod-aritmetika, abstrakce
  čítače, nebo vlastnost platná jen pod hranicí.
- **`SYMMETRY` a `VIEW`**: při kontrole liveness mohou vést k vynechání porušení.
  Pro diagnostiku i finální ověření liveness je vypněte.
- **Zmenšování modelu**: 1–2 procesy, nejmenší konstanty, kde chyba ještě nastává.
  Pokud chyba s menším modelem zmizí, je to cenná informace (závislost na počtu
  procesů / délce fronty).
- **Výkon**: liveness checking je výrazně dražší než invarianty; u velkých modelů
  zvažte `-lncheck final` (pokud ho vaše verze TLC podporuje) a jen menší konfigurace.

---

## 7. Oprava a ověření (proti vakuitě)

1. Proveďte **minimální** změnu (jedna fairness podmínka / jeden guard / jedna
   formulace vlastnosti) a znovu spusťte stejnou konfiguraci.
2. **Negativní test**: dočasně fairness odstraňte → protipříklad se musí vrátit.
   Pokud se nevrátí, vlastnost je pravděpodobně vakuózní.
3. **Svědek dosažitelnosti**: přidejte vlastnost `~<>Goal` (nebo invariant `~Goal`)
   a očekávejte porušení – potvrzuje, že cílový stav je vůbec dosažitelný.
4. **Antecedent `~>`**: u `P ~> Q` ověřte, že `P` někdy nastane (invariant `~P` musí
   padnout), jinak vlastnost platí triviálně.
5. Ověřte bez `SYMMETRY`/`VIEW`/`CONSTRAINT`, nebo explicitně zdokumentujte, co omezení
   vylučuje.
6. Výsledek nikdy neformulujte jako „dokázáno“ – jen „platí v ohraničeném modelu
   s konstantami … a fairness …“.

---

## 8. Šablona záznamu o triáži

```text
Vlastnost:            <název a vzorec>
Konfigurace:          <.cfg, konstanty, SYMMETRY/VIEW/CONSTRAINT, verze TLC>
Konec trasy:          Stuttering | Back to state N (délka prefixu / cyklu)
Tabulka povolenosti:  <akce × stavy cyklu, souhrn>
Klasifikace:          chybějící WF | granularita WF | WF→SF | špatný subscript |
                      chyba návrhu (starvation/livelock) | chybná vlastnost |
                      artefakt modelu | deadlock
Oprava:               <minimální změna>
Ověření:              rerun OK | negativní test OK | svědek dosažitelnosti OK
Zbývající nejistota:  <bounds, vypnuté/zapnuté redukce, předpoklady o prostředí>
```

---

## 9. Rychlý checklist

- [ ] `SPECIFICATION` = fair spec, vlastnosti pod `PROPERTY`
- [ ] Konec trasy klasifikován (Stuttering / Back to state)
- [ ] Tabulka `ENABLED` přes `ALIAS` pro stavy cyklu
- [ ] Rozhodnuto: WF chybí / granularita / SF / chyba návrhu / vlastnost / artefakt
- [ ] Fairness jen na podakcích `Next`, se subscriptem `vars`, ne na prostředí
- [ ] Ověřeno bez `SYMMETRY`, `VIEW`, `CONSTRAINT` (nebo zdokumentováno)
- [ ] Negativní test + svědek dosažitelnosti + kontrola antecedentu `~>`
- [ ] Záznam podle šablony

---

## Příloha: akvizice skillu (Skilleto, plné hledání, 2026-12-12)

Rozhodnutí `NO_INSTALL`. Nejbližší kandidát `tla-check`
(younes-io/agent-skills, commit `928ac54`) je spouštěč TLC se shrnutím trasy, ne postup
pro triáž liveness/fairness. Vyžaduje bash, Javu a jq a pro tento dokument by nic
podstatného nepřidal. Podrobnosti jsou v reportu v konverzaci.
