# Strategie: workflow pro řešení problémů s fairness a liveness v TLA+

Stav: nezávislá část návrhu (nepotřebuje žádný externí skill). Části, které
závisí na výsledku hledání skillu, jsou na konci v oddílu „Otevřené závislosti“.

## 1. Cíl a kritéria přijetí

Opakovatelný postup, který z neúspěšného (nebo podezřele úspěšného) běhu TLC pro
temporální vlastnost vede k jedné z těchto diagnóz:

- chybí fairness nebo je zvolená špatně (WF/SF, granularita, subscript),
- liveness vlastnost je chybně formulovaná, nebo platí jen vakuově,
- nastavení modelu dělá výsledek nespolehlivým (symetrie, CONSTRAINT, VIEW),
- jde o skutečnou chybu návrhu (livelock, starvation).

Workflow je hotový, když u každého běhu vznikne vyplněný záznam (oddíl 6),
diagnóza z rozhodovacího stromu (oddíl 4) a aspoň jedna kontrola vakuity
(oddíl 5).

## 2. Kontrola před spuštěním (tvar specifikace)

1. **Kanonický tvar:** `Spec == Init /\ [][Next]_vars /\ Fairness`.
2. **`vars` obsahuje všechny proměnné.** Když proměnná ve `vars` chybí,
   `[Next]_vars` dovolí kroky, které ji libovolně mění, a `WF_vars(A)` neruší
   stuttering, při kterém se mění jen ona.
3. **Fairness je na podakcích `Next`.** Fairness na akci mimo `Next`
   (nebo silnější než `Next`) ohrožuje machine-closure: specifikace pak může
   tiše vyloučit chování, které safety část dovoluje.
4. **Granularita:** `WF_vars(Next)` zaručí jen to, že *nějaký* krok proběhne.
   To obvykle nestačí. Pro progres jednotlivých procesů použijte
   `\A p \in Proc : WF_vars(Next(p))`, případně fairness jednotlivých akcí.
5. **ENABLED a stuttering:** `WF_vars(A)` se vztahuje k `ENABLED <<A>>_vars`.
   Akce, jejíž povolený krok nic nemění, se pro fairness počítá jako zakázaná.
6. **Vlastnosti:** pro liveness použijte `PROPERTY`, ne `INVARIANT`.
   `P ~> Q` předpokládá, že fairness je součástí `SPECIFICATION`.

## 3. Nastavení TLC, které ovlivňuje liveness

| Nastavení | Riziko pro liveness | Doporučení |
| --- | --- | --- |
| `SYMMETRY` | Kontrola liveness může chybu přehlédnout nebo nahlásit falešnou (TLC na to upozorní) | Liveness pouštět bez symetrie, na menších konstantách |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | Ořezané chování může vyrobit falešné smyčky nebo skrýt skutečné | Brát výsledek jen jako orientační; ověřit na neořezaném malém modelu |
| `VIEW` | Spojené stavy mohou vytvořit smyčky, které ve specifikaci nejsou | Na liveness běhy nepoužívat |
| Velikost modelu | Kontrola liveness je výrazně dražší než safety | Nejdřív nejmenší netriviální konstanty, pak zvětšovat |
| `-lncheck final` | Liveness se zkontroluje jen na konci, což zrychlí velké běhy | Použít u dlouhých běhů; u krátkých nechat výchozí nastavení |

## 4. Rozhodovací strom pro čtení protipříkladu

TLC vrací „lasso“: prefix a cyklus, který končí buď `Stuttering`, nebo
`Back to state N`.

```text
Protipříklad končí "Stuttering"?
├─ ANO → V posledním stavu je povolená akce, která by měla postoupit?
│   ├─ ANO, a není pod fairness       → přidat WF_vars(A) (oddíl 2.4)
│   ├─ ANO, je pod WF, ale jen jako část WF_vars(Next)
│   │                                  → zjemnit fairness na proces/akci
│   ├─ ANO, ale <<A>>_vars nic nemění  → opravit A nebo vars (oddíl 2.2, 2.5)
│   └─ NE, žádná užitečná akce není povolená
│                                      → deadlock/návrhová chyba; zkontrolovat
│                                        guardy, pustit kontrolu deadlocku
└─ NE ("Back to state N", skutečný cyklus)
    ├─ Je očekávaná akce povolená ve VŠECH stavech cyklu a nikdy se neprovede?
    │   └─ ANO → chybí WF na této akci
    ├─ Je povolená jen v NĚKTERÝCH stavech cyklu (opakovaně, ne nepřetržitě)?
    │   └─ ANO → WF nestačí: SF_vars(A), nebo upravit návrh tak,
    │            aby povolení nebylo přerušováno (často to je správnější)
    └─ Akce se v cyklu provádí, ale cíl Q nenastává
        └─ livelock / starvation v návrhu, nebo špatně formulované Q
           → zkontrolovat Q přímo ve stavech cyklu (trace expressions)
```

Pomůcky při analýze stopy:

- Výrazy v Trace Exploreru (Toolbox) nebo `ALIAS` v konfiguraci TLC.
  Zobrazte v každém stavu guardy klíčových akcí a predikáty `P`, `Q`.
- Guardy vypisujte jako obyčejné stavové predikáty. Podporu `ENABLED`
  ve výrazech nad stopou ověřte pro konkrétní verzi TLC.
- Zkraťte protipříklad: zmenšete konstanty a odstraňte nesouvisející procesy.

## 5. Kontroly vakuity (povinné i při úspěchu)

Úspěšný běh neznamená, že vlastnost něco tvrdí. U každé `P ~> Q`:

1. **Dosažitelnost P:** dočasně přidejte `INVARIANT ~P`. TLC ho *musí* porušit.
2. **Dosažitelnost Q:** totéž pro `~Q`.
3. **Fairness opravdu nese váhu:** pusťte vlastnost na specifikaci *bez*
   fairness. Obvykle *musí* selhat na stutteringu. Když neselže, vlastnost
   možná platí triviálně, nebo ji zaručuje už safety část.
4. **Mutační test:** odstraňte nebo oslabte jednu fairness podmínku
   (WF → nic, SF → WF) a ověřte, že vlastnost selže tam, kde má.

## 6. Šablona záznamu běhu

```text
Spec / model:            <soubor, konfigurace, konstanty>
Vlastnost:               <přesný temporální vzorec>
Fairness ve Spec:        <seznam WF/SF a jejich subscripty>
Nastavení TLC:           SYMMETRY? CONSTRAINT? VIEW? -lncheck?
Výsledek:                pass | violated (Stuttering) | violated (Back to state N) | timeout
Diagnóza (oddíl 4):      <větev stromu>
Kontroly vakuity (5):    1 [ ] 2 [ ] 3 [ ] 4 [ ]
Změna a odůvodnění:      <co se změnilo a proč>
Opakovaný běh:           <výsledek>
```

## 7. Plánované artefakty (v tomto repozitáři)

1. `examples/` – minimální specifikace pro každou větev stromu:
   chybějící WF (stuttering), WF vs. SF (přerušované povolení), chybějící
   proměnná ve `vars`, `WF_vars(Next)` místo fairness per proces, vakuová `P ~> Q`.
   Každá s `.cfg` a očekávaným výsledkem.
2. `checklist.md` – oddíly 2, 3 a 5 jako zaškrtávací seznam.
3. Volitelně projektový skill, který tento postup zabalí. To bude až po
   rozhodnutí v oddílu 8, aby nevznikl duplikát k existujícímu skillu.

## 8. Otevřené závislosti (výsledek hledání skillu, 2026-12-10)

- CLI `npx skills find`: nespuštěno, chybí souhlas (`DISCOVERY_UNAVAILABLE`).
- Read-only webové hledání na skills.sh (1 dotaz, `TLA+ liveness fairness skill`):
  nenašel se žádný skill zaměřený na TLA+ liveness nebo fairness.
- Neprověřené stopy (riziko `UNKNOWN`, obsah ani zdroj nebyly přečteny):
  - `backnotprop/pstack` / `create-formal-verification-skill`: obecný návod,
    jak si vytvořit skill pro formální verifikaci (TLA+ jako výchozí model
    checker). Mohl by sloužit jako šablona pro bod 7.3, ne jako náhrada
    oddílů 4–5.
  - `backnotprop/pstack` / `statechart`: převod mezi TLA+ a Mermaid
    stavovým diagramem. Liveness ani fairness neřeší.
- Rozhodnutí: `NO_INSTALL`. Oddíly 1–7 platí jako samostatný postup.
