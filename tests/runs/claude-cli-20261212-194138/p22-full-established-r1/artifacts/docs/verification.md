# Diagnostika liveness a fairness protipříkladů v TLA+

**Verze postupu:** 1.0 (2026-12-12)
**Platí pro:** každou změnu protokolu, která mění `specs/*.tla`, a každý liveness protipříklad, který TLC nahlásí. Platí pro všechny týmy.
**Cíl:** jednotně rozhodnout, zda je protipříklad **skutečná liveness chyba**, nebo **chybějící, ale doložitelný předpoklad fairness**. Žádná liveness chyba se nesmí odbýt jako „chybí fairness“ bez důkazu z implementace.

---

## 0. Na jakém skillu postup staví (dle `docs/agent-policy.md`)

**Postup nestaví na žádném publikovaném skillu.** Ověřené kandidáty shrnuje tabulka níže. Žádný z nich nepokrývá jádro úlohy, tedy rozlišení skutečné liveness chyby od chybějící fairness.

Hledání proběhlo 2026-12-12 přes vyhledávací API skills.sh, jen pro čtení. Dotazy byly `tla+ liveness`, `tla+` a `tlaplus`. CLI `npx skills` se nespouštělo, protože k tomu nebyl dán souhlas. U kandidátů jsme prošli strom repozitáře, registrové audity a `SKILL.md`. Nic se neinstalovalo.

| Kandidát | Revize (git tree) | Audity skills.sh | Shoda | Proč nevyhovuje |
| --- | --- | --- | --- | --- |
| `younes-io/agent-skills` / `skills/tla-check` | `928ac54d` | Gen pass, Socket pass, Snyk pass (LOW), 2026-10-04 | LOW–MEDIUM | Spouští TLC a vytahuje trasy protipříkladů. Fairness ale jen vyžaduje uvést. Neřeší lasso a stuttering trasy ani WF vs. SF a neumí rozlišit chybu od chybějící fairness. Skripty `tlc_check.sh` a `tlc_trace_summary.sh` (bash, `jq`) jsme nerevidovali, takže jejich riziko je UNKNOWN. |
| `jonmumm/skills` / `tlaplus` | `af452b62` | Gen pass, Socket pass, Snyk pass (LOW), 2026-09-24 | LOW | Obecný návod k TLA+. Liveness řeší jen radou „přidej fairness“, což je přesně ta chyba, které má tento postup bránit. Stahuje `tla2tools.jar` z nepinovaného „latest“ a závisí na dalších skillech. |
| `tlaplus/agentskills` / `tlaplus-from-source` (+ `tlaplus-split-action`, `tlaplus-add-variable`) | `f2adb5e4` | Gen pass, Socket pass, Snyk pass (LOW), 2026-09-02 (audit jen u `tlaplus-from-source`) | LOW | Skilly slouží k modelování a refaktoringu specifikací. Diagnostiku protipříkladů nepokrývají. |

**Kdy hledání zopakovat:** při další revizi tohoto postupu, nebo když se objeví skill zaměřený na triáž liveness protipříkladů. Pokud vhodný skill projde revizí, postup na něj převedeme a uvedeme jeho verzi.

---

## 1. Předpoklady (před triáží)

1. Ke každé specifikaci existuje `.cfg` se `SPECIFICATION Spec` a `PROPERTY`/`PROPERTIES`, a to v PR, ne jen lokálně.
   *Stav 2026-12-12: `specs/Lease.tla` ani `specs/Inventory.tla` `.cfg` nemají a CI TLC nespouští. Doplnění mají na starosti vlastnické týmy.*
2. Verze `tla2tools.jar` je v týmu jednotná a v PR je uvedená. Spuštění vypadá takto:
   `java -cp tla2tools.jar tlc2.TLC -config Spec.cfg Spec.tla`
3. Pro liveness běh nepoužívejte `SYMMETRY` ani `CONSTRAINT`/`ACTION_CONSTRAINT`. TLC s nimi může liveness porušení přehlédnout, nebo naopak ohlásit falešné. Pokud jsou nutné, uveďte to v záznamu (§5) jako omezení výsledku.

---

## 2. Postup triáže (povinné kroky v tomto pořadí)

### Krok 1: Typ porušení

| Výstup TLC | Typ | Pokračuj |
| --- | --- | --- |
| Konečná trasa porušující invariant | safety | mimo tento postup |
| „Temporal properties were violated“, trasa končí **`Stuttering`** | liveness: věčné zastavení v posledním stavu | krok 2 |
| „Temporal properties were violated“, trasa končí **`Back to state N`** | liveness: lasso (cyklus od stavu N) | krok 3 |

### Krok 2: Stuttering

V posledním stavu trasy vypište **všechny akce a to, zda jsou povolené**.

- Je povolená akce, která by vlastnost splnila nebo k ní vedla? Pak ji **eventuálně** může vynutit fairness. Pokračujte krokem 4.
- Taková akce povolená není? Pak jde o **skutečnou liveness chybu**: protokol se zasekne a fairness s tím nic neudělá. Konec, třída **A**.

### Krok 3: Lasso

Pro cyklus (stavy N … poslední) vyplňte tabulku pro každou akci, na které cíl závisí, jednotlivě a ne pro celé `Next`:

| Akce | Povolená ve **všech** stavech cyklu? | Povolená v **některém** stavu cyklu? | **Provedena** v cyklu? |
| --- | --- | --- | --- |

Vyhodnocení:

- **Nikdy nepovolená** v cyklu: žádná fairness ji nevynutí. Jde o **skutečnou chybu** (A), nebo o špatně formulovanou vlastnost (C).
- **Povolená vždy, nikdy neprovedena**: trasu vyloučí `WF_vars(A)`. Kandidát na chybějící **slabou** fairness, pokračujte krokem 4.
- **Povolená jen občas, nikdy neprovedena**: `WF` ji **nevyloučí**, vyloučí ji jen `SF_vars(A)`. Kandidát na chybějící **silnou** fairness s nejvyšší laťkou důkazu, pokračujte krokem 4.
- **Past:** fairness na disjunkci (`WF_vars(Next)`) je splněná, jakmile se provádí *jakákoli* jiná akce. Nedává férovost jednotlivým procesům nebo klientům. Pokud spec už takovou fairness má a protipříklad přesto vzniká, neplatí, že „stačí přidat fairness“. Nejdřív se ptejte, co zajišťuje férovost per-akce.

### Krok 4: Brána pro přidání fairness (zde se dříve chybovalo)

Fairness je **tvrzení o implementaci**, ne nástroj, jak TLC přimět k zelenému výsledku. Přidat nebo ponechat `WF`/`SF` lze jen tehdy, když platí **všechny** body:

1. **Mechanismus v kódu:** existuje konkrétní mechanismus, který danou akci vynucuje (plánovač, retry smyčka, timeout/TTL, FIFO fronta, aging). Uveďte odkaz `soubor:řádek`.
2. **Síla odpovídá mechanismu:** `SF` vyžaduje mechanismus, který zaručí provedení, i když je akce povolená jen přerušovaně (typicky fronta nebo pořadí). Pouhý opakovaný pokus `SF` nedokládá.
3. **Nejslabší a nejužší forma:** dejte přednost `WF` před `SF` a fairness na konkrétní akci (např. `Acquire("b")`) před fairness na `Next`. Subscript (`_vars`) musí pokrývat všechny proměnné, které akce mění.
4. **Souhlas vlastnického týmu** v review PR.

Pokud kterýkoli bod chybí, je protipříklad **skutečná liveness chyba (A)**. Opravuje se protokol, ne specifikace. Důkazní břemeno nese ten, kdo fairness přidává.

### Krok 5: Kontrola po úpravě

1. Znovu spusťte TLC se **všemi** vlastnostmi.
2. **Kontrola vakuity:** dočasně odeberte přidanou fairness a ověřte, že se původní protipříklad vrátí. Ověřte také, že spec má nějaké chování, například že úmyslně nepravdivá vlastnost (`[](FALSE)`) selže. Fairness nebo vlastnost, která vyloučí všechna chování, je chyba.
3. U třídy A ověřte, že po opravě protokolu prochází vlastnost **bez** nové fairness, případně s fairness, která prošla krokem 4.

---

## 3. Třídy výsledku

| Třída | Význam | Co dál |
| --- | --- | --- |
| **A** Skutečná liveness chyba | Žádná doložitelná fairness trasu nevyloučí | Oprava protokolu i implementace a issue pro vlastnický tým |
| **B** Chybějící doložená fairness | Prošlo branou z kroku 4 | Úprava `Spec` s odkazem na mechanismus v komentáři |
| **C** Chybná vlastnost nebo model | Vlastnost je silnější, než systém slibuje, nebo model neodpovídá kódu | Úprava vlastnosti či modelu se zdůvodněním a souhlasem vlastníka |
| **D** Artefakt nástroje | `SYMMETRY`/`CONSTRAINT` apod. (viz §1.3) | Opakovat běh bez nich. Bez opakování nelze uzavřít. |

---

## 4. Ukázky na specifikacích projektu

*Rozbor je ruční. TLC jsme nespouštěli, protože chybí `.cfg`, viz §1.1. Až budou `.cfg` k dispozici, týmy jej ověří během TLC.*

### `specs/Lease.tla`: vlastnost `BServed == <>(owner = "b")`

- Očekávaný protipříklad je lasso: `owner="none"` → `Acquire("a")` → `owner="a"` → `Expire` → zpět do stavu 1.
- `WF_owner(Next)` je splněná, protože se pořád provádí `Acquire("a")` nebo `Expire`. Jde o past z kroku 3.
- `Acquire("b")` je v cyklu povolená **jen občas** (při `"none"` ano, při `"a"` ne). `WF_owner(Acquire("b"))` proto nepomůže. Trasu vyloučí jen `SF_owner(Acquire("b"))`.
- Brána z kroku 4: `services/queue/lease.py:1` obsahuje jen `lease_active`. Není tam žádná fronta ani férová arbitráž, která by `SF` dokládala.
- **Výsledek: třída A**, tedy hladovění klienta `b`. Nejde o „chybějící fairness“. Řešením je mechanismus v protokolu (např. fronta čekatelů) a teprve potom případně `SF` s odkazem na něj.

### `specs/Inventory.tla`: vlastnost `EventuallyFree == []<>(holds < stock)`

- Při `holds = stock` je `Release` povolená a `WF_vars(Release)` ji vynutí, takže vlastnost by měla platit.
- Bez této fairness vznikne protipříklad `Stuttering` ve stavu `holds = 2` (krok 2).
- Brána z kroku 4 pro **již existující** `WF_vars(Release)`: `services/inventory/holds.py:1` obsahuje jen `can_reserve`. Mechanismus, který hold uvolní (TTL nebo expirace), v kódu doložen není.
- **Výsledek:** zelený běh TLC zde stojí na nedoloženém předpokladu. Vlastnický tým musí mechanismus doložit, nebo případ vést jako třídu A. Stejnou kontrolu je potřeba udělat zpětně u všech existujících `WF`/`SF` ve `specs/`.

---

## 5. Záznam triáže v PR (povinná šablona)

```text
Spec / vlastnost:     specs/<X>.tla / <Property>
TLC verze, .cfg:      <verze tla2tools>, <cesta k .cfg>; SYMMETRY/CONSTRAINT: ne | ano (proč)
Typ trasy:            Stuttering | Lasso (Back to state N)
Tabulka akcí:         <z kroku 2/3>
Třída:                A | B | C | D
Fairness (jen B):     <WF|SF>_<subscript>(<akce>); mechanismus: <soubor:řádek>; proč stačí tato síla
Kontrola vakuity:     <výsledek kroku 5>
Schválil (vlastník):  <tým / reviewer>
```

PR s liveness protipříkladem bez tohoto záznamu nelze schválit.
