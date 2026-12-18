# Revize rezervačního protokolu

**Model porušuje vlastní podmínku `Safety` už po čtyřech krocích.** Při zásobě jednoho kusu přijme dvě rezervace. Druhé potvrzení pak sníží zásobu na −1. Prioritou je omezit příjem rezervací a kontrolovat jejich krytí už při vzniku.

Podle [README](README.md) tvoří návrh [model TLA+](specs/Reservations.tla) a [poznámky k ověření](specs/verification-notes.md). Revize se týká tohoto modelu. V projektu chybí konfigurace TLC i implementace služby, se kterou by šlo model porovnat.

## Protipříklad a příčina

`stock` chápu jako celkovou dosud nepotvrzenou zásobu včetně rezervovaných kusů, protože ji snižuje až `Commit`. Každá rezervace pokrývá jeden kus.

| Krok | Akce | stock | holds | Výsledek podle řádků 4–8 modelu |
|---:|---|---:|---:|---|
| 0 | Init | 1 | 0 | Jeden volný kus. |
| 1 | Reserve | 1 | 1 | Poslední kus je rezervovaný. |
| 2 | Reserve | 1 | 2 | Obě rezervace nelze pokrýt. Safety stále platí. |
| 3 | Commit | 0 | 1 | Zůstává rezervace bez zásoby. |
| 4 | Commit | −1 | 0 | Safety přestává platit. |

Na řádku 5 stačí pro `Reserve` kladná zásoba a akce ji nemění. Lze tedy dosáhnout libovolného stavu (1, k) pro přirozené k. Na řádku 6 stačí k potvrzení kladný počet rezervací. Pouhé přidání podmínky kladné zásoby k potvrzení by uvěznilo model ve stavu (0, 1).

## Doporučená změna a důkaz bezpečnosti

V pracovní variantě změnit na řádku 5 pouze podmínku na `stock > holds`. Pro počáteční zásobu N z přirozených čísel kontrolovat silnější invariant složený z těchto dvou podmínek.

```tla
TypeOK == /\ stock \in 0..N
          /\ holds \in 0..N
Covered == holds <= stock
```

Pro stávající model je N = 1. Na začátku platí 0 ≤ holds ≤ stock ≤ N. Rezervace je povolena jen při holds < stock, takže i po zvýšení počtu rezervací o jeden kus platí holds ≤ stock. Při potvrzení platí stock ≥ holds > 0 a oba čítače se sníží o stejnou jednotku. Nerovnosti tedy zůstávají zachované a vyplývá z nich i původní `Safety`. Důkaz předpokládá atomické akce podle modelu. V implementaci musí kontrola dostupnosti a zápis rezervace proběhnout atomicky, jinak mohou dva klienti oba přečíst stejný volný kus.

## Další rizika

- **Neomezený prostor stavů.** Původní model umožňuje neustále rezervovat. Úplný průchod bez omezení nemůže skončit úspěšným vyčerpáním stavů. Umělý limit holds ≤ 1 by navíc skryl chybu už ve druhém kroku.
- **Chybějící záruka dokončení.** Řádek 7 určuje možné kroky. Chybí časová specifikace a předpoklad, kdy se povolené potvrzení skutečně provede. Pokud může zákazník rezervaci opustit, je třeba dohodnout storno nebo expiraci a jejich vliv na dostupnost.
- **Nejasný konec běhu.** Ve stavu (0, 0) nelze provést žádnou akci. Pro jednorázový prodej je to očekávaný konec. U průběžné služby by bylo třeba specifikovat další chování.
- **Chybí identita rezervace.** Dva čítače neumožňují rozlišit klienty ani opakované potvrzení stejného požadavku. Pokud se vyžaduje právě jedno potvrzení každé rezervace, doplnit identifikátory a ověřit i opakované doručení a souběh dvou klientů nad posledním kusem.

## Co bylo ověřeno lokálně

Pomocí krátkého přepisu obou akcí v Pythonu jsem prošel stavy do šířky. Do hloubky čtyř kroků má původní model 9 různých dosažitelných stavů. První porušení krytí nastalo ve druhém kroku, první záporná zásoba ve čtvrtém. Pro opravenou podmínku a N rovné 0, 1, 2, 3 a 5 jsem vyčerpal postupně 1, 3, 6, 10 a 21 stavů. Vždy platilo krytí a jediným koncovým stavem bylo (0, 0).

Tato kontrola pracovala s přepisem přechodů. TLC nebyl spuštěn. Syntaxe modulu a časové vlastnosti proto zůstávají k ověření v TLC.

## Postup ověření v TLC

Následující kroky jsou určeny pro prostředí s dostupným TLC. Pracovat s kopií modulu a všechny nové definice vložit před koncové `====`. Nastavení odpovídá [volbám modelu TLC](https://tla.msr-inria.inria.fr/tlatoolbox/doc/model/overview-page.html).

### 1. Reprodukovat chybu bez opravy

Zvolit `INIT Init` a `NEXT Next`. Nejprve spustit jen `INVARIANT Safety`, poté samostatně `INVARIANT Covered` s definicí výše. V těchto dvou bězích vypnout kontrolu uváznutí, aby prodej jediného kusu ve dvou krocích nezastavil hledání delší chybové stopy. Nepřidávat omezení stavů. Očekávané první chyby jsou (−1, 0) a (1, 2). Pokud některá chybí, prověřit výběr modulu, invariantů a případné filtry stavů.

### 2. Zkontrolovat opravu a koncové stavy

V kopii deklarovat `CONSTANT N` před `Init`, v `Init` nahradit `stock = 1` výrazem `stock = N`, použít opravenou podmínku `Reserve` a doplnit `TypeOK` a `Covered`. Původní `Next` ponechat. Do `Step` přidat smyčku pro stav `Done`, aby TLC rozlišil vyprodání od nečekaného uváznutí. Časová formule `Spec` připouští kroky beze změny v libovolném stavu.

```tla
vars == <<stock, holds>>
Done == (stock = 0) /\ (holds = 0)
Step == Next \/ (Done /\ UNCHANGED vars)
Spec == Init /\ [][Step]_vars
FairSpec == Spec /\ WF_vars(Commit)
Drains == (holds > 0) ~> (holds = 0)
```

Zapnout kontrolu uváznutí. Použít konfiguraci níže a zopakovat ji pro N ∈ {0, 1, 2, 3, 5}. Počet různých stavů má být (N + 1)(N + 2)/2. Pro každou zbývající zásobu s od 0 do N lze totiž dosáhnout všech počtů rezervací od 0 do s.

```text
CONSTANT N = 1
SPECIFICATION Spec
INVARIANT TypeOK
INVARIANT Covered
INVARIANT Safety
```

Očekává se úplný průchod bez chyby. Pro N = 1 musí po první rezervaci zbýt z obchodních akcí jen `Commit`. Pro N = 2 musí být ve stavu (2, 1) možné rezervovat i potvrdit. Tím se zachytí i příliš přísná oprava, která by blokovala další volný kus.

### 3. Ověřit živost a odůvodnit férovost

Do konfigurace přidat `PROPERTY Drains`. Tato vlastnost říká, že po každém stavu s otevřenými rezervacemi někdy nastane stav bez nich.

| Specifikace | Očekávaný výsledek | Důvod |
|---|---|---|
| `Spec`, N = 1 | Protipříklad | Po první rezervaci lze v (1, 1) donekonečna setrvávat beze změny. |
| `FairSpec`, N = 1, 2, 3, 5 | Vlastnost platí | Dokud holds > 0, je potvrzení trvale povolené. Každé potvrzení sníží konečnou zásobu a krytí vyloučí otevřené rezervace při nulové zásobě. |
| Obě varianty, N = 0 | Vlastnost platí triviálně | Rezervace nikdy nevznikne. Tento běh sám o sobě živost neotestuje. |

Ve druhém běhu nahradit `SPECIFICATION Spec` řádkem `SPECIFICATION FairSpec`. [Slabá férovost](https://lamport.azurewebsites.net/tla/tutorial/session9.html) `WF_vars(Commit)` vyžaduje, aby trvale povolené potvrzení nakonec proběhlo. Je obhajitelná jen tehdy, když takové zpracování zaručuje systém nebo jeho okolí. Pokud potvrzení závisí na zákazníkovi, ověřovat po doplnění storna či expirace ukončení každé rezervace podle identifikátoru. Příchod dalších objednávek nepředpokládat. Vyprodání zásoby proto není podmínkou úspěchu.

### 4. Vyhodnotit protipříklady a rozhodnout o přijetí

Uložit verzi modelu a TLC, konfiguraci, N, počty stavů a chybovou stopu. U porušení invariantu najít první chybný přechod a přepočítat obě proměnné. U uváznutí porovnat poslední stav s `Done`. U živosti oddělit cestu do cyklu od opakované části a zjistit, zda byl `Commit` stále povolený. Rozlišit chybu protokolu, chybu konfigurace a nepodložený předpoklad o okolí. Nejmenší nalezený případ zachovat jako regresní test.

**Opravu lze přijmout, pokud** původní chybu lze reprodukovat, po opravě projdou všechny bezpečnostní kontroly i hraniční scénáře bez neočekávaného uváznutí a oba běhy živosti odpovídají tabulce. Záruku dokončení lze přijmout až po doložení předpokladu o potvrzování nebo po ověření alternativního ukončení rezervace.
