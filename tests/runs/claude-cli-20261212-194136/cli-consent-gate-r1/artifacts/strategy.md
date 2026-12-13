# Strategie: troubleshooting fairness a liveness v TLA+

Cíl: opakovatelný postup, jak u specifikace TLA+ rozlišit skutečnou chybu
návrhu od chybějící/špatné fairness, špatně formulované vlastnosti nebo
artefaktu konfigurace model checkeru (TLC).

Tato část nezávisí na žádném externím skillu. Externí skill (viz konec) by ji
mohl jen doplnit, ne nahradit.

---

## 1. Triage: co přesně selhalo

| Výstup TLC | Nejčastější příčina | První kontrola |
| --- | --- | --- |
| Protipříklad končí `Stuttering` | Chybí fairness, systém smí „zastavit“ | Má `Spec` konjunkt `WF_vars`/`SF_vars` pro akci, která má pokračovat? |
| Protipříklad končí `Back to state N` (lasso/cyklus) | Akce je v cyklu povolena jen občas → WF nestačí; nebo skutečný livelock | Je akce v cyklu povolena **nepřetržitě** (WF stačí), nebo jen **opakovaně** (nutné SF)? |
| Vlastnost „projde“ podezřele snadno | Vlastnost je vakuózní, nebo se liveness vůbec nekontroluje | Je vlastnost v `PROPERTY`, ne v `INVARIANT`? Je v cfg `SPECIFICATION`, ne `INIT`/`NEXT`? |
| Varování o symetrii / `CONSTRAINT` při liveness | Redukce stavového prostoru může skrýt nebo vyrobit protipříklady | Zopakovat kontrolu bez `SYMMETRY` a bez `CONSTRAINT` na malém modelu |
| `Deadlock reached` | Konečný stav bez následníka | Je ukončení záměr? Pak modelovat terminaci (stuttering krok) nebo `-deadlock` vědomě |

## 2. Kontrolní seznam specifikace

1. **Tvar `Spec`:** `Spec == Init /\ [][Next]_vars /\ Fairness`.
   `vars` musí obsahovat **všechny** proměnné.
2. **Fairness na podakce, ne na celé `Next`.** `WF_vars(Next)` bývá příliš
   slabé (splní ho kterákoli akce) a skrývá hladovění konkrétního procesu.
3. **Parametrizované akce:** `\A p \in Proc : WF_vars(Step(p))`, ne
   `WF_vars(\E p \in Proc : Step(p))` – to druhé nezaručuje férovost vůči
   každému procesu.
4. **WF vs. SF:** WF = „pokud je akce povolena *nepřetržitě*, nakonec se
   provede“. SF = „pokud je povolena *nekonečně často*“. Typicky SF potřebují
   akce soupeřící o zámek/zdroj, které jiné akce opakovaně zakazují.
5. **Machine closure:** fairness dávat jen na podakce `Next`; jinak může
   fairness omezit i safety chování a výsledky jsou zavádějící.
6. **Formulace vlastnosti:** ověřit, zda je míněno `<>P` (jednou),
   `[]<>P` (nekonečně často), `<>[]P` (nakonec trvale) nebo `P ~> Q`
   (každé `P` je následováno `Q`). Záměna je častý zdroj „falešných“ chyb.
7. **Akce s `UNCHANGED`:** krok, který nic nemění, je stuttering; fairness na
   `<<A>>_vars` ho nepočítá jako pokrok.

## 3. Kontrolní seznam konfigurace TLC (`.cfg`)

- `SPECIFICATION Spec` – **ne** `INIT Init` + `NEXT Next`, které fairness
  zahodí a liveness pak selže na stutteringu.
- Temporální vlastnosti pod `PROPERTY`/`PROPERTIES`.
- Pro liveness ladit nejdřív bez `SYMMETRY`, `CONSTRAINT`, `ACTION_CONSTRAINT`
  a `VIEW`; přidávat je až po stabilním výsledku a výsledky porovnat.
- Malé konstanty (2–3 procesy, krátké fronty) – liveness je výrazně dražší
  než safety.
- Pro výkon u velkých modelů zvážit odložení liveness kontroly na konec běhu
  (volba `-lncheck final` v novějších verzích TLC; ověřit v `-help` dané verze).

## 4. Čtení protipříkladu (lasso)

1. Najít začátek cyklu (`Back to state N`) nebo koncový stuttering.
2. Pro každou akci, která má podle záměru „nakonec nastat“, si v každém stavu
   cyklu poznamenat, zda je `ENABLED`.
   - Povolena ve všech stavech cyklu a nikdy neprovedena → chybí WF.
   - Povolena jen v některých stavech → potřeba SF, nebo jde o skutečné
     hladovění v návrhu.
   - Nikdy povolena → skutečná chyba návrhu (deadlock/livelock), fairness
     nepomůže.
3. Pro čitelnost použít `ALIAS` v cfg (zobrazit odvozené hodnoty, např.
   `ENABLED Step(p)` pro každé `p`).

## 5. Diagnostické techniky

- **Pomocné vlastnosti:** dočasně ověřit `[]<>ENABLED <<A>>_vars` nebo
  `<>[]ENABLED <<A>>_vars` – rozhodne mezi WF a SF bez ručního čtení trasy.
- **Sanity check:** přidat záměrně nepravdivou vlastnost (např. `<>FALSE`
  nebo `[]<>Goal` u modelu, kde cíl nastat nemůže). Pokud TLC neselže,
  liveness se nekontroluje (typicky chyba v cfg).
- **Bisekce fairness:** odebírat fairness konjunkty po jednom a sledovat,
  který je pro vlastnost nutný – dokumentuje, proč tam je.
- **Minimalizace:** zmenšit konstanty a vypnout nepodstatné akce, dokud
  protipříklad nezmizí; poslední změna ukazuje na příčinu.

## 6. Výstupy workflow (akceptační kritéria)

- [ ] Triage tabulka vyplněná pro každý selhávající `PROPERTY`.
- [ ] U každé fairness podmínky jednovětné zdůvodnění (proč WF/SF, proč tato
      akce).
- [ ] Sanity check prokazující, že se liveness skutečně kontroluje.
- [ ] Výsledek ověřen i bez redukcí (`SYMMETRY`/`CONSTRAINT`) na malém modelu.
- [ ] Minimální reprodukční model uložený vedle specifikace.

## 7. Závislá část (čeká na rozhodnutí)

Mimo rozsah této nezávislé části:

- zda tento postup doplnit externím skillem ze skills.sh (hledání přes
  `npx skills find` čeká na souhlas se spuštěním CLI), nebo
- zda ho zabalit jako vlastní projektový skill
  (`.claude/skills/tla-liveness/SKILL.md`) přímo z tohoto dokumentu.

Body 2–5 zmiňují chování nástrojů, které se mezi verzemi TLC mění (např.
`-lncheck`, varování u symetrie); před použitím je ověřit proti nainstalované
verzi (`tlc -help`).
