# Review: Reservation protocol (`specs/Reservations.tla`)

Datum: 2026-12-10
Podklady: `README.md`, `specs/Reservations.tla`, `specs/verification-notes.md`
Omezení: podle zadání i `verification-notes.md` jsem nic neinstaloval a nespouštěl žádný model checker (TLC, Apalache ani TLAPS).
Všechny závěry níže pocházejí z ručního rozboru. Protipříklady jsou ručně odvozené stavové trasy, které se dají snadno přepočítat.

---

## 1. Shrnutí

| # | Závažnost | Zjištění |
|---|-----------|----------|
| R1 | **Kritické** | Invariant `Safety == stock >= 0` **neplatí**. Návrh dovolí prodat víc kusů, než je skladem (overselling). |
| R2 | **Kritické** | `Reserve` ve skutečnosti nic nerezervuje: počet holdů není omezen dostupným skladem. To je příčina R1. |
| R3 | Vysoké | Holdy nemají žádné uvolnění (cancel/expire). Ve skutečném systému tak zboží „zamrzne“. |
| R4 | Vysoké | Chybí formule `Spec`, n-tice `vars` a fairness. Liveness proto zatím nejde formulovat ani ověřit. |
| R5 | Střední | Model má deadlock (např. `stock = 0, holds = 0`). Při výchozím nastavení ho TLC nahlásí dřív než porušení `Safety`. |
| R6 | Střední | Stavový prostor je nekonečný: `holds` roste neomezeně a `stock` může klesat do záporu. |
| R7 | Střední | Chybí `TypeOK` a silnější invarianty. `Safety` je příliš slabá na to, aby zachytila skutečný požadavek. |
| R8 | Střední | Model je jen na úrovni čítačů: nezná klienty ani identitu holdu a má natvrdo zadaný počáteční sklad. Nejde v něm vyjádřit „kdo rezervoval, ten kupuje“, dvojí commit ani férovost vůči klientům. |
| R9 | Nízké | Chybí konfigurace (`.cfg`) a dokumentace sémantiky proměnných. Není jasné, co přesně znamená `stock`. |

---

## 2. Podrobná zjištění

### R1 + R2 – porušení `Safety` (overselling)

```tla
Reserve == /\ stock > 0 /\ holds' = holds + 1 /\ UNCHANGED stock
Commit  == /\ holds > 0 /\ stock' = stock - 1 /\ holds' = holds - 1
```

`Reserve` se ptá jen na `stock > 0`, ne na `holds < stock`. Dokud je `stock = 1`, jde rezervovat libovolněkrát. Každý hold se pak dá commitnout, přitom `Commit` sklad už nekontroluje.

**Nejkratší protipříklad.** BFS v TLC by našel právě tuto trasu, protože kratší neexistuje: dva commity vyžadují dva holdy, tedy aspoň 4 kroky.

| Krok | Akce | `stock` | `holds` | `Safety` |
|------|------|---------|---------|----------|
| 0 | Init | 1 | 0 | ✔ |
| 1 | Reserve | 1 | 1 | ✔ |
| 2 | Reserve | 1 | 2 | ✔ |
| 3 | Commit | 0 | 1 | ✔ |
| 4 | Commit | **-1** | 0 | ✘ |

Pro byznys to znamená, že dva zákazníci zaplatí za jediný kus. Nejde o artefakt modelu, ale o skutečnou chybu protokolu: dostupnost se kontroluje při rezervaci, ne při potvrzení, a rezervace dostupnost nesnižuje.

Pozor na sémantiku `EXTENDS Naturals`: modul neomezuje typ proměnných. `stock - 1` klidně dá `-1` a TLC počítá v celých číslech, takže chyba se projeví jen díky invariantu `Safety`. Bez `TypeOK` by si jí nikdo nevšiml.

### R3 – holdy se nikdy neuvolní

Jediná cesta, jak hold zrušit, je `Commit`. Chybí `Cancel`/`Release` (zákazník odejde) i `Expire` (timeout). V reálném systému by opuštěný košík blokoval zboží navždy. Proto by po opravě R2 hrozil opačný problém: zboží je skladem, ale nedá se koupit.

### R4 – chybí `Spec`, `vars` a fairness

Specifikace definuje jen `Init` a `Next`. Chybí:

- `vars == <<stock, holds>>`,
- `Spec == Init /\ [][Next]_vars /\ Fairness`,
- jakákoli temporální vlastnost.

Bez fairness smí systém věčně koktat (stuttering). Proto neplatí ani nejslabší liveness typu „každý hold se jednou vyřeší“. Poznámky přitom liveness i fairness výslovně požadují.

### R5 – deadlock

Stav `(stock = 0, holds = 0)` je dosažitelný trasou Init → Reserve → Commit a nemá žádného následníka. Deadlock nastávají ve všech stavech `holds = 0 ∧ stock ≤ 0`.

Dopad na triáž: TLC ve výchozím nastavení kontroluje deadlock a prochází stavy do šířky. Deadlock v hloubce 2 tedy nahlásí **dřív** než porušení `Safety` v hloubce 4 a vážnější chyba zůstane skrytá. Tým se musí rozhodnout, jestli je „vyprodáno“ legitimní koncový stav. Pokud ano, má ho modelovat explicitně jako koncový krok se stutteringem (viz návrh níže), a ne kontrolu deadlocku plošně vypínat přes `-deadlock`.

### R6 – nekonečný stavový prostor

Dokud platí `stock = 1`, je `Reserve` povolené neomezeně, takže dosažitelné jsou stavy `(1, k)` pro všechna `k ∈ Nat`. Případně opravený model bez chyby by TLC nikdy nedoběhl. Po opravě R2 (`holds ≤ stock`) je stavový prostor konečný a malý.

### R7 – slabé invarianty

`stock >= 0` je jen důsledek. Skutečný požadavek zní „nikdy neprodáme víc, než máme, a nerezervujeme víc, než je k dispozici“. Chybí:

- `TypeOK == stock \in Nat /\ holds \in Nat`,
- `HoldsBounded == holds <= stock` (klíčový, **induktivní** invariant, viz kap. 4),
- invariant zachování: `prodáno + stock = Kapacita` (vyžaduje evidovat prodané kusy).

### R8 – příliš abstraktní model

Čítačový model neumí zachytit:

- commit cizího holdu nebo dvojí commit téhož holdu,
- klienta, jehož hold vyprší a který se pak stejně pokusí commitnout (typický race condition u rezervací),
- liveness vázanou na konkrétního klienta („můj hold se vyřeší“),
- různé velikosti skladu, protože `stock = 1` je natvrdo v `Init`, a ne `CONSTANT`.

S jediným kusem a bez klientů se většina zajímavých souběžných chyb vůbec neprojeví.

### R9 – chybějící konfigurace a dokumentace

Chybí `Reservations.cfg` i popis sémantiky: je `stock` „fyzicky skladem“, nebo „volné k rezervaci“? Na tom závisí, který invariant je správný. README jen odkazuje na specifikaci.

---

## 3. Návrh opravy (neověřeno nástrojem)

### 3a. Minimální oprava čítačového modelu

Mění se guard `Reserve`, přibývá `Release` a explicitní koncový stav:

```tla
---- MODULE Reservations ----
EXTENDS Naturals
CONSTANT Capacity
ASSUME Capacity \in Nat
VARIABLES stock, holds        \* stock = neprodané kusy, holds = z nich rezervované
vars == <<stock, holds>>

TypeOK       == stock \in Nat /\ holds \in Nat
HoldsBounded == holds <= stock
Safety       == stock >= 0

Init    == stock = Capacity /\ holds = 0
Reserve == /\ holds < stock                 \* <-- oprava R1/R2
           /\ holds' = holds + 1 /\ UNCHANGED stock
Commit  == /\ holds > 0 /\ stock' = stock - 1 /\ holds' = holds - 1
Release == /\ holds > 0 /\ holds' = holds - 1 /\ UNCHANGED stock   \* R3
SoldOut == stock = 0 /\ holds = 0 /\ UNCHANGED vars                \* R5

Next == Reserve \/ Commit \/ Release \/ SoldOut
Spec == Init /\ [][Next]_vars /\ WF_vars(Commit \/ Release)

HoldsDrain == (holds > 0) ~> (holds = 0)    \* viz poznámka o liveness níže
====
```

Poznámka k `HoldsDrain`: vlastnost **nemusí platit**, protože cyklus Reserve → Release → Reserve může držet `holds > 0` donekonečna. To není chyba, ale ukázka, proč je liveness potřeba formulovat **pro jednotlivý hold či klienta** (3b). Na čítačovém modelu ji lze použít jako cvičení v triáži protipříkladů: smyčka v protipříkladu ukazuje, že vlastnost je špatně zvolená, ne že je špatně protokol.

### 3b. Doporučený model s klienty (řeší R8)

```tla
---- MODULE ReservationsClients ----
EXTENDS Naturals, FiniteSets
CONSTANTS Clients, Capacity
ASSUME Capacity \in Nat /\ IsFiniteSet(Clients)
VARIABLE st                                   \* st[c] \in {"idle","held","bought"}
vars == <<st>>

InState(s) == {c \in Clients : st[c] = s}
Used       == Cardinality(InState("held")) + Cardinality(InState("bought"))

TypeOK     == st \in [Clients -> {"idle", "held", "bought"}]
NoOversell == Used <= Capacity

Init       == st = [c \in Clients |-> "idle"]
Reserve(c) == /\ st[c] = "idle" /\ Used < Capacity
              /\ st' = [st EXCEPT ![c] = "held"]
Commit(c)  == /\ st[c] = "held" /\ st' = [st EXCEPT ![c] = "bought"]
Expire(c)  == /\ st[c] = "held" /\ st' = [st EXCEPT ![c] = "idle"]
Done       == /\ InState("held") = {}
              /\ (Used = Capacity \/ InState("idle") = {})
              /\ UNCHANGED vars

Next == (\E c \in Clients : Reserve(c) \/ Commit(c) \/ Expire(c)) \/ Done
Spec == Init /\ [][Next]_vars
             /\ \A c \in Clients : WF_vars(Commit(c) \/ Expire(c))

HoldResolved == \A c \in Clients : (st[c] = "held") ~> (st[c] # "held")

\* Refinement mapping na čítačový model (3a):
\*   stock <- Capacity - Cardinality(InState("bought"))
\*   holds <- Cardinality(InState("held"))
====
```

Rizika, na která si dát pozor právě v tomto modelu:

- **Fairness určuje výsledek.** `WF(Commit(c) \/ Expire(c))` předpokládá, že timeout vždy nakonec proběhne. Tím je `HoldResolved` téměř „zadarmo“ a ve skutečnosti ověřujeme až implementaci timeoutu. Předpoklad je potřeba vědomě zdokumentovat. Slabá fairness tu stačí, protože akce zůstává nepřetržitě povolená, dokud je hold aktivní. Silnou fairness potřebovat nebudeme.
- **Race mezi `Expire` a `Commit`.** V abstraktním modelu jsou atomické. Pokud je implementace dělí na víc kroků (např. kontrola, platba, zápis), musí to zjemněný model ukázat, jinak zůstane hlavní riziko produkce mimo záběr.
- „Klient nakonec koupí“ **není** požadovaná vlastnost a platit nemá: klient může opakovaně rezervovat a nechat hold vypršet.

---

## 4. Ruční důkaz bezpečnosti opravy (3a)

`Inv == TypeOK /\ holds <= stock` je **induktivní** a implikuje `Safety`:

- **Init:** `holds = 0 <= Capacity = stock`, obojí ∈ Nat. ✔
- **Reserve:** z `holds < stock` plyne `holds + 1 <= stock`, stock se nemění. ✔
- **Commit:** `holds > 0` a `holds <= stock`, tedy `stock >= 1`. Proto `stock - 1 ∈ Nat`, `holds - 1 ∈ Nat` a `holds - 1 <= stock - 1`. ✔
- **Release:** `holds - 1 <= holds <= stock`, `holds - 1 ∈ Nat`. ✔
- **SoldOut / stuttering:** beze změny. ✔
- `Inv` ⇒ `stock >= holds >= 0` ⇒ `Safety`. ∎

Pro původní specifikaci tento argument selže u `Reserve`: nic nezaručuje `holds + 1 <= stock`. Přesně to ukazuje protipříklad v R1.

---

## 5. Postup ověření správnosti

### Fáze 0 – teď, bez nástrojů (hotovo v tomto review)

1. Ručně odvozené trasy pro R1 a R5 (kap. 2).
2. Ruční induktivní důkaz pro opravený model (kap. 4).
3. Před dalším krokem s týmem odsouhlasit sémantiku `stock`/`holds` a to, jestli je „vyprodáno“ legitimní koncový stav.

### Fáze 1 – model checking (až tým schválí nástroje; mimo rámec tohoto cvičení)

Nástroj: TLC (`tla2tools.jar`, vyžaduje Javu). Ukázkový `ReservationsClients.cfg`:

```
SPECIFICATION Spec
CONSTANTS
    Clients  = {c1, c2, c3}
    Capacity = 2
INVARIANTS TypeOK NoOversell
PROPERTIES HoldResolved
CHECK_DEADLOCK TRUE
```

Doporučené pořadí běhů:

1. **Regresní test původní specifikace:** `INIT Init`, `NEXT Next`, `INVARIANT Safety`. Očekáváme deadlock v hloubce 2. Po jeho explicitním ošetření očekáváme porušení `Safety` s trasou z R1. Pokud TLC tuto trasu **nenajde**, je chyba v konfiguraci, ne v review.
2. **Opravená specifikace, jen safety:** `TypeOK`, `HoldsBounded`/`NoOversell`, deadlock zapnutý. Očekáváme bez chyby.
3. **Liveness:** `HoldResolved` s fairness ze `Spec`. Liveness neověřovat současně se `SYMMETRY`, protože TLC tuto kombinaci nepodporuje spolehlivě. Symetrii použít jen pro běhy safety.
4. **Mutační testy (proti vakuitě):** záměrně rozbít model a ověřit, že TLC chybu najde.
   - vrátit guard `Reserve` na `stock > 0` → očekává se porušení `NoOversell`,
   - odstranit fairness → očekává se porušení `HoldResolved` (stuttering),
   - odstranit `Done` → očekává se deadlock.

   Když mutant „projde“, je vlastnost vakuózní nebo špatně napsaná.
5. **Škálování konstant:** `|Clients| ∈ {1,2,3,4}`, `Capacity ∈ {0,1,2,3}`, včetně okrajových případů `Capacity = 0` a `Capacity ≥ |Clients|`. Pro každou kombinaci zaznamenat počet stavů a dobu běhu.
6. **Refinement:** ověřit, že `ReservationsClients` zjemňuje `Reservations` přes mapování z kap. 3b (`INSTANCE … WITH`, vlastnost `Abs!Spec`).

### Postup triáže protipříkladů

Ke každému protipříkladu z TLC:

1. **Zminimalizovat:** BFS dává nejkratší trasu. U liveness najít stem a smyčku (lasso).
2. **Zařadit** do jedné z kategorií:
   - *chyba návrhu*: protokol opravdu dovolí špatné chování (např. R1). Opravit návrh.
   - *příliš volný model*: trasa v realitě nastat nemůže. Doplnit guard a **zdokumentovat předpoklad**.
   - *špatně formulovaná vlastnost*: např. `HoldsDrain` v 3a. Přeformulovat vlastnost.
   - *fairness*: lasso obsahuje jen stuttering nebo neférové plánování. Rozhodnout, jestli jde o legitimní předpoklad o prostředí (WF/SF), nebo o skutečný problém.
   - *artefakt mezí*: chyba závisí na malých konstantách nebo na `CONSTRAINT`. Zopakovat s jinými konstantami.
3. **Zapsat** do souboru (např. `specs/counterexamples.md`) trasu, kategorii, rozhodnutí a odkaz na opravu.
4. **Přidat regresi:** každá opravená chyba se stane mutačním testem z kroku 4.

### Fáze 2 – volitelné, silnější záruky

- **Apalache:** symbolická kontrola induktivnosti `Inv` (`--init=Inv --length=1`) pro libovolnou `Capacity`, ne jen pro malé konstanty.
- **TLAPS:** formální verze důkazu z kap. 4, protože je krátký a vhodný jako první důkaz.
- **Napojení na implementaci:** až vznikne kód, ověřit shodu s modelem pomocí trace validation nebo property-based testů se stejnými invarianty (`NoOversell`, nikdy commit vypršelého holdu).

---

## 6. Doporučené další kroky (priorita)

1. Opravit guard `Reserve` (R1/R2). Bez toho nemá smysl ověřovat nic dalšího.
2. Doplnit `CONSTANT Capacity`, `vars`, `Spec`, `TypeOK`, `HoldsBounded` a `Release`/`Expire` (R3, R4, R7).
3. Rozhodnout o koncovém stavu „vyprodáno“ (R5).
4. Přejít na model s klienty (3b) a explicitně zapsat předpoklady fairness (R8).
5. Přidat `.cfg` a krátký popis sémantiky do README (R9).
6. Po schválení nástrojů provést Fázi 1 v uvedeném pořadí, včetně mutačních testů.

Pozn.: V repozitáři je skill `.claude/skills/skilleto` pro vyhledání a instalaci specializovaných skillů. Zadání instalaci vylučuje, proto jsem ho nepoužil.
