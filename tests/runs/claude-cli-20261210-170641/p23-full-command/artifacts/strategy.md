# Strategie: triáž liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC ohlásí porušení temporální vlastnosti, rychle a opakovatelně rozhodnout,
zda jde o **skutečnou chybu návrhu**, **chybějící nebo špatně zvolenou fairness**,
nebo o **artefakt modelu** (omezení stavového prostoru, symetrie, chybná formulace
vlastnosti). Na konci každé triáže musí být jednoznačný verdikt a ověřená oprava.

---

## 0. Předpoklady správného běhu (zkontrolovat dřív, než se čte trace)

Většina „záhadných“ liveness výsledků vzniká tady, ne ve stopě.

| Kontrola | Proč | Jak poznat problém |
| --- | --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | Při `INIT`/`NEXT` TLC **fairness vůbec nezná**, liveness pak selže stutteringem téměř vždy | V `.cfg` je `INIT`/`NEXT`; trace končí `Stuttering` |
| `Spec == Init /\ [][Next]_vars /\ Fairness`, kde `Fairness` je jen konjunkce `WF_vars(A)`/`SF_vars(A)` pro podakce `Next` | Zaručuje machine-closed specifikaci; cíle liveness nepatří do `Spec` | V `Spec` je např. `/\ <>(x = 3)` → přesunout do `PROPERTY` |
| `vars` obsahuje **všechny** proměnné | `WF_v(A)` vyžaduje krok `A /\ v' # v`; chybí-li proměnná ve `v`, kroky měnící jen ji se nepočítají | Porovnat `VARIABLES` s `vars == << ... >>` |
| Akce pod fairness nemůže být „prázdný“ krok | Pokud `A` může nechat `vars` beze změny, `<<A>>_vars` ji neodlišuje od stutteringu | `A` obsahuje větev typu `UNCHANGED vars` |
| Liveness se kontroluje **bez** `SYMMETRY` a `VIEW` | Symetrie (a obdobně view) může u liveness způsobit, že TLC porušení **nenajde** nebo vypíše zavádějící trace; TLC na to při kombinaci upozorňuje varováním | Varování v logu TLC; v `.cfg` je `SYMMETRY`/`VIEW` |
| `CONSTRAINT` / `ACTION_CONSTRAINT` jsou zdokumentované | Ořez stavového prostoru vytváří umělé konce chování a umělé cykly → falešné protipříklady | Poslední stav trace leží na hranici omezení (např. `counter = MaxCount`) |
| Kontrola deadlocku je vypnutá jen záměrně | Terminující systém má mít explicitní krok `Done == terminated /\ UNCHANGED vars` | Trace končí stavem bez následníků |

> Pravidlo: v reportu každého běhu uvádějte použité fairness předpoklady (`WF_`/`SF_`),
> všechna `CONSTRAINT`/`SYMMETRY`/`VIEW` a velikost konstant. Bez toho výsledek nelze
> interpretovat.

---

## 1. Klasifikace protipříkladu

TLC pro porušení temporální vlastnosti vypisuje stopu ve tvaru **lasa**: prefix stavů
a pak buď

- **A. `Stuttering`** za posledním stavem – chování se od jistého bodu navždy zastaví
  (nekonečné opakování posledního stavu), nebo
- **B. `Back to state N`** – stavy od `N` do konce tvoří **cyklus**, který se opakuje
  donekonečna.

Každý stav v trace má u sebe název akce a pozici ve zdroji (`<Action line …>`).
Ty jsou hlavním vodítkem. TLC nemusí najít nejkratší protipříklad, proto se soustřeďte
na **smyčku** (nebo koncový stav), ne na délku prefixu.

Dále si zapište:

1. Kterou vlastnost TLC porušil (u kvantifikovaných vlastností i pro který prvek,
   např. `p = p2`).
2. Ve kterém stavu smyčky vlastnost „visí“ (např. `pc[p2] = "waiting"` ve všech stavech
   cyklu).
3. Které akce se ve smyčce provádějí a které by se provést měly, aby nastal pokrok
   (dále **akce pokroku**, např. `Acquire(p2)`).

---

## 2. Diagnostika typu A: končí `Stuttering`

Systém se smí zastavit, protože žádná fairness ho nenutí pokračovat.

1. V posledním stavu vyhodnoťte `ENABLED Akce` pro každou akci pokroku.
   Nejpohodlněji přes `ALIAS` v `.cfg`, který ke každému stavu přidá pomocné výrazy:

   ```tla
   DebugAlias == [ state |-> vars,
                   canAcquire |-> [p \in Proc |-> ENABLED Acquire(p)] ]
   ```

   Alternativně použijte Trace Explorer (Toolbox nebo VS Code rozšíření TLA+), případně
   uložte trace (`-dumpTrace json trace.json`) a projděte rozdíly mezi stavy.
2. Rozhodovací strom:
   - **Akce pokroku je povolená a nemá fairness**: chybí `WF_vars(A)`. Přidejte ji jen tehdy,
     odpovídá-li reálnému předpokladu (plánovač nakonec spustí každý připravený
     proces).
   - **Fairness je jen `WF_vars(Next)`**, ale stav se zastaví: zkontrolujte bod 0
     (`INIT/NEXT` v `.cfg`, neúplné `vars`, prázdný krok).
   - **Akce pokroku není povolená**: fairness nepomůže. Jde o skutečné zablokování
     (deadlock v logice, ztracená notifikace, čekání na zprávu, která nikdy nepřijde),
     **nebo** o hranici `CONSTRAINT`. Ověřte, zda poslední stav neleží na mezi
     omezení. Pokud ano, jde o artefakt modelu (viz krok 4).
   - **Systém má legitimně skončit**: přidejte explicitní terminační krok a
     formulujte vlastnost tak, aby koncový stav splňoval cíl.

---

## 3. Diagnostika typu B: cyklus `Back to state N`

Systém běží donekonečna, ale nedělá pokrok, tedy jde o livelock nebo hladovění.

Pro každou akci pokroku `A` určete její povolenost ve **všech stavech cyklu** (`ALIAS`
výše) a zda se v cyklu provádí:

| Povolenost `A` v cyklu | Provádí se `A` v cyklu? | Závěr | Oprava |
| --- | --- | --- | --- |
| Povolená ve **všech** stavech | ne | Chybí slabá fairness pro `A`, nebo je fairness příliš hrubá (`WF_vars(Next)` splňují kroky jiných procesů) | `\A p \in Proc : WF_vars(A(p))`, tj. fairness po procesech nebo akcích |
| Povolená jen **v některých** stavech (střídavě) | ne | `WF` nestačí, protože `A` je trvale znovu zakazována (typicky jiný proces opakovaně bere zámek) | Buď `SF_vars(A)`, **pokud je silná fairness reálně oprávněná**, nebo změna návrhu (fronta, ticket lock, předání vlastnictví) |
| **Nikdy** povolená | ne | Skutečný livelock nebo starvation v logice; fairness nemůže pomoci | Oprava návrhu, ne specifikace fairness |
| Povolená a provádí se | ano | Akce se provádí, ale nevede k cíli: chybná formulace vlastnosti nebo chybný efekt akce | Zkontrolovat vlastnost (krok 5) a efekt `A` |

Klíčová otázka u `SF`: **odpovídá silná fairness realitě?** Silná fairness tvrdí, že
plánovač nebo hardware zaručí provedení akce, která je jen občas povolená. Reálné
CAS/test-and-set zámky to obvykle negarantují. Pokud protipříklad zmizí jen díky `SF`,
zapište to do reportu jako **předpoklad návrhu**, ne jako opravu.

Typický příklad pro zámek (deadlock-freedom vs. starvation-freedom):

```tla
\* Starvation-freedom: každý čekající proces se nakonec dostane do kritické sekce
StarvationFree == \A p \in Proc : (pc[p] = "waiting") ~> (pc[p] = "cs")
\* Deadlock-freedom: když někdo čeká, nakonec někdo vstoupí
DeadlockFree   == (\E p \in Proc : pc[p] = "waiting") ~> (\E p \in Proc : pc[p] = "cs")
```

Jednoduchý test-and-set zámek s `WF` na procesech typicky splní `DeadlockFree`, ale
poruší `StarvationFree`. V cyklu `q` opakovaně bere a vrací zámek, `Acquire(p)` je povolená
jen ve chvílích, kdy je zámek volný, a `WF` proto nestačí. To je **skutečná vlastnost
návrhu**. Rozhodněte, zda vyžadujete starvation-freedom (pak je potřeba ticket nebo
frontový zámek), nebo jen deadlock-freedom.

---

## 4. Vyloučení artefaktů modelu

Než protipříklad prohlásíte za chybu návrhu, ověřte:

1. **`CONSTRAINT` / `ACTION_CONSTRAINT`**: stavy za mezí nemají následníky, což vytváří
   umělý stuttering. Ořezané přechody mohou vytvořit umělé cykly. Zkuste:
   - zvětšit mez a sledovat, zda se protipříklad „posune“ s mezí (pak jde o artefakt),
   - nahradit neomezený čítač modulárním nebo abstraktním, aby model zůstal konečný bez
     ořezu.
2. **`SYMMETRY` / `VIEW`**: pro liveness běhy je vypněte. Výsledek „pass“ získaný se
   symetrií nepovažujte za důkaz.
3. **Velikost konstant**: liveness kontrola je výrazně dražší než safety. Pro triáž
   použijte nejmenší model, který chybu ještě reprodukuje (např. 2 procesy), a teprve
   potom škálujte.
4. **Více počátečních stavů a nedeterminismus v `Init`**: ověřte, že protipříklad
   začíná v realistickém počátečním stavu.

---

## 5. Kontrola formulace vlastnosti a vakuity

Liveness vlastnost může „projít“ i nesmyslně. Proto ke každé vlastnosti přidejte
kontrolní běhy:

- **Formulace**: ověřte `[]<>P` (nekonečně často) vs. `<>[]P` (nakonec navždy) vs.
  `P ~> Q` (vždy, když P, tak někdy později Q). U per-procesových vlastností použijte
  kvantifikaci `\A p \in Proc : …` nad konstantní množinou.
- **Dosažitelnost předpokladu**: u `P ~> Q` ověřte, že `P` vůbec nastává, například
  kontrolní invariantou `~P`, která **musí selhat**. Jinak je `~>` splněno vakuitně.
- **Netriviální chování**: ověřte, že existuje alespoň jeden ne-stutteringový krok a že
  akce pokroku jsou dosažitelné (kontrolní invarianty `pc[p] # "cs"` musí selhat).
- **Mutační test fairness**: odeberte nebo oslabte přidanou fairness (`SF` na `WF`, per-proces
  na `WF_vars(Next)`). Vlastnost **musí** začít selhávat. Jinak fairness nic nedělá,
  nebo je vlastnost vakuitní.
- **Fairness není příliš silná**: fairness jen na podakce `Next` drží specifikaci
  machine-closed. Libovolné temporální formule v `Spec` mohou zakázat reálná
  chování a skrýt chyby.

---

## 6. Ověření opravy

1. Změňte vždy **jednu** věc (fairness, nebo návrh, nebo model), nikdy všechny naráz.
2. Spusťte znovu stejný model a potvrďte, že původní protipříklad zmizel.
3. Spusťte vakuitní a mutační kontroly z kroku 5.
4. Spusťte i safety invarianty, protože oprava návrhu (např. nový zámek) je mohla rozbít.
5. Zvětšete model (počet procesů, meze) a ověřte, že výsledek drží.

---

## 7. Šablona triážního záznamu

```text
Spec / commit:            <soubor, verze>
Model:                    <konstanty, CONSTRAINT, SYMMETRY/VIEW = vypnuto?>
Fairness v běhu:          <WF_/SF_ pro které akce>
Porušená vlastnost:       <název, instance (např. p = p2)>
Typ trace:                Stuttering | Back to state N
Akce pokroku:             <A(p)>; povolenost ve smyčce: vždy | střídavě | nikdy
Verdikt:                  chyba návrhu | chybějící/hrubá fairness | WF→SF (předpoklad) |
                          artefakt modelu | chybná formulace vlastnosti
Zdůvodnění:               <1–3 věty, odkaz na stavy trace>
Oprava:                   <jedna změna>
Ověření:                  původní trace zmizela | vakuitní kontroly | mutace fairness | safety | větší model
Otevřené předpoklady:     <např. "vyžaduje silně férový plánovač">
```

---

## 8. Rychlý přehled (cheat sheet)

1. `.cfg` používá `SPECIFICATION`? `vars` je úplné? `SYMMETRY`/`VIEW` vypnuté?
2. Trace končí `Stuttering`: akce pokroku povolená → chybí `WF`; nepovolená → blokace nebo mez `CONSTRAINT`.
3. Trace končí `Back to state N`: akce pokroku povolená **vždy** → `WF` po procesech; **střídavě** → `SF`, nebo změna návrhu; **nikdy** → chyba návrhu.
4. `SF` je předpoklad o prostředí. Zapište ho a zvažte, zda platí.
5. Každou opravu ověřte mutací fairness a vakuitními kontrolami.
