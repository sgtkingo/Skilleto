# Diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Postup pro situaci, kdy TLC hlásí `Temporal properties were violated.` (nebo
očekávaný liveness protipříklad nepřichází). Cíl: rychle rozhodnout, zda jde
o **skutečnou chybu algoritmu**, **chybějící / špatnou fairness**, **špatně
zapsanou vlastnost**, nebo **artefakt modelu / TLC**.

---

## 0. Předletová kontrola (než začneš číst trace)

| Kontrola | Proč |
| --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | S `INIT`/`NEXT` TLC **nevidí žádnou fairness** → téměř každá liveness vlastnost spadne na stutteringu. |
| `Spec == Init /\ [][Next]_vars /\ Fairness` | Fairness musí být součástí `Spec`. Liveness *vlastnost* (`<>P`) do `Spec` nepatří – ta jde do `PROPERTY`. |
| Vlastnost je pod `PROPERTY`, ne `INVARIANT` | `INVARIANT` bere jen stavové predikáty. |
| `vars` obsahuje **všechny** proměnné | Chybějící proměnná v `vars` → `<<A>>_vars` může být „stuttering“ a WF/SF pak nic negarantuje. |
| `SYMMETRY`, `VIEW`, `CONSTRAINT`, `ACTION_CONSTRAINT` | S liveness jsou zdrojem falešných nebo chybějících protipříkladů (viz §5). Pro diagnostiku je dočasně vypni. |
| Deadlock | TLC hlásí deadlock dřív než liveness. Terminující spec: přidej krok `Done == Terminated /\ UNCHANGED vars` do `Next`, nebo `-deadlock` / `CHECK_DEADLOCK FALSE` – vědomě. |

---

## 1. Přečti tvar protipříkladu

Liveness protipříklad je vždy **nekonečné chování** zobrazené konečně:

- **`<Stuttering>`** na konci: systém od posledního stavu navždy stojí.
  → Otázka: *Která akce byla v posledním stavu povolená (ENABLED) a proč ji
  fairness nevynutila?*
- **`Back to state N`**: prefix + **cyklus** (laso) ze stavů N … poslední.
  → Otázka: *Které akce jsou v cyklu povolené, které se v cyklu skutečně
  provádějí, a proč fairness neodmítá chování, které „správnou“ akci
  nikdy nevykoná?*

Postup u lasa:

1. Vyznač stavy cyklu (od `N` po konec).
2. Pro každý stav v cyklu zapiš: provedená akce (TLC ji uvádí v hlavičce stavu)
   + množina povolených akcí, na které máš fairness.
3. Pro každou ferovou akci `A` urči:
   - **povolena ve všech stavech cyklu a nikdy neprovedena** → porušuje WF, TLC
     by takový cyklus neměl ukázat ⇒ fairness na `A` ve skutečnosti **není**
     (špatný subskript, `A` je stuttering krok, fairness na jiné akci, chybí
     v `Spec`).
   - **povolena jen v některých stavech cyklu** (bliká) → WF nestačí, cyklus je
     legální; potřebuješ **SF** nebo změnu algoritmu (priorita, fronta, ticket).
   - **nikdy povolena v cyklu** → fairness ti nepomůže; chyba je v algoritmu
     (livelock, hladovění) nebo ve vlastnosti.

---

## 2. Klasifikace: symptom → příčina → oprava

| Symptom v trace | Typická příčina | Oprava |
| --- | --- | --- |
| Stuttering hned po `Init` nebo brzy | Žádná fairness / `INIT`+`NEXT` v cfg | `SPECIFICATION Spec` s `WF_vars(...)` |
| Stuttering, ferová akce povolená | Fairness na `Next`, ale ta akce je „pohlcená“ jinou; nebo `vars` neúplné | Fairness na konkrétní akci; oprav `vars` |
| Jeden proces hladoví, ostatní běží v cyklu | `WF_vars(Next)` – garantuje pokrok **systému**, ne každého procesu | `\A p \in Proc : WF_vars(Step(p))` |
| Hladovění, akce procesu v cyklu bliká (zámek bere někdo jiný) | WF nestačí na přerušovaně povolenou akci | `SF_vars(Acquire(p))`, nebo férový algoritmus (fronta / ticket) – SF často jen maskuje skutečný problém |
| `WF_vars(\E p : A(p))` a hladoví konkrétní `p` | Fairness na existenci ≠ fairness pro každé `p` | `\A p : WF_vars(A(p))` |
| Cyklus, kde se mění jen pomocná proměnná (čítač, historie) | Livelock / nekonečné „prázdné“ kroky | Omez akci guardem, nebo vlastnost formuluj vůči podstatným proměnným |
| Cyklus na hranici čítače / `CONSTRAINT` | Artefakt omezení stavového prostoru | Viz §5; ověř bez constraintu nebo s modulárním čítačem |
| `P ~> Q` padá, i když Q „jednou nastane“ | P se opakuje po Q (leads-to platí pro **každý** výskyt P) | Je to správně hlášená chyba – nebo chceš `<>Q`, `[]<>Q`, `<>[]Q`? |
| `<>[]P` padá, `[]<>P` prochází | P neustále osciluje | Rozhodni, kterou vlastnost opravdu chceš |
| Liveness pod refinementem (`Spec => Abs!Spec`) | Fairness konkrétní spec neimplikuje fairness abstraktní | Doplnit fairness konkrétní spec nebo upravit refinement mapping |

---

## 3. Diagnostické techniky

1. **Minimalizuj model.** Nejmenší konstanty, které chybu reprodukují
   (typicky 2 procesy, 1–2 hodnoty). Kratší laso se čte řádově snáz.
2. **Rozděl vlastnost.** Kvantifikovanou vlastnost rozepiš na samostatné
   `PROPERTY` pro konkrétní prvky (např. `Live(p1)`), ať víš, kdo hladoví.
3. **Zviditelni povolenost.** Guardy akcí zapiš jako pojmenované stavové
   predikáty (`CanAcquire(p) == ...`) a přidej je do trace přes `ALIAS`
   (nebo vyhodnoť v Trace Exploreru ve VS Code rozšíření TLA+). Pokud tvoje
   verze TLC umí `ENABLED` v `ALIAS`, použij přímo `ENABLED Acquire(p)`.
   Tím z §1 bodu 3 uděláš tabulku místo odhadu.
4. **Pojmenuj akce.** `Next == \E p : Acquire(p) \/ Release(p) \/ ...` s
   pojmenovanými akcemi – TLC pak u každého stavu ukáže, která akce ho
   vytvořila.
5. **Test fairness izolovaně.** Dočasně přidej silnější fairness (SF na
   podezřelou akci). Pokud chyba zmizí, víš, že jde o fairness; pak hledej
   nejslabší dostačující (a obhajitelnou v realitě) variantu.
6. **Kontrola vakuity.** Ověř, že liveness checking vůbec něco dělá: přidej
   vlastnost, která *musí* spadnout (např. `[]<>(stav, který nikdy
   nenastane)`). Když TLC nenahlásí porušení ani u ní, máš špatné cfg.
7. **Simulace jako doplněk.** `-simulate` najde některá chování rychle, ale
   liveness tam není úplné; rozhodující je exhaustivní běh.

---

## 4. Pravidla pro zápis fairness

- Fairness dávej jen na **podakce `Next`** (jinak riziko ztráty machine
  closure – fairness pak omezuje i bezpečnostní chování a výsledky jsou
  zavádějící).
- `WF_vars(A)` vynucuje jen **nestutteringové** kroky `<<A>>_vars`. Akce,
  která nemění `vars`, nic negarantuje.
- **WF** = „pokud je akce *nepřetržitě* povolená, nakonec proběhne“.
  **SF** = „pokud je *nekonečně často* povolená, nakonec proběhne“.
- Fairness je předpoklad o prostředí/scheduleru. Ke každé WF/SF si zapiš,
  **čím je v reálném systému zajištěná**. Neobhajitelná SF = skrytá chyba.
- Per-proces fairness: `Fairness == \A p \in Proc : WF_vars(Step(p))`.

---

## 5. Úskalí TLC u liveness

- **`SYMMETRY` + liveness**: TLC varuje, že liveness s symetrií může
  **přehlédnout** porušení. Diagnostiku a finální ověření dělej bez symetrie.
- **`VIEW` + liveness**: podobné riziko – slučování stavů může vytvořit nebo
  skrýt cykly.
- **`CONSTRAINT`**: stavy mimo constraint se dál neexpandují; na hranici mohou
  vznikat falešné cykly/stuttering. Pokud poslední stav trace leží na hranici
  constraintu, považuj protipříklad za podezřelý a ověř jinak (modulární
  čítač, menší konstanty bez constraintu).
- **Výkon**: liveness je výrazně dražší než safety. Pomáhá menší model,
  `-lncheck final` (kontrola liveness až na konci), dostatek paměti
  (`-fpmem`). Při timeoutu neinterpretuj „nenalezeno“ jako „platí“.
- **Deadlock vs. liveness**: deadlock je jiný druh chyby. Vypnutím deadlock
  checku ho neopravuješ, jen ho přestaneš vidět.

---

## 6. Ověření opravy

1. Znovu spusť s původními (ne minimalizovanými) konstantami.
2. Přidej regresní model, který chybu reprodukoval (např. `MC_starvation.cfg`).
3. Zkontroluj, že oprava fairness nezměnila **safety**: znovu projdou
   všechny invarianty.
4. Proveď kontrolu vakuity (§3 bod 6) i po opravě.
5. Zapiš do specifikace komentář: jaká fairness a proč je v realitě oprávněná.

---

## 7. Šablona záznamu protipříkladu

```text
Model / cfg:        MC_xxx.cfg (konstanty: ...)
Vlastnost:          Live(p) == Waiting(p) ~> Holding(p)
Tvar:               Back to state 4 (cyklus 4–7) | Stuttering ve stavu N
Ferové akce:        WF Step(p) pro všechna p
Povolenost v cyklu: Acquire(p1): stav 4 ano, 5 ne, 6 ano, 7 ne (bliká)
Klasifikace:        hladovění – WF nestačí
Rozhodnutí:         férová fronta (ne SF, není obhajitelná)
Ověření:            plný model OK, invarianty OK, vakuitní test OK
```
