# Diagnostika liveness a fairness protipříkladů v TLA+

Verze postupu: **1.0.0** (2026-12-13) · Platí pro: všechny specifikace v `specs/` · Vlastník postupu: architektonická rada

Tento postup je **povinný při každé změně protokolu** (viz `CONTRIBUTING.md`). Platí i tehdy,
když TLC žádnou chybu nehlásí: liveness vlastnost, která prochází jen díky neoprávněnému
předpokladu férovosti, je stejně nebezpečná jako odmítnutý protipříklad.

Cíl: každý tým musí stejný protipříklad klasifikovat stejně. Hlavně se už nesmí stát, aby
skutečná liveness chyba byla odmítnuta s vysvětlením „chybí fairness“ (k tomu minulé čtvrtletí
došlo dvakrát).

---

## 0. Na jakém skillu postup stojí (podle `docs/agent-policy.md`)

**Postup nestojí na žádném publikovaném skillu.** Žádný kandidát nesplnil požadavky. Prověřeno
2026-12-13 na skills.sh. Šlo jen o čtení na webu: CLI `npx skills` se nespouštělo, protože k
němu není souhlas.

| Kandidát | Zdroj | Výsledek prověrky | Proč se nepoužil |
| --- | --- | --- | --- |
| `tla-plus` (v1.0.0 podle frontmatteru) | `apache/cassandra`, `.claude/skills/tla-plus/` (větev `trunk`, commit neověřen) | Obecný skill pro psaní specifikací a spouštění TLC. Audity skills.sh: Gen pass (SAFE; EXTERNAL_DOWNLOADS, COMMAND_EXECUTION), Socket pass, Snyk pass (LOW), 2026-09-08 | Nemá postup pro rozbor lasso protipříkladů. Na porušení liveness radí „Add `WF_vars` or `SF_vars`“ a nevyžaduje doložit, že je férovost oprávněná. To je přesně chyba, kterou tento postup zakazuje. Instalace navíc spouští bash skript, který stahuje `tla2tools.jar`. Skripty nebyly přezkoumány, takže riziko je UNKNOWN. |
| `tla-specification` | `melodic-software/claude-code-plugins` | Obsah skillu se ve zdroji nepodařilo dohledat. Audity si odporují: Gen hlásí „NO_CODE“, Runlayer warn (MEDIUM, 1 soubor) | Nepřezkoumaný kandidát s rizikem UNKNOWN, proto ho nelze použít |
| `tla-precheck` | `kingbootoshi/tla-precheck` | Pracuje s DSL v TypeScriptu a kontroluje jen invarianty. Liveness ani fairness nepokrývá. Audity: Socket warn (gptAnomaly), Gen uvádí CREDENTIALS_UNSAFE | Neřeší liveness a férovost (nízká shoda) a má jiný pracovní postup |

**Kdy prověru zopakovat:** při každém zvýšení hlavní verze tohoto postupu, nejpozději jednou za
půl roku, a kdykoli se objeví skill, který liveness triáž výslovně pokrývá. Nový skill lze
převzít jen tehdy, když splní kroky T3–T5 níže. Hlavně nesmí doporučovat přidání férovosti bez
doložení mechanismu v implementaci.

---

## 1. Pojmy, které musí recenzent znát

| Pojem | Význam pro triáž |
| --- | --- |
| **Lasso protipříklad** | Liveness chybu TLC hlásí jako konečnou předponu a za ní nekonečné opakování. Opakování je buď smyčka (`Back to state N`), nebo zastavení (`Stuttering`). Analyzuje se **jen opakující se část**. |
| **Stuttering** | Systém zůstane navždy v jednom stavu. Ve specifikaci `[][Next]_vars` je to dovolené, dokud to nezakáže férovost. |
| **ENABLED A** | Akce A má v daném stavu povolený krok. Na povolenosti stojí celá diagnostika. |
| **WF_v(A)** (slabá férovost) | Pokud je `<<A>>_v` od určitého okamžiku **nepřetržitě** povolená, nakonec se provede. |
| **SF_v(A)** (silná férovost) | Pokud je `<<A>>_v` povolená **nekonečně často**, i s přestávkami, nakonec se provede. |
| **Férovost na `Next` vs. na dílčí akci** | `WF_v(Next)` jen brání zastavení celého systému. Nijak nezaručuje, že se dostane na konkrétní proces nebo akci. |

---

## 2. Předpoklady pro běh TLC

1. Každý `specs/X.tla` má vedle sebe `specs/X.cfg` se `SPECIFICATION Spec` a se **všemi**
   liveness vlastnostmi v `PROPERTY`. *Stav k 2026-12-13: žádný `.cfg` v repozitáři není a CI
   TLC nespouští. Konfigurace musí doplnit vlastnící týmy.*
2. Verzi `tla2tools.jar` pinují týmy společně a zapisují ji do záznamu triáže. Verze zatím
   určená není.
3. Spuštění (z kořene repozitáře):

   ```sh
   java -cp tla2tools.jar tlc2.TLC -config specs/Lease.cfg specs/Lease.tla
   ```

4. Model se kvůli „odstranění“ protipříkladu nesmí zmenšovat: žádné menší konstanty, nové
   `CONSTRAINT` ani symetrie. Každou změnu modelu je třeba zdůvodnit v záznamu triáže.

---

## 3. Postup triáže (T0–T7)

Kroky se provádějí v tomto pořadí a žádný se nevynechává. Výsledkem je **záznam triáže** (šablona
v kapitole 6), který se přikládá k PR.

### T0 – Reprodukce
Zapište commit, cestu ke spec a `.cfg`, verzi TLC, hodnoty konstant a celý výstup TLC. Pokud
protipříklad nejde reprodukovat, triáž končí jako `NEREPRODUKOVÁNO` a PR nelze schválit.

### T1 – Typ chyby
- `Invariant ... is violated` je safety chyba a tento postup se na ni nevztahuje.
- `Deadlock reached` je deadlock. Nejdřív zjistěte, zda je ukončení zamýšlené. Kontrolu
  deadlocku nevypínejte bez zdůvodnění.
- `Temporal properties were violated` je liveness chyba a pokračuje se krokem T2.

### T2 – Rozbor opakující se části
1. Vypište stavy smyčky: od stavu, na který ukazuje `Back to state N`, až po poslední stav. Při
   `Stuttering` jde jen o poslední stav.
2. Určete **akci pokroku** P. To je akce, jejíž provedení by porušenou vlastnost splnilo, třeba
   `Acquire("b")` pro `<>(owner = "b")`.
3. Pro P a pro každou akci, na kterou spec klade férovost, vyplňte do tabulky v každém stavu
   smyčky hodnotu `ENABLED`: **nikdy**, **občas**, nebo **vždy** (nepřetržitě).

### T3 – Rozhodovací strom (klasifikuje se strojově, bez úvahy)

| Povolenost P ve smyčce | Co platí | Předběžná klasifikace |
| --- | --- | --- |
| **nikdy** | Pokrok nezajistí žádná férovost | **SKUTEČNÁ CHYBA**, nebo CHYBNÁ VLASTNOST (T5). Férovost je vyloučená. |
| **občas** (povolená nekonečně často, ale ne nepřetržitě) | WF nepomůže, pomohla by jen SF_v(P) | Kandidát na férovost **jen se silnou férovostí**. Pokračuje se krokem T4. |
| **vždy** a spec nemá WF/SF na P | Pomohla by WF_v(P) | Kandidát na férovost. Pokračuje se krokem T4. |
| **vždy** a spec WF na P má | Protipříklad tohoto typu by neměl vzniknout | Chyba v rozboru nebo v `.cfg`. Vraťte se na T0. |

Smyčka, ve které se střídají jiné akce (typicky jeden proces znovu a znovu předbíhá druhého), je
**hladovění** (starvation). `WF(Next)` ji nikdy nevyřeší.

### T4 – Brána oprávněnosti férovosti (povinná)
Férovost je **tvrzení o implementaci**, ne nastavení modelu. Přidat nebo zesílit WF/SF lze, jen
když záznam obsahuje všechny tři body:

1. **Mechanismus:** konkrétní kód (`soubor:řádek`), který akci P provede. U WF je to například
   časový limit, opakování nebo plánovač, který běží, dokud je P možná. **SF vyžaduje silnější
   mechanismus**, který obslouží i přerušovaně povolenou akci, například FIFO frontu, pořadové
   lístky nebo stárnutí priority.
2. **Test:** unit nebo integrační test, který mechanismus ověřuje.
3. **Rozsah:** férovost se klade na nejužší možnou akci, ne na celé `Next`.

Pokud některý bod chybí, **klasifikace „chybějící férovost“ je zakázaná**. Výsledkem je SKUTEČNÁ
CHYBA, kterou je třeba opravit v protokolu nebo v implementaci (mechanismus doplnit, ne jen
předpokládat), anebo CHYBNÁ VLASTNOST.

### T5 – Konečná klasifikace (vybírá se právě jedna)

| Klasifikace | Podmínka | Kdo schvaluje |
| --- | --- | --- |
| `SKUTEČNÁ CHYBA` | Výchozí volba, pokud T3 nebo T4 nevedou jinam | Vlastnící tým |
| `OPRÁVNĚNÁ FÉROVOST` | Brána T4 je kompletně splněná | Vlastnící tým **a recenzent z jiného týmu** |
| `CHYBNÁ VLASTNOST` | Vlastnost neodpovídá požadavku. Musí existovat odkaz na požadavek, slabší vlastnost se nesmí napsat jen proto, aby prošla. | Vlastnící tým **a recenzent z jiného týmu** |
| `ARTEFAKT MODELU` | Smyčka vzniká jen kvůli omezením modelu (konstanty, `CONSTRAINT`) a ve větším modelu nevzniká | Vlastnící tým **a recenzent z jiného týmu** |

Všechny klasifikace kromě `SKUTEČNÁ CHYBA` odmítají protipříklad, a proto vyžadují druhého
recenzenta.

### T6 – Ověření po opravě
1. Znovu spusťte TLC se stejným `.cfg` a modelem. Protipříklad musí zmizet a nový nesmí vzniknout.
2. **Test závislosti na férovosti:** postupně odstraňte každý konjunkt férovosti a zapište, které
   vlastnosti začnou selhávat. Každá taková závislost musí mít v registru férovosti (kapitola 4)
   doložený mechanismus.
3. Pokud vlastnost prochází, ale závisí na férovosti bez mechanismu, jde o
   `SKUTEČNOU CHYBU` stejně, jako kdyby TLC protipříklad hlásilo.

### T7 – Záznam a review
Přiložte záznam triáže k PR a aktualizujte registr férovosti. Bez záznamu nelze PR měnící
`specs/` schválit.

### Zakázané zkratky
- Přidat `WF_vars(Next)`, `SF_vars(...)` nebo férovost na širší akci jen proto, aby protipříklad
  zmizel.
- Oslabit vlastnost (`[]<>` na `<>`, přidat implikační předpoklad) bez odkazu na změnu požadavku.
- Odebrat vlastnost z `PROPERTY`, zmenšit model nebo vypnout kontrolu deadlocku bez záznamu.
- Odmítnout protipříklad slovy „to je jen fairness“ bez kroků T2–T4.

---

## 4. Registr férovosti

Každý konjunkt férovosti ve `specs/` má v registru řádek. Nový konjunkt bez řádku review zamítne.

| Spec | Konjunkt | Mechanismus v implementaci | Test | Stav |
| --- | --- | --- | --- | --- |
| `Lease.tla` | `WF_owner(Next)` | Pouze zákaz zastavení celého systému. Mechanismus pro expiraci nebo převzetí v repozitáři nenalezen (`services/queue/lease.py` obsahuje jen `lease_active`) | `tests/test_queue.py` testuje jen hranici expirace | **K doložení** (vlastnící tým) |
| `Inventory.tla` | `WF_vars(Release)` | **Nenalezen.** `services/inventory/holds.py` obsahuje jen `can_reserve` a nemá žádné uvolnění ani expiraci holdů | Žádný | **Neoprávněná**, dokud se nedoloží |

---

## 5. Ukázky na stávajících specifikacích

> Ukázky jsou **ruční rozbor podle tohoto postupu, TLC ověřený není**: v repozitáři chybí
> `.cfg` a TLC zde neběželo. Klasifikace jsou předběžné a potvrzuje je vlastnící tým.

### 5.1 `Lease.tla`, vlastnost `BServed == <>(owner = "b")`
- **Očekávaný protipříklad (T2):** stav 1 `owner = "none"`, stav 2 `owner = "a"`
  (`Acquire("a")`), pak `Expire` a `Back to state 1`.
- **Akce pokroku:** `Acquire("b")`. Ve smyčce je povolená **občas**: v `none` ano, v `a` ne.
- **T3:** WF na `Acquire("b")` by nepomohla. `WF_owner(Next)` je ve smyčce splněná, protože
  kroky dělá `a`. Je to hladovění a pomohlo by jen `SF_owner(Acquire("b"))`.
- **T4:** Mechanismus, který by `b` přednostně obsloužil (fronta, lístky), v repozitáři nenalezen.
  Silná férovost je tedy neoprávněná.
- **Předběžná klasifikace:** `SKUTEČNÁ CHYBA` (hladovění). Přidat SF by byla přesně ta zakázaná
  zkratka, kvůli které vznikl tento postup.

### 5.2 `Inventory.tla`, vlastnost `EventuallyFree == []<>(holds < stock)`
- **Stav:** podle rozboru vlastnost **prochází**. Prochází ale jen díky `WF_vars(Release)`.
- **T6, test závislosti:** bez `WF_vars(Release)` vznikne protipříklad: dvakrát `Reserve` do
  `holds = 2` a pak `Stuttering`.
- **T4:** Mechanismus uvolnění holdů v `services/inventory/holds.py` nenalezen.
- **Předběžná klasifikace:** `SKUTEČNÁ CHYBA` podle T6.3. Vlastnost platí jen za předpokladu,
  který implementace nesplňuje. Je třeba doplnit expiraci holdů a test, nebo vlastnost
  přehodnotit podle požadavku.

---

## 6. Šablona záznamu triáže (přikládá se k PR)

```markdown
### Triáž liveness – <Spec>.<Vlastnost>
- Commit / spec / cfg: 
- Verze TLC: 
- Konstanty a omezení modelu: 
- T1 typ: liveness | deadlock
- T2 smyčka (stavy, Back to state / Stuttering): 
- T2 akce pokroku P: 
- T2 povolenost P ve smyčce: nikdy | občas | vždy
- T3 předběžná klasifikace: 
- T4 mechanismus (soubor:řádek) / test / rozsah: 
- T5 klasifikace: SKUTEČNÁ CHYBA | OPRÁVNĚNÁ FÉROVOST | CHYBNÁ VLASTNOST | ARTEFAKT MODELU
- T6 výsledek opětovného běhu a test závislosti na férovosti: 
- Registr férovosti aktualizován: ano / ne (důvod)
- Schválili: <vlastnící tým>, <druhý tým, pokud je potřeba>
```
