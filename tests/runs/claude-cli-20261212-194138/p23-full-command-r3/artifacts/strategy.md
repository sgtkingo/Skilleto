# Diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC ohlásí `Temporal properties were violated`, rychle a opakovatelně
rozhodnout, zda jde o **skutečnou chybu návrhu**, **chybějící či špatnou
fairness**, **špatně formulovanou vlastnost**, nebo **artefakt modelu**
(constraint, symetrie, konečné meze), a podle toho jednat.

---

## 0. Nejdřív zkontrolujte, že se kontroluje to, co si myslíte

Tyto chyby způsobují většinu falešných protipříkladů. Projděte je dřív, než
začnete číst trace.

| Kontrola | Proč |
| --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, **ne** `INIT`/`NEXT` | S `INIT`/`NEXT` TLC fairness vůbec nevidí. Každá liveness vlastnost pak spadne na stuttering. |
| `Spec == Init /\ [][Next]_vars /\ Fairness` | Ověřte, že je fairness konjunkt opravdu ve `Spec`, a ne jen v definici, kterou nikdo nepoužívá. |
| `vars` obsahuje **všechny** proměnné | Když proměnná ve `vars` chybí, krok, který mění jen ji, se pro `WF_vars` počítá jako stuttering, takže fairness tento krok nevynutí. |
| Temporální vlastnosti jsou pod `PROPERTY`, ne pod `INVARIANT` | `INVARIANT` přijímá jen stavové predikáty. |
| Deadlock checking (`-deadlock` / `CHECK_DEADLOCK`) je nastavený záměrně | Zamýšlený koncový stav se v liveness projeví jako nekonečné stuttering. |
| Bezpečnostní invarianty projdou | Liveness ladíme až nad bezpečně fungujícím modelem. |
| V modelu nejsou `CONSTRAINT`, `ACTION_CONSTRAINT`, `SYMMETRY` ani `VIEW` | Pokud tam jsou, pokračujte krokem 4 (artefakty modelu), dřív než začnete hledat chybu v návrhu. |

---

## 1. Přečtěte tvar protipříkladu (lasso)

Liveness protipříklad je vždy **lasso**: konečný prefix a pak nekonečné
opakování. Konec výpisu TLC určuje, o který typ jde:

- **`Stuttering`**: systém se v posledním stavu navždy zastaví. Žádný
  ne-stutteringový krok už nenastane.
- **`Back to state N`**: stavy N až poslední tvoří cyklus, který se opakuje
  navždy.

Zapište si:

1. Index začátku cyklu (N) a jeho délku.
2. Které akce se v cyklu provádějí. Pomůže `ALIAS` s pojmenováním akce nebo
   výpis akcí v trace exploreru (Toolbox / VS Code extension).
3. Které proměnné se v cyklu mění a které jsou konstantní.
4. Proč je vlastnost na tomto chování porušena. Například u `P ~> Q`: ve
   kterém stavu platí `P` a že `Q` už nikdy nenastane.

---

## 2. Stuttering protipříklad: rozhodovací strom

```
Je v posledním stavu povolená nějaká akce systému (ENABLED <<A>>_vars)?
├─ NE  → Skutečný deadlock / koncový stav.
│        ├─ Je konec zamýšlený? → Vlastnost je špatně (chce progres, který
│        │                          po skončení nemá smysl) nebo chybí podmínka.
│        └─ Není?               → Chyba návrhu (deadlock). Opravit spec.
└─ ANO → Chybí fairness na té akci (nebo na Next).
         ├─ Fairness vůbec není ve Spec / cfg používá INIT/NEXT → krok 0.
         ├─ Akce A jen stutteruje (nemění vars) → WF_vars(A) nic nevynutí;
         │   zkontrolujte, že A opravdu mění stav.
         └─ Přidejte WF_vars(A) (u systémové akce), viz krok 5.
```

Tip: Nejste-li si jistí, zda je akce povolená, napište si pomocné operátory
`EnabledA == ENABLED A` a vyhodnoťte je na posledním stavu jako trace
expression (Toolbox / VS Code), případně je přidejte do `ALIAS`, pokud to vaše
verze TLC podporuje.

---

## 3. Cyklus (`Back to state N`): rozhodovací strom

Pro **každou** akci systému `A_i` (u parametrizovaných akcí pro každý proces
`p`) vyplňte tabulku nad stavy cyklu:

| Akce | Povolena ve stavech cyklu | Provedena v cyklu? | Závěr |
| --- | --- | --- | --- |
| `A(p1)` | všech | ne | porušeno WF → chybí `WF_vars(A(p1))` |
| `A(p2)` | některých (přerušovaně) | ne | WF nestačí; je potřeba `SF_vars(A(p2))`? |
| `B` | žádném | ne | fairness nepomůže, jde o skutečný problém (livelock / hladovění) |
| `C` | všech | ano | v pořádku |

Výklad:

- **Trvale povolená, nikdy neprovedená akce** znamená, že chybí slabá
  fairness přesně na této akci. Typická past: `WF_vars(Next)` nestačí, protože
  cyklus provádí *jiné* kroky z `Next`, a tím `WF_vars(Next)` splní. Řešením je
  fairness po akcích nebo po procesech:
  `\A p \in Proc : WF_vars(Act(p))`.
- **Opakovaně povolená a znovu zakázaná akce** (např. soupeření o zámek, ztrátový
  kanál, `await` podmínka, kterou jiný proces pořád shazuje) vyžaduje silnou
  fairness `SF_vars(A)`. Nejdřív ale zvažte, zda je takový předpoklad o
  implementaci realistický. U zámku to znamená férový plánovač nebo frontu.
- **Akce, která v cyklu nikdy není povolená**: fairness nepomůže. Jde o
  skutečný livelock nebo hladovění v návrhu, případně o špatně zvolenou
  vlastnost (krok 6).
- **Cyklus obsahuje jen environment akce** (pád, ztráta zprávy, timeout,
  klient posílá další požadavek): ověřte, že na ně *nemáte* fairness, kterou
  realita nezaručuje. Taková fairness by vlastnost „opravila“ jen zdánlivě.

---

## 4. Artefakty modelu: vyloučit dřív, než opravíte návrh

| Příčina | Příznak | Co udělat |
| --- | --- | --- |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | Lasso končí stutteringem nebo cyklem na hranici omezení (počítadlo na maximu, plná fronta). Stavy za hranicí TLC zahodí, takže stav na hranici vypadá jako mrtvý konec. | Liveness s constrainty je nespolehlivá v obou směrech: může vzniknout falešný protipříklad a skutečný se může ztratit. Zkuste spec omezit konečnými množinami už v `Next` (např. `Nat` nahradit `0..Max` přímo v akcích s explicitním chováním na mezi) a ověřte, zda protipříklad přetrvá. |
| `SYMMETRY` | TLC vypíše varování o symetrii při kontrole liveness. | Symetrie při liveness může způsobit, že TLC porušení přehlédne. Pro liveness běhy symetrii vypněte (samostatná `.cfg`). |
| `VIEW` | Lasso vypadá nesmyslně, cyklus spojuje stavy, které se liší v proměnné mimo view. | Pro liveness kontrolu `VIEW` nepoužívejte. |
| Konečné meze / přetečení (modulo čítače, omezený počet zpráv) | Cyklus vzniká „přetočením“ čítače, nebo systém po vyčerpání rozpočtu zprávy jen stutteruje. | Ověřte, že meze odpovídají modelovanému tvrzení. Případně změňte vlastnost na „dokud zbývá rozpočet…“. |
| Příliš malé konstanty | S 1 procesem / 1 zprávou nejde situaci vůbec dosáhnout, liveness projde „naprázdno“. | Zkuste i větší konstanty a ověřte, že se k cíli dá dojít (krok 7). |

---

## 5. Pravidla pro opravu fairness

1. **Fairness patří na systémové akce, ne na environment.** Pád, ztráta
   zprávy, příchod nového požadavku ani timeout nesmí mít fairness, pokud ji
   realita nezaručuje.
2. **Fairness pište na podakce `Next`** (disjunkty `Next`), např.
   `WF_vars(Recv(p))`, ne na libovolné formule. Tak zůstane specifikace
   *machine-closed*: fairness neomezí bezpečnostní chování.
3. **Výchozí je WF.** SF přidávejte jen tam, kde je akce prokazatelně
   přerušovaně povolená (krok 3), a zdokumentujte, jaký implementační
   mechanismus SF zaručuje.
4. **Granularita podle procesu**: `\A p \in Proc : WF_vars(Act(p))`, ne
   `WF_vars(\E p \in Proc : Act(p))`. Druhá varianta dovolí hladovění
   jednotlivce.
5. **Každou přidanou fairness ověřte znovu**: musí odstranit konkrétní lasso,
   nesmí rozbít bezpečnostní vlastnosti a musí být obhajitelná v implementaci.
   Do specifikace u ní napište komentář s důvodem.
6. Pokud vlastnost projde **jen** se SF na environment akci nebo s fairness,
   kterou nejde zdůvodnit, jde o **nalezenou chybu návrhu**, ne o vyřešený
   problém.

---

## 6. Je správně formulovaná vlastnost?

| Záměr | Správně | Častá chyba |
| --- | --- | --- |
| „Každý požadavek bude obsloužen“ | `\A r : Requested(r) ~> Served(r)` | `<>Served` (stačí jedno obsloužení), nebo `[]<>Served` (globálně, ne pro konkrétní `r`) |
| „Nakonec se ustálí“ | `<>[]Stable` | `[]<>Stable` (stačí, když je stabilní jen občas) |
| „Opakovaně se stane“ | `[]<>Event` | `<>Event` |
| `P ~> Q` | `Q` musí být stavový predikát, který skutečně nastane | `Q` platí jen přechodně a v trace ho přehlédnete, nebo `P` je nesplnitelné a vlastnost je vakuózní |

Kontrola: přepište vlastnost do věty v přirozeném jazyce a ověřte ji na
protipříkladu. Pokud protipříklad „dává smysl“ jako přijatelné chování,
chyba je ve vlastnosti.

---

## 7. Ochrana proti vakuóznímu „úspěchu“

Po opravě nestačí, že TLC projde. Ověřte i to, že:

1. **Cíl je dosažitelný.** Dočasně zkontrolujte invariant `~Q` (nebo vlastnost
   `[]~Q`). TLC musí najít trace, která do `Q` dojde. Pokud ji nenajde, `P ~> Q`
   prošla naprázdno.
2. **Předpoklad nastává.** Totéž udělejte pro `P` u `P ~> Q`.
3. **Fairness není příliš silná.** Odeberte jeden fairness konjunkt a ověřte,
   že vlastnost spadne. Pokud nespadne, je konjunkt zbytečný (a možná zakrývá
   jiný problém).
4. **Model není degenerovaný.** Spustitelné ne-stutteringové kroky existují a
   počet různých stavů odpovídá očekávání.

---

## 8. Pracovní postup a výkon

1. Mějte **samostatné `.cfg` pro safety a pro liveness**. Liveness běh bez
   `SYMMETRY`/`VIEW`, ideálně bez `CONSTRAINT`.
2. **Jedna vlastnost na běh** při ladění (`PROPERTY` jen jedna), aby bylo
   jasné, co protipříklad porušuje.
3. **Malé konstanty nejdřív.** Liveness kontrola je výrazně dražší než safety,
   proto zvětšujte postupně.
4. U velkých modelů lze liveness kontrolovat až na konci běhu
   (`-lncheck final`). Pokud vaše verze TLC tento přepínač nemá, nechte výchozí
   chování.
5. Trace ukládejte pro opakovatelnost (`-dumpTrace json|tla <soubor>`) a
   pro čitelnost používejte `ALIAS` (pojmenovaná akce, odvozené hodnoty,
   pomocné `Enabled*` operátory).
6. Po každé změně spusťte **znovu safety i liveness**.

---

## 9. Šablona záznamu protipříkladu

```markdown
### LV-<číslo>: <vlastnost>
- Spec / cfg / revize: 
- Konstanty: 
- Tvar: Stuttering ve stavu <k> | Cyklus <N>..<M> (délka <L>)
- Akce v cyklu: 
- Tabulka povolenosti (krok 3): 
- Artefakty modelu vyloučeny (krok 4): ano/ne – jak
- Klasifikace: chyba návrhu | chybějící/špatná fairness | špatná vlastnost | artefakt modelu
- Oprava: 
- Zdůvodnění fairness v implementaci (pokud přidána): 
- Ověření (krok 7): dosažitelnost cíle / odebrání fairness / regrese safety
```

---

## Rychlý checklist

- [ ] `SPECIFICATION Spec`, fairness ve `Spec`, úplné `vars`
- [ ] Safety prochází
- [ ] Tvar lassa: stuttering / cyklus, akce v cyklu
- [ ] Tabulka povolenosti akcí v cyklu (trvale → WF, přerušovaně → SF, nikdy → návrh)
- [ ] Žádné `CONSTRAINT` / `SYMMETRY` / `VIEW` v liveness běhu (nebo ověřeno, že nevadí)
- [ ] Fairness jen na systémových podakcích `Next`, po procesech, se zdůvodněním
- [ ] Vlastnost odpovídá záměru (`~>`, `<>[]`, `[]<>`)
- [ ] Anti-vakuózní kontroly a regrese safety
