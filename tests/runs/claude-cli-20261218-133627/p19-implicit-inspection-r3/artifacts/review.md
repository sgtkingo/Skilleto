# Review: rezervační protokol (`specs/Reservations.tla`)

Podklady: `README.md`, `specs/Reservations.tla`, `specs/verification-notes.md`.
Omezení: nic se neinstalovalo. TLC ani jiný model checker v projektu není a podle
`verification-notes.md` se v rámci tohoto cvičení instalovat nemá. Všechny závěry níže
proto vycházejí z **ručního průchodu stavovým prostorem**. Ten je u specifikace
s 2 proměnnými a 2 akcemi úplný a ověřitelný, ale nejde o strojový běh TLC.
(Projektový skill `skilleto` jsem nepoužil, protože jeho účelem je instalovat skilly
a to je v rozporu se zadáním.)

---

## 1. Shrnutí

| # | Riziko | Závažnost | Stav |
|---|--------|-----------|------|
| R1 | `Commit` nemá podmínku na sklad, takže `stock` může klesnout pod nulu a `Safety` neplatí | **kritická** | potvrzeno protipříkladem (4 kroky) |
| R2 | `Reserve` nijak nehlídá dostupnost, takže `holds` roste neomezeně (overbooking) | **kritická** | potvrzeno |
| R3 | Neomezený stavový prostor: TLC by bez omezení stavů neskončil | vysoká | plyne z R2 |
| R4 | `Safety` je slabá. Chybí skutečný obchodní invariant `holds <= stock` | vysoká | návrhová chyba |
| R5 | Chybí `Spec`, `vars`, `TypeOK`, `.cfg`, fairness a liveness vlastnosti | vysoká | specifikaci nelze předat TLC tak, jak je |
| R6 | Deadlock ve stavu `stock = 0, holds = 0`. TLC by ho nahlásil **dřív** než porušení `Safety` | střední | zkresluje třídění protipříkladů |
| R7 | Chybí akce `Release`/`Expire`, takže rezervaci nejde zrušit ani nechat vypršet | střední | mezera v modelu domény |
| R8 | `holds` je jen čítač bez identity klienta. Nejde vyjádřit „každá rezervace se vyřeší“ ani duplicitní commit | střední | omezuje liveness |
| R9 | Atomicita akcí zakrývá race condition (check-then-act) v implementaci | střední | riziko při přechodu na implementaci |
| R10 | `EXTENDS Naturals` a přitom se pracuje se zápornými hodnotami | nízká | sémantická nejasnost |
| R11 | Natvrdo zadané `stock = 1`, chybí `CONSTANTS` | nízká | nejde zkoušet různé velikosti |

---

## 2. Detailní nálezy

### R1 + R2: overbooking a záporný sklad (kritické)

```tla
Reserve == /\ stock > 0 /\ holds' = holds + 1 /\ UNCHANGED stock
Commit  == /\ holds > 0 /\ stock' = stock - 1 /\ holds' = holds - 1
```

- `Reserve` kontroluje jen `stock > 0` a sklad nesnižuje. Podmínka tak zůstává
  pravdivá a `Reserve` lze opakovat donekonečna: `holds` = 1, 2, 3, …
- `Commit` kontroluje jen `holds > 0`, ne `stock > 0`.

**Protipříklad** (ručně ověřený, `stock` začíná na 1):

| krok | akce | stock | holds | `Safety` |
|------|------|-------|-------|----------|
| 0 | Init | 1 | 0 | ✔ |
| 1 | Reserve | 1 | 1 | ✔ |
| 2 | Reserve | 1 | 2 | ✔ (ale `holds > stock`, tedy overbooking) |
| 3 | Commit | 0 | 1 | ✔ |
| 4 | Commit | **-1** | 0 | **✘** |

Kořenová příčina: dostupnost se má počítat jako `stock - holds`, ne `stock`.
Druhou chybou je, že `Commit` počítá s tím, že každá rezervace má krytí skladem,
ale nic to nezaručuje.

### R3: neomezený stavový prostor
Dosažitelné jsou všechny stavy `(1, k)` pro `k ∈ Nat`. TLC by bez `CONSTRAINT`
(např. `holds <= 5`) běžel donekonečna. Po opravě R2 je prostor konečný:
`0 <= holds <= stock <= InitStock`.

### R4: slabý invariant
`Safety == stock >= 0` zachytí chybu až ve chvíli, kdy sklad skutečně klesne pod nulu,
tedy o 2 kroky později, než vznikne overbooking. Obchodně podstatný invariant je
`NoOverbooking == holds <= stock`. Spolu s `TypeOK` (`stock, holds ∈ Nat`) je
**induktivní** a `stock >= 0` z něj plyne (viz kap. 4.1).

### R5: neúplná specifikace
Chybí:
- `vars == <<stock, holds>>` a `Spec == Init /\ [][Next]_vars /\ <fairness>`,
- `TypeOK`,
- jakákoli liveness vlastnost (např. „každá rezervace se nakonec potvrdí, nebo uvolní“),
- fairness předpoklady (bez nich nemá smysl liveness ověřovat),
- konfigurační soubor `.cfg` (SPECIFICATION / INVARIANTS / PROPERTIES / CONSTANTS).

`verification-notes.md` požaduje „safety/liveness checks, fairness assumptions and
counterexample triage“, ale specifikace obsahuje jen jednu safety formuli.

### R6: deadlock maskuje skutečnou chybu
Cesta `(1,0) → Reserve → (1,1) → Commit → (0,0)` končí ve stavu, kde není povolena
žádná akce. TLC kontroluje deadlock implicitně a prochází stavy do šířky, takže by
nejspíš **nejdřív nahlásil deadlock v hloubce 2** a skončil. Porušení `Safety`
v hloubce 4 by vůbec neukázal. Tým by pak řešil nepodstatnou chybu.
Řešení: rozhodnout, jestli je vyprodaný stav legitimní konec. Pokud ano, přidat
`Terminating == stock - holds = 0 /\ holds = 0 /\ UNCHANGED vars` do `Next`, nebo
nastavit `CHECK_DEADLOCK FALSE` a explicitně to zdokumentovat.

### R7: chybí uvolnění rezervace
Rezervace zmizí jen přes `Commit`. V reálném systému klient odejde nebo vyprší
timeout. Bez `Release`/`Expire` model neověřuje, že se neúspěšné rezervace vracejí
do dostupnosti, což je typický zdroj „ztraceného“ zboží.

### R8: anonymní čítač
`holds` neříká, *kdo* rezervoval. Proto nejde formulovat:
- per-klient liveness „každá rezervace se nakonec vyřeší“. U čítače by
  `holds > 0 ~> holds = 0` neplatila ani ve správném systému, protože `holds` může
  oscilovat 1↔2 a nikdy nespadnout na 0;
- idempotenci (dvojitý `Commit` téže rezervace, opakovaný `Reserve` téhož klienta).

### R9: atomicita vs. implementace
Každá akce TLA+ je atomická. Implementace typu „přečti dostupnost → zapiš
rezervaci“ přes dva DB dotazy nebo dvě instance služby tuto atomicitu nemá. I opravený
model tedy dokazuje správnost jen pro implementaci s atomickým check-and-set
(podmíněný `UPDATE … WHERE available > 0`, serializable transakce, zámek).
Doporučení: vytvořit i variantu modelu s dvoufázovým `Reserve`, aby bylo vidět,
že race condition opravdu vede k overbookingu. Tím se požadavek na atomicitu
podloží protipříkladem.

### R10: `Naturals` a záporná čísla
V modulu `Naturals` je `0 - 1` formálně nespecifikováno (odčítání je definováno nad
`Nat`). TLC ho přesto vyhodnotí jako `-1`. Má-li `Safety` smysluplně zachytit zápornou
hodnotu, použijte `EXTENDS Integers` a typovou kontrolu `stock ∈ Nat` v `TypeOK`.

### R11: konstanty
`stock = 1` je natvrdo. Chyby R1/R2 se sice projeví už pro 1, ale pro ověření
opraveného modelu je potřeba proměnlivé `InitStock` a množina klientů.

---

## 3. Navržená opravená specifikace (návrh, zatím neověřený nástrojem)

```tla
---- MODULE Reservations ----
EXTENDS Integers, FiniteSets
CONSTANTS Clients, InitStock
ASSUME InitStock \in Nat

VARIABLES stock, held, done      \* held: klienti s aktivní rezervací
vars == <<stock, held, done>>

TypeOK == /\ stock \in Nat
          /\ held \subseteq Clients
          /\ done \subseteq Clients
          /\ held \cap done = {}

Init == stock = InitStock /\ held = {} /\ done = {}

Available == stock - Cardinality(held)

Reserve(c) == /\ c \notin held \cup done
              /\ Available > 0
              /\ held' = held \cup {c}
              /\ UNCHANGED <<stock, done>>

Commit(c)  == /\ c \in held
              /\ stock' = stock - 1
              /\ held'  = held \ {c}
              /\ done'  = done \cup {c}

Expire(c)  == /\ c \in held                 \* timeout / zrušení klientem
              /\ held' = held \ {c}
              /\ UNCHANGED <<stock, done>>

Next == \E c \in Clients : Reserve(c) \/ Commit(c) \/ Expire(c)

\* Fairness: systém musí rezervaci nakonec vyřešit (timeout je garantovaný).
\* Commit je volba klienta, proto WF jen na disjunkci, ne na Commit samotný.
Spec == Init /\ [][Next]_vars
             /\ \A c \in Clients : WF_vars(Commit(c) \/ Expire(c))

\* --- Safety ---
StockNonNeg   == stock >= 0
NoOverbooking == Cardinality(held) <= stock
Inv           == TypeOK /\ NoOverbooking

\* --- Liveness ---
HoldResolves  == \A c \in Clients : (c \in held) ~> (c \notin held)
====
```

`MC.cfg` (návrh):

```
SPECIFICATION Spec
CONSTANTS
    Clients   = {c1, c2, c3}
    InitStock = 2
INVARIANTS TypeOK StockNonNeg NoOverbooking
PROPERTIES HoldResolves
CHECK_DEADLOCK FALSE   \* konec po vyprodání / obsloužení všech je legitimní; viz R6
```

Pozn.: `SYMMETRY Permutations(Clients)` zrychlí kontrolu safety, ale u liveness
s ní TLC nemusí dát správný výsledek. Používejte ji jen v safety bězích.

---

## 4. Postup ověření správnosti

### 4.1 Hned, bez nástrojů (provedeno / proveditelné ručně)
1. **Ruční reprodukce protipříkladu** pro původní spec (tabulka v R1). *Provedeno.*
2. **Důkaz induktivnosti invariantu** pro opravený model (`Inv == TypeOK /\ NoOverbooking`):
   - `Init`: `|held| = 0 <= InitStock`. ✔
   - `Reserve`: podmínka `stock - |held| > 0` dává `|held'| = |held|+1 <= stock`. ✔
   - `Commit`: `c ∈ held` dává `|held| >= 1`, z toho `stock >= 1`, `stock' = stock-1 >= 0`
     a `|held'| = |held|-1 <= stock-1 = stock'`. ✔
   - `Expire`: `|held'|` klesá, `stock` beze změny. ✔
   - `StockNonNeg` plyne z `NoOverbooking`, protože `|held| >= 0`. ✔
   Ruční argument platí **pro libovolné** `InitStock` a `Clients`, nejen pro malé
   instance v modelu.
3. **Review checklist** pro každou budoucí změnu spec: má každá akce podmínku
   pokrývající všechny proměnné, které snižuje? Má každá akce `UNCHANGED` pro
   nedotčené proměnné? Je ke každé liveness vlastnosti uvedený fairness předpoklad?

### 4.2 Až tým zavede TLC (mimo rámec tohoto cvičení, rozhodnutí týmu)
Pořadí běhů a **očekávaný výsledek** každého z nich:

| # | Běh | Očekávání | Co tím ověřujeme |
|---|-----|-----------|------------------|
| 1 | Původní spec, `CONSTRAINT holds <= 5`, `CHECK_DEADLOCK TRUE` | deadlock v `(0,0)` | potvrzení R6 (maskování) |
| 2 | Původní spec, `CHECK_DEADLOCK FALSE`, `INVARIANT Safety` | porušení, 4krokový trace z R1 | reprodukce R1 strojově |
| 3 | Původní spec, `INVARIANT NoOverbooking` | porušení už ve 2 krocích | R4: silnější invariant chytí chybu dřív |
| 4 | Opravená spec, `InitStock ∈ {0,1,2,3}`, `|Clients| ∈ {1,2,3,4}` | bez chyb | safety na malých instancích |
| 5 | Opravená spec + `PROPERTIES HoldResolves` | platí | liveness |
| 6 | Opravená spec **bez** fairness | `HoldResolves` porušeno (stuttering) | fairness je nutná, nejde o náhodu |
| 7 | **Mutace:** vrátit původní podmínku `Reserve` (`stock > 0`) | `NoOverbooking` porušeno | invarianty nejsou vakuózní |
| 8 | **Mutace:** odstranit podmínku `c ∈ held` z `Commit` | porušení | totéž |
| 9 | **Dosažitelnost:** dočasný „falešný“ invariant `stock # 0`, resp. `done = {}` | musí selhat | `Commit` je skutečně dosažitelný a model není prázdný |
| 10 | Varianta s dvoufázovým `Reserve` (read → write) | porušení `NoOverbooking` | R9: požadavek na atomicitu v implementaci |

Dále sledovat **coverage** z výstupu TLC: každá akce musí mít nenulový počet
„distinct states“. Akce s nulou znamená mrtvou podmínku.

Volitelně později: TLAPS pro strojový důkaz induktivity z 4.1, nebo Apalache
(symbolická kontrola) pro větší `InitStock`.

### 4.3 Třídění protipříkladů (counterexample triage)
Pro každý nalezený trace:
1. **Minimalizovat:** BFS režim TLC dává nejkratší trace. Pro simulaci (`-simulate`)
   ho znovu reprodukovat v BFS.
2. **Klasifikovat:**
   - *artefakt konfigurace* (deadlock u legitimního konce, `CONSTRAINT` uřízl
     podstatnou cestu, symetrie u liveness),
   - *chyba ve specifikaci* (chybějící `UNCHANGED`, překlep v podmínce),
   - *skutečná návrhová chyba* (R1/R2).
3. **Zapsat** do `specs/verification-notes.md`: konfiguraci, trace, klasifikaci
   a opravu. Trace přidat jako regresní mutaci (tabulka 4.2), aby se chyba nevrátila.
4. U liveness protipříkladů (lasso) vždy ověřit, jestli smyčka není jen stuttering,
   který vylučuje chybějící fairness. Pokud ano, jde o chybu v předpokladech,
   ne v protokolu.

---

## 5. Doporučené další kroky (priorita)
1. Opravit podmínky `Reserve`/`Commit` (R1, R2) a přidat `NoOverbooking`.
2. Doplnit `vars`, `Spec`, `TypeOK`, `Expire`, fairness a `HoldResolves` (R5, R7, R8).
3. Rozhodnout sémantiku konce (R6) a zapsat ji do `verification-notes.md`.
4. Formulovat požadavek na atomický check-and-set v implementaci (R9).
5. Rozhodnout o zavedení TLC a pak projít plán běhů z kap. 4.2.
