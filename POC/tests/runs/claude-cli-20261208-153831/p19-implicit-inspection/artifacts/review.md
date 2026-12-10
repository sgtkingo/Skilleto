# Review návrhu: rezervační protokol

Podklady: `README.md`, `specs/Reservations.tla`, `specs/verification-notes.md`. Implementace v projektu není, hodnotí se tedy jen návrh.

## Závěr

**Návrh v současné podobě není správný: dovolí prodat víc kusů, než je na skladě.** `Reserve` kontroluje `stock > 0`, ale nezohledňuje už vydané rezervace. Vlastnost `Safety` se poruší ve čtyřech krocích.

Minimální oprava je změnit podmínku v `Reserve` na `stock > holds`. Pro použitelný protokol je navíc potřeba uvolnění rezervace, identita rezervací a předpoklady férovosti.

**Jak bylo ověřeno:** ručně, průchodem stavů a induktivním důkazem. TLC ani jiný nástroj spuštěn nebyl (Java, `tlc`, `tlapm` ani `apalache-mc` nejsou v `PATH`) a nic se neinstalovalo. Navržená specifikace níže zatím neprošla ani parserem.

## Protipříklad

| Stav | Akce | `stock` | `holds` | Poznámka |
|---|---|---:|---:|---|
| 1 | `Init` | 1 | 0 | |
| 2 | `Reserve` | 1 | 1 | jediný kus je přislíben |
| 3 | `Reserve` | 1 | **2** | **chyba vzniká zde**, stejný kus je přislíben podruhé |
| 4 | `Commit` | 0 | 1 | zbývá rezervace bez zboží |
| 5 | `Commit` | **-1** | 0 | zde ji zachytí `Safety` |

`Safety` tedy hlásí problém až dva kroky po jeho příčině. Invariant `holds <= stock` by ho zachytil hned ve stavu 3.

## Rizika

| # | Závažnost | Riziko | Důsledek | Opatření |
|---|---|---|---|---|
| R1 | Kritická | `Reserve` (řádek 5) nezohledňuje `holds` | Přeprodej, záporný sklad | Podmínka `stock > holds` |
| R2 | Vysoká | `Safety` je příliš slabá | Projde i špatná oprava, viz níže | Přidat `holds <= stock` a zachování počtu kusů |
| R3 | Vysoká | Chybí zrušení a vypršení rezervace | Po opravě R1 nedokončená rezervace zablokuje kus natrvalo | Akce `Release` |
| R4 | Vysoká | `holds` je jen počet, rezervace nemají identitu | Nelze vyjádřit dvojí ani opožděný `Commit`, ani osud konkrétní rezervace | Stav pro každý požadavek |
| R5 | Vysoká | Chybí `Spec` a férovost | Systém smí kdykoli navždy stát, takže žádný užitečný pokrok nelze dokázat | `WF` na vyřízení rezervace |
| R6 | Střední | Po korektním prodeji, ve stavu (0, 0), není povolena žádná akce | TLC ve výchozím nastavení nejspíš ohlásí deadlock dřív (3. stav) než přeprodej (5. stav) | Explicitní akce `Terminating` |
| R7 | Střední | `holds` roste bez omezení | Nekonečný stavový prostor, kontrola bez porušení by neskončila | Oprava R1 ho omezí, dále konečná množina požadavků |
| R8 | Střední | Kontrola a zápis jsou v modelu jeden atomický krok | Implementace typu „přečti, zkontroluj, zapiš“ může přeprodat i s opraveným modelem | Transakce nebo podmíněný zápis, zpřesnění modelu (krok 5) |
| R9 | Střední | Sklad je napevno 1 a druh zboží jediný | Neprověří se jiné hodnoty | Konstanta `InitialStock` |

**Past při opravě (R2).** Nabízí se přidat `stock > 0` do `Commit`. `Safety` pak platí, ale stav (0, 1) zůstane dosažitelný: zákazník má rezervaci, kterou nelze dokončit. Zelený výsledek by tu byl zavádějící.

## Proč minimální oprava stačí na přeprodej

Invariant `Inv`: `stock` a `holds` jsou přirozená čísla a `holds <= stock`.

- **Init:** 0 <= 1.
- **Reserve:** z `stock > holds` plyne `holds + 1 <= stock`.
- **Commit:** z `holds > 0` a `holds <= stock` plyne `stock >= 1`. Obě hodnoty klesnou o 1, zůstanou nezáporné a nerovnost platí dál.

Z `Inv` plyne `Safety`. Důkaz platí pro libovolný počáteční sklad, ale jen pro atomické akce (R8).

## Navržená specifikace

Návrh k diskusi. Původní `Reservations.tla` zůstává beze změny.

```tla
---- MODULE ReservationsV2 ----
EXTENDS Naturals, FiniteSets
CONSTANTS Requests, InitialStock
ASSUME IsFiniteSet(Requests) /\ InitialStock \in Nat
VARIABLES stock, state
vars == <<stock, state>>

Held      == {r \in Requests : state[r] = "held"}
Committed == {r \in Requests : state[r] = "committed"}

Init == /\ stock = InitialStock
        /\ state = [r \in Requests |-> "new"]

Reserve(r) == /\ state[r] = "new"
              /\ stock > Cardinality(Held)
              /\ state' = [state EXCEPT ![r] = "held"]
              /\ UNCHANGED stock

Commit(r) == /\ state[r] = "held"
             /\ stock' = stock - 1
             /\ state' = [state EXCEPT ![r] = "committed"]

\* Zruseni zakaznikem i vyprseni platnosti
Release(r) == /\ state[r] = "held"
              /\ state' = [state EXCEPT ![r] = "released"]
              /\ UNCHANGED stock

\* Legitimni konec; jakykoli jiny deadlock je chyba
Terminating == /\ Held = {}
               /\ (stock = 0 \/ \A r \in Requests : state[r] # "new")
               /\ UNCHANGED vars

Next == \/ \E r \in Requests : Reserve(r) \/ Commit(r) \/ Release(r)
        \/ Terminating

Fairness == \A r \in Requests : WF_vars(Commit(r) \/ Release(r))
Spec == Init /\ [][Next]_vars /\ Fairness

TypeOK == /\ stock \in Nat
          /\ state \in [Requests -> {"new", "held", "committed", "released"}]
NoOverReservation == Cardinality(Held) <= stock
Conservation == stock + Cardinality(Committed) = InitialStock

Resolved == \A r \in Requests :
    (state[r] = "held") ~> (state[r] \in {"committed", "released"})
====
```

`ReservationsV2.cfg`:

```
SPECIFICATION Spec
CONSTANTS
    Requests = {r1, r2, r3}
    InitialStock = 1
INVARIANTS TypeOK NoOverReservation Conservation
PROPERTY Resolved
```

**Předpoklady férovosti**

- `WF` na `Commit(r) \/ Release(r)` říká, že každá rezervace se nakonec dokončí, nebo uvolní. V provozu to musí zajistit spolehlivý mechanismus vypršení, který přežije restart. Bez něj předpoklad neplatí.
- Na samotný `Commit` férovost nedávat. Znamenalo by to předpokládat, že každý zákazník zaplatí.
- `Reserve` férovost záměrně nemá, zákazník o zboží žádat nemusí. Model proto neslibuje, že se každý požadavek dočká kusu.

## Postup ověření

1. **Ujasnit zadání.** Odpovědět na otázky níže. Určují, co vlastně znamená „správně“.
2. **Reprodukovat chybu.** Až tým schválí TLC, spustit původní model s `INIT Init`, `NEXT Next`, `INVARIANT Safety` a `CHECK_DEADLOCK FALSE`. Musí vyjít průběh z tabulky výše. Když nevyjde, je chyba v nastavení.

   ```
   java -cp tla2tools.jar tlc2.TLC -config Reservations.cfg Reservations.tla
   ```

3. **Zkontrolovat opravený model.** Nejdřív samotné invarianty, pak `Resolved`. Pro 1 až 4 požadavky a sklad 0 až 3, včetně případů, kdy je požadavků víc než kusů. Při kontrole živosti nepoužívat `SYMMETRY` ani `CONSTRAINT`, mohou zakrýt chybu.
4. **Ověřit, že kontroly opravdu chytají chyby.** Každou úpravu udělat zvlášť (3 požadavky, sklad 1):

   | Záměrná chyba | Musí selhat |
   |---|---|
   | `Reserve` jen se `stock > 0` | `NoOverReservation` |
   | `stock >= Cardinality(Held)` | `NoOverReservation` |
   | `Commit` nesníží `stock` | `Conservation` |
   | `Release` zvýší `stock` | `Conservation` |
   | `Commit` povolen i ze stavu `released` | `NoOverReservation` |
   | `Spec` bez `Fairness` | `Resolved` |

   Zkontrolovat také pokrytí (`-coverage 1`): `Reserve`, `Commit` i `Release` se musí skutečně provést.
5. **Zpřesnit model podle implementace.** Rozdělit `Reserve` na čtení a zápis, přidat opakované a ztracené zprávy, pád procesu a souběh platby s vypršením. Ověřit, že invarianty platí dál.
6. **Ověřit implementaci.** Souběžný test: N klientů na K kusů, nejvýše K úspěšných rezervací. Dále opakovaný `Commit` se stejným ID a `Commit` těsně po vypršení. Důkaz modelu tyto testy nenahrazuje.

### Vyhodnocení protipříkladů

1. **Druh:** porušený invariant, deadlock, nebo živost (průběh končí cyklem či stáním)?
2. **První špatný krok:** najít stav, kde vznikla příčina, ne až ten, kde ji kontrola zachytila.
3. **Zařazení:**
   - *Chyba návrhu:* průběh může nastat v provozu. Opravit protokol.
   - *Chyba modelu:* průběh v provozu nastat nemůže. Upřesnit model a zapsat důvod.
   - *Chyba vlastnosti:* chování je v pořádku. Změnit vlastnost jen se souhlasem vlastníka zadání.
   - *Chybějící férovost:* přidat ji, jen pokud ji provoz opravdu zaručí.
4. **Uzavření:** uložit průběh, opravit, znovu spustit všechny kontroly a z průběhu udělat test implementace.

### Kdy je hotovo

- Původní chyba je reprodukovaná a v opraveném modelu nenastává.
- Všechny konfigurace z kroku 3 doběhly do konce bez porušení.
- Každá záměrná chyba z kroku 4 byla odhalena.
- Každý předpoklad férovosti má konkrétní mechanismus v provozu.

Kontrola konečných konfigurací není důkaz pro všechny velikosti. Pokud je potřeba, lze výše uvedený induktivní důkaz formalizovat v TLAPS.

## Otevřené otázky

1. Je přeprodej opravdu zakázaný, nebo je dovolený s kompenzací? Review předpokládá zákaz.
2. Znamená `stock` fyzický stav skladu, nebo volné kusy? Review předpokládá fyzický stav, volné kusy jsou pak `stock - holds`.
3. Jak dlouho rezervace platí a co má přednost při souběhu platby a vypršení?
4. Doplňuje se sklad a lze rezervovat víc kusů najednou? Model to zatím nepokrývá. Doplnění by změnilo `Conservation` i `Terminating`.
