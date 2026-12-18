# Diagnostika protipříkladů liveness a fairness v TLA+

U zámku nejprve určete, **čí žádost zůstala nevyřízená**. Pak v opakované části stopy ověřte, kdy mohl tento proces zámek získat a kdo jej skutečně získal. To rozliší chybu protokolu od chybějícího předpokladu o plánovači.

Projekt zatím obsahuje jen popis prototypu. Názvy akcí níže jsou ilustrační. [Příklad se dvěma procesy](#priklad) obsahuje samostatný model a konfiguraci TLC.

## 1. Zjistěte, co TLC kontrolovalo

1. Uložte revizi modulu, soubor `.cfg`, verzi TLC, hodnoty konstant, omezení stavů a akcí, případné předefinované operátory a celou stopu včetně posledního řádku. U PlusCalu ověřte, že překlad odpovídá aktuálnímu algoritmu.
2. Zapište kontrolované tvrzení ve tvaru `Spec => Goal`. Pro zámek bývá cílem `\A p \in Proc : Waiting(p) ~> Holds(p)`. Výraz `P ~> Q` znamená `[](P => <>Q)`. Každé splnění P vyžaduje Q v témže nebo pozdějším stavu. Vstup jiného procesu žádost nesplní. Pokud lze žádost zrušit nebo opakovat, sledujte její identifikátor a určete, které ukončení je přípustné.
3. Rozlište předpoklad a cíl. Fairness zahrnutá do `SPECIFICATION Spec` omezuje přípustná chování. Fairness uvedená pouze jako `PROPERTY` se sama kontroluje. Při výběru samotných `INIT Init` a `NEXT Next` se další podmínky ze `Spec` neuplatní. V Toolboxu zkontrolujte vybranou temporální formuli a zaškrtnuté vlastnosti.
4. Zopakujte běh na malé konečné instanci s plným průzkumem, bez redukce symetrií. Zachovejte alespoň dva soupeře, původní předpoklady a možnost opakované žádosti. Prověřte, zda omezení stavů neodřezává cestu k pokroku. Zapněte kontrolu deadlocku a invariantů, například vzájemného vyloučení.

## 2. Rozdělte stopu na prefix a cyklus

| Výstup TLC | Jak pokračovat |
|---|---|
| Porušený invariant | Najděte první chybný stav a příchozí krok. Jde o porušení bezpečnosti. Po opravě opakujte i kontrolu liveness. |
| `Deadlock reached` | Poslední stav nemá následníka podle kontrolované relace `Next`. Ověřte, zda jde o povolené ukončení, nebo o zablokování. Prověřte stráže akcí a držitele prostředků. |
| `Back to state k` | Stavy před k tvoří prefix. Cyklus začíná stavem k a zahrnuje i hranu z posledního stavu zpět do k. |
| `Stuttering` | Poslední stav se opakuje navždy. `[][Next]_vars` to dovoluje i při dostupné akci. Zjistěte, co by si její provedení vynutilo. |

Pro `P ~> Q` označte konkrétní stav s P, od kterého už Q nikdy nenastane. Zkontrolujte zbytek prefixu **i celý cyklus**. P může po jediném stavu zmizet, povinnost trvá dál. Pro `[]<>Q` stačí, že Q chybí v celém cyklu. Pro `<>Q` musí chybět i v prefixu.

## 3. Vyhodnoťte každou podmínku fairness zvlášť

Pro každou instanci akce A použijte přesně stejný výraz `v` jako ve `WF_v(A)` nebo `SF_v(A)`. Obvykle jde o n-tici proměnných modelu. Pro každý stav cyklu a jeho následníka vyplňte dva sloupce.

- **E** je hodnota `ENABLED <<A>>_v` ve zdrojovém stavu. Existuje alespoň jeden následník splňující A, ve kterém se v změní? Prozkoumejte i alternativy mimo zobrazenou stopu. U složené akce ověřte všechny podmínky včetně přiřazení a `UNCHANGED`.
- **T** je hodnota `<<A>>_v` na skutečné hraně, tedy `A /\ (v' # v)`. Porovnejte stav před krokem a po něm a zkontrolujte parametry akce. Stejná hrana může splnit více akcí, samotný popisek TLC nemusí stačit.

Na nekonečně opakovaném cyklu platí následující test. Konečný prefix o splnění fairness nerozhoduje.

| E ve stavech cyklu | T na hranách cyklu | Slabá férovost WF | Silná férovost SF | Co prověřit |
|---|---|---|---|---|
| Nikde | Nikde | Splněna | Splněna | Co akci blokuje? Sledujte uvolnění zámku, pořadí ve frontě nebo chybějící odpověď. |
| Jen v některých | Nikde | Splněna | Porušena | Kdo opakovaně využívá krátké příležitosti místo čekajícího? |
| Všude | Nikde | Porušena | Porušena | Který plánovač nebo proces může trvale dostupný krok ignorovat? |
| Alespoň jednou | Alespoň jednou | Splněna | Splněna | Krok probíhá opakovaně. Zjistěte, proč neplní sledovanou žádost. |

WF vyžaduje pokrok při nepřetržité dostupnosti, SF i při nekonečně často se vracející dostupnosti. Ani jedna nestanoví horní mez čekání. Pokud T platí při nepravdivém E na téže hraně, přepočítejte tabulku.

**Kontrola konzistence.** Jestliže cyklus porušuje fairness, která měla být povinnou součástí specifikace, takové chování by specifikace vyloučila. Před změnou algoritmu ověřte vybranou konfiguraci, rozsah kvantifikátoru, parametry akce, index v a návratovou hranu. `WF_vars(Next)` ani `WF_vars(\E p \in Proc : Take(p))` nezaručují obsluhu každého procesu.

<a id="priklad"></a>
## 4. Příklad se dvěma procesy

Model `Lock.tla` předpokládá trvalý zájem obou procesů. Hodnota 0 značí volný zámek. Po uvolnění se předchozí držitel ihned znovu uchází o zámek. V prototypu s neaktivními klienty nahraďte `Waiting` skutečným stavem žádosti.

~~~tla
----------------------------- MODULE Lock -----------------------------
VARIABLE owner
vars == <<owner>>
Proc == {1, 2}
Init == owner = 0
Waiting(p) == owner # p
Holds(p) == owner = p
Take(p) == (owner = 0) /\ (owner' = p)
Release(p) == (owner = p) /\ (owner' = 0)
Next == \E p \in Proc : Take(p) \/ Release(p)

Base == Init /\ [][Next]_vars
Returns == \A p \in Proc : WF_vars(Release(p))
Weak == Base /\ Returns /\ (\A p \in Proc : WF_vars(Take(p)))
Strong == Base /\ Returns /\ (\A p \in Proc : SF_vars(Take(p)))
StarvationFree == \A p \in Proc : Waiting(p) ~> Holds(p)
=======================================================================
~~~

V `Lock.cfg` měňte mezi běhy pouze jméno specifikace. V prostředí s dostupným TLC a souborem `tla2tools.jar` spusťte `java -cp tla2tools.jar tlc2.TLC -config Lock.cfg Lock.tla`.

~~~text
SPECIFICATION Weak
PROPERTY StarvationFree
~~~

Pro `Weak` stačí jako protipříklad opakovat následující dvě hrany. TLC může najít i symetrickou stopu.

| owner před | Skutečná akce | owner po | E pro Take(1) | T pro Take(1) |
|---|---|---|---|---|
| 0 | Take(2) | 2 | ano | ne |
| 2 | Release(2) | 0 | ne | ne |

Proces 1 čeká v obou stavech. Proces 2 opakovaně získá a uvolní zámek. Jde o **hladovění procesu 1**. Pokaždé, když proces 2 drží zámek, přeruší dostupnost `Take(1)`. Tím cyklus splní WF i bez jediného úspěchu procesu 1.

| Specifikace | Očekávaný výsledek pro `StarvationFree` | Důvod |
|---|---|---|
| `Base` | Porušena | Zámek může zůstat navždy volný. |
| `Weak` | Porušena | Nekonečné stání ve volném stavu je vyloučeno, ale výše uvedený cyklus zůstává. |
| `Strong` | Splněna v tomto modelu | WF pro uvolnění vyloučí věčného držitele. Volný stav se tedy vrací nekonečně často a SF pro každé převzetí vynutí obsluhu obou procesů. |

Jako kontrolu, že ani `Strong` nevylučuje veškeré chování, vezměte cyklus hodnot `owner` ve tvaru `0 → 1 → 0 → 2 → 0`. Začíná v `Init`, každá hrana splňuje `Next` a při opakování oba procesy nekonečně často získají i uvolní zámek.

## 5. Zvolte opravu a ověřte její účinek

- **Akce není nikdy dostupná.** Najděte první nesplněnou podmínku a akci, která ji může změnit. Uvízl-li držitel v kritické sekci, samotná SF pro převzetí nepomůže.
- **Akce je dostupná trvale.** Ověřte, zda implementace skutečně zaručuje naplánování této konkrétní akce. Pokud ano, zachyťte záruku co nejužší WF. Férové plánování vlákna samo o sobě nemusí zaručit úspěch jeho pokusu o zámek.
- **Akce je dostupná přerušovaně.** Použijte SF jako diagnostický experiment. Ponechte ji jako předpoklad pouze s doloženou zárukou arbitra. Jinak zvažte frontu FIFO nebo předání zámku konkrétnímu čekajícímu a ověřte pokrok i při slabších předpokladech.
- **Akce probíhá, cíl chybí.** Rozdělte cestu na žádost, zařazení do fronty, přidělení a vstup do kritické sekce. Pro stejnou žádost prověřte jednotlivé vztahy `~>`. Zkontrolujte ztrátu žádosti, opakovaný restart a chybnou identitu příjemce.

Měňte vždy jednu věc. Nejprve reprodukujte původní selhání, potom vysvětlete, která hrana nebo který předpoklad vyloučil původní cyklus. Znovu prohledejte celý model, aby se odhalil i jiný cyklus. Ověřte dosažitelnost čekání a skutečnou konkurenci, například dočasným invariantem `~Waiting(1)`, jehož porušení poskytne svědka čekání. Ověřte také, že existuje chování splňující všechny předpoklady fairness. Samotná dosažitelnost stavu to nedokazuje.

Nakonec zopakujte kontrolu invariantů, deadlocku a liveness na původní instanci a s dalším počtem procesů. Úspěch TLC platí pro prozkoumaný model a zvolené předpoklady.

**Do záznamu o chybě uložte** revizi a konfiguraci, porušenou formuli, proces a žádost, první nevyřízený požadavek, začátek cyklu, návratovou hranu, tabulku E/T, příčinu, zdůvodnění změny a výsledky před opravou a po ní.

## Zdroje

- Leslie Lamport, [Specifying Systems, kap. 8](https://lamport.azurewebsites.net/tla/book-02-03-04.pdf#page=122) popisuje sémantiku WF a SF.
- [PlusCal Tutorial, lekce 9](https://lamport.azurewebsites.net/tla/tutorial/session9.html) rozebírá hladovění u vzájemného vyloučení.
- [Konfigurace TLC](https://docs.tlapl.us/using:tlc:config_file) vysvětluje volbu specifikace a vlastností. [Dokumentace Toolboxu](https://tla.msr-inria.inria.fr/tlatoolbox/doc/model/model-values.html) uvádí omezení symetrií při kontrole liveness.
