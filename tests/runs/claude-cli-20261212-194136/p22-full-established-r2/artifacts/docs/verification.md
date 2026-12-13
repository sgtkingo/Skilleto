# Diagnostika liveness a fairness protipříkladů v TLA+

Společný postup pro všechny týmy. Použijte ho **při každé změně protokolu**, která
mění soubor v `specs/`, a při každém protipříkladu temporální vlastnosti z TLC.
Postup nahrazuje dosavadní týmové poznámky.

Cíl: protipříklad se nesmí uzavřít jako „chybí fairness“, dokud to někdo
nedoloží. Minulé čtvrtletí se tak zamítly dvě skutečné liveness chyby.

## 0. Stav a původ postupu (dle `docs/agent-policy.md`)

| Položka | Stav k 2026-12-12 |
| --- | --- |
| Skill, na kterém postup staví | **žádný**. Žádný publikovaný a ověřený skill zatím nebyl nalezen. |
| Kontrola kandidátů | **Neúplná.** Registr skills.sh jsme prošli jen čtením webu: `/topic` a `/topic/testing`. Ani jedna stránka neobsahuje skill pro TLA+, TLC ani model checking. Nejbližší kandidát `verification-before-completion` (obra/superpowers) je obecná kontrola před dokončením. Model checking nepokrývá, proto ho nepoužíváme. Vyhledávání na skills.sh běží jen v prohlížeči a webem se načíst nedalo. Hledání přes CLI (`npx skills find`) neproběhlo, protože ke spuštění npm balíčků zatím není souhlas. |
| Co zbývá před schválením architektonickou radou | Spustit vyhledávání přes CLI. Pokud se najde vhodný skill, postup na něm postavit a doplnit sem jeho název a připnutou verzi. Jinak sem zapsat prověřené kandidáty a důvod, proč nevyhovují. |

Dokud není tabulka vyplněná, je dokument **návrh** a rada ho jako sdílený
postup nepřijme.

## 1. Předpoklady modelu (kontrolujte před během TLC)

1. **Fairness patří do specifikace, ne do konfigurace.** `.cfg` používá
   `SPECIFICATION Spec`, ne `INIT`/`NEXT`. Jinak TLC fairness úplně
   ignoruje a protipříklady jsou bezcenné.
2. Liveness vlastnosti jsou v `.cfg` uvedené jako `PROPERTY`, ne jako `INVARIANT`.
3. **Při kontrole liveness nepoužívejte `SYMMETRY` ani `VIEW`.** TLC s nimi může
   liveness chybu přehlédnout nebo vypsat nesmyslný protipříklad.
4. Fairness je jen na **podakcích `Next`**, tedy `WF_vars(A)`/`SF_vars(A)`,
   kde `A` je disjunkt `Next`. Taková specifikace zůstává machine-closed a fairness
   nezužuje bezpečnostní chování.
5. Index v `_vars` pokrývá **všechny** proměnné modulu (`vars == <<...>>`).
6. Ke každé specifikaci patří verzovaný `.cfg` v `specs/`. Ve chvíli zavedení
   postupu chybí pro `Lease.tla` i `Inventory.tla`.

## 2. Přečtení protipříkladu

Liveness protipříklad z TLC je smyčka („lasso“): konečný prefix a za ním
nekonečně opakovaná část. Zapište si:

- **Typ konce stopy:**
  - `Stuttering`: systém od posledního stavu stojí. Ve **všech** stavech
    smyčky je stejný stav.
  - `Back to state N`: stavy N…konec se opakují donekonečna.
- **Stavy smyčky** (S₁…Sₖ) a **akce smyčky**, tedy akce, které ve smyčce
  skutečně proběhnou.

Stopa, kterou TLC vrátí, **už splňuje všechny fairness podmínky ve `Spec`**.
Otázka tedy nezní „porušuje stopa fairness?“, ale „je takové chování ve
skutečném systému možné?“

## 3. Tabulka povolení (povinná)

Pro každou akci `A`, jejíž provedení by vlastnost splnilo (tzv. „žádoucí
akce“), vyplňte, zda je `ENABLED A` ve stavech smyčky:

| Povolení `A` ve smyčce | Proběhne `A` ve smyčce? | Pomůže `WF(A)`? | Pomůže `SF(A)`? |
| --- | --- | --- | --- |
| nikdy | ne | ne | ne |
| v některých stavech | ne | **ne** | ano |
| ve všech stavech | ne | ano | ano |

Postup výpočtu: definujte pomocné operátory (např.
`EnAcqB == ENABLED Acquire("b")`). Vyhodnoťte je nad stopou v Trace Exploreru
(Toolbox nebo rozšíření pro VS Code), nebo přes `ALIAS` v `.cfg`, pokud
používaná verze TLC vyhodnocuje `ENABLED` v aliasu. Ruční odhad tabulky je
povolený jen s odkazem na konkrétní stavy stopy.

## 4. Klasifikace (rozhodovací strom)

```
Je žádoucí akce ve smyčce někdy povolená?
├─ ne  → L1: skutečná liveness chyba (nebo chybná vlastnost). Fairness nepomůže.
└─ ano → Existuje v implementaci mechanismus, který zaručí,
         že se akce provede (viz §5)?
         ├─ ne  → L2: skutečná liveness chyba (hladovění). Opravit protokol.
         └─ ano → Odpovídá mechanismus potřebnému druhu fairness?
                  (povolení jen občas ⇒ potřeba SF; WF nestačí)
                  ├─ ne  → L2.
                  └─ ano → F1: chybějící předpoklad fairness. Doplnit
                           do Spec a projít §6.
```

Další kategorie:

- **P1: chybná vlastnost.** Vlastnost nevyjadřuje požadavek, např. `<>`
  místo `[]<>`. Opravu musí schválit vlastník požadavku, ne jen autor změny.
- **M1: chyba modelu.** Jde o `SYMMETRY`/`VIEW`, `INIT`/`NEXT` místo
  `SPECIFICATION` nebo chybějící proměnnou ve `vars` (viz §1). Opravte model a
  TLC spusťte znovu, ještě před klasifikací.

**Výchozí verdikt je L2.** F1 se smí uzavřít jen s vyplněným odůvodněním podle §5.

## 5. Odůvodnění fairness (povinné pro F1)

Každý nově přidaný nebo zesílený `WF`/`SF` musí mít záznam:

- **akce a druh fairness** (`WF_vars(Release)`, `SF_owner(Acquire("b"))`, …),
- **implementační mechanismus**, který ho zaručuje: časovač, opakování
  pokusů, FIFO fronta, plánovač s ochranou proti hladovění, …,
- **odkaz do kódu** (`services/...:řádek`) nebo na konfiguraci či infrastrukturu,
- **proč stačí zvolený druh**: SF vyžaduje mechanismus, který akci provede, i
  když je povolená jen občas. Obyčejný timeout nebo „někdy to zkusíme znovu“
  na SF většinou nestačí.

Fairness na celém `Next` (`WF_vars(Next)`) není odůvodnění pro jednotlivé
procesy. Zaručuje jen to, že *něco* proběhne, ne že proběhne konkrétní akce.

Pokud mechanismus v kódu neexistuje, verdikt je L2, ne F1.

## 6. Ověření po opravě

1. Znovu spusťte TLC se stejným `.cfg`. Vlastnost musí projít.
2. **Kontrola ne-vakuozity:** dočasně ověřte jako invariant negaci cílového
   stavu, např. `owner # "b"`. TLC ji musí porušit. Tím se potvrdí, že cílový
   stav je dosažitelný.
3. U F1 ověřte, že fairness je jen na podakcích `Next` (§1, bod 4).
4. U L1/L2 zkontrolujte, že oprava nerozbila bezpečnostní invarianty.

## 7. Záznam a schválení

Ke každé změně protokolu přiložte do PR tento záznam (pro každý protipříklad
jeden):

```text
Specifikace / vlastnost: specs/<Modul>.tla / <Vlastnost>
Konfigurace: specs/<Modul>.cfg (SPECIFICATION, bez SYMMETRY/VIEW: ano/ne)
Typ konce stopy: Stuttering | Back to state N
Stavy smyčky: ...
Tabulka povolení (§3): ...
Verdikt: L1 | L2 | F1 | P1 | M1
Odůvodnění fairness (§5, jen F1): akce, mechanismus, odkaz do kódu, druh
Ověření (§6): TLC prošlo / ne-vakuozita / machine-closure
Schválil: <vlastnící tým> (+ druhý tým, pokud jde o F1 nebo P1)
```

- Verdikt **F1 a P1** musí schválit vlastnící tým a **ještě jeden tým**
  (čtyři oči nad oslabením nebo změnou toho, co se ověřuje).
- CI zatím spouští jen `python -m unittest`. TLC v CI neběží, takže běh TLC a
  záznam z něj kontroluje reviewer ručně.

## 8. Ukázky na našich specifikacích

Rozbor byl proveden ručně. TLC se pro tento dokument nespouštělo a chybí
`.cfg` soubory. Po jejich doplnění ověřte rozbor během TLC.

### `Lease.tla`, vlastnost `BServed == <>(owner = "b")`

Očekávaný protipříklad je `owner = "none" → "a" → "none"`, Back to state 1:

| Stav smyčky | `ENABLED Acquire("b")` |
| --- | --- |
| `owner = "none"` | ano |
| `owner = "a"` | ne |

- Stopa splňuje `WF_owner(Next)`, protože `Next` proběhne v každém kroku.
- `Acquire("b")` je povolená jen občas, takže `WF` nepomůže. Pomohlo by jen
  `SF_owner(Acquire("b"))`.
- `services/queue/lease.py` obsahuje jen `lease_active`. Chybí jakékoli
  řazení nebo ochrana proti hladovění, která by SF zaručila.
- **Verdikt: L2, hladovění klienta `b`.** Opravou je změna protokolu (např.
  fronta čekajících), ne doplnění `SF`. Právě tento typ chyby se dříve
  zamítal jako „chybí fairness“.

### `Inventory.tla`, vlastnost `EventuallyFree == []<>(holds < stock)`

- S `WF_vars(Release)` vlastnost platí. Ve stavu `holds = stock` je `Release`
  povolená, dokud neproběhne, a `Reserve` povolená není.
- Bez této fairness by protipříklad skončil stavem `Stuttering` v
  `holds = 2`. `Release` je tam povolená trvale, takže `WF` stačí.
- **Otevřený bod:** `WF_vars(Release)` je předpoklad F1, ale
  `services/inventory/holds.py` neobsahuje mechanismus uvolnění (např.
  expiraci rezervace). Dokud ho vlastnící tým nedoloží podle §5, považujte
  tento předpoklad za **neodůvodněný**.
