# Jak rozebrat protipříklad živosti v TLA+

Začni otázkou, **který požadavek zůstává nesplněný a co se na opakující se části stopy děje s akcí, která ho může splnit**. Výstupem je svědek porušení, posouzení předpokladů férovosti (fairness) a kontrolní experiment. Postup lze použít ručně nad úplným záznamem běhu.

## Co je v projektu dostupné

README zmiňuje také zpřesnění specifikace (refinement). Při vstupní kontrole projekt obsahoval pouze README a projektové Skilleto. Chybí moduly TLA+, konfigurace, stopy i nástroj pro ověření. V dostupných dovednostech a nástrojích relace Codex jsem nenašel odpovídající specializaci. Java, TLC ani Apalache nejsou na `PATH`.

**Skilleto — `NO_INSTALL`.** Režim `quick` odpovídá malému projektu s jednou konkrétní mezerou. Vyhledávání na skills.sh neproběhlo (`DISCOVERY_UNAVAILABLE`, 0 dotazů, 0 stránek). Zadání zakazuje síť, `npx` i jiné instalátory. Nemáme ověřeného kandidáta, jehož vhodnost, riziko či audity by šlo posoudit. Nic se neinstalovalo ani neaktivovalo, manifest a historie zůstaly beze změny. Dostupnost externích řešení zůstává otevřená.

**Možnosti doplnění**

1. Nyní používej tento postup a záznam na konci souboru. Pro nácvik stačí příklad níže. Pro skutečný případ potřebuješ alespoň specifikaci, přesné nastavení a stopu se smyčkou.
2. Pro opakované použití lze z ověřených rozborů připravit místní dovednost s anonymizovanými testy. Musí rozlišit trvale a přerušovaně povolenou akci, zkontrolovat mapování stavů a při neúplné stopě uvést, co nelze rozhodnout.
3. Pokud tým později poskytne zdrojové soubory existující dovednosti k místní kontrole, porovnej ji se stejnými testy. Prověř původ, revizi, instrukce, skripty, závislosti a případný přenos dat. O nasazení do projektu rozhodni zvlášť až po kontrole a výslovném souhlasu.

## 1. Obnov přesné zadání kontroly

- Ulož původní moduly včetně importů, revizi, použitou konfiguraci, verzi nástroje, příkaz a celý výstup. Zapiš konstanty, rozsahy množin, přepsané operátory, omezení stavů a akcí i případné redukce prostoru stavů.
- Rozepiš skutečně kontrolovanou specifikaci a vlastnost. U `SPECIFICATION Spec` rozbal definici `Spec` včetně všech `WF` a `SF`. Při samostatném `INIT Init` a `NEXT Next` se předpoklady z jiné definice `Spec` samy nepřidají. Rozliš předpoklady od kontrolovaných `PROPERTY`.
- Ověř typ hlášení. Porušení invariantu, konečný deadlock a porušení temporální vlastnosti eviduj odděleně. Z pouhého konce výpisu neodvozuj nekonečné stání.

## 2. Najdi svědka porušení

1. Očísluj stavy a doplň hodnoty, které zkrácený výpis vynechal jako nezměněné. Podle `Back to state k` odděl prefix od smyčky `s_k → … → s_n → s_k`. Zahrň i poslední návratovou hranu. Při výslovném `Stuttering` použij smyčku `s_n → s_n`. Bez údaje o návratu nebo stání nech závěr o cyklu otevřený.
2. Pro `P ~> Q` (tedy `[](P => <>Q)`) označ výskyt `P`, od něhož včetně daného stavu už nikdy neplatí `Q`. Zkontroluj zbytek prefixu a celou smyčku. U kvantifikované vlastnosti drž stejné ID požadavku. Pro `[]<>Q` stačí ukázat, že `Q` chybí na celé smyčce. Jiné formule vyhodnoť podle jejich vlastní sémantiky.
3. Zapiš pro každou hranu zdroj, cíl, změněné proměnné a splněné akce. Když `Q` na smyčce pro sledované ID nastává, tato smyčka nevyvrací dané `P ~> Q`. Překontroluj ID, formuli a konfiguraci.

## 3. Zkontroluj férovost na smyčce

Pro každou relevantní akci `A` a přesný výraz `v` z `WF_v(A)` nebo `SF_v(A)` vyplň následující tabulku. Vyhodnocuj jednotlivé instance, například `Serve(i)`. Férovost výběru libovolného klienta může připouštět hladovění jednoho klienta.

| Hrana | P, Q ve zdroji | E ve zdroji | T na hraně | Důvod |
|---|---|---|---|---|
| `s_i → s_j` | hodnoty pro dané ID | ano / ne / ? | ano / ne / ? | možný následník, blokující podmínka nebo změna `v` |

- `E = ENABLED <<A>>_v` znamená, že existuje následník splňující `A` a zároveň `v' # v`. Uveď takového následníka nebo vysvětli, proč žádný neexistuje. Samotná podmínka na vstupu do akce nemusí stačit. Z jediné pozorované hrany nelze odvodit, že jiná akce nebyla povolená.
- `T = <<A>>_v` znamená, že **skutečná** dvojice stavů splňuje `A /\ (v' # v)`. Jméno přechodu ve výpisu samo nestačí. Jedna hrana může splňovat více akcí.

| Pozorování na jednom celém opakovaném cyklu | `WF_v(A)` | `SF_v(A)` |
|---|---|---|
| `T` alespoň jednou | splněna | splněna |
| `T` nikdy, `E` ve všech stavech | porušena | porušena |
| `T` nikdy, `E` v některých stavech, v jiných ne | splněna | porušena |
| `T` nikdy, `E` nikde | splněna | splněna |

Prefix verdikt o férovosti nemění. Pokud neznámé hodnoty mohou verdikt změnit, vyžádej chybějící definici nebo hodnoty. Jestliže cyklus porušuje předpoklad skutečně zahrnutý ve `Spec`, nemůže být platným svědkem proti této specifikaci. Nejdřív prověř konfiguraci, index akce, výraz `v` a návratovou hranu.

### Ruční test bez TLC

Začni ve stavu `s0`, kde žádost čeká na vyřízení a přepážka je otevřená. Následující fragment dovoluje přepnout stav přepážky, obsloužit žádost nebo ponechat stav beze změny. Kontroluj vlastnost `Progress` postupně pro `Base`, `Base /\ WF_v(Serve)` a `Base /\ SF_v(Serve)`.

```tla
VARIABLES pending, open
v        == <<pending, open>>
Init     == pending /\ open
Toggle   == open' = ~open /\ UNCHANGED pending
Serve    == pending /\ open /\ pending' = FALSE /\ UNCHANGED open
Next     == Toggle \/ Serve
Base     == Init /\ [][Next]_v
Progress == pending ~> (~pending)
```

| Hrana | `pending` | `open` | `E` pro `Serve` | `T` pro `Serve` |
|---|---|---|---|---|
| `s0 → s1` přes `Toggle` | TRUE | TRUE | ano | ne |
| `s1 → s0` přes `Toggle` | TRUE | FALSE | ne | ne |

Požadavek z `s0` zůstává na celé smyčce nevyřízený. Z `s0` by `Serve` mohla přejít do `<<FALSE, TRUE>>`, zatímco v `s1` je zavřeno. Slabá férovost `WF_v(Serve)` smyčku připouští. Silná férovost `SF_v(Serve)` ji vylučuje. Jako kontrolu nahraď oba přechody nekonečným stáním v `s0`. Teď je `Serve` povolena stále a smyčku vylučuje už `WF`. Při stání v `s1` nepomůže ani `SF`. Jde o ilustrační rozbor, nikoli výsledek běhu projektu.

## 4. Urči příčinu a ověř změnu

- **Akce není nikdy povolena.** Najdi blokující podmínku, chybějící událost prostředí nebo stav, ze kterého nelze obnovit pokrok. Prověř také omezení modelu.
- **Akce je povolena, ale neproběhne.** Podle tabulky urči, jakou záruku by musel poskytovat plánovač. Přidej ji pouze tehdy, když ji skutečný systém poskytuje. Jinak prověř úpravu fronty nebo způsobu výběru klienta.
- **Akce probíhá, ale cíl nenastane.** Sleduj účinek pro správné ID, přepis výsledku a definici `Q`. Silnější férovost téže akce tento cyklus nevyloučí.
- **Při refinementu** promítni každý stav do abstraktních proměnných. Ověř abstraktní `Init` a na každé hraně abstraktní krok nebo povolené stání. Nad projekcí znovu vyhodnoť abstraktní cíl a férovost. Zvlášť prověř, zda se celý konkrétní cyklus nepromítá do jediného abstraktního stavu. Uveď, který konkrétní mechanismus má zajistit abstraktní pokrok.

Jakmile bude k dispozici schválená místní Java a `tla2tools.jar`, spusť z adresáře s modelem následující šablonu PowerShellu. Názvy souborů nahraď skutečnými cestami. Původní běh nejdřív zopakuj s jeho nastavením.

```powershell
java -cp .\tla2tools.jar tlc2.TLC -config .\Model.cfg .\Model.tla
```

Pro kontrolní pokus zmenšuj vždy jen jeden parametr a zachovej podmínky potřebné pro stejný typ hladovění. Použij úplný průchod konečným modelem se zapnutou kontrolou živosti, bez symetrie a bez ořezání relevantních přechodů. Porovnej původní variantu s jedinou změnou. Ověř, že spouštěcí stav `P` zůstává dosažitelný, původní svědek je vysvětlený a kontrola nenašla jiný cyklus ani porušení bezpečnosti. Zapiš rozsah a dokončení běhu. Úspěch platí jen pro prozkoumaný model.

## Záznam jednoho případu

```text
Revize, nástroj, konfigurace, příkaz a cesta k výstupu =
Přesná specifikace, předpoklady a kontrolovaná vlastnost =
ID, stav vzniku závazku a důkaz nesplnění =
Prefix, smyčka a návratová hrana =
Akce, výraz v, hodnoty E a T po hranách, verdikt WF/SF =
Abstraktní projekce a odpovídající krok, je-li relevantní =
Příčina, chybějící důkazy a navržená změna =
Výsledek před změnou a po ní, dosažitelnost P a meze ověření =
```
