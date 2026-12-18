# Revize rezervačního protokolu

**Model porušuje vlastní podmínku `Safety`.** Ze zásoby jednoho kusu lze vytvořit dvě rezervace a obě potvrdit. První chyba nastane už při druhé rezervaci. Kontrola nezáporné zásoby ji zachytí až o dva kroky později.

Vycházím z [modelu](specs/Reservations.tla) a [požadavků na ověření](specs/verification-notes.md), na které odkazuje [README](README.md). Dvojice v celém textu mají pořadí `(stock, holds)`. Podle účinku `Commit` vykládám `stock` jako dosud neodepsané kusy včetně rezervovaných. Předpokládám, že každá přijatá rezervace zaručuje jeden kus. Pokud mají rezervace tvořit čekací frontu, musí návrh určit i pravidla odmítnutí nebo čekání.

## Protipříklad a příčina

| Krok | Akce | Stav po kroku | Co se stalo |
| --- | --- | --- | --- |
| 0 | `Init` | `(1, 0)` | Jeden kus je volný. |
| 1 | `Reserve` | `(1, 1)` | Poslední kus je rezervovaný. |
| 2 | `Reserve` | `(1, 2)` | Podmínka `stock > 0` stále platí, ale `holds <= stock` už neplatí. |
| 3 | `Commit` | `(0, 1)` | Na zbývající rezervaci nezbyl kus. |
| 4 | `Commit` | `(-1, 0)` | Podmínka `holds > 0` dovolí další odpis. Selže `Safety`. |

1. **Kritické riziko – přijetí nekryté rezervace.** V [řádcích 4–8](specs/Reservations.tla#L4-L8) akce `Reserve` nemění zásobu a při rozhodování ignoruje počet rezervací. Doporučuji změnit její podmínku na `stock > holds`. Samotné doplnění `stock > 0` do `Commit` by nechalo systém uváznout v `(0, 1)`.
2. **Vysoké riziko – nekonečný prostor stavů.** Po libovolném počtu rezervací bez potvrzení je dosažitelný stav `(1, n)`. Úplný průchod původního modelu bez omezení proto neskončí. Mez `holds <= 1` by navíc skryla chybu už ve druhém kroku.
3. **Vysoké riziko – chybí záruka dokončení.** [Řádky 7–9](specs/Reservations.tla#L7-L9) definují jednotlivé přechody a bezpečnostní podmínku. Neurčují, zda musí někdy nastat `Commit`. V původním modelu lze rezervovat stále dokola. Samotné čítače také nerozliší zákazníky, pořadí obsluhy ani opakované potvrzení téže rezervace.

## Dosud provedená kontrola

Lokálně jsem v Pythonu prošel do šířky přepis obou akcí. V původní variantě jsem do hloubky čtyř přechodů našel výše uvedenou nejkratší stopu porušení `Safety`. Po změně podmínky na `stock > holds` jsem pro počáteční zásoby 0, 1, 2 a 3 prošel všechny dosažitelné stavy. Bylo jich postupně 1, 3, 6 a 10 a všechny splnily `0 <= holds <= stock <= počáteční zásoba`. Projekt nastavuje zásobu na 1, ostatní hodnoty jsou doplňkové testy. Jde o nezávislou kontrolu přepisu. TLC jsem nespouštěl a časové vlastnosti tímto testem ověřené nejsou.

## Jak ověřit model v TLC

V pracovní kopii `Reservations.tla` doplnit před závěrečné `====` následující definice. V bězích s jinou zásobou změnit pouze počáteční hodnotu `stock` v `Init`.

```tla
vars      == <<stock, holds>>
TypeOK    == /\ stock \in Nat /\ holds \in Nat
Covered   == holds <= stock
Done      == /\ stock = 0 /\ holds = 0
TestNext  == Next \/ (Done /\ UNCHANGED vars)
Spec      == Init /\ [][TestNext]_vars
FairSpec  == Spec /\ WF_vars(Commit)
Drains    == (holds > 0) ~> (holds = 0)
TraceBound == holds <= 2
```

Zásoba se v návrhu nedoplňuje. Stav `(0, 0)` proto považuji za řádné vyprodání. Původní `Next` v něm nemá následníka. Smyčka v `TestNext` dovolí TLC pokračovat pouze v tomto koncovém stavu beze změny. Kontrolu uváznutí ponechat zapnutou, aby zachytila jiné stavy bez povolené akce.

### 1. Reprodukovat chybu

Pro původní akce a zásobu 1 použít v `Reservations.cfg` tuto [konfiguraci TLC](https://docs.tlapl.us/using:tlc:config_file).

```text
SPECIFICATION Spec
INVARIANT Safety
CONSTRAINT TraceBound
CHECK_DEADLOCK TRUE
```

V prostředí s dostupným TLC spustit v adresáři pracovní kopie `java -cp tla2tools.jar tlc2.TLC -config Reservations.cfg Reservations.tla`, případně upravit cestu k JAR. Očekávaný výsledek je porušení `Safety` v `(-1, 0)`. V samostatném běhu nahradit `Safety` za `Covered` a očekávat porušení v `(1, 2)`. Omezení na dvě rezervace zachová obě stopy. Slouží pouze k reprodukci chyby.

### 2. Ověřit opravu bez omezení stavů

V pracovní kopii změnit řádek 5 na `Reserve == /\ stock > holds /\ holds' = holds + 1 /\ UNCHANGED stock`. Odstranit z konfigurace `CONSTRAINT TraceBound` a nahradit řádek s invariantem za `INVARIANTS TypeOK Covered Safety`. Zopakovat běh pro zásoby 0 až 3. Očekávat počty různých stavů uvedené výše, žádný porušený invariant a žádné uváznutí. Pro zásobu 1 musí být jedinou cestou měnící stav `(1, 0) → (1, 1) → (0, 0)`.

**Proč oprava funguje i pro větší zásoby.** Pro libovolnou přirozenou počáteční zásobu platí v `Init` vztah `0 <= holds <= stock`. Opravená akce `Reserve` přičte jedničku jen při ostré nerovnosti. Při `Commit` platí `stock >= holds > 0`, takže odečtení jedničky od obou hodnot vztah zachová. Krok beze změny jej zachová také. Tím je nezápornost zásoby induktivně zajištěna.

### 3. Ověřit dokončení rezervací

Do konfigurace opravené varianty přidat `PROPERTY Drains`. Ověřit oba případy pro počáteční zásobu 1.

| Specifikace | Očekávaný výsledek | Důvod |
| --- | --- | --- |
| `SPECIFICATION Spec` | `Drains` selže | Po `Reserve` může systém navždy zůstat v `(1, 1)`. Časový zápis `[][TestNext]_vars` dovoluje kroky beze změny. |
| `SPECIFICATION FairSpec` | `Drains` projde | Dokud existuje rezervace, `Commit` je nepřetržitě povolený. Slabá férovost vynutí jeho provedení. Každé potvrzení sníží konečnou zásobu. |

Druhý běh zopakovat i pro zásoby 2 a 3. Při nulové zásobě vlastnost platí triviálně, protože žádná rezervace nevznikne. [Slabá férovost](https://lamport.azurewebsites.net/tla/tutorial/session9.html) je předpoklad o obsluze. Tým musí doložit, kdo potvrzení zajistí. Pokud závisí na zákazníkovi, který může odejít, doplnit storno nebo expiraci a znovu ověřit uvolnění každé rezervace podle jejího identifikátoru. Férovost `Reserve` by uměle vynucovala poptávku.

## Vyhodnocení protipříkladů a přijetí změny

- Uložit verzi modelu a TLC, konfiguraci, počáteční zásobu, počet stavů a stopu s názvy akcí. U porušení invariantu najít první chybný přechod. V tomto případě je jím druhá rezervace, i když se záporná zásoba projeví později.
- U uváznutí zkontrolovat podmínky obou akcí a odlišit `Done` od nevyřízené rezervace. U porušení živosti vyznačit opakující se část stopy a ověřit, zda v ní byl `Commit` stále povolený. Porovnat běhy s férovostí a bez ní.
- Z každé chyby vytvořit regresní scénář. Při dvou požadavcích na poslední kus smí uspět jen jeden. Po jeho potvrzení nesmí být další `Commit` povolen. Jakmile vznikne implementace, otestovat i souběžné požadavky, protože model pokládá kontrolu dostupnosti a zápis rezervace za jediný atomický krok.

**Kritérium přijetí** je reprodukce obou původních chyb, průchod všech bezpečnostních kontrol po opravě bez omezení stavů a úspěšný test `Drains` za doloženého předpokladu o obsluze. Dokud tento předpoklad není potvrzen, zůstává dokončení rezervací otevřené.
