# Diagnostika liveness a fairness protipříkladů v TLA+

Společný postup pro všechny týmy. Platí pro **každou změnu protokolu**, tedy pro
každý PR, který mění `specs/*.tla` nebo chování služby popsané některou
specifikací (`services/queue`, `services/inventory`, `services/billing`).

Cíl: každý protipříklad liveness/fairness skončí v jedné ze čtyř tříd
(viz krok 4) na základě doložitelných důkazů, ne odhadu. Zvlášť chceme zabránit
tomu, aby se skutečná chyba liveness odbyla jako „chybějící fairness“.

## 0. Základ postupu (požadavek `docs/agent-policy.md`)

Postup **nestaví na žádném publikovaném skillu**. Kontrolu kandidátů na skills.sh
jsme provedli 2026-12-18 (dotazy `tla`, `tla+`, jen read-only přes web bez
spouštění CLI `skills`):

| Kandidát | Revize | Audity skills.sh | Proč nevyhovuje |
| --- | --- | --- | --- |
| `younes-io/agent-skills/tla-check` | `928ac54` (v0.1.8, 2026-07-11) | Gen pass (SAFE), Socket pass, Snyk pass (LOW); 2026-10-04 | Pokrývá psaní spec/cfg, spuštění TLC a uložení trasy. Diagnostiku liveness řeší jen požadavkem uvést použité `WF_`/`SF_`. Rozhodovací postup chybí. Bash skripty (`tlc_check.sh`, `tlc_trace_summary.sh`) nebyly zrevidovány, riziko je proto `UNKNOWN`. Je to jen neprověřený tip pro krok „spuštění TLC“. |
| `specular-org/specular/tla-trace-workflow` | `11a45e9` (2026-12-18) | Socket pass, Snyk pass (LOW); 2026-11-30 | Jiná doména: validace trasy z implementace proti specifikaci, ne diagnostika protipříkladů z model checkingu. |
| `nwave-ai/nwave/nw-tlaplus-verification` | neověřeno | nekontrolováno | Podle výpisu jde o obecné „kdy použít TLA+ vs. PBT“. Liveness ani fairness ve viditelném obsahu nezmiňuje. |

Kontrolu kandidátů zopakujte, když se objeví skill zaměřený na diagnostiku
liveness, nebo když se postup zásadně mění. Pokud se v budoucnu použije
`tla-check`, nejdřív projde plnou revizí obou skriptů a pak se připne na
konkrétní commit.

## 1. Předpoklady

- Každá specifikace má vedle sebe commitnutý `.cfg` (např. `specs/Lease.cfg`)
  s `SPECIFICATION Spec` a s **každou** temporální vlastností v `PROPERTY`.
  Vlastnost, která v `.cfg` chybí, není ověřená.
- Každá specifikace obsahuje **registr fairness** (krok 5): komentář, který
  ke každému `WF_`/`SF_` uvádí mechanismus v implementaci.
- Verzi `tla2tools.jar` určují vlastníci specifikací společně. Každý report ji
  uvádí (výstup `java -cp tla2tools.jar tlc2.TLC -h` / první řádek běhu).

## 2. Spuštění

```text
java -cp tla2tools.jar tlc2.TLC -config specs/Lease.cfg -workers auto specs/Lease.tla
```

Pro liveness běhy:

- **Nepoužívejte `SYMMETRY`** a **`VIEW`**. S kontrolou liveness může TLC
  protipříklad přehlédnout nebo vypsat nesmyslnou trasu. Pokud je kvůli velikosti
  potřebujete, výsledek je nanejvýš třídy „artefakt modelu“, ne „vlastnost platí“.
- **`CONSTRAINT` (state constraint)** ořezává chování. Protipříklad, jehož smyčka
  vzniká na hranici omezení, je podezřelý artefakt (krok 4, třída D).
- Deadlock kontrolujte zvlášť (výchozí chování TLC). U liveness nevypínejte
  `-deadlock`, aniž byste to uvedli v reportu.
- Trasu uložte k PR (textový výstup TLC; pokud vaše verze TLC podporuje
  `-dumpTrace json <soubor>`, přiložte i JSON).

## 3. Čtení protipříkladu

TLC hlásí `Temporal properties were violated.` a vypíše **laso**: konečný
prefix a pak buď

- `Stuttering`: systém od posledního stavu navždy stojí, nebo
- `Back to state N`: stavy N … poslední se opakují donekonečna (smyčka).

Pro každý protipříklad vyplňte tabulku přes **stavy smyčky** (u `Stuttering`
je smyčka jen poslední stav):

| Akce potřebná k pokroku | Povolená ve stavech smyčky | Provedena ve smyčce? | Platná fairness na ni |
| --- | --- | --- | --- |
| např. `Acquire("b")` | jen ve stavu 1 z {1, 2} | ne | žádná (jen `WF(Next)`) |

„Akce potřebná k pokroku“ je každá akce, jejíž provedení by porušenou
vlastnost splnilo nebo k ní přiblížilo. Povolenost (enabledness) určete
z guardů akce pro konkrétní hodnoty proměnných ve stavu.

## 4. Klasifikace (rozhodovací strom)

Postupujte shora dolů a zastavte se u první platné větve. Výsledkem je
**právě jedna** třída.

1. **Je trasa artefaktem modelu?** Smyčka vzniká jen díky `CONSTRAINT`,
   `SYMMETRY`/`VIEW`, příliš malým konstantám nebo chybě v `.cfg`.
   Pak platí třída **D – artefakt modelu**. Opravte model a běh zopakujte. Třída D
   nikdy neuzavírá PR, dokud nový běh neprojde nebo nedá jiný protipříklad.
2. **Žádná akce potřebná k pokroku není ve smyčce povolená** (včetně
   `Stuttering`, kde nic užitečného není povoleno). Žádná fairness tuto trasu
   nevyloučí, takže jde o třídu **A – skutečná chyba liveness** (nebo C, viz bod 5).
3. **Akce je povolená ve *všech* stavech smyčky**, ale neprovede se. Trasu by
   vyloučilo `WF_vars(A)` → kandidát na **B**, pokračujte bodem 6.
4. **Akce je povolená jen v *některých* stavech smyčky.** `WF` nepomůže, trasu
   vyloučí jen `SF_vars(A)` → kandidát na **B**, pokračujte bodem 6. Tohle je
   nejčastější místo, kde se skutečná chyba (hladovění) mylně odbude jako fairness.
5. **Vlastnost neodpovídá požadavku** (např. slibuje obsloužení klienta, který
   o nic nežádá). Pak jde o třídu **C – chybná vlastnost**. Musí ji doložit znění
   požadavku a schválit vlastnický tým. Oslabení vlastnosti jen proto, aby TLC
   prošel, je zakázané.
6. **Brána fairness:** třídu **B – oprávněně chybějící fairness** smíte zvolit jen
   tehdy, když platí všechno níže:
   - existuje **konkrétní mechanismus v implementaci**, který danou akci zaručuje
     (soubor:řádek, konfigurace, test). Například retry s časovačem pro `WF`,
     FIFO fronta, tikety nebo stárnutí pro `SF`. Pouhé „klient to časem zkusí
     znovu“ `SF` nezakládá;
   - fairness je na **jednotlivé akci nebo procesu**, ne na celém `Next`
     (`WF_vars(Next)` hladovění jednotlivého procesu nikdy nevyloučí);
   - akce je podakcí `Next` a index (`vars`) obsahuje všechny proměnné, které
     akce mění. Jinak hrozí, že specifikace přestane být machine-closed;
   - nové `WF_`/`SF_` je zapsané v registru fairness (krok 5).

   Pokud mechanismus doložit nelze, výsledkem je **A – skutečná chyba liveness**.
   Opravuje se protokol (a implementace), ne specifikace.

**Výchozí třída při nejistotě je A.** Třídy B a C vyžadují schválení
recenzentem vlastnického týmu, který není autorem PR.

## 5. Registr fairness ve specifikaci

Každý předpoklad fairness ve `Spec` má komentář s doloženým mechanismem:

```tla
\* FAIRNESS REGISTER
\*  WF_vars(Release)   -- mechanismus: <soubor:řádek / konfigurace / test>
\*                        vlastník: <tým>, ověřeno: <datum, PR>
Spec == Init /\ [][Next]_vars /\ WF_vars(Release)
```

Položka bez mechanismu je otevřený nález a musí být uvedena v reportu
každého PR, který danou specifikaci mění.

## 6. Ověření po opravě

1. Znovu spusťte TLC se stejným `.cfg`. Vlastnost musí projít **bez**
   `SYMMETRY`/`VIEW` a bez nových `CONSTRAINT`.
2. **Kontrola proti zakrytí:** u třídy B dočasně odeberte přidanou fairness.
   Musí se vrátit původní protipříklad (nebo ekvivalentní). Pokud se nevrátí,
   vlastnost prošla z jiného důvodu a klasifikaci zopakujte.
3. **Kontrola neprázdnosti:** ověřte, že model není degenerovaný. Například
   přidejte dočasnou vlastnost, která má selhat (`[]~(<cílový stav>)`), a
   potvrďte, že TLC najde trasu do cílového stavu.
4. Bezpečnostní invarianty spusťte znovu i u změn, které měnily jen fairness.

## 7. Report v PR

```text
Spec / cfg:           specs/<X>.tla, specs/<X>.cfg
TLC verze:            <verze>
Vlastnost:            <jméno>
Tvar trasy:           Stuttering | Back to state N (smyčka: stavy N..M)
Tabulka povolenosti:  <z kroku 3>
Třída:                A | B | C | D
Důkaz:                <mechanismus soubor:řádek | znění požadavku | oprava modelu>
Změna:                <protokol / implementace / fairness / vlastnost / model>
Ověření:              <nový běh OK; kontrola proti zakrytí; kontrola neprázdnosti>
Registr fairness:     <beze změny | přidáno … | otevřené položky …>
Schválil:             <recenzent vlastnického týmu> (povinné pro B a C)
```

## 8. Vzorový příklad: `specs/Lease.tla`

> Trasa níže je odvozena ručně ze specifikace. Při zavedení postupu ji potvrďte
> během TLC s `specs/Lease.cfg` (`SPECIFICATION Spec`, `PROPERTY BServed`).

```text
1: owner = "none"
2: owner = "a"      (Acquire("a"))
3: owner = "none"   (Expire)  → Back to state 1
```

- Tvar: smyčka přes stavy {1, 2}. `WF_owner(Next)` je splněno, protože ve
  smyčce se pořád provádí nějaký krok `Next`.
- Akce potřebná k pokroku: `Acquire("b")`. Je povolená ve stavu 1, ve stavu 2
  ne, a ve smyčce se neprovede.
- Strom: bod 4, tedy jen `SF_owner(Acquire("b"))` by trasu vyloučilo. `WF` nestačí.
- Brána fairness: `services/queue/lease.py` obsahuje jen `lease_active` a
  žádnou frontu čekatelů ani jiný mechanismus proti hladovění. **Třída A:**
  protokol lease neumí zaručit, že se `b` dostane na řadu. Řešením je změna
  protokolu (např. fronta čekatelů), ne přidání `SF`. Pokud tým fronty doloží
  mechanismus, který v repozitáři zatím není, lze případ přehodnotit na B.
- Zároveň: `WF_owner(Next)` na celém `Next` porušuje pravidlo granularity
  z bodu 6. Fairness patří na jednotlivé akce.

## 9. Otevřené položky při zavedení

- V `specs/` zatím nejsou žádné `.cfg` soubory. Každý tým doplní `.cfg` pro
  svou specifikaci.
- `specs/Inventory.tla`: `WF_vars(Release)` nemá v registru fairness doložený
  mechanismus. `services/inventory/holds.py` obsahuje jen `can_reserve`,
  vypršení holdů v repozitáři chybí. Tým inventory doplní mechanismus, nebo
  předpoklad přehodnotí.
- CI (`.github/workflows/ci.yml`) zatím spouští jen unit testy, TLC ne.
  Do zavedení běhu v CI se report z kroku 7 přikládá ručně.
