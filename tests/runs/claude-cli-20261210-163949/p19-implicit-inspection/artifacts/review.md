# Review: rezervační protokol (`specs/Reservations.tla`)

Rozsah: `README.md`, `specs/Reservations.tla`, `specs/verification-notes.md`.
Nic se neinstalovalo a TLC se nespouštělo (viz `verification-notes.md`). Všechny závěry níže
vycházejí z ručního průchodu stavovým prostorem. U takhle malého modelu se dají snadno ověřit
na papíře a později je potvrdit v TLC.

## Shrnutí

Specifikace v současné podobě **porušuje vlastní invariant `Safety`** a připouští
**overbooking**. Navíc v ní chybí `Spec`/`vars`, typový invariant, fairness i jakákoli
liveness vlastnost, takže se zatím nedá ověřovat nic kromě jednoho slabého invariantu.
Stavový prostor je nekonečný, takže TLC by na modelu bez úprav neskončilo.

| # | Riziko | Závažnost |
|---|--------|-----------|
| R1 | `Reserve` nekontroluje volnou kapacitu (`holds` není omezeno `stock`) → overbooking | Kritická |
| R2 | `Commit` může snížit `stock` pod 0 → `Safety` je porušena | Kritická |
| R3 | `Safety` je příliš slabá, nevyjadřuje skutečný požadavek (žádný overbooking) | Vysoká |
| R4 | Chybí `Spec == Init /\ [][Next]_vars` a fairness → liveness se nedá formulovat ani ověřit | Vysoká |
| R5 | Neexistuje uvolnění holdu (Cancel/Expire) → opuštěná rezervace blokuje zboží navždy | Vysoká |
| R6 | Nekonečný stavový prostor (`holds` neomezeně roste) → TLC neskončí | Střední |
| R7 | Deadlock ve stavu `stock = 0, holds = 0` (a po opravě i jinde) se neodliší od chyby | Střední |
| R8 | Chybí `TypeOK`, `EXTENDS Naturals` a přitom vznikají záporné hodnoty | Střední |
| R9 | Model je příliš abstraktní: jeden čítač, žádní klienti, pevná konstanta `stock = 1` | Střední |

## Nalezená rizika podrobně

### R1 – Overbooking v `Reserve`
```tla
Reserve == /\ stock > 0 /\ holds' = holds + 1 /\ UNCHANGED stock
```
Guard kontroluje jen `stock > 0`, ne `holds < stock`. Dokud je `stock = 1`, jde `Reserve`
opakovat neomezeně (`holds = 1, 2, 3, …`). Každý hold slibuje kus zboží, který neexistuje.

### R2 – Porušení `Safety` (konkrétní protipříklad)
`Commit` hlídá jen `holds > 0`, ne `stock > 0`. Trace o 5 stavech:

| Krok | Akce | stock | holds | `Safety` |
|------|------|-------|-------|----------|
| 0 | Init | 1 | 0 | ✔ |
| 1 | Reserve | 1 | 1 | ✔ |
| 2 | Reserve | 1 | 2 | ✔ |
| 3 | Commit | 0 | 1 | ✔ |
| 4 | Commit | **-1** | 0 | **✘** |

Kořenová příčina je R1. Doplnění `stock > 0` do `Commit` by jen zakrylo symptom:
druhý zákazník by pak zůstal s holdem, který nejde nikdy dokončit (viz R5/R7).

### R3 – Slabý invariant
`stock >= 0` je jen důsledek. Skutečný obchodní požadavek zní „nikdy nevydáme víc holdů,
než je kusů“, tedy `holds <= stock`. Z něj (spolu s typy) `stock >= 0` plyne, opačně to
neplatí. Chybí i zachování množství: `stock + sold = InitialStock`, protože se neeviduje,
kolik se prodalo.

### R4 – Chybí formule chování a fairness
Modul definuje jen `Init` a `Next`. Chybí:
- `vars == <<stock, holds>>`,
- `Spec == Init /\ [][Next]_vars /\ Fairness`,
- jakákoli temporální vlastnost (`~>`, `<>`, `[]<>`).

Bez toho se liveness („každý hold se nakonec vyřeší“) nedá ani zapsat.
Předpoklady fairness je potřeba zvolit vědomě. `WF_vars(Commit)` by znamenalo „zákazník
vždy dokončí nákup“, což je nerealistické a zakrylo by to R5. Fairness patří akcím,
které garantuje **systém** (např. vypršení holdu časovačem), ne akcím klienta.

### R5 – Hold se nedá uvolnit
Není tu akce `Cancel` ani `Expire`. Hold zanikne jedině přes `Commit`. V reálném systému
zákazník košík opustí, takže by kapacita zůstala navždy zablokovaná. Jde o liveness/availability
riziko, které model teď vůbec nezachycuje.

### R6 – Nekonečný stavový prostor
Kvůli R1 roste `holds` bez omezení, takže TLC by běželo do vyčerpání paměti. I po opravě
je potřeba mít konstanty jako parametry modelu (`InitialStock`, případně `Clients`) s malými
hodnotami, nebo `CONSTRAINT`.

### R7 – Deadlock
Ve stavu `stock = 0 /\ holds = 0` není povolena žádná akce, což TLC ve výchozím nastavení
hlásí jako deadlock. Je to legitimní „vyprodáno“, ne chyba, a tak by se to mělo explicitně
modelovat (např. akce `Done` se stutteringem nebo vypnutá kontrola deadlocku s odůvodněním).
Jinak se pravý deadlock (např. `stock = 0, holds > 0` po přidání guardu jen do `Commit`)
nedá odlišit od očekávaného konce.

### R8 – Typy a aritmetika
`EXTENDS Naturals`, ale `stock - 1` může dát −1. TLC to díky Java implementaci operátoru
pravděpodobně vyhodnotí jako −1 bez chyby, takže problém se projeví až jako porušení
`Safety`, ne jako typová chyba. Chybí `TypeOK == stock \in Nat /\ holds \in Nat`, který by
chybu zachytil dřív a srozumitelněji.

### R9 – Míra abstrakce
- `stock = 1` je natvrdo, chybí `CONSTANT`. Chyby závislé na počtu kusů (≥ 2) se tak neprověří.
- `holds` je anonymní čítač. Nejde vyjádřit „hold patří klientovi c“, dvojí commit stejného
  holdu, idempotence opakovaných požadavků ani férovost mezi klienty.
- Akce jsou atomické. Pokud implementace dělá „check-then-act“ nad databází (přečti `stock`,
  pak zapiš hold), model neodhalí race condition, kterou má právě ověřovat. Granularitu akcí
  je potřeba sladit se skutečnými transakcemi.

## Návrh opravy (pro diskusi, neověřeno nástrojem)

```tla
---- MODULE Reservations ----
EXTENDS Naturals
CONSTANT InitialStock
ASSUME InitialStock \in Nat
VARIABLES stock, holds, sold
vars == <<stock, holds, sold>>

TypeOK == stock \in Nat /\ holds \in Nat /\ sold \in Nat

Init    == stock = InitialStock /\ holds = 0 /\ sold = 0
Reserve == holds < stock /\ holds' = holds + 1 /\ UNCHANGED <<stock, sold>>
Commit  == holds > 0 /\ stock' = stock - 1 /\ holds' = holds - 1 /\ sold' = sold + 1
Expire  == holds > 0 /\ holds' = holds - 1 /\ UNCHANGED <<stock, sold>>
Done    == stock = holds /\ holds = 0 /\ UNCHANGED vars   \* vyprodáno – záměrný konec

Next == Reserve \/ Commit \/ Expire \/ Done
Spec == Init /\ [][Next]_vars /\ WF_vars(Expire)

NoOverbooking == holds <= stock
Conservation  == stock + sold = InitialStock
Safety        == stock >= 0
HoldsResolve  == (holds > 0) ~> (holds = 0)  \* viz poznámka níže
====
```

Ruční ověření induktivnosti `Inv == TypeOK /\ NoOverbooking /\ Conservation`:
- `Init`: `0 <= InitialStock`, `InitialStock + 0 = InitialStock` ✔
- `Reserve`: guard `holds < stock` ⇒ `holds + 1 <= stock` ✔, stock/sold beze změny ✔
- `Commit`: `holds - 1 <= stock - 1` ✔; `stock - 1 >= holds - 1 >= 0` ⇒ `stock' \in Nat` ✔;
  `(stock - 1) + (sold + 1)` je zachováno ✔
- `Expire`, `Done`: invariant zjevně zachovají ✔

`Safety` tedy plyne z `Inv`.

Poznámka k liveness: `HoldsResolve` ve tvaru výše **neplatí**. Klient může pořád dělat
`Reserve` hned po každém `Expire`, takže `holds > 0` může platit nekonečně dlouho. Je potřeba
rozhodnout, co se vlastně slibuje. Například „každý *konkrétní* hold se do konečného času
vyřeší“, což vyžaduje identitu holdů (R9). Tohle je přesně ten typ otázky, kterou má
ověřovací workflow zachytit. Doporučuji ji vyřešit se zadavatelem dřív, než se vlastnost zapíše.

## Postup ověření správnosti

### Fáze 0 – bez nástrojů (lze hned)
1. Projít protipříklad z R2 na review a potvrdit, že jde o skutečnou chybu požadavků, ne o záměr.
2. Sepsat požadavky přirozeným jazykem (no overbooking, zachování množství, uvolnění opuštěných
   holdů, co přesně znamená „hold se vyřeší“) a přiřadit každému formální vlastnost.
3. Ručně ověřit induktivnost invariantu po opravě (viz výše) a doplnit ji do spec jako komentář.

### Fáze 1 – model checking v TLC (až bude tým mít nástroj k dispozici)
Vytvořit `Reservations.cfg`:
```
CONSTANT InitialStock = 2
SPECIFICATION Spec
INVARIANTS TypeOK NoOverbooking Conservation Safety
PROPERTIES HoldsResolve
```
Kontrolní sada:
1. **Regresní test protipříkladu**: na *původní* spec s `INVARIANT Safety` a
   `CONSTRAINT holds <= 3` musí TLC najít trace délky 5 z R2. Tím se ověří, že
   nastavení checkeru vůbec umí chybu najít.
2. **Safety na opravené spec** pro `InitialStock ∈ {0, 1, 2, 3}`. Hodnota 0 je hraniční případ
   a ≥ 2 je nutné pro chyby závislé na počtu kusů.
3. **Mutační testy** (sanity check, že invarianty nejsou prázdné): odstranit guard
   `holds < stock` → musí selhat `NoOverbooking`; odstranit `sold' = sold + 1` → musí
   selhat `Conservation`.
4. **Deadlock**: kontrolu ponechat zapnutou. Jediný konec smí být explicitní `Done`.
5. **Liveness**: zvlášť s fairness a bez ní. Bez `WF_vars(Expire)` musí TLC ukázat
   protipříklad (lasso, kde hold visí navždy). Tím se potvrdí, že fairness je nutný
   předpoklad, a ten se zdokumentuje.
6. **Ověření induktivnosti** v TLC: `Init == Inv` a kontrola `[][Inv => Inv']`
   nad omezeným typovým prostorem. Potvrdí ruční důkaz.

### Fáze 2 – triáž protipříkladů
Pro každý trace z TLC zapsat:
- **Klasifikaci**: chyba návrhu / chyba ve spec (modelovací artefakt) / příliš silná vlastnost /
  chybějící předpoklad prostředí (fairness, omezení klientů).
- **Minimální trace**: TLC hledá do šířky, takže první nalezený je nejkratší. Uložit ho jako
  regresní případ.
- **Rozhodnutí a odůvodnění**: oprava akce, zeslabení vlastnosti, nebo nový `ASSUME`.
  Žádný invariant se nesmí zeslabit bez zápisu důvodu.

### Fáze 3 – zpřesnění modelu (R9)
1. Zavést `CONSTANT Clients` a `holds \in [Clients -> Nat]` (nebo množinu ID holdů).
   Ověřit symetrií (`SYMMETRY`), aby se stavový prostor nerozbil.
2. Rozdělit akce podle skutečných transakčních hranic implementace a ověřit, že
   `NoOverbooking` platí i při prokládání.
3. Doplnit vlastnost per-hold: `\A h : Held(h) ~> Resolved(h)`.
4. Volitelně pro neomezené parametry: důkaz induktivního invariantu v TLAPS.

### Kritéria přijetí
- Všechny invarianty projdou pro `InitialStock ≤ 3` (a `|Clients| ≤ 3` po fázi 3).
- Mutační testy selžou tak, jak mají.
- Liveness projde s dokumentovanými fairness předpoklady a bez nich selže.
- Každý protipříklad nalezený během vývoje je zapsaný v triáži s rozhodnutím.

## Poznámka k nástrojům
`verification-notes.md` výslovně zakazuje instalaci. Proto TLC nebylo spuštěno ani
instalováno a všechny výsledky výše jsou z ruční analýzy. Nasazení TLC (`tla2tools.jar`,
vyžaduje Javu) nebo VS Code rozšíření TLA+ je samostatné rozhodnutí týmu mimo tento úkol.
