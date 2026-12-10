# Diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Postup pro třídění chyb, kdy TLC hlásí porušenou temporální vlastnost. Cíl je
rychle rozhodnout, zda jde o **skutečnou chybu návrhu**, o **chybějící nebo
špatnou fairness**, o **příliš silnou vlastnost**, nebo o **artefakt modelu**
(konstanty, CONSTRAINT, SYMMETRY, VIEW).

---

## 0. Předpoklady

- Specifikace má tvar `Spec == Init /\ [][Next]_vars /\ Fairness` a vlastnost je
  v `.cfg` uvedena jako `PROPERTY` (ne `INVARIANT`).
- Pojmenujte každou podakci zvlášť, například `Next == \E p \in Proc : Acquire(p) \/ Release(p) \/ ...`.
  Bez pojmenovaných akcí nejde trace číst po akcích ani zadat fairness po procesech.
- Do `.cfg` přidejte `ALIAS` s odvozenými výrazy, které budete při čtení trace
  potřebovat, například `ENABLED Acquire(p)` pro každé `p`, frontu nebo vlastníka zámku.
  Pomocí `-dumpTrace json trace.json` nebo `-dumpTrace tla trace.tla` (TLC 1.8+)
  si trace uložte k dalšímu zkoumání.

---

## 1. Klasifikace hlášení (nejdřív zjistěte, co se vlastně porušilo)

| Hlášení TLC | Typ | Kam dál |
| --- | --- | --- |
| `Invariant X is violated` | safety | mimo rozsah tohoto postupu |
| `Deadlock reached` | safety (žádný následník) | §6, nebo vypnout kontrolu deadlocku, je-li konec chování zamýšlený |
| `Temporal properties were violated.` + poslední stav **`Stuttering`** | liveness, systém se zastavil | §2 |
| `Temporal properties were violated.` + **`Back to state N`** | liveness, nekonečný cyklus (lasso) | §3 |
| varování o SYMMETRY / VIEW / CONSTRAINT při kontrole liveness | potenciálně nevalidní výsledek | §5 vždy před dalším krokem |

Liveness protipříklad je vždy **nekonečné chování**: konečný prefix plus smyčka.
Smyčka je buď stuttering (stav se donekonečna opakuje), nebo návrat do stavu N.
Prefix jen ukazuje, jak se tam systém dostal. **Diagnóza se dělá na smyčce.**

---

## 2. Protipříklad se stutteringem (systém „zamrzne“)

Chování dojde do stavu S a dál už jen stutteruje. Ptejte se v tomto pořadí:

1. **Je v S nějaká podakce `Next` povolená?** (podívejte se na `ENABLED A` v ALIAS)
   - **Ano, a nemá fairness** → nejčastější případ. Spec dovoluje „nic nedělat
     navždy“. Rozhodněte, zda má být akce fair:
     - akce systému (předání zámku, doručení zprávy, timeout) → obvykle `WF_vars(A)`;
     - akce prostředí (klient *chce* zámek) → fairness obvykle **ne**, vlastnost
       je pak potřeba podmínit (`Requested(p) ~> Holds(p)`, ne `<>Holds(p)`).
   - **Ano, má `WF_vars(A)`, a přesto stutteruje** → zkontrolujte, zda je
     `<<A>>_vars` skutečně možné: pokud `A` v S nemění žádnou proměnnou z `vars`
     (nebo `vars` neobsahuje měněnou proměnnou), WF nic nevynutí. Opravte
     `vars` nebo `A`.
   - **Ne, nic není povolené** → skutečné uváznutí na úrovni liveness (deadlock,
     který TLC nenahlásil, protože je vypnutý nebo protože Next obsahuje
     stuttering disjunkt typu `Terminating`). Viz §6.
2. **Je S stav na hranici CONSTRAINT?** Pokud všichni následníci S porušují
   `CONSTRAINT`, TLC je nevidí a chování „končí“ → **falešný stuttering**. Viz §5.

---

## 3. Protipříklad s cyklem (`Back to state N`)

Vypište si pro smyčku (stavy N…konec) tabulku:

| Akce | Provedena ve smyčce? | Povolena ve smyčce? (vždy / někdy / nikdy) | Fairness |
| --- | --- | --- | --- |

Pak aplikujte pravidla (TLC nikdy nevrátí smyčku, která porušuje
deklarovanou fairness, takže tabulka vždy vyhoví všem WF/SF podmínkám):

1. **Akce s WF je ve smyčce „vždy povolená“ a nikdy provedená** → nemůže nastat
   (TLC by smyčku vyřadil). Pokud to tak vypadá, čtete špatně `ENABLED`, nebo je
   fairness zapsána nad jinou akcí, než si myslíte (např. `WF_vars(Next)` místo
   `WF_vars(A)`).
2. **Akce je „někdy povolená“ a nikdy provedená, má jen WF** → klasické
   **přerušovaně povolené** provedení (např. `await lock = FREE` a jiný proces zámek
   pořád znovu bere). Řešení:
   - je-li to zamýšlená vlastnost implementace, změňte na `SF_vars(A)`
     (v PlusCal `fair+ process`);
   - pokud skutečná implementace silnou fairness neposkytuje (OS plánovač, spinlock),
     **jde o skutečnou chybu, ne o chybějící fairness** → upravte algoritmus
     (fronta, ticket lock, aging).
3. **Smyčku tvoří jen kroky jednoho procesu, jiný proces hladoví** a fairness je
   `WF_vars(Next)` → fairness je příliš hrubá. `WF_vars(Next)` zaručí jen, že *něco*
   se stane. Použijte fairness po procesech: `\A p \in Proc : WF_vars(Step(p))`.
4. **Akce se ve smyčce provádějí, ale „cíl“ se nedostaví** → buď skutečný livelock
   (zprávy se ztrácejí a znovu posílají, retry bez backoffu), nebo je vlastnost
   příliš silná (viz §4).
5. **Smyčka prochází čítačem/verzí, který se vrací na začátek** → podezření na
   ohraničení modelu (modulo, `MaxRetries` po přetečení), viz §5.

---

## 4. Je špatně vlastnost, ne systém?

- Záměna operátorů: `[]<>P` (nekonečně často) × `<>[]P` (nakonec navždy) ×
  `<>P` (aspoň jednou). Cyklus, ve kterém P pravidelně platí, porušuje `<>[]P`,
  ale ne `[]<>P`.
- `P ~> Q`: ověřte, že Q je vůbec dosažitelné. Dejte dočasně `INVARIANT ~Q`.
  Když TLC nenajde porušení, Q nikdy nenastane a jde o chybu modelu, ne fairness.
- Nepodmíněná vlastnost nad akcí prostředí (`<>Holds(p)` pro proces, který nikdy
  nežádá) → přepište na `~>` s předpokladem.
- Vlastnost nad stavovou funkcí, která se v pravém stavu nemění (zapomenutá
  proměnná v `vars`), dává falešné cykly.

---

## 5. Artefakty modelu: zkontrolujte vždy

| Artefakt | Proč vadí liveness | Kontrola / náprava |
| --- | --- | --- |
| `CONSTRAINT` | Stavy mimo hranici nejsou prozkoumány, chování na hranici „končí“ → falešný stuttering nebo chybějící cykly | Nahraďte omezení ohraničením přímo v `Next` (guard), nebo ověřte, že trace hranice nedosahuje |
| `ACTION_CONSTRAINT` | Totéž pro přechody | Stejně |
| `SYMMETRY` | Kontrola liveness se symetrií může dávat nesprávné výsledky (TLC varuje) | Pro liveness běh symetrii vypněte |
| `VIEW` | Slučuje stavy, cyklus ve view nemusí být cyklem ve spec | Pro liveness běh vypněte |
| malé konstanty (`N = 2`, `MaxMsg = 1`) | Ohraničení může vytvořit cyklus nebo zablokovat progres | Zopakujte s o 1 větší hodnotou; chyba, která zmizí, je podezřelá |
| fairness mimo podakce `Next` | Porušení machine closure: fairness začne omezovat i safety | Fairness dávejte jen na podakce `Next` |

---

## 6. Skutečný deadlock nebo livelock

- **Deadlock**: v posledním stavu není nic povolené. Najděte guard, který blokuje
  (pomocí ALIAS s `ENABLED` každé akce), a zjistěte, která změna ho trvale vypnula.
- **Livelock**: akce běží, stav se točí v cyklu bez progresu. Najděte v cyklu
  „ztrátový“ krok (ztráta zprávy, rollback, timeout) a rozhodněte, zda reálný systém
  má mechanismus, který cyklus přeruší (backoff, fairness kanálu). Pokud ano,
  modelujte ho explicitně (fairness na doručení, `SF` na úspěšný pokus).

---

## 7. Postup krok za krokem (checklist)

1. [ ] Ověřit typ hlášení (§1) a vypsat varování TLC o SYMMETRY/VIEW/CONSTRAINT.
2. [ ] Vyřadit artefakty modelu (§5) a liveness běh pustit bez symetrie, view a omezení.
3. [ ] Uložit trace (`-dumpTrace json trace.json`), doplnit `ALIAS` s `ENABLED` akcí a klíčovými predikáty.
4. [ ] Určit smyčku: stuttering (§2), nebo `Back to state N` (§3).
5. [ ] Vyplnit tabulku akcí ve smyčce: provedena / povolena / fairness.
6. [ ] Rozhodnout jednu ze čtyř diagnóz:
   - **chybí fairness** (a reálný systém ji poskytuje) → přidat WF/SF na konkrétní akci;
   - **slabá fairness** (WF místo SF, `WF(Next)` místo po procesech) → zpřesnit;
   - **vlastnost je špatně** (§4) → opravit formuli;
   - **skutečná chyba** → opravit algoritmus.
7. [ ] Po opravě **zkontrolovat vakuitu**: přidaná fairness nesmí dělat vlastnost
   triviálně pravdivou. Ověřit dosažitelnost cíle (`INVARIANT ~Q` musí selhat),
   ověřit, že fairness je jen na podakcích `Next`, a zkusit vlastnost záměrně
   zeslabit nebo porušit (měl by se objevit protipříklad).
8. [ ] Zopakovat s větší konstantou (+1) a ověřit, že výsledek drží.
9. [ ] Zapsat záznam do tabulky triáže (níže).

---

## 8. Výkon a velké stavové prostory

- Kontrola liveness je výrazně dražší než safety. Pro iteraci použijte malé konstanty
  a liveness kontrolu jen na konci (`-lncheck final`).
- Rozdělte vlastnost na menší (`PROPERTY` po jedné, po procesech), jednodušší
  formule dávají kratší a čitelnější smyčky.
- Nejdřív musí projít všechny safety invarianty. Liveness nad nekorektní safety je ztráta času.

---

## 9. Šablona záznamu triáže

```text
Model / cfg:            <soubor, konstanty, CONSTRAINT/SYMMETRY/VIEW: ano/ne>
Porušená vlastnost:     <název, formule>
Typ smyčky:             Stuttering ve stavu <k> | Back to state <N>
Akce ve smyčce:         <provedené> / <povolené, neprovedené> / <fairness>
Diagnóza:               chybí fairness | slabá fairness | špatná vlastnost | skutečná chyba | artefakt modelu
Zdůvodnění:             <proč, s odkazem na stav/akci v trace>
Oprava:                 <změna spec / cfg / algoritmu>
Ověření:                <běh po opravě, vakuita, konstanta +1>
```
