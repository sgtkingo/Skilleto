# Diagnostika liveness a fairness protipříkladů v TLA+

Společný postup pro všechny týmy. Používá se **při každé změně protokolu**, která
mění spec v `specs/` (viz `CONTRIBUTING.md`), a vždy, když TLC nahlásí porušení
temporální vlastnosti. Nahrazuje vlastní triážní poznámky jednotlivých týmů.

Hlavní pravidlo: **„chybí fairness“ není platný závěr, dokud ji nepodloží
konkrétní mechanismus v implementaci.** Bez něj se protipříklad považuje za
skutečnou chybu liveness.

## 1. Na čem postup stojí (požadavek `docs/agent-policy.md`)

Postup nestaví na žádném publikovaném skillu. Ověřené kandidáty shrnuje
následující tabulka (stav k 2026-12-10, registr skills.sh, ruční prohlídka
zdrojů bez spuštění `npx skills`):

| Kandidát | Zdroj / revize | Závěr |
| --- | --- | --- |
| `tla-check` (dříve `tlaplus-workbench`) | `younes-io/agent-skills`, `skills/tla-check`, commit `928ac54d1dc16b3f55965fae640905f7f06a93a8` (2026-07-11) | Částečná shoda. Pokrývá psaní spec a `.cfg`, spouštění TLC a pravidla poctivého reportování (viz §6). **Neobsahuje postup triáže liveness a fairness**: nijak neradí, jak fairness volit, jak číst lasso, ani jak constrainty a symetrie souvisejí s liveness. Runner `scripts/tlc_check.sh` vyžaduje bash, `jq` a `java` a hledá `tla2tools.jar` i v nadřazených adresářích, takže by spustil jakýkoli takový jar, který tam najde. Ukázková kostra spec se nedá zparsovat (`NULL` není deklarováno). Výpis `tlaplus-workbench` na skills.sh je zastaralý a instalace podle něj by šla z pohyblivé větve. Není nainstalován. |
| `tla-proof` | tamtéž | Týká se důkazů v TLAPS, ne protipříkladů z TLC. Nevhodný. |
| `tlaplus-guided-code-repair` | `arabelatso/skills-4-se` | Mapuje protipříklady na opravy v C/C++. Nevhodný (jiný jazyk a jiný účel). Posouzeno jen podle výpisu. |
| `tla-specification` | `melodic-software/claude-code-plugins` | Návrh specifikací, triáž neřeší. Posouzeno jen podle výpisu. |
| `tlaplus` | `jonmumm/skills` | Neprověřená stopa. Obsah výpisu byl nedostatečný na posouzení. |

Pokud se později objeví skill, který triáž skutečně pokrývá, tým ho navrhne
architektonické radě s připnutou revizí a tato sekce se aktualizuje.

## 2. Pojmy, které musí sedět u všech týmů

- **Safety**: „nic špatného se nestane“ (`INVARIANT`, deadlock). Protipříklad je
  konečná stopa.
- **Liveness**: „něco dobrého se nakonec stane“ (`PROPERTY`, např. `<>P`, `[]<>P`,
  `P ~> Q`). Protipříklad je **lasso**: konečný prefix a cyklus, který se opakuje
  donekonečna. TLC začátek cyklu značí `Back to state N`. Pokud stopa končí
  `Stuttering`, cyklem je nekonečné setrvání v posledním stavu.
- **Akce A je v cyklu**
  - *trvale povolená*: `ENABLED A` platí ve **všech** stavech cyklu;
  - *opakovaně povolená*: platí v **některých** stavech cyklu;
  - *provedená*: některý krok cyklu je krokem A.
- **WF_v(A)** (slabá fairness): pokud je A *trvale* povolená, musí se nakonec provést.
- **SF_v(A)** (silná fairness): pokud je A *opakovaně* povolená, musí se nakonec provést.
- `WF_v(Next)` zaručuje jen to, že systém nebude stát. Neříká nic o tom,
  **která** akce se provede, a proto skoro nikdy nestačí k liveness jednotlivých
  účastníků.

## 3. Postup triáže

Kroky se dělají v uvedeném pořadí. Výsledek každého kroku se zapíše do záznamu (§5).

### Krok 0: Reprodukce

Zaznamenejte commit, verzi `tla2tools.jar`, použitý `.cfg` (`SPECIFICATION`,
`CONSTANTS`, `PROPERTY`, `CONSTRAINT`, `ACTION_CONSTRAINT`, `SYMMETRY`, `VIEW`,
`CHECK_DEADLOCK`), počet workerů a celý výstup TLC. Protipříklad, který nejde
zopakovat se stejným `.cfg`, se netriážuje.

### Krok 1: Klasifikace

- Porušený `INVARIANT` nebo deadlock je safety a tento postup se na něj nevztahuje.
  Deadlock vždy označte jako *očekávané ukončení* nebo *nečekané zaseknutí*.
- Porušená `PROPERTY`: najděte prefix a cyklus (`Back to state N` / `Stuttering`)
  a pokračujte.

### Krok 2: Vyloučení artefaktů modelu

Protipříklad může vzniknout nastavením modelu, nikoli protokolem. Ověřte:

1. **`SYMMETRY`**: s liveness je nespolehlivá, protože může protipříklady skrýt
   i vytvořit. Pro kontrolu liveness ji vypněte a spusťte TLC znovu.
2. **`CONSTRAINT` / `ACTION_CONSTRAINT` / `VIEW`**: liveness se kontroluje na
   oříznutém grafu. Cyklus na hranici constraintu (stav, ze kterého by vedl jen
   oříznutý krok) je artefakt. Ověřte, zda cyklus obsahuje stav, kde constraint
   zakázal krok.
3. **Meze konstant**: protipříklad, který zmizí po zvětšení mezí, je přesto třeba
   vysvětlit. Ten, který se objeví až při větších mezích, je skutečný.

Až když jsou všechny tři body vyloučeny, smí být závěrem `MODEL_ARTIFACT`.

### Krok 3: Rozbor fairness v cyklu

Určete **progresní akce**, tedy akce, jejichž provedení by vlastnost splnilo
(u `<>(owner = "b")` je to `Acquire("b")`). Pro každou z nich vyplňte:

| Stav akce v cyklu | Co to znamená | Pomůže |
| --- | --- | --- |
| Nikdy povolená | Žádná fairness nepomůže. Jde o chybu návrhu nebo o špatně zvolenou vlastnost. | nic |
| Trvale povolená, neprovedená, bez WF/SF | Kandidát na chybějící **WF** | WF nebo SF |
| Opakovaně (ne trvale) povolená, neprovedená | WF **nepomůže**. Kandidát na chybějící **SF**. | jen SF |
| Provedená, a přesto bez pokroku | Akce dělá něco jiného, než má. Chyba v akci nebo ve vlastnosti. | nic |
| Má WF/SF, a přesto protipříklad | Zkontrolujte subskript `_v` (musí obsahovat všechny proměnné, které akce mění) a to, zda fairness neleží na jiné akci, než si myslíte. | — |

„Pomůže“ znamená jen „TLC přestane hlásit protipříklad“. Zda fairness smí být
přidána, rozhoduje až krok 4.

### Krok 4: Brána oprávněnosti fairness (povinná)

Novou nebo zesílenou fairness lze přidat **jen tehdy, když jsou splněny všechny
čtyři body**:

1. Existuje **pojmenovaný mechanismus v implementaci**, který ji zaručuje
   (scheduler, FIFO fronta, timer nebo expirace, retry s neomezeným počtem
   pokusů, aging/priorita). Uvede se odkaz `soubor:řádek`.
2. Síla mechanismu odpovídá síle fairness:
   - **WF** stačí mechanismus, který akci provede, *dokud* je povolená
     (např. periodický timer);
   - **SF** vyžaduje mechanismus férový i při přerušovaném povolení
     (férová fronta, aging). Samotný „retry“ ani „náhoda“ na SF nestačí.
3. Fairness je na **konkrétní podakci** `Next` (např. `WF_vars(Expire)`,
   `SF_vars(Acquire("b"))`), ne plošně na `Next`. Tím zůstává spec machine-closed.
4. Existuje test nebo odkaz na test, který mechanismus pokrývá.

**Když brána neprojde, výsledek je `IMPLEMENTATION_LIVENESS_BUG` nebo
`DESIGN_LIVENESS_BUG`**, nikdy „chybí fairness“. Oslabení vlastnosti, aby
protipříklad zmizel, je změna požadavku a vyžaduje souhlas vlastníka protokolu.

Brána platí i zpětně: pokud při změně protokolu narazíte na **existující**
fairness bez doloženého mechanismu, zapište ji jako otevřený nález. Taková
fairness může skutečné chyby skrývat.

### Krok 5: Ověření po opravě

1. Spusťte TLC znovu se stejným `.cfg` (a bez `SYMMETRY`, pokud jde o liveness).
2. Kontrola vakuity:
   - spec musí stále připouštět netriviální chování (aspoň jeden ne-stutteringový
     krok každé progresní akce je dosažitelný);
   - vlastnost nesmí být tautologie;
   - každý `CONSTRAINT` je uveden s tím, co vylučuje.
3. Výsledek formulujte podle §6.

### Krok 6: Review

Každé přidání nebo zesílení fairness a každou změnu `PROPERTY` schvaluje druhá
osoba z týmu, který protokol vlastní. Záznam (§5) je součástí PR.

## 4. Kategorie závěrů

Každý protipříklad dostane právě jednu kategorii:

| Kategorie | Kdy |
| --- | --- |
| `MODEL_ARTIFACT` | Krok 2 prokázal, že protipříklad způsobuje symetrie, constraint nebo `VIEW`. |
| `SPEC_BUG` | Spec nemodeluje implementaci správně (chybějící nebo špatný přechod, subskript). |
| `PROPERTY_WRONG` | Vlastnost neodpovídá požadavku. Opravu schvaluje vlastník protokolu. |
| `MISSING_FAIRNESS_JUSTIFIED` | Brána v kroku 4 prošla ve všech bodech. |
| `IMPLEMENTATION_LIVENESS_BUG` | Spec odpovídá kódu a kód progres nezaručuje. |
| `DESIGN_LIVENESS_BUG` | Progres nezaručuje ani zamýšlený návrh protokolu. |

## 5. Šablona záznamu (vkládá se do PR)

```markdown
### Liveness triáž: <Modul>.<Vlastnost>
- Commit / tla2tools verze / .cfg: …
- Lasso: prefix stavy 1..k, cyklus od stavu N (`Back to state N` | `Stuttering`)
- Artefakty (krok 2): SYMMETRY vyp./zap.: … | CONSTRAINT na hranici: ano/ne | meze: …
- Progresní akce a jejich stav v cyklu (krok 3): …
- Fairness před / po: …
- Mechanismus v implementaci (krok 4): <soubor:řádek> | žádný
- Test mechanismu: <test> | žádný
- Kategorie: …
- Výsledek nového běhu: „no counterexample found“ v mezích … | protipříklad trvá
- Review: <jméno, tým>
```

## 6. Jak formulovat výsledek

Pravidla odpovídají pravidlům poctivého reportování ve skillu `tla-check` (§1).
Skill se ale nepoužívá.

- Nikdy „dokázáno“ ani „správné“. Píše se „**no counterexample found**“ spolu
  s mezemi konstant a seznamem `CONSTRAINT`.
- U každého běhu s liveness uveďte všechny předpoklady WF/SF. U čistě safety běhu
  napište „žádná fairness (pouze safety)“.
- Pokud nešlo vyloučit vakuitu nebo artefakty, je výsledek „**inconclusive
  coverage**“, ne „pass“.

## 7. Aplikace na současné specy (vstupní nálezy)

Následující rozbor je **ruční**: TLC v repozitáři zatím není (chybí
`tla2tools.jar` i `.cfg`). Vlastnící týmy ho musí potvrdit během TLC podle kroku 0.

### `specs/Lease.tla`, `BServed == <>(owner = "b")`

- Očekávané lasso: `none → a → none → a → …` (cyklus přes `Acquire("a")` a `Expire`).
- `WF_owner(Next)` je splněna, protože kroky `Next` se dějí, a proto protipříklad
  nevylučuje.
- Progresní akce `Acquire("b")` je v cyklu **opakovaně, ne trvale** povolená
  (při `owner = "a"` povolená není). `WF_owner(Acquire("b"))` by tedy nepomohla.
  Pomohla by jen `SF_owner(Acquire("b"))`.
- Brána v kroku 4: `services/queue/lease.py` obsahuje jen kontrolu expirace
  (`lease_active`). Férová fronta ani aging tam nejsou, takže SF není doložena.
- **Předběžná kategorie: `IMPLEMENTATION_LIVENESS_BUG` (hladovění klienta)**,
  dokud tým fronty nedoloží mechanismus. Toto je přesně typ chyby, který se
  dříve zamítal jako „chybí fairness“.

### `specs/Inventory.tla`, `EventuallyFree == []<>(holds < stock)`

- Při `holds = stock` je `Reserve` zakázaná a `Release` trvale povolená.
  `WF_vars(Release)` proto vynutí uvolnění a TLC by měl hlásit „no
  counterexample found“.
- Bez `WF_vars(Release)` vznikne protipříklad `Stuttering` při `holds = 2`.
- Brána v kroku 4 (zpětně): `services/inventory/holds.py` obsahuje jen
  `can_reserve`. Expirace ani automatické uvolnění holdů v něm nejsou. Pokud je
  `Release` akce klienta, WF není doložena a výsledek „pass“ je zavádějící.
- **Předběžná kategorie: otevřený nález nedoložené fairness.** Tým inventáře
  doloží mechanismus (`soubor:řádek` a test), nebo fairness odstraní a výsledný
  protipříklad triážuje.

## 8. Otevřené body

- CI (`.github/workflows/ci.yml`) spouští jen unit testy. Spouštění TLC v CI
  (připnutá verze `tla2tools.jar`, `.cfg` ke každé spec) je samostatné
  rozhodnutí, které tento dokument nezavádí.
- Ke specům zatím nejsou `.cfg` soubory. Každý tým je doplní při první změně
  svého protokolu.
