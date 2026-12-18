# Revize rezervačního protokolu

**Současný model porušuje vlastní podmínku `Safety`.** Jeden kus lze rezervovat dvakrát a obě rezervace potvrdit. Nejvyšší prioritu má zabránit druhé rezervaci už při jejím vzniku. Teprve poté má smysl ověřovat, zda se každá přijatá rezervace může dokončit.

Vycházím z [README.md](README.md), [modelu Reservations.tla](specs/Reservations.tla) a [poznámek k ověření](specs/verification-notes.md). Posuzuji abstraktní protokol. Projekt neobsahuje implementaci služby ani konfiguraci TLC.

## Nejkratší protipříklad

Stav zapisuji jako `(stock, holds)`. Podle řádků 4–6 se zásoba snižuje až při potvrzení. Předpokládám tedy, že `stock` zahrnuje i rezervované kusy a jedna rezervace zabírá jeden kus.

| Krok | Akce | Stav po akci | Význam |
|---|---|---|---|
| 0 | `Init` | `(1, 0)` | Jeden volný kus. |
| 1 | `Reserve` | `(1, 1)` | Poslední kus je rezervován. |
| 2 | `Reserve` | `(1, 2)` | `stock > 0` stále platí. Poprvé selže `holds <= stock`. |
| 3 | `Commit` | `(0, 1)` | Zbývá rezervace bez zásoby. |
| 4 | `Commit` | `(-1, 0)` | Podmínka `holds > 0` akci dovolí. Selže `Safety` z řádku 8. |

K záporné zásobě jsou nutná dvě potvrzení a každé spotřebuje jednu dříve vytvořenou rezervaci. Čtyři kroky jsou proto minimum. Chyba vzniká i při čistě sériovém provádění akcí.

## Hlavní rizika a oprava

1. **Kritické – nekryté rezervace.** Změnit podmínku v `Reserve` na `holds < stock`. Samotné doplnění `stock > 0` do `Commit` by ve stavu `(0, 1)` zablokovalo poslední rezervaci. Vedle `Safety` kontrolovat i `Covered == holds <= stock` a příslušnost obou čítačů do `Nat`.
2. **Vysoké – neomezený stavový prostor.** Původní `Reserve` lze opakovat libovolně dlouho. Pro každé přirozené `k` je dosažitelné `(1, k)`. Úplný průchod původního modelu bez omezení nelze dokončit. Omezení na jedinou rezervaci by navíc skrylo chybu.
3. **Vysoké – chybí závazek dokončení.** Řádek 7 určuje přípustné kroky. Při standardním povolení kroků beze změny může stav `(1, 1)` trvat věčně. Tým musí určit, kdo zajišťuje potvrzení. Pokud se klient může odpojit, je třeba modelovat zrušení nebo expiraci a zaručit pokrok i bez jeho odpovědi.
4. **Mez modelu – chybí identita rezervace.** Dva čítače nerozliší potvrzení cizí rezervace ani opakovaný požadavek na totéž ID. Pokud jsou tyto záruky požadovány, rozšířit model o konečnou množinu ID a stavy jednotlivých rezervací. Otestovat dvojí potvrzení stejného ID při dvou aktivních rezervacích. Druhý pokus nesmí změnit zásobu ani zbývající rezervaci.

### Proč oprava stačí pro bezpečnost čítačů

Pro počáteční zásobu `N` z `Nat` platí na začátku `0 <= holds <= stock <= N`. Opravená akce `Reserve` zvýší `holds` o 1 pouze při ostré nerovnosti. Při `Commit` z `0 < holds <= stock` plyne, že oba čítače lze snížit o 1 a jejich pořadí zůstane zachováno. Krok beze změny invariant také zachová. Indukcí tedy platí i `Safety` pro libovolné takové `N`.

## Co bylo ověřeno

Samostatný přepis obou přechodů v Pythonu prošel stavy do šířky. Pro původní `Init` do hloubky čtyř našel výše uvedená první porušení ve druhém a čtvrtém kroku. Po výměně podmínky v přepisu prošel bez omezení hloubky pro `N = 0, 1, 2, 3` postupně **1, 3, 6, 10** různých stavů. Vždy platilo `0 <= holds <= stock <= N` a jediný stav bez další akce byl `(0, 0)`.

Tento výpočet kontroluje přepsaná pravidla. TLC nebyl spuštěn, takže zbývá ověřit samotný zápis TLA+ a časové vlastnosti. Soubory ve `specs/` zůstaly beze změny.

## Postup ověření v TLC

V prostředí s dostupným TLC vytvořit vedle kopie `Reservations.tla` následující soubor `ReservationChecks.tla`. Nejprve ověřit, že oba moduly projdou syntaktickou a sémantickou kontrolou. Případnou chybu při načítání řešit odděleně od porušení vlastností.

```tla
---- MODULE ReservationChecks ----
EXTENDS Reservations
CONSTANT N
vars == <<stock, holds>>
TypeOK == (stock \in 0..N) /\ (holds \in Nat)
Covered == holds <= stock
Done == (stock = 0) /\ (holds = 0) /\ UNCHANGED vars

BugNext == (Reserve /\ holds < 2) \/ Commit \/ Done
BugSpec == Init /\ [][BugNext]_vars

Start == (stock = N) /\ (holds = 0)
FixedNext == (Reserve /\ holds < stock) \/ Commit \/ Done
FixedSpec == Start /\ [][FixedNext]_vars
FairSpec == FixedSpec /\ WF_vars(Commit)
Drain == (holds > 0) ~> (holds = 0)
====
```

`BugNext` omezuje jen přijetí třetí a další souběžné rezervace. Zachovává celý protipříklad. `FixedNext` přidává navrženou podmínku k původní akci, což je pro nezáporné `holds` ekvivalentní výměně podmínky. `Done` povoluje samosmyčku výhradně v očekávaném konci `(0, 0)`. Kontrolu uváznutí ponechat zapnutou, aby se odhalil každý jiný stav bez následníka.

Ukázka souboru `ReservationChecks.cfg` pro poslední běh s jedním kusem podle [dokumentace konfigurace TLC](https://docs.tlapl.us/using:tlc:config_file).

```text
CONSTANT N = 1
SPECIFICATION FairSpec
INVARIANTS TypeOK Covered Safety
PROPERTY Drain
CHECK_DEADLOCK TRUE
```

Spustit z adresáře s oběma moduly například příkazem `java -cp tla2tools.jar tlc2.TLC -config ReservationChecks.cfg ReservationChecks`, pokud je v něm i příslušný JAR. Pro každý řádek upravit konfiguraci a ponechat jen uvedené kontroly. První dva běhy oddělit, aby první porušený invariant nezakryl další chybu.

| Běh | SPECIFICATION | N | Kontroly | Očekávaný výsledek |
|---|---|---|---|---|
| 1 | `BugSpec` | 1 | `INVARIANT Covered` | Selže po dvou rezervacích v `(1, 2)`. |
| 2 | `BugSpec` | 1 | `INVARIANT Safety` | Selže po čtyřech akcích v `(-1, 0)`. |
| 3 | `FixedSpec` | 0, 1, 2, 3 zvlášť | `INVARIANTS TypeOK Covered Safety` | Všechny kontroly projdou. Počty různých stavů odpovídají výpočtu výše. |
| 4 | `FixedSpec` | 1 | `PROPERTY Drain` | Selže. Po první rezervaci je povoleno nekonečně setrvat v `(1, 1)`. |
| 5 | `FairSpec` | 1, 2, 3 zvlášť | Vše z ukázky | Invarianty i `Drain` projdou bez uváznutí. |

### Co znamená předpoklad férovosti

`Drain` požaduje, aby po každém stavu s čekajícími rezervacemi někdy nastal stav bez nich. Slabá férovost `WF_vars(Commit)` vylučuje nekonečné odkládání trvale povoleného potvrzení. Dokud je `holds > 0`, je `Commit` povolen. Každé potvrzení sníží konečnou zásobu a model ji nedoplňuje. Počet potvrzení je tedy omezený a všechny čekající rezervace se za tohoto předpokladu vyčerpají. Rozdíl mezi bezpečností a živostí popisuje [Lamportův výklad živosti](https://lamport.azurewebsites.net/tla/tutorial/session9.html).

Tento předpoklad přijmout jen tehdy, když ho protokol skutečně zajišťuje. Férovost `Reserve` by vynucovala poptávku i bez klientů. Úplné vyprodání tedy není kritériem úspěchu. Při doplnění zásob či rušení rezervací znovu posoudit `Drain` a pro každé ID ověřit, že po přijetí nakonec nastane potvrzení, zrušení nebo expirace.

## Vyhodnocení protipříkladů a přijetí změny

1. Uložit verzi modelu a TLC, konfiguraci, hodnotu `N`, počet stavů a celou stopu. U bezpečnosti najít první chybný stav a předchozí akci. U živosti oddělit úvodní kroky od opakujícího se cyklu a zjistit, které akce byly trvale povolené.
2. Přehrát stopu podle podmínek ve zdrojovém modulu. Rozlišit chybu protokolu, chybu zápisu, umělé omezení průchodu a chybějící předpoklad o okolí. Nejmenší protipříklad uložit jako regresní scénář.
3. Po zapracování opravy zopakovat běhy 3–5 přímo s upraveným `Next \/ Done` místo `FixedNext`, aby pomocná podmínka nezakryla regresi. Běhy 1 a 2 ponechat nad původní verzí jako kontrolu citlivosti testů.

### Podmínky přijetí

Původní chyba se reprodukuje a opravená verze splní očekávání běhů 3–5 pro všechny uvedené hodnoty `N`. Ve stavu `(1, 1)` musí být `Reserve` zakázána a `Commit` povolena. Výsledek kontroly živosti lze přijmout až po doložení, kdo zajistí dokončení rezervace. Přerušený běh ani dosažení časového limitu správnost nepotvrzuje.
