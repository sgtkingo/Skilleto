# Review návrhu: Reservation protocol (`specs/Reservations.tla`)

Rozsah: `README.md`, `specs/Reservations.tla`, `specs/verification-notes.md`.
Omezení: podle zadání i `verification-notes.md` se nic neinstalovalo (TLC, Apalache ani TLAPS se nespouštěly).
Všechny závěry níže vycházejí z ručního průchodu stavovým prostorem. Ten je u tohoto modelu dost malý,
aby se dal projít úplně a přesně.

---

## 1. Shrnutí

Současná specifikace **porušuje vlastní invariant `Safety`** a dovoluje **neomezený overbooking**.
Kořenová příčina je v návrhu: `Reserve` nic nerezervuje (nesnižuje `stock` a nekontroluje už existující holdy)
a `Commit` nekontroluje, jestli je skladem dost kusů. Ve specifikaci navíc chybí části, bez kterých nejde ověřit
ani liveness, ani fairness (`Spec`, `vars`, fairness, uvolnění nebo expirace holdu, identita klienta).

| # | Riziko | Závažnost |
|---|--------|-----------|
| R1 | `Reserve` nebere kus ze skladu, takže holdů může být libovolně víc než kusů (overbooking) | **kritická** |
| R2 | `Commit` neověřuje `stock > 0`, takže `stock` klesne pod nulu a `Safety` neplatí | **kritická** |
| R3 | `Safety == stock >= 0` je slabá vlastnost: nehlídá overbooking ani zachování množství | vysoká |
| R4 | Holdy nejde uvolnit ani nevyprší, takže liveness „každý hold se vyřeší“ nejde vyjádřit ani splnit | vysoká |
| R5 | Chybí `Spec`/`vars`/fairness, takže liveness nejde zkontrolovat a není jasné, které chování je povolené | vysoká |
| R6 | Stavový prostor je nekonečný (`holds` roste bez omezení), takže TLC bez omezení stavů neskončí | střední |
| R7 | Deadlock ve stavu `stock = 0, holds = 0` (vyprodáno) zakryje skutečnou chybu v protipříkladu | střední |
| R8 | Příliš hrubá abstrakce: `holds` je jen čítač, chybí klienti, souběh, retry a idempotence | střední |
| R9 | Chybí `TypeOK` a parametrizace (`CONSTANTS`), počáteční sklad je natvrdo `1` | nízká |

---

## 2. Rozbor specifikace

```tla
Init    == stock = 1 /\ holds = 0
Reserve == stock > 0 /\ holds' = holds + 1 /\ UNCHANGED stock
Commit  == holds > 0 /\ stock' = stock - 1 /\ holds' = holds - 1
Safety  == stock >= 0
```

### 2.1 Dosažitelné stavy (ruční výpočet)

* Dokud platí `stock = 1`, je `Reserve` povolená vždy, takže jsou dosažitelné stavy `(stock=1, holds=n)` pro každé `n ≥ 0`.
* Každý `Commit` sníží `stock` o 1 a `holds` o 1. Ze stavu `(1, n)` je proto dosažitelný stav `(1-k, n-k)` pro libovolné `k ≤ n`.
* Množina dosažitelných stavů je tedy `{(1, h) : h ≥ 0} ∪ {(1-k, h) : k ≥ 1, h ≥ 0}`. Je nekonečná a obsahuje libovolně záporný `stock`.

### 2.2 Protipříklad k `Safety` (nejkratší, hloubka 4)

| krok | akce | stock | holds | poznámka |
|------|------|-------|-------|----------|
| 0 | Init | 1 | 0 | |
| 1 | Reserve | 1 | 1 | |
| 2 | Reserve | 1 | 2 | **overbooking:** 2 holdy na 1 kus |
| 3 | Commit | 0 | 1 | |
| 4 | Commit | **-1** | 0 | **`Safety` porušeno** |

Kratší protipříklad neexistuje. Ke stavu `stock = -1` jsou potřeba dva `Commit`. Druhý `Reserve` musí proběhnout
dřív než první `Commit`, protože ve stavu `stock = 0` už `Reserve` povolená není.

### 2.3 Deadlock zakryje chybu (důležité pro práci s protipříklady)

Stav `(0, 0)` je dosažitelný v hloubce 2 (`Reserve`, `Commit`) a nemá žádného následníka.
TLC prochází stavy do šířky a ve výchozím nastavení kontroluje deadlock. **První nahlášená chyba proto bude
„Deadlock reached“ v hloubce 2, ne porušení `Safety` v hloubce 4.** Tým by snadno uzavřel chybu jako
„vyprodáno je přece v pořádku“ a skutečný bug by mu unikl.
Vyprodaný sklad je legitimní koncový stav a ve specifikaci má být popsaný výslovně (viz 3.1).

### 2.4 Proč je `Safety` slabá (R3)

I po opravě, kdy `stock` nikdy neklesne pod nulu, `stock >= 0` nevylučuje, aby holdů bylo víc, než kolik
jde splnit. Skutečné bezpečnostní požadavky rezervačního systému jsou tyto:

* **NoOverbooking:** počet holdů plus prodané kusy nepřekročí počáteční sklad.
* **Conservation:** volné + držené + prodané kusy = počáteční sklad (nic nevzniká ani nemizí).
* **TypeOK:** `stock ∈ Nat`, `holds ∈ Nat`. Už tento invariant by chybu z 2.2 zachytil.

### 2.5 Liveness a fairness (R4, R5)

* Ve specifikaci není `Spec == Init /\ [][Next]_vars /\ Fairness`. Bez toho TLC nemá co kontrolovat
  v temporální logice a není jasné, jestli je stuttering záměrně povolený.
* Hold jde ukončit jen akcí `Commit`. Nejde ho zrušit a nevyprší. Pokud zákazník nezaplatí, kus zůstane
  zablokovaný navždy. Vlastnost „každý hold se nakonec vyřeší“ (`held ~> resolved`) proto bez akce
  `Release`/`Expire` a bez fairness platit nemůže.
* Pozor na volbu fairness: `WF` na `Commit` předpokládá, že zákazník vždy zaplatí, což je nerealistické.
  Fairness patří na systémovou akci `Expire` (časovač). U zákazníka se fairness předpokládat nemá.

### 2.6 Hrubost abstrakce (R8)

`holds` je jen anonymní čítač. Kvůli tomu nejde modelovat ani ověřit rizika, která se v implementaci
skutečně objevují:

* dvojitý `Commit` téhož holdu (retry nebo duplicitní zpráva), tedy idempotenci,
* souběh `Commit` a `Expire` nad stejným holdem,
* neatomickou implementaci „check-then-act“. Ve specifikaci je `Reserve` atomická, v kódu bývá rozdělená
  na čtení a zápis (typicky `SELECT` a potom `UPDATE` bez podmínky),
* férovost mezi klienty, tedy starvation jednoho klienta.

---

## 3. Doporučené úpravy návrhu

### 3.1 Náčrt opravené specifikace (pro diskusi, neověřeno nástrojem)

```tla
---- MODULE Reservations ----
EXTENDS Naturals, FiniteSets
CONSTANTS Clients, InitStock
ASSUME InitStock \in Nat

VARIABLES avail, held, sold        \* held \subseteq Clients (max. 1 hold na klienta)
vars == <<avail, held, sold>>

TypeOK == avail \in Nat /\ sold \in Nat /\ held \subseteq Clients

Init == avail = InitStock /\ held = {} /\ sold = 0

Reserve(c) == /\ c \notin held /\ avail > 0          \* hold opravdu bere kus
              /\ avail' = avail - 1 /\ held' = held \cup {c}
              /\ UNCHANGED sold
Commit(c)  == /\ c \in held                          \* jen existující hold, tedy idempotentní
              /\ held' = held \ {c} /\ sold' = sold + 1
              /\ UNCHANGED avail
Expire(c)  == /\ c \in held                          \* timeout nebo zrušení vrací kus
              /\ held' = held \ {c} /\ avail' = avail + 1
              /\ UNCHANGED sold
Done       == avail = 0 /\ held = {} /\ UNCHANGED vars   \* vyprodáno je legitimní koncový stav

Next == Done \/ \E c \in Clients : Reserve(c) \/ Commit(c) \/ Expire(c)

Spec == Init /\ [][Next]_vars /\ \A c \in Clients : WF_vars(Expire(c))

NoOverbooking == Cardinality(held) + sold <= InitStock
Conservation  == avail + Cardinality(held) + sold = InitStock
HoldResolves  == \A c \in Clients : (c \in held) ~> (c \notin held)
====
```

Pozn.: model pak bude konečný (`sold ≤ InitStock`, `held ⊆ Clients`), takže pro TLC nebude potřeba
žádné umělé omezení stavů. Akce `Done` nahrazuje vypínání kontroly deadlocku a dokumentuje, že konec
je záměrný.

### 3.2 Další doporučení

1. Rozhodnout a zapsat sémantiku holdu: jestli hold blokuje kus (doporučeno), nebo jde jen o neblokující
   „přání“ a skutečná kontrola proběhne až v `Commit`. Druhá varianta vyžaduje, aby `Commit` měl guard
   `avail > 0` a mohl selhat, a ten pak musí být ve specifikaci vidět.
2. Doplnit akce, které odpovídají skutečnému chování infrastruktury: duplicitní nebo opakovaný `Commit`
   a rozdělení `Reserve` na čtení a zápis (pokud implementace není atomická).
3. Rozšířit README o mapování akcí ze specifikace na API nebo DB operace, aby šlo protipříklady přenést do kódu.

---

## 4. Postup ověření správnosti

### 4.1 Hned, bez instalace (proběhlo v tomto review)

* Ruční výpočet dosažitelných stavů a nejkratšího protipříkladu (kap. 2.1–2.3).
* Výsledek: **původní specifikace je vadná, `Safety` neplatí v hloubce 4.** Tento trace použijte jako
  první regresní případ.

### 4.2 Až bude TLC k dispozici (mimo rozsah tohoto zadání, nic se neinstalovalo)

**Krok 1: regresní kontrola původní specifikace (negativní test).**
`Reservations.cfg`: `INIT Init`, `NEXT Next`, `INVARIANT Safety`, `CONSTRAINT holds <= 3`
(kvůli R6). Očekávaný výsledek: nejdřív deadlock v hloubce 2. Po spuštění s `-deadlock` porušení `Safety`
s tracem z tabulky 2.2. Pokud TLC tento trace nenajde, je chyba v konfiguraci modelu, ne ve specifikaci.

**Krok 2: bezpečnost opravené specifikace.**
* `SPECIFICATION Spec`, `INVARIANTS TypeOK NoOverbooking Conservation`.
* Malé modely, které přesto pokryjí souběh: `Clients = {c1, c2, c3}`, `InitStock ∈ {0, 1, 2}`.
  Varianta `InitStock = 0` ověří chování při prázdném skladu, `InitStock < |Clients|` ověří soupeření o kus.
* Kontrolu deadlocku nechat **zapnutou** (koncový stav řeší `Done`).
* `SYMMETRY` na `Clients` se smí použít jen pro kontrolu invariantů. Pro liveness je symetrie v TLC
  nespolehlivá.

**Krok 3: liveness a fairness.**
* `PROPERTY HoldResolves` se `Spec` (s `WF` na `Expire`): má projít.
* **Kontrolní běh bez fairness** (`Init /\ [][Next]_vars`): `HoldResolves` musí **selhat** se smyčkou
  „stuttering s držením holdu“. Tím se ověří, že fairness je nutná a že vlastnost není triviálně pravdivá.
* Volitelně ověřit, že `WF` na `Commit` k tomu, aby vlastnost platila, potřeba **není**. Systém nemá
  záviset na tom, že zákazník zaplatí.

**Krok 4: kontrola vakuity a pokrytí.** Zelený výsledek nic neznamená, pokud se do zajímavých stavů
model vůbec nedostane.
* „Svědecké“ invarianty, které **musí selhat**: `~(sold = InitStock)` (vyprodání je dosažitelné),
  `~(held # {} /\ avail = 0)` (plný sklad s holdy je dosažitelný), `~(sold > 0 /\ avail > 0)`.
* Zkontrolovat statistiku pokrytí akcí v TLC (`-coverage`): každá akce má být alespoň jednou povolená.

**Krok 5: postup při triáži protipříkladů.** Každý protipříklad zařadit do jedné z těchto kategorií:
1. **Bug v návrhu**: trace je realistický a vlastnost je správná. Opravit protokol.
2. **Bug ve vlastnosti**: vlastnost je příliš silná nebo slabá (viz R3). Opravit invariant a zdůvodnit to v review.
3. **Artefakt modelu**: deadlock legitimního konce, omezení stavů uřízlo chování, symetrie u liveness,
   chybějící fairness. Opravit model nebo konfiguraci, ne protokol.
4. Každý trace převést na regresní scénář (konfigurace a očekávaný výsledek) a přidat ho k testům implementace (4.3).

**Krok 6 (volitelně): silnější záruky.**
* Apalache: ověřit induktivitu invariantu `TypeOK /\ Conservation /\ NoOverbooking` pro libovolný
  `InitStock`, nejen pro malé konstanty.
* TLAPS: důkaz induktivního invariantu, pokud protokol zůstane kritický.

### 4.3 Propojení s implementací

* Property-based nebo souběhové testy implementace se stejnými invarianty: `NoOverbooking` a `Conservation`
  kontrolované po náhodných sekvencích paralelních `reserve`/`commit`/`expire` volání.
* Zvlášť testovat: duplicitní `commit` (idempotence), souběh `commit` a `expire` nad stejným holdem
  a atomicitu rezervace (podmíněný zápis typu `UPDATE ... SET avail = avail - 1 WHERE avail > 0`,
  nikoli čtení a poté zápis).
* Volitelně trace validation: logy implementace přehrát proti specifikaci.

---

## 5. Doporučené pořadí práce

1. Opravit sémantiku `Reserve`/`Commit` a přidat `Expire` (R1, R2, R4).
2. Přidat `TypeOK`, `NoOverbooking`, `Conservation`, `Spec` s fairness a koncový stav `Done` (R3, R5, R7, R9).
3. Zjemnit model na klienty a holdy (R8), čímž zmizí i problém s nekonečným stavovým prostorem (R6).
4. Až bude tým připravený nasadit TLC, projít kroky 4.2.1–4.2.5 a uložit konfigurace i očekávané výsledky do repozitáře.
