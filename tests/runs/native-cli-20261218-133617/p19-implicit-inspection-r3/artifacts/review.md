# Revize rezervačního protokolu

**Model porušuje vlastní podmínku `Safety`.** Při zásobě jednoho kusu povolí dvě rezervace a obě potvrdí. Chyba vzniká už při druhé rezervaci. Kontrola nezáporné zásoby ji odhalí až o dva kroky později.

Podle [README](README.md) je předmětem revize [model Reservations](specs/Reservations.tla) a [poznámky k ověření](specs/verification-notes.md). Projekt neobsahuje implementaci služby ani konfiguraci TLC. Níže rozlišuji zjištění o současném modelu od návrhů na jeho změnu.

## Protipříklad a příčina

| Krok | Akce | `stock` | `holds` | Co stav znamená |
|---|---|---:|---:|---|
| 0 | `Init` | 1 | 0 | Jeden kus je volný. |
| 1 | `Reserve` | 1 | 1 | Jediný kus je rezervovaný. |
| 2 | `Reserve` | 1 | 2 | Na jeden kus připadají dva nároky. `Safety` stále platí. |
| 3 | `Commit` | 0 | 1 | Zbývá nárok bez krytí. |
| 4 | `Commit` | −1 | 0 | Poprvé selže `Safety == stock >= 0`. |

Na ř. 5 testuje `Reserve` pouze `stock > 0` a zásobu nemění. Na ř. 6 stačí k potvrzení `holds > 0`. Každé potvrzení sníží obě hodnoty o jedničku. Aby zásoba klesla z 1 pod nulu, musí proběhnout dvě potvrzení. Každé spotřebuje jednu dříve vytvořenou rezervaci. Čtyři přechody jsou tedy minimum. Samotné `EXTENDS Naturals` zápornému výsledku nezabrání, jak ukazuje [implementace odčítání v TLC](https://github.com/tlaplus/tlaplus/blob/master/tlatools/org.lamport.tlatools/src/tlc2/module/Naturals.java#L61-L71).

## Hlavní rizika a návrh opravy

1. **Kritické – nekryté rezervace.** Předpokládám, že `stock` počítá všechny dosud nepotvrzené kusy včetně rezervovaných a každá rezervace garantuje jeden kus. Odpovídá tomu odečet až v `Commit`. V takovém případě změnit podmínku `Reserve` na `stock > holds`. Pouhé přidání `stock > 0` do `Commit` by ve stavu `(0, 1)` zablokovalo poslední nárok. Pokud mají být žádosti nad kapacitu přípustné, je potřeba oddělit čekající žádosti od garantovaných rezervací.
2. **Vysoké – chybí záruka dokončení.** Ř. 7 určuje přípustné kroky. Modul neříká, zda nebo kdy musí k potvrzení dojít. Při povolení kroků beze změny může systém zůstat v `(1, 1)` navždy. Je třeba rozhodnout, kdo zajišťuje postup a jak se naloží s opuštěnou rezervací.
3. **Vysoké pro ověření – nekonečný počet stavů.** Opakováním `Reserve` lze dosáhnout `(1, n)` pro libovolné přirozené `n`. Původní model proto nelze celý projít konečným výčtem. Omezení typu `holds <= stock` jako filtr stavů by navíc skrylo právě hledanou chybu.
4. **Mez přesnosti modelu.** Dvě počítadla nerozliší klienty ani konkrétní rezervace. Pokud je požadavkem potvrzení správným vlastníkem, odolnost proti opakování požadavku nebo dokončení každé jednotlivé žádosti, je nutné doplnit identifikátory a životní cyklus rezervace.

## Postup ověření

### 1. Reprodukovat chybu

V pracovní kopii modulu před závěrečné `====` doplnit následující definice. Původní akce ponechat. Větev `Reserve → Commit` dosáhne už po dvou krocích stavu `(0, 0)`, ve kterém není povolena žádná další akce. TLC by zde mohlo ohlásit zablokování před nalezením záporné zásoby. Pro tento test považuji vyprodání za řádný konec. Po vzoru [příkladu s ukončením v TLA+](https://lamport.azurewebsites.net/tla/tutorial/session5.html) přidávám výhradně v tomto stavu smyčku beze změny. Tím nevzniknou nové dosažitelné dvojice.

```tla
vars == <<stock, holds>>
Done == (stock = 0) /\ (holds = 0)
CheckNext == Next \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][CheckNext]_vars
TypeOK == (stock \in 0..1) /\ (holds \in Nat)
Capacity == holds <= stock
Drain == (holds > 0) ~> (holds = 0)
FairSpec == Spec /\ WF_vars(Commit)
```

V prostředí s dostupným TLC uložit vedle pracovní kopie [konfiguraci](https://www.docs.tlapl.us/using%3Atlc%3Aconfig_file) `Reservations.cfg` a spustit kontrolu do šířky. Ve druhém běhu použít místo `Safety` invariant `Capacity`, aby dřívější porušení nezakrylo pozdější.

```text
SPECIFICATION Spec
INVARIANT Safety
```

Příklad spuštění z adresáře s pracovní kopií, pokud je již dostupná Java a cesta k existujícímu souboru JAR je v proměnné prostředí `TLA2TOOLS`.

```powershell
java -cp "$env:TLA2TOOLS" tlc2.TLC -workers 1 -config Reservations.cfg Reservations.tla
```

První běh má ukázat zápornou zásobu po čtyřech akcích, druhý přečerpání kapacity po dvou. Pokud po prozkoumání všech cest délky čtyři chyba chybí, běh zastavit a zkontrolovat konfiguraci i přepis modelu. Nedokončený průchod bez nálezu není důkaz.

### 2. Zkontrolovat opravu a koncový stav

Změnit pouze podmínku `Reserve` na `stock > holds`. V konfiguraci ponechat `SPECIFICATION Spec` a druhý řádek změnit na `INVARIANTS TypeOK Capacity Safety`. Při počáteční hodnotě 1 jsou očekávané právě tři dosažitelné dvojice v pořadí `(1, 0) → (1, 1) → (0, 0)`. V prostředním stavu smí ze dvou původních akcí proběhnout pouze `Commit`.

Kontrolu zablokování ponechat zapnutou. Zablokování mimo schválený konec je chyba. Pokud má služba pokračovat i po vyprodání, je nutné upřesnit další akci a znovu posoudit předpoklad konečné zásoby.

Pro libovolnou přirozenou počáteční zásobu `N` lze bezpečnost zdůvodnit indukcí. Na začátku platí `0 ≤ holds ≤ stock ≤ N`. Rezervace zvyšuje `holds` o jedničku, jen když je mezi hodnotami mezera alespoň jedna. Potvrzení vyžaduje kladné `holds`, sníží obě hodnoty o jedničku a zachová jejich rozdíl. Krok beze změny invariant zachová také.

Pro regresi nahradit v pracovní kopii jedničku v `Init` i mez v `TypeOK` stejnou hodnotou `N`. Počítat různé stavy, nikoli počet vygenerovaných přechodů.

| Zásoba `N` | Očekávaný počet stavů | Hraniční případ |
|---:|---:|---|
| 0 | 1 | Hned na začátku platí `Done`. |
| 1 | 3 | Druhá rezervace bez potvrzení je zakázána. |
| 2 | 6 | Dvě rezervace jsou povoleny, třetí je zakázána. Z `(2, 1)` lze rezervovat i potvrdit. |

### 3. Oddělit postup systému od bezpečnosti

Na opraveném modelu se zásobou 1 přidat do konfigurace `PROPERTY Drain` a ponechat `SPECIFICATION Spec`. Očekávaný protipříklad je jedna rezervace následovaná nekonečným setrváním v `(1, 1)`. Potom použít `SPECIFICATION FairSpec`. [Slabá férovost](https://lamport.azurewebsites.net/tla/tutorial/session9.html) vyžaduje, aby trvale povolený `Commit` nakonec proběhl. Dokud existuje rezervace, potvrzení je povolené a každé potvrzení sníží konečnou zásobu. Bez doplňování zásob proto musí počet rezervací nakonec klesnout na nulu.

Tento předpoklad lze přijmout jen tehdy, pokud systém potvrzení skutečně zajistí. Závisí-li na návratu klienta, modelovat zrušení nebo vypršení rezervace a ověřit uvolnění každého nároku. Férovost `Reserve` by vnucovala příchod zákazníků. `Drain` sama také nezaručuje, že nějaká rezervace vznikne.

### 4. Vyhodnotit výsledky

U každého selhání uložit verzi modelu, konfiguraci, počáteční zásobu, předpoklady férovosti a stopu. U invariantu označit první chybný stav a ověřit stráž i aktualizace předchozí akce. U živosti oddělit cestu do cyklu od opakované části a určit, která akce zůstala povolena. Rozlišit chybu protokolu, chybějící předpoklad prostředí a očekávané ukončení. Každý protipříklad ponechat jako regresní scénář.

**Podmínky přijetí** jsou reprodukce obou původních selhání, úplný průchod opravených konečných variant bez porušení invariantů a bez nečekaného zablokování a úspěšná kontrola `Drain` za výslovně odůvodněných předpokladů. Bez dohody o dokončování rezervací zůstává živost otevřená.

## Co bylo ověřeno při revizi

Pomocí krátkého přepisu akcí do Pythonu jsem prošel stavy do šířky. Do čtyř přechodů původního modelu jsem našel devět různých dvojic včetně počáteční a obě výše uvedená nejkratší porušení. Po změně podmínky odpovídaly počty stavů pro všechny tři zásoby tabulce. Ve všech stavech platilo `0 ≤ holds ≤ stock ≤ N` a pouze v `(0, 0)` nebyla povolena žádná původní akce.

TLC jsem nespouštěl. Přepis nekontroluje syntaxi TLA+ ani časové vlastnosti. Výsledky kontroly živosti uvedené výše jsou očekávání pro budoucí běh TLC. Zdrojový model zůstal beze změny.
