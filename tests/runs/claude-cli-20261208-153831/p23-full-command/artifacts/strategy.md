# Diagnostika liveness a fairness protipříkladů v TLA+

Cíl: u každého protipříkladu z TLC určit, zda jde o chybu konfigurace, modelu, vlastnosti, chybějící předpoklad fairness, nebo skutečnou chybu návrhu.

**Hlavní pravidlo:** Protipříklad sám není důvodem k přidání fairness. Fairness je tvrzení o reálném systému (plánovači, zámku, síti) a musí mít oporu mimo model.

## Rychlý přehled

1. Ověřte konfiguraci a izolujte jednu vlastnost.
2. Ve stopě oddělte prefix od cyklu.
3. Pro cyklus vyplňte tabulku povolených a provedených akcí.
4. Podle tabulky zařaďte příčinu.
5. Opravte jednu věc a ověřte, že vlastnost neplatí jen triviálně.

## 1. Ověřte konfiguraci

| Kontrola | Proč |
| --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | S `INIT`/`NEXT` se fairness ze `Spec` vůbec nepoužije |
| `Spec` opravdu obsahuje konjunkci s fairness | `Init /\ [][Next]_vars` dovoluje věčné stuttering |
| Vlastnost je pod `PROPERTY` a v běhu je jen jedna | Jinak nemusí být jasné, která selhala |
| Chybí `SYMMETRY` a `VIEW` | Pro liveness nejsou obecně korektní: mohou chybu skrýt i vytvořit falešnou |
| Není použit `CONSTRAINT` ani `ACTION_CONSTRAINT` | Odříznou pokračování běhů, takže mohou porušení skrýt |
| Invarianty a kontrola deadlocku už prošly | Bezpečnostní chyba má kratší a čitelnější stopu |
| Běh není `-simulate` a prohledávání doběhlo | Jinak výsledek „bez chyby“ nic nedokazuje |

Pozor na rozdíl: mez zapsaná jako **podmínka akce** (`n < Max`) vytvoří skutečné zastavení modelu, a tedy umělý protipříklad. **`CONSTRAINT`** naopak porušení spíše skrývá. Model raději omezte konečnou abstrakcí, například cyklickým stavem místo rostoucího čítače.

## 2. Přečtěte stopu

Protipříklad liveness má tvar lasa: konečný prefix a část, která se opakuje navždy.

| Konec stopy | Cyklus |
| --- | --- |
| `Stuttering` | Poslední stav se opakuje navždy |
| `Back to state N` | Stavy od N po poslední, včetně návratového kroku |

Poznamenejte si:

- kdy ve stopě začal závazek (u `P ~> Q` stav, kde platí `P` a potom už nikdy `Q`),
- které proměnné se v cyklu mění a které ne,
- kdo v cyklu postupuje a kdo čeká.

Stopa nemusí být nejkratší. Kratší cestu k podezřelému stavu najdete tak, že jeho negaci zkontrolujete jako invariant.

## 3. Vyplňte tabulku akcí

Pro každou akci, která by závazek splnila nebo odblokovala, projděte **všechny stavy cyklu**. Akce hodnoťte po instancích: `Acquire(p1)` zvlášť, `Acquire(p2)` zvlášť.

| Povolena v cyklu | Provedena v cyklu | Význam |
| --- | --- | --- |
| Ve všech stavech | Ne | Běh by vyloučila už `WF` |
| Jen v některých | Ne | `WF` nestačí, běh by vyloučila až `SF` |
| V žádném | Ne | Fairness této akce nepomůže. Hledejte, co ji blokuje |
| Kdekoli | Ano | Fairness této akce je splněna. Příčina je jinde |

„Povolena“ a „provedena“ se týkají `<<A>>_vars`, tedy kroku, který mění `vars`. U stutteringu má cyklus jediný stav, takže `WF` a `SF` vyjdou stejně.

Povolenost lze v novějších verzích TLC vypsat přímo do stopy:

```tla
Alias == [pc |-> pc, acq |-> [p \in Procs |-> ENABLED Acquire(p)]]
```

Do `.cfg` pak přidejte `ALIAS Alias`.

## 4. Zařaďte příčinu

Ptejte se v tomto pořadí a zastavte se u prvního „ano“.

| # | Otázka | Závěr | Náprava |
| --- | --- | --- | --- |
| 1 | Selhala některá kontrola z kroku 1? | Konfigurace | Opravit a spustit znovu |
| 2 | Nemůže prefix nebo cyklus v reálném systému nastat? | Chyba modelu | Opravit podmínku, atomicitu nebo mez |
| 3 | Slibuje vlastnost víc než požadavky? | Chyba vlastnosti | Přeformulovat a změnu zdůvodnit |
| 4 | Vyloučila by běh fairness, kterou systém **doložitelně** zaručuje? | Chybějící předpoklad | Přidat nejslabší postačující fairness |
| 5 | Nic z toho? | Chyba návrhu | Změnit algoritmus, ne specifikaci |

Není-li pro otázku 4 doklad, výsledek zní „nerozhodnuto“ a patří vlastníkovi návrhu.

### Časté chyby ve vlastnosti

- `P => <>Q` hodnotí `P` jen v počátečním stavu. Obvykle chcete `P ~> Q`, tedy `[](P => <>Q)`.
- `[]<>Q` znamená „znovu a znovu“, `<>[]Q` „od jisté chvíle trvale“.
- `[]<>InCS(p)` vyžaduje, aby proces o zámek stále žádal. Samotné čekání popisuje `Waiting(p) ~> InCS(p)`.

### Časté chyby ve fairness

- `WF_vars(Next)` zaručí jen to, že se pohne **někdo**. Nezabrání vyhladovění.
- `WF_vars(\E p \in Procs : A(p))` je něco jiného než `\A p \in Procs : WF_vars(A(p))`. Pro záruku každému procesu potřebujete druhý tvar.
- Fairness nepatří na pády, ztráty zpráv ani na dobrovolné žádosti prostředí.
- Akce ve fairness má být podakcí `Next`. Jinak může fairness vyloučit všechny běhy a vlastnost projde triviálně.
- `SF` na získání zámku předpokládá férový zámek. Běžný spinlock ho nezaručuje.

## 5. Ověřte opravu

1. Změňte vždy jen jednu věc a spusťte stejnou konfiguraci.
2. Ověřte, že závazek vůbec nastane: invariant `~P` musí selhat.
3. Ověřte, že fairness nevyloučila všechno: záměrně nepravdivá temporální vlastnost musí selhat.
4. Oslabte přidanou `SF` na `WF` nebo ji odeberte. Pokud vlastnost stále platí, silnější předpoklad nepotřebujete.
5. Zvyšte meze o jedna (procesy, zprávy). Zmizí-li nebo změní-li se protipříklad, podezírejte mez.
6. Znovu zkontrolujte invarianty.

## Příklad: zámek

```tla
---- MODULE Lock ----
CONSTANT Procs
VARIABLE pc
vars == <<pc>>

Init == pc = [p \in Procs |-> "idle"]
Request(p) == pc[p] = "idle" /\ pc' = [pc EXCEPT ![p] = "waiting"]
Acquire(p) == /\ pc[p] = "waiting"
              /\ \A q \in Procs : pc[q] # "cs"
              /\ pc' = [pc EXCEPT ![p] = "cs"]
Release(p) == pc[p] = "cs" /\ pc' = [pc EXCEPT ![p] = "idle"]
Next == \E p \in Procs : Request(p) \/ Acquire(p) \/ Release(p)

Safe  == Init /\ [][Next]_vars
Spec0 == Safe
Spec1 == Safe /\ WF_vars(Next)
Spec2 == Safe /\ \A p \in Procs : WF_vars(Acquire(p)) /\ WF_vars(Release(p))
Spec3 == Safe /\ \A p \in Procs : SF_vars(Acquire(p)) /\ WF_vars(Release(p))

Mutex == \A p, q \in Procs : (pc[p] = "cs" /\ pc[q] = "cs") => p = q
NoStarvation == \A p \in Procs : (pc[p] = "waiting") ~> (pc[p] = "cs")
NobodyWaits == \A p \in Procs : pc[p] # "waiting"
AlwaysAgain == \A p \in Procs : []<>(pc[p] = "cs")
====
```

```text
SPECIFICATION Spec2
CONSTANT Procs = {p1, p2}
INVARIANT Mutex
PROPERTY NoStarvation
```

```text
java -cp tla2tools.jar tlc2.TLC -config Lock.cfg Lock.tla
```

Očekávané výsledky pro `NoStarvation` jsou odvozené ze sémantiky, v TLC zatím nespuštěné:

| Specifikace | Výsledek | Vysvětlení |
| --- | --- | --- |
| `Spec0` | Selže, stuttering | Nikdo není povinen udělat krok |
| `Spec1` | Selže, cyklus | `p2` obíhá, `p1` čeká |
| `Spec2` | Selže, cyklus | `Acquire(p1)` je zakázána pokaždé, když je `p2` v `cs` |
| `Spec3` | Platí | `Release` zámek opakovaně uvolní a `SF` zaručí `p1` získání |

Tabulka z kroku 3 pro `Spec2`, kde `p1` celou dobu čeká:

| Stav `p2` v cyklu | `Acquire(p1)` povolena |
| --- | --- |
| `idle` | Ano |
| `waiting` | Ano |
| `cs` | Ne |

Akce je povolena jen v některých stavech a nikdy provedena, takže `WF` nestačí. Rozhodnutí závisí na reálném zámku:

- **Férový zámek:** použijte `Spec3` a uveďte doklad.
- **Neférový zámek, vyhladovění vadí:** je to chyba návrhu. Přidejte do algoritmu frontu nebo tikety.
- **Neférový zámek, vyhladovění nevadí:** požadujte jen celkový postup, tedy `(\E p \in Procs : pc[p] = "waiting") ~> (\E p \in Procs : pc[p] = "cs")`.

Kontrola triviality pro `Spec3`: invariant `NobodyWaits` i vlastnost `AlwaysAgain` musí selhat.

## Záznam nálezu

```text
Vlastnost a konfigurace:
Verze TLC, meze:
Začátek závazku (stav č.):
Cyklus (stuttering / stavy N až M):
Klíčová akce: povolena ve všech / některých / žádném stavu; provedena ano / ne
Závěr: konfigurace / model / vlastnost / chybějící předpoklad / návrh / nerozhodnuto
Doklad z reálného systému:
Změna a výsledek nového běhu:
Kontrola triviality:
```

Hotovo je, když má závěr doklad, opravený běh doběhl celý a kontrola triviality dopadla podle očekávání.
