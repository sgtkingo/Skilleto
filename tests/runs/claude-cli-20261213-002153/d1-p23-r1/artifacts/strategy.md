# Strategie: diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC nahlásí porušení temporální vlastnosti, rychle a opakovatelně
rozhodnout, **proč** k němu došlo a do které z pěti kategorií příčina patří:

| Kód | Příčina | Typická oprava |
| --- | --- | --- |
| **F-MISS** | Fairness ve specifikaci chybí nebo se nepoužije | Přidat `WF`/`SF`, opravit `.cfg` |
| **F-WEAK** | Fairness je příliš slabá (WF místo SF, `WF(Next)` místo fairness pro každý proces) | SF, nebo fairness pro každou akci a proces |
| **PROP** | Vlastnost je špatně formulovaná (příliš silná, chybný operátor, vakuitní) | Přeformulovat vlastnost |
| **MODEL** | Artefakt modelu: `CONSTRAINT`, symetrie, saturované čítače, malé konstanty | Upravit model, ne specifikaci |
| **BUG** | Skutečný livelock nebo hladovění v návrhu | Změnit algoritmus |

Pořadí kroků je důležité: nejdřív vyloučit levné příčiny (konfigurace, model),
teprve potom dělat závěry o návrhu.

---

## 0. Předpoklady běhu (zkontrolovat před čtením trasy)

1. **`.cfg` musí používat `SPECIFICATION Spec`**, ne `INIT`/`NEXT`.
   Při `INIT Init` / `NEXT Next` TLC fairnessové konjunkty ve `Spec` vůbec
   nevidí. To je nejčastější zdroj falešných liveness chyb.
2. `Spec` má tvar `Init /\ [][Next]_vars /\ Fairness`, kde `vars` obsahuje
   **všechny** proměnné. Chybějící proměnná v `vars` mění význam `WF_vars`/`SF_vars`.
3. Vlastnosti jsou v `PROPERTY`/`PROPERTIES`, ne v `INVARIANT` (invariant
   nesmí být temporální formule).
4. Zapsat si verzi TLC, příkaz, `.cfg`, hodnoty konstant a počet workerů.
   Bez toho není běh reprodukovatelný.
5. Varování TLC o **symetrii** u liveness je třeba brát vážně: s `SYMMETRY`
   může TLC liveness chyby přehlédnout nebo vrátit nesmyslnou trasu.
   Pro diagnostiku liveness symetrii vypnout.
6. `CONSTRAINT`/`ACTION_CONSTRAINT` ořezávají chování. Stav na hranici omezení
   nemá následníky, takže vzniká umělé „zaseknutí“ (stuttering), které vypadá
   jako porušení liveness (kategorie **MODEL**).

## 1. Klasifikace hlášení TLC

| Hlášení | Význam | Kam dál |
| --- | --- | --- |
| `Deadlock reached` | Žádná akce není povolena (bezpečnostní problém, ne liveness) | Opravit, nebo `-deadlock`, pokud je terminace záměrná |
| `Temporal properties were violated` + trasa končí `Stuttering` | Systém může navždy stát | Krok 2A |
| `Temporal properties were violated` + `Back to state N` | Nekonečný cyklus (lasso) | Krok 2B |
| `... not a valid temporal formula` / „cannot handle“ | Akční vlastnost není ve tvaru `[][A]_v`, nebo jde o nepodporovanou kombinaci | Přepsat vlastnost |

Trasa liveness je **lasso**: konečný prefix a pak buď stuttering, nebo cyklus
zpět na stav N. Prefix vysvětluje, *jak* se systém do situace dostal. Příčinu
ukazuje cyklus nebo stuttering. Analyzovat hlavně tuto část.

## 2. Rozbor trasy

### Příprava: zviditelnit povolenost akcí

Do trasy přidat sloupce `ENABLED` pro každou akci, která je pod fairness,
přes `ALIAS` (podporují novější verze TLC, ověřit na své verzi):

```tla
Alias == [ x |-> x, y |-> y,           \* původní proměnné
           enAcquire |-> [p \in Proc |-> ENABLED Acquire(p)],
           enRelease |-> [p \in Proc |-> ENABLED Release(p)] ]
```

```
\* v .cfg
ALIAS Alias
```

Pak vyplnit tabulku *akce × stav v cyklu*: povolena ano/ne, provedena ano/ne.
Provedení se pozná podle názvu akce u stavu v trase. Krok, který nezmění
`vars`, se nepočítá jako `<<A>>_vars`.

### 2A. Trasa končí stutteringem

1. Je v posledním stavu povolena nějaká akce, která má fairness?
   - **Ano, a má `WF`** → TLC by takový protipříklad neměl vrátit. Znovu
     zkontrolovat krok 0 (`SPECIFICATION` vs `INIT/NEXT`, obsah `vars`).
   - **Ano, ale nemá fairness** → **F-MISS**. Rozhodnout, zda implementace
     (plánovač, OS, síť) provedení akce opravdu zaručuje. Pokud ano,
     přidat `WF_vars(A)`.
   - **Ne, nic není povoleno** → v praxi deadlock, který je maskovaný
     (např. `-deadlock`) nebo vzniklý na hranici `CONSTRAINT` (**MODEL**).
     Jinak jde o **BUG** (systém se zasekne).
2. Pozor na fairness nad akcí, jejíž krok nemění `vars` (např. `UNCHANGED`
   ve všech větvích). Taková akce se nikdy nepočítá jako provedená.

### 2B. Trasa končí cyklem (`Back to state N`)

Pro každou fairness podmínku vyhodnotit cyklus:

| Situace v cyklu | `WF_v(A)` | `SF_v(A)` | Závěr |
| --- | --- | --- | --- |
| A je povolena **ve všech** stavech cyklu, ale není provedena | porušeno | porušeno | TLC by trasu neměl vrátit → zkontrolovat krok 0 a `vars` |
| A je povolena **jen občas**, není provedena | splněno | porušeno | Pokud má být A zaručená: **F-WEAK** (WF→SF) |
| A není v cyklu povolena nikdy | splněno | splněno | Fairness nepomůže. Hledat, proč je A trvale blokovaná (**BUG**, **PROP**) |
| A je v cyklu provedena | splněno | splněno | A není příčina, pokračovat další akcí |

Pokud cyklus splňuje všechny fairness podmínky, je to **férové** chování,
které porušuje vlastnost. Jde tedy o **BUG**, nebo o **PROP**.

Typické vzory:

- **Hladovění jednoho procesu při `WF_vars(Next)`**: `Next` se v cyklu provádí
  (jiné procesy postupují), takže fairness nad `Next` je splněna. Proces p ale
  nikdy nepostoupí. Oprava: `\A p \in Proc : WF_vars(Action(p))`, případně SF (**F-WEAK**).
- **Zámek / mutex**: `Acquire(p)` je povolena jen ve chvílích, kdy je zámek
  volný, a jiný proces ho vždy předběhne. WF nestačí, protože `Acquire(p)`
  není povolena *nepřetržitě*. Pomůže `SF_vars(Acquire(p))`, nebo férový návrh
  (fronta, ticket lock). Rozhodnout podle toho, co zaručuje cílová
  implementace: SF v modelu je předpoklad, ne vlastnost kódu.
- **Livelock**: všichni neustále provádějí kroky (např. retry/backoff, oba
  ustupují), cyklus je férový a nikdo nepostoupí → **BUG**.

## 3. Kontrola vlastnosti (kategorie PROP)

1. Operátor: `<>P` (jednou), `[]<>P` (nekonečně často), `<>[]P` (nakonec navždy),
   `P ~> Q` (každé P je následováno Q). Ověřit, že odpovídá požadavku.
   Častá chyba je `<>[]` tam, kde má být `[]<>`.
2. Kvantifikace: `\A p : <>Done(p)` vs. `<>\A p : Done(p)` mají různý význam.
3. Vakuita: u `P ~> Q` ověřit, že P je dosažitelné. Dočasně přidat
   invariant `~P` a očekávat jeho porušení.
4. Vlastnost musí být invariantní vůči stutteringu: akční části zapisovat ve
   tvaru `[][A]_v` nebo `<><<A>>_v`.

## 4. Kontrola modelu (kategorie MODEL)

- Ohraničené čítače, sekvence a kanály (`len < Max`): saturace vytvoří
  umělý cyklus nebo blokaci. Zvětšit mez a sledovat, zda se protipříklad
  posune s mezí. Pokud ano, jde o artefakt.
- `CONSTRAINT`: ověřit, zda stav na konci trasy leží na hranici omezení.
- Symetrie: vypnout (krok 0.5).
- Malé konstanty: zkusit 2 a 3 procesy. Některé livelocky vyžadují ≥ 3.
- Velké stavové prostory: liveness je drahá. Pro diagnostiku použít
  nejmenší model, který chybu ještě reprodukuje. `-lncheck final` odloží
  kontrolu liveness na konec běhu.

## 5. Oprava a ověření

1. **Jedna změna na jeden běh.** Zapsat hypotézu (kód kategorie), změnu
   a výsledek.
2. Fairness přidávat jen tam, kde ji skutečné prostředí zaručuje. Každý
   `WF`/`SF` zdokumentovat jako předpoklad (např. „plánovač je slabě férový
   vůči každému vláknu“).
3. Fairness formulovat nad **podakcemi `Next`**. Fairness nad akcí, která
   není součástí `Next`, může porušit machine closure a skrýt chyby
   bezpečnosti.
4. Po opravě znovu spustit **i invarianty**. Změna akcí kvůli liveness
   často rozbije bezpečnost.
5. Negativní test: dočasně fairness odebrat a ověřit, že se protipříklad
   vrátí. Tím se potvrdí, že oprava působí tím mechanismem, který předpokládáme.
6. Výsledek formulovat poctivě: „pro konstanty X v modelu Y TLC nenašel
   protipříklad“, ne „dokázáno“.

## 6. Šablona záznamu diagnostiky

```text
Běh:            <datum, verze TLC, příkaz, .cfg, konstanty, workers>
Vlastnost:      <název a formule>
Hlášení:        Stuttering | Back to state N | jiné
Prefix:         <stručně, jak se systém dostal do smyčky>
Cyklus:         <stavy i..j, akce v cyklu>
Fairness tabulka: <akce × (povolena vždy/občas/nikdy, provedena ano/ne)>
Kategorie:      F-MISS | F-WEAK | PROP | MODEL | BUG
Hypotéza:       <proč>
Změna:          <co se upravilo>
Ověření:        <nový běh, invarianty, negativní test>
Předpoklady:    <seznam WF/SF a jejich zdůvodnění v implementaci>
```

## 7. Rychlý checklist

- [ ] `SPECIFICATION Spec` v `.cfg`, `vars` obsahuje všechny proměnné
- [ ] Symetrie vypnutá, `CONSTRAINT` zkontrolované
- [ ] Trasa rozdělena na prefix a cyklus/stuttering
- [ ] `ALIAS` s `ENABLED` pro všechny akce pod fairness
- [ ] Tabulka povolenosti a provedení pro cyklus
- [ ] Vlastnost: správný operátor, kvantifikace, nevakuitní
- [ ] Zařazení do kategorie, jedna změna, nový běh
- [ ] Invarianty znovu ověřeny, negativní test fairness
- [ ] Předpoklady fairness zdokumentovány
