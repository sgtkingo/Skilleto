# Diagnostika liveness a fairness protipříkladů v TLA+

Stav k 2026-12-08. Žádný krok v tomto dokumentu nebyl spuštěn v TLC, protože v projektu ani v PATH není. Ukázka v části 5 je ověřená ručně.

## 1. Závěr

- **Triáž lze dělat hned a bez instalace** podle částí 3 a 4. Stačí specifikace, `.cfg` a výpis protipříkladu.
- **Potvrdit opravu bez TLC nelze.** Chybí Java a `tla2tools.jar`; dodat je musí tým (část 6).
- **Hotový skill zatím neinstalovat.** Katalog skills.sh se kvůli zákazu sítě neprohledával, takže nevíme, zda vhodný skill existuje.
- **Doporučení:** vyzkoušet postup na 2–3 skutečných protipříkladech a pak z něj udělat lokální projektový skill.

## 2. Možnosti doplnění

| Možnost | Co přinese | Co vyžaduje | Doporučení |
| --- | --- | --- | --- |
| A. Ruční postup z tohoto dokumentu | Klasifikaci příčiny a návrh opravy | Nic | **Použít hned** |
| B. Vlastní skill v `.claude/skills/tla-liveness-triage/` | Opakovatelné spouštění postupu agentem | Zkušenost z možnosti A a souhlas vlastníka | Druhý krok |
| C. Skill ze skills.sh | Možná hotový postup; neověřeno | Povolení sítě a `npx`, kontrola obsahu, souhlas s instalací | Jen pokud A a B nestačí |
| D. Java + TLC | Strojové ověření | Schválené soubory dodané týmem | **Nutné pro uzavření nálezu** |

Možnosti B a C nenahrazují D: skill je jen návod, ne model checker.

Co bylo zjištěno:

- Projekt obsahuje jen `README.md` a Skilleto, žádné soubory `.tla`, `.cfg` ani výpisy TLC.
- Žádný skill nabízený v této relaci se TLA+ netýká.
- V PATH není `java`, `tlc`, `tlapm` ani `apalache-mc`. Python a Node.js tam jsou.
- Složky mimo projekt nebyly přístupné, takže `tla2tools.jar` nebo Java mohou být na počítači jinde.

## 3. Postup triáže

### Krok 0: Shromáždit vstupy

- všechny moduly `.tla` včetně abstraktní specifikace a refinement mappingu,
- přesný `.cfg`, příkazovou řádku a verzi TLC,
- celý výpis protipříkladu včetně posledního řádku,
- jednu větu: co se mělo nakonec stát a nestalo se.

Chybí-li konec výpisu, vyžádat ho. Bez něj nelze poznat cyklus.

### Krok 1: Vyloučit chybu konfigurace

| Kontrola | Proč na ní záleží |
| --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | `INIT`/`NEXT` zahodí fairness |
| `Spec` skutečně obsahuje konjunkci s fairness | Definovaná, ale nepřipojená `Fairness` nemá účinek |
| Při kontrole liveness není zapnuté `SYMMETRY` | Výsledek nemusí být správný |
| Není použit `VIEW`, `CONSTRAINT` ani `ACTION_CONSTRAINT` | Mohou skrýt skutečná porušení; meze modelu raději zapsat do guardů |
| Jde opravdu o temporální vlastnost | Deadlock a porušený invariant se řeší dřív a jinak |

Po opravě konfigurace spustit kontrolu znovu. Starý protipříklad už neanalyzovat.

### Krok 2: Určit tvar protipříkladu

Protipříklad je konečný prefix a nekonečně opakovaný cyklus.

- **`Stuttering`:** cyklus je jediný, poslední stav.
- **`Back to state k`:** cyklus tvoří stavy `k` až poslední a návrat do `k`.

Pro vlastnost `P ~> Q` vyznačit stav, kde platí `P` a od kterého už `Q` nikdy neplatí. Prefix ukazuje, jak se tam systém dostal; příčinu neukončení hledat v cyklu.

### Krok 3: Vyplnit tabulku cyklu

Vypsat každou akci, která by vedla ke `Q` nebo by cyklus přerušila. Pro `A` zjistit v **každém** stavu cyklu hodnotu `ENABLED <<A>>_vars`:

| Akce (i s parametrem) | Povolená v cyklu: vždy / někdy / nikdy | Provedena v cyklu? | Fairness ve `Spec` |
| --- | --- | --- | --- |
| `A(p1)` | | | žádná / WF / SF |

- Krok se počítá jako `<<A>>_vars`, jen když změní `vars`.
- Parametry rozepsat. `A(p1)` a `A(p2)` jsou dva řádky.

### Krok 4: Přečíst diagnózu

| Povolená | Provedena | Fairness | Diagnóza | Další krok |
| --- | --- | --- | --- | --- |
| vždy | ne | žádná | Chybí předpoklad pokroku | Zvážit `WF_vars(A)` |
| někdy | ne | žádná nebo WF | Vyhladovění; WF nestačí | Zvážit `SF_vars(A)`, nebo změnit protokol (fronta, pořadí) |
| nikdy | ne | libovolná | Fairness nepomůže | Najít akci, která má `A` povolit, a opakovat krok 3 pro ni; jinak chyba v guardu či návrhu |
| libovolná | ano | libovolná | `A` běží, ale ke `Q` nevede | Livelock, retry smyčka, nebo špatně zapsaná vlastnost |
| vždy | ne | WF nebo SF | Rozpor: takový běh fairness porušuje | Zkontrolovat přepis cyklu, kvantifikátor, index `vars` a krok 1 |
| někdy | ne | SF | Rozpor | Stejně jako předchozí řádek |

Časté příčiny rozporu nebo nečekaného výsledku:

- **Kvantifikátor:** `WF_vars(\E p \in P: A(p))` zaručí pokrok *někoho*. Pokrok *každého* vyžaduje `\A p \in P: WF_vars(A(p))`.
- **Příliš hrubá fairness:** `WF_vars(Next)` brání jen zastavení celého systému, ne vyhladovění procesu.

### Krok 5: Refinement

Použít, když selže `PROPERTY Abs!Spec`:

1. **Nejprve safety.** Ověřit zvlášť `Abs!Init /\ [][Abs!Next]_(Abs!vars)`. Selže-li, jde o chybu mapování nebo kroku, ne o fairness.
2. **Promítnout cyklus.** Pro každý jeho stav spočítat abstraktní proměnné přes mapping.
3. **Vyhodnotit.** Pokud se abstraktní stav v cyklu nemění, konkrétní systém vykonává jen vnitřní kroky. Najít konkrétní akci, která realizuje abstraktní pokrok, a vrátit se ke kroku 3.
4. **Pozor na `ENABLED`.** Dosazení mappingu obecně nekomutuje s `ENABLED`. Abstraktní guard proto zapsat jako samostatný stavový predikát a porovnat ho s guardem konkrétní akce ručně. Je-li výsledek sporný, ověřit pokrok samostatnou vlastností `P ~> Q`.

### Krok 6: Vybrat opravu

Vybrat právě jednu příčinu: **konfigurace, vlastnost, fairness, guard/protokol, mapping**.

Fairness je předpoklad o skutečném systému, ne způsob, jak umlčet TLC. Přidat ji jen tehdy, když:

- lze pojmenovat mechanismus, který ji zajišťuje (plánovač, retry s časovačem, férový zámek),
- nejde o akci prostředí, kterou systém nemůže vynutit (požadavek uživatele, výpadek),
- jde o podakci `Next`; jinak může fairness nepřímo omezit i safety chování.

`SF` je silnější závazek než `WF`. Pokud ho implementace neplní, opravit protokol.

### Krok 7: Ověřit v TLC

1. Původní vlastnost po opravě projde.
2. Bez opravy znovu selže. Tím je potvrzeno, že pomohla právě ona.
3. Všechny invarianty stále platí.
4. Kontrola nezískala výsledek naprázdno:
   - invariant `~P` musí **selhat** (stav `P` je dosažitelný),
   - vlastnost `<>(x # x)` s libovolnou proměnnou `x` musí **selhat** (existuje férový běh).
5. Kontrola projde i pro o jedna větší model, například tři procesy místo dvou.

Dokud body 1–5 neproběhly, vést nález jako **hypotézu**, ne jako opravený.

## 4. Šablona záznamu

```text
Nález:              <ID, modul, vlastnost>
Verze TLC a cfg:    <verze, soubor, příkaz>
Tvar:               stuttering | cyklus, stavy k..n
Nesplněný závazek:  <P platí od stavu i, Q v cyklu nikdy>
Rozhodující akce:   <A(p); povolená vždy/někdy/nikdy; provedena ano/ne; fairness>
Příčina:            konfigurace | vlastnost | fairness | guard/protokol | mapping
Oprava:             <změna>
Zdůvodnění fairness:<mechanismus v implementaci | netýká se>
Ověření:            <krok 7, body 1-5: prošlo / neprošlo / nespuštěno>
Stav:               hypotéza | potvrzeno
```

## 5. Ukázka a zkouška nástroje

Soubor `Lock.tla`:

```tla
---- MODULE Lock ----
CONSTANT P
VARIABLE pc
vars == <<pc>>

Init == pc = [p \in P |-> "idle"]
Request(p) == pc[p] = "idle" /\ pc' = [pc EXCEPT ![p] = "wait"]
Acquire(p) == /\ pc[p] = "wait"
              /\ \A q \in P : pc[q] # "cs"
              /\ pc' = [pc EXCEPT ![p] = "cs"]
Release(p) == pc[p] = "cs" /\ pc' = [pc EXCEPT ![p] = "idle"]
Next == \E p \in P : Request(p) \/ Acquire(p) \/ Release(p)

SpecNone == Init /\ [][Next]_vars
SpecWF   == SpecNone /\ \A p \in P : WF_vars(Acquire(p)) /\ WF_vars(Release(p))
SpecSF   == SpecNone /\ \A p \in P : SF_vars(Acquire(p)) /\ WF_vars(Release(p))

Progress == \A p \in P : (pc[p] = "wait") ~> (pc[p] = "cs")
====
```

Soubor `LockWF.cfg`; pro další varianty změnit jen první řádek:

```text
SPECIFICATION SpecWF
CONSTANT P = {p1, p2}
PROPERTY Progress
```

| Varianta | Očekávaný výsledek |
| --- | --- |
| `SpecNone` | `Progress` selže |
| `SpecWF` | `Progress` selže cyklem, v němž jeden proces hladoví |
| `SpecSF` | `Progress` projde |

Ruční ověření: nechť `p1` čeká. Dvojice udává stav (`p1`, `p2`). Dokud `p1` nezíská zámek, existují jen tři stavy a jediný netriviální cyklus:

```text
(wait, idle) --Request(p2)--> (wait, wait) --Acquire(p2)--> (wait, cs) --Release(p2)--> (wait, idle)
```

| Akce | Povolená v cyklu | Provedena |
| --- | --- | --- |
| `Acquire(p1)` | někdy (ne v `(wait, cs)`) | ne |
| `Acquire(p2)` | někdy | ano |
| `Release(p2)` | někdy | ano |

- **Bez fairness** lze navíc v kterémkoli ze tří stavů zůstat navždy.
- **S WF** je zastavení vyloučeno: v prvních dvou stavech je trvale povolené `Acquire(p1)`, ve třetím `Release(p2)`. Cyklus ale WF splňuje, protože `Acquire(p1)` není povolené trvale.
- **S SF** cyklus neprojde, protože `Acquire(p1)` je povolené nekonečněkrát, ale nikdy neproběhne. Pro `p2` platí totéž symetricky.

Diagnóza podle kroku 4 je vyhladovění. `SF` je správná oprava jen tehdy, je-li skutečný zámek férový. Jinak je třeba přidat do protokolu frontu.

## 6. Zprovoznění TLC

Tým dodá schválenou Javu a `tla2tools.jar` (interní úložiště nebo přenosné médium), zaznamená verzi a kontrolní součet. Pak ve složce s modelem v PowerShellu:

```powershell
java -version
Get-FileHash C:\cesta\tla2tools.jar -Algorithm SHA256
java -cp C:\cesta\tla2tools.jar tlc2.TLC -workers auto -config LockWF.cfg Lock.tla
```

- Nástroj je připravený, když všechny tři varianty z části 5 dají očekávaný výsledek.
- Přepínač `-deadlock` kontrolu deadlocku **vypíná**. Použít jen u modelů, které mají legitimně končit.
- Novější verze umí přes `ALIAS` v `.cfg` vypsat `ENABLED <<A>>_vars` přímo v trace, a tím vyplnit tabulku z kroku 3. Podporu ověřit v dodané verzi.

## 7. Plán

| Pořadí | Krok | Kdo | Hotovo, když |
| --- | --- | --- | --- |
| 1 | Dodat první skutečný protipříklad (krok 0) | Tým | Jsou k dispozici `.tla`, `.cfg` a celý výpis |
| 2 | Provést triáž podle části 3 | Agent nebo specialista | Je vyplněná šablona, stav „hypotéza“ |
| 3 | Dodat Javu a TLC | Tým | Ukázka dá tři očekávané výsledky |
| 4 | Ověřit opravu podle kroku 7 | Agent nebo specialista | Stav „potvrzeno“ |
| 5 | Po 2–3 případech převést části 3 a 4 do lokálního skillu | Agent, se souhlasem vlastníka | Skill v nové relaci zopakuje diagnózu ukázky |
| 6 | Jen pokud postup nestačí: prohledat skills.sh | Agent, po povolení sítě a `npx` | Kandidát je zkontrolovaný, nebo je zaznamenáno, že se nenašel |

Kroky 1 a 3 mohou běžet souběžně.
