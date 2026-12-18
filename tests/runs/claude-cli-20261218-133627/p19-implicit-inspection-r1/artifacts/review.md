# Review návrhu rezervačního protokolu

Rozsah: `README.md`, `specs/Reservations.tla`, `specs/verification-notes.md`.
Podle `verification-notes.md` a zadání se nic neinstalovalo a TLC (ani jiný model checker) se nespouštěl. Všechny závěry níže pochází z ruční analýzy specifikace. Stavový prostor modelu je tak malý, že ho lze ručně projít celý (viz kap. 2).

---

## 1. Shrnutí

| # | Závažnost | Zjištění | Místo |
|---|-----------|----------|-------|
| R1 | **Kritické** | `Commit` nemá podmínku na sklad, takže `stock` klesne pod nulu a invariant `Safety` **neplatí** | `Reservations.tla:6` |
| R2 | **Kritické** | `Reserve` nic neblokuje (sklad nesníží, počet rezervací neomezí), takže vzniká overbooking: více holdů, než je zboží | `Reservations.tla:5` |
| R3 | Vysoké | `Safety == stock >= 0` je příliš slabá: nezachytí overbooking ani ztrátu či vznik zboží | `Reservations.tla:8` |
| R4 | Vysoké | Chybí `Spec`, `vars`, fairness a jakákoli liveness vlastnost, takže liveness nelze ani formulovat, natož ověřit | celý modul |
| R5 | Střední | Neomezený stavový prostor (`holds` roste bez omezení), takže TLC po opravě R1 neskončí | `Reservations.tla:5` |
| R6 | Střední | Chybí akce `Release`/`Expire`: hold nelze zrušit, zákazník, který nezaplatí, blokuje zboží navždy | `Next`, ř. 7 |
| R7 | Střední | Koncový stav `(stock=0, holds=0)` je deadlock. Není rozlišeno, jestli jde o legitimní konec, nebo o chybu | `Next`, ř. 7 |
| R8 | Nízké | Model nemá identitu klientů ani parametry (`CONSTANTS`), sklad je natvrdo `1`. Nelze vyjádřit vlastnosti typu „každý klient…“ | ř. 3–4 |
| R9 | Nízké | Chybí `TypeOK`, konfigurační soubor `.cfg` a popis zamýšlené sémantiky (co je „hold“, kdy se odečítá sklad) | – |

---

## 2. Ruční průchod stavovým prostorem

Stav je dvojice `(stock, holds)`. Dosažitelné stavy z `Init = (1, 0)`:

```
(1,0) --Reserve--> (1,1)
(1,1) --Reserve--> (1,2)      (1,1) --Commit--> (0,0)   [deadlock: nic není povoleno]
(1,2) --Reserve--> (1,3) ...  (1,2) --Commit--> (0,1)
(0,1) --Commit--> (-1,0)      ← porušení Safety
(1,n) --Reserve--> (1,n+1)    (nekonečně mnoho stavů)
```

### Protipříklad k `Safety` (R1 + R2), nejkratší, délka 5 stavů

| Krok | Akce | stock | holds | Poznámka |
|------|------|-------|-------|----------|
| 0 | Init | 1 | 0 | |
| 1 | Reserve | 1 | 1 | |
| 2 | Reserve | 1 | 2 | overbooking: 2 holdy na 1 kus (R2) |
| 3 | Commit | 0 | 1 | zbývá hold bez zboží |
| 4 | Commit | **-1** | 0 | `Safety` porušena (R1) |

Tuto stopu by měl TLC najít jako první (BFS hledá nejkratší protipříklad). Poznámka k `EXTENDS Naturals`: TLC počítá `0 - 1 = -1` jako celé číslo, takže porušení `stock >= 0` skutečně ohlásí a nespadne na typové chybě. Pokud by se přidal `TypeOK == stock \in Nat`, porušil by se ve stejném kroku.

Se silnějším invariantem `holds <= stock` (viz kap. 3) se chyba projeví už v kroku 2, tedy dřív a blíž ke skutečné příčině.

---

## 3. Podrobnosti k rizikům

**R1: Commit bez kontroly skladu.** `Commit` vyžaduje jen `holds > 0`. Protože `Reserve` zboží nerezervuje (R2), může být holdů víc než kusů a každý commit odečte kus. To je doslovně prodej zboží, které už není (oversell).

**R2: Rezervace, která nic nerezervuje.** `Reserve` kontroluje `stock > 0`, ale `stock` nemění. Jeden kus tak lze rezervovat libovolněkrát. Návrh musí rozhodnout, jaká je sémantika holdu:
- *a)* hold si kus vyhradí, tj. při `Reserve` se sníží „dostupné“ zboží. To je doporučeno, protože to odpovídá běžné představě rezervace.
- *b)* hold je jen „zájem“ a o kus se soutěží až při `Commit`. Pak `Commit` musí hlídat `stock > 0` a neúspěšný commit musí hold zrušit (chybí akce typu `CommitFail`).

**R3: Slabý invariant.** `stock >= 0` je jen důsledek. Chybí invarianty, které popisují skutečný smysl protokolu:
- **zachování zboží:** `available + held + sold = Stock`,
- **žádný overbooking:** `held <= Stock - sold`,
- **typová správnost:** všechny čítače jsou v `Nat`.

**R4: Chybí temporální specifikace.** Bez `Spec == Init /\ [][Next]_vars /\ Fairness` nelze kontrolovat liveness. `verification-notes.md` přitom liveness i fairness výslovně požaduje.

**R5: Nekonečný stavový prostor.** `Reserve` je povolen ve všech stavech `(1, n)`, takže TLC bez `CONSTRAINT` nikdy nedokončí průzkum. Po opravě podle varianty *a)* se prostor omezí přirozeně.

**R6: Chybí uvolnění holdu.** Bez `Release`/`Expire` je liveness „každý hold se jednou vyřeší“ splnitelná jen tak, že je vynucený `Commit`. To v reálném systému neplatí, protože zákazník může odejít.

**R7: Deadlock.** Stav `(0,0)` nemá žádného následníka. TLC ve výchozím nastavení ohlásí deadlock. Doporučuji koncový stav modelovat explicitně (např. `Done == sold = Stock /\ held = 0 /\ UNCHANGED vars`) a deadlock check **nevypínat**. Jinak by zůstaly skryté skutečné deadlocky v pozdějších verzích.

**R8: Žádní klienti.** S jediným čítačem nelze říct „klient c, který má hold, ho jednou buď zaplatí, nebo ztratí“. Nelze ani zachytit dvojí commit téhož holdu nebo souběh více klientů.

---

## 4. Návrh opravené specifikace (podklad k diskusi, soubory projektu jsem neměnil)

```tla
---- MODULE Reservations ----
EXTENDS Naturals, FiniteSets
CONSTANTS Clients, Stock          \* např. Clients = {c1,c2,c3}, Stock = 2
ASSUME Stock \in Nat

VARIABLES available, held, sold   \* held, sold \subseteq Clients
vars == <<available, held, sold>>

TypeOK == /\ available \in 0..Stock
          /\ held \subseteq Clients
          /\ sold \subseteq Clients
          /\ held \cap sold = {}

Init == available = Stock /\ held = {} /\ sold = {}

Reserve(c) == /\ c \notin held \cup sold
              /\ available > 0
              /\ available' = available - 1
              /\ held' = held \cup {c}
              /\ UNCHANGED sold

Commit(c)  == /\ c \in held
              /\ held' = held \ {c}
              /\ sold' = sold \cup {c}
              /\ UNCHANGED available

Release(c) == /\ c \in held                 \* zrušení / expirace
              /\ held' = held \ {c}
              /\ available' = available + 1
              /\ UNCHANGED sold

Done == /\ held = {}
        /\ (available = 0 \/ held \cup sold = Clients)
        /\ UNCHANGED vars                   \* legitimní konec, ne deadlock

Next == \/ \E c \in Clients : Reserve(c) \/ Commit(c) \/ Release(c)
        \/ Done

Fairness == \A c \in Clients : WF_vars(Commit(c) \/ Release(c))
Spec == Init /\ [][Next]_vars /\ Fairness

\* --- Safety ---
Conservation == available + Cardinality(held) + Cardinality(sold) = Stock
NoOversell   == Cardinality(sold) <= Stock
Safety       == TypeOK /\ Conservation /\ NoOversell

\* --- Liveness ---
HoldResolved == \A c \in Clients : (c \in held) ~> (c \notin held)
SoldIsFinal  == \A c \in Clients : [](c \in sold => [](c \in sold))
====
```

Poznámky k návrhu:
- `SoldIsFinal` je ve skutečnosti safety vlastnost (tvar `[][...]_vars`). Formulovaná jako temporální formule ji ale TLC zkontroluje také.
- `Done` jako explicitní stuttering zajistí, že TLC nehlásí falešný deadlock, a skutečné deadlocky se dál odhalí.
- Fairness je zvolena záměrně slabá (`WF` na „vyřeš hold“). Vlastnost „zboží se jednou prodá“ (`<>(sold # {})`) s ní **platit nebude**, protože existuje nekonečná smyčka `Reserve(c) → Release(c) → Reserve(c) …`. To je očekávaný protipříklad (viz kap. 5.4) a návrhové rozhodnutí: buď ho přijmout, nebo přidat `SF_vars(Commit(c))`, případně omezit počet pokusů.

---

## 5. Postup ověření správnosti

### 5.1 Fáze 0: bez nástrojů (lze hned, nic se neinstaluje)
1. **Ruční průchod stavů** pro malé parametry (Stock = 1, |Clients| = 2), stejně jako v kap. 2. U opraveného modelu je to zhruba 10–15 stavů.
2. **Kontrola každé akce zvlášť** (induktivní argument): za předpokladu `Safety` ve stavu s ověřit, že po každé akci platí `Safety` i ve stavu s'. U návrhu z kap. 4 je to jednoduché, protože každá akce přesouvá přesně jeden kus mezi `available`, `held` a `sold`.
3. **Review checklist** pro každou akci: Je guard dostatečný? Mění akce všechny proměnné, nebo je uvádí v `UNCHANGED`? Může být povolena donekonečna?
4. Doplnit do repozitáře slovní popis zamýšlené sémantiky holdu (varianta *a* nebo *b*, R2).

### 5.2 Fáze 1: model checking (až bude TLC schváleno týmem)
Navržený `Reservations.cfg`:
```
CONSTANTS
  Clients = {c1, c2, c3}            \* c1..c3 jsou model values
  Stock   = 2
SPECIFICATION Spec
INVARIANTS TypeOK Conservation NoOversell
PROPERTIES HoldResolved SoldIsFinal
SYMMETRY ClientSymmetry
CHECK_DEADLOCK TRUE
```
`ClientSymmetry == Permutations(Clients)` vyžaduje `EXTENDS TLC` ve specifikaci. Symetrie zrychlí kontrolu safety, ale u liveness může TLC kvůli ní chybu přehlédnout. Pro běhy s `PROPERTIES` ji proto vynechat.
Doporučené běhy:

| Běh | Parametry | Účel |
|-----|-----------|------|
| A | původní `Reservations.tla`, `INVARIANT Safety` | **regresní potvrzení**: musí najít protipříklad z kap. 2 (5 stavů) |
| B | opravený model, Stock ∈ {0,1,2}, \|Clients\| ∈ {1,2,3} | safety a deadlock na malých instancích |
| C | jako B, bez `SYMMETRY`, s `PROPERTIES` | liveness za fairness |
| D | jako C, ale **bez** `Fairness` ve `Spec` | sanity check: `HoldResolved` musí **selhat** (stuttering). Pokud neselže, vlastnost je formulována vakuózně |
| E | Stock > \|Clients\| a Stock = 0 | hraniční případy |

### 5.3 Kontrola, že vlastnosti nejsou vakuózní
- **Mutační testy specifikace:** záměrně zavést chybu (odebrat `available > 0` z `Reserve`, odebrat `available' = available + 1` z `Release`, přidat druhý `Commit` téhož klienta). Každá mutace musí porušit aspoň jeden invariant. Mutace, kterou nic nezachytí, ukazuje díru v sadě vlastností.
- **Dosažitelnost:** ověřit, že zajímavé stavy skutečně nastanou. Lze přidat „falešné“ invarianty `~(Cardinality(sold) = Stock)` nebo `~(held # {} /\ available = 0)` a očekávat jejich porušení. Pokud se neporuší, model je příliš restriktivní.
- Sledovat v TLC počet distinct states a hloubku diametru mezi verzemi. Náhlý pokles signalizuje, že nějaká akce přestala být povolená.

### 5.4 Triáž protipříkladů
Pro každý protipříklad zapsat do `specs/verification-notes.md`:
1. **Typ:** safety (konečná stopa) / liveness (lasso, smyčka) / deadlock.
2. **Klasifikace:**
   - *chyba návrhu* → opravit protokol (např. R1, R2),
   - *chyba specifikace vlastnosti* → přeformulovat vlastnost (např. příliš silná liveness),
   - *chybějící předpoklad prostředí* → doplnit fairness nebo `ASSUME` a **explicitně ho zdokumentovat** jako předpoklad o reálném systému (např. „klient do T minut buď zaplatí, nebo hold vyprší“),
   - *artefakt modelu* → omezení konstant, symetrie apod.
3. **Minimalizace:** zopakovat na nejmenších parametrech, při kterých se chyba ještě projeví.
4. **Regrese:** po opravě ponechat konfiguraci, která protipříklad našla, jako trvalý test.

Očekávané nálezy k triáži již teď:
- původní model: oversell (kap. 2), **chyba návrhu**,
- původní model: deadlock v `(0,0)`, **chybějící definice konce**,
- opravený model: liveness `<>(sold # {})` selže na smyčce Reserve/Release, **rozhodnutí o fairness** (kap. 4).

### 5.5 Fáze 2 (volitelně, později)
- Induktivní invariant a ruční nebo TLAPS důkaz `Spec => []Safety` pro libovolné `Stock` a `Clients`. TLC ověřuje jen konečné instance.
- Pokud se protokol bude implementovat distribuovaně (více replik skladu, síťové zprávy), rozšířit model o zprávy a nedeterministické ztráty nebo duplikace. Současná abstrakce předpokládá atomické akce nad sdíleným stavem, a to je samo o sobě silný předpoklad, který je potřeba vůči implementaci zdůvodnit (transakce, zámky, compare-and-set).

---

## 6. Doporučené pořadí kroků
1. Rozhodnout sémantiku holdu (R2) a doplnit ji do dokumentace.
2. Opravit `Reserve`/`Commit` (R1, R2), přidat `Release` (R6) a explicitní konec (R7).
3. Doplnit `TypeOK`, `Conservation`, `NoOversell`, `Spec` s fairness a liveness (R3, R4).
4. Provést ruční kontrolu podle 5.1.
5. Po schválení nástroje spustit běhy A–E a mutační testy (5.2–5.3) a výsledky triážovat podle 5.4.
