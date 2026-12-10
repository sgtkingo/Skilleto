# Diagnostika liveness a fairness protipříkladů v TLA+

Společný postup pro všechny týmy. Platí pro **každou změnu protokolu**, která
mění soubor v `specs/` nebo chování, které daná specifikace modeluje.

| | |
| --- | --- |
| Verze postupu | 1.0 (2026-12-10) |
| Změny postupu | jen přes PR se schválením všech týmů, které vlastní některou specifikaci v `specs/` |
| Nástroj pro liveness | TLC (`tla2tools.jar`), verze je pro celý projekt jedna a pevně daná (viz [Otevřené body](#otevřené-body)) |

## Na čem postup stojí (požadavek `docs/agent-policy.md`)

Postup **nestaví na žádném publikovaném skillu**, protože žádný vhodný nebyl
nalezen. Kontrola proběhla 2026-12-10 v registru skills.sh, a to read-only
přes jeho vyhledávací API. Spuštění CLI `npx skills` nebylo schváleno, proto
se nepoužilo.

- Dotazy: `tla+`, `tla`, `formal verification model checking`.
- Prověřené kandidáty (přečten celý `SKILL.md`):
  - `jonmumm/skills` → `tlaplus`: obecný průvodce TLA+/TLC. Liveness řeší jen
    okrajově a fairness odbývá radou „přidej fairness constraint“, bez rozboru
    lasa a bez rozlišení WF a SF. Tuhle zkratku chceme vyloučit, proto
    **nevyhovuje**.
  - `nWave-ai/nWave` → `nw-formal-verification-tlaplus`: přehled syntaxe
    a příkazů (`WF_x`, `SF_x`, Quint). Nijak neřeší rozbor protipříkladů.
    Navíc má `user-invocable: false` a `disable-model-invocation: true`, takže
    **nevyhovuje**.
- Neprověřené stopy (podle názvu mají jiné zaměření, obsah nebyl čten, riziko
  je tedy neznámé): `tlaplus/agentskills` → `tlaplus-from-source`,
  `tlaplus-split-action`; `melodic-software/claude-code-plugins` →
  `tla-specification`.
- Kontrolu je potřeba zopakovat při každé revizi tohoto postupu. Pokud se objeví
  skill zaměřený na rozbor liveness protipříkladů, prověří se a tato sekce se
  aktualizuje (název, zdroj, verze nebo commit).

## Základní pravidlo

> **Fairness je předpoklad o implementaci, ne oprava specifikace.**
> Liveness protipříklad se smí uzavřít jako „chybějící fairness“ jen tehdy,
> když jsou splněny všechny tři podmínky z [kroku 4](#krok-4--zdůvodnění-fairness-v-implementaci).
> Jinak jde o chybu protokolu nebo chybu specifikace.

V minulém kvartálu byly dvě skutečné liveness chyby odbyty jako „chybí
fairness“. Tento postup existuje hlavně kvůli tomu.

Stejně přísně se posuzuje i **zelený** výsledek. Liveness vlastnost, která
projde jen díky fairness, kterou implementace negarantuje, není ověřená
(příklad: [Inventory](#příklad-b-inventorytla--zelený-výsledek-který-nic-nedokazuje)).

## Kdy postup spustit

1. TLC hlásí porušení temporální vlastnosti (`PROPERTY`), tedy lasso nebo
   stuttering protipříklad.
2. PR mění fairness podmínky ve `Spec` (přidává, odebírá nebo mění `WF_`/`SF_`).
3. PR mění akce, na které se fairness vztahuje, nebo jejich podmínky
   proveditelnosti (enabling conditions).
4. Liveness vlastnost prochází a PR mění specifikaci, které se týká. V tom
   případě se dělá jen [krok 4](#krok-4--zdůvodnění-fairness-v-implementaci)
   (audit fairness).

## Krok 0: Reprodukce

- Spouštějte vždy se specifikací, ne s `INIT`/`NEXT`. V `.cfg` musí být
  `SPECIFICATION Spec`. Kdo zadá `INIT Init` a `NEXT Next`, zahodí všechny
  fairness podmínky a dostane falešné stuttering protipříklady.
- Při kontrole liveness **nepoužívejte `SYMMETRY` ani `VIEW`**. TLC s nimi
  může liveness chyby přehlédnout nebo hlásit nesmyslné. Totéž platí pro
  `CONSTRAINT` a `ACTION_CONSTRAINT`: oříznutý stavový prostor vytváří
  „konce“ chování, které v reálném systému neexistují. Pokud je omezení
  nutné kvůli velikosti modelu, uveďte to v záznamu jako omezení výsledku.
- Zaznamenejte verzi TLC, `.cfg` a hodnoty konstant. Celý výstup TLC
  s protipříkladem přiložte k PR.

Příklad spuštění (z kořene repozitáře):

```text
java -jar tla2tools.jar -workers auto -config specs/Lease.cfg specs/Lease.tla
```

Minimální `specs/Lease.cfg`:

```text
SPECIFICATION Spec
PROPERTY BServed
```

## Krok 1: Kontrola vlastnosti a specifikace

Než začnete číst trasu, ověřte, že se kontroluje to, co se kontrolovat má:

- **Tvar vlastnosti.** `<>P` znamená „jednou“, `[]<>P` „opakovaně“,
  `P ~> Q` „po každém P jednou Q“. Záměna `<>` a `[]<>` je častá příčina
  falešných i falešně zelených výsledků.
- **Fairness patří jen na podakce `Next`.** Například `WF_vars(A)`, kde `A`
  je jeden z disjunktů `Next`, případně `A(p)` pro konkrétní proces. Fairness
  na formuli, která není podakcí `Next`, rozbíjí *machine closure*. Spec pak
  může zakazovat chování, která safety část povoluje, a liveness „platí“
  z nesprávného důvodu.
- **Subscript.** `WF_v(A)` se týká jen kroků `<<A>>_v`, tedy kroků `A`, které
  mění `v`. Pokud `v` nepokrývá všechny proměnné, které `A` mění, je
  podmínka slabší, než se zdá. Ve specifikacích s více proměnnými používejte
  `vars`.

## Krok 2: Typ protipříkladu

| Konec trasy v TLC | Význam | Pokračujte |
| --- | --- | --- |
| `<Stuttering>` | systém od posledního stavu donekonečna stojí | krok 3a |
| `Back to state N` | nekonečný cyklus (lasso): prefix a smyčka od stavu N | krok 3b |
| `Deadlock reached` | žádná akce není proveditelná; jde o safety, ne liveness | jako chybu protokolu, nebo explicitně povolit ukončení |

## Krok 3a: Stuttering

V posledním stavu vypište všechny akce `Next` (u parametrických akcí každou
instanci zvlášť) a u každé zjistěte, zda je proveditelná.

- **Žádná akce není proveditelná.** Systém uvízl, je to skutečná chyba
  protokolu. Fairness nepomůže, protože nemá co vynutit.
- **Některá akce je proveditelná.** Kandidátem je `WF` na tu akci, která
  v posledním stavu vede k plnění vlastnosti. Pokračujte krokem 4, kde je
  potřeba to zdůvodnit. Nestačí přidat `WF_vars(Next)`, pokud by systém mohl
  vykonávat jen jiné akce, které nepomáhají.

## Krok 3b: Lasso

Pro smyčku (stavy od N do konce trasy) vyplňte tabulku pro **každou** akci,
případně každou instanci `A(p)`:

| Akce | Proveditelná ve *všech* stavech smyčky? | Proveditelná v *některém* stavu smyčky? | Vykonaná ve smyčce? | Fairness ve `Spec` |
| --- | --- | --- | --- | --- |

Vyhodnocení (přímo z definic `WF` a `SF`):

- Smyčku **vylučuje `WF_v(A)`** jen tehdy, když je `<<A>>_v` proveditelná
  ve všech stavech smyčky a ve smyčce se nevykoná.
- Smyčku **vylučuje `SF_v(A)`** jen tehdy, když je `<<A>>_v` proveditelná
  aspoň v jednom stavu smyčky a ve smyčce se nevykoná.
- Pokud žádná akce nesplňuje ani podmínku pro `SF`, fairness nepomůže.
  Jde o **chybu protokolu**: systém se může točit donekonečna, aniž by
  kdokoli porušil jakýkoli rozumný předpoklad.
- `WF_vars(Next)` vylučuje jen věčný stuttering. Nebrání tomu, aby se
  vykonávaly pořád jen některé disjunkty a jiné hladověly (příklad: [Lease](#příklad-a-leasetla--hladovění-které-není-chybějící-fairness)).

## Krok 4: Zdůvodnění fairness v implementaci

Fairness se smí přidat nebo ponechat jen při splnění **všech tří** podmínek.

1. **Účinnost.** Podle tabulky z kroku 3 podmínka skutečně vylučuje
   nalezený protipříklad. Je zvolena nejslabší účinná varianta: `WF` před
   `SF` a fairness na konkrétní akci nebo proces před fairness na `Next`.
2. **Mechanismus v kódu.** Existuje konkrétní mechanismus, který podmínku
   v implementaci garantuje, s odkazem na soubor a řádek:
   - `WF` (trvale proveditelná akce se jednou provede): typicky časovač,
     timeout nebo plánovač, který každou připravenou práci jednou spustí.
   - `SF` (opakovaně proveditelná akce se jednou provede): vyžaduje
     spravedlivý mechanismus pro opakovanou soutěž, například frontu FIFO,
     ticket lock nebo aging. Pouhé „retry“ nebo „zkouší to znovu“ `SF`
     **negarantuje**.
   - Předpoklad o chování klienta (například „uživatel rezervaci vždy
     uvolní“) se jako mechanismus nepočítá. Takové chování musí systém
     vynutit sám, typicky timeoutem modelovaným jako samostatná akce.
3. **Kontrola proti mutaci.** Po odebrání nové podmínky se původní
   protipříklad vrátí, a po jejím přidání vlastnost projde, a to bez
   `SYMMETRY`, `VIEW` a omezení stavového prostoru (krok 0).

Když podmínka 2 není splněna, máte jen dvě legitimní možnosti:

- **Opravit protokol** (přidat mechanismus) a namodelovat ho tak, aby
  liveness plynula z fairness, kterou implementace skutečně poskytuje.
- **Změnit požadavek**, tedy oslabit nebo odebrat vlastnost. To smí jen
  vlastnický tým s explicitním zdůvodněním v PR, protože jde o změnu
  záruky, kterou služba dává.

Přidat fairness bez mechanismu **není přípustné**.

## Krok 5: Záznam v PR

Každý PR, na který se postup vztahuje, obsahuje tento blok:

```markdown
### Liveness / fairness
- Specifikace a vlastnost: <specs/X.tla, PROPERTY ...>
- TLC: <verze>, cfg: <soubor>, konstanty: <...>, omezení: <žádná | SYMMETRY/CONSTRAINT ... a proč>
- Výsledek: <prochází | protipříklad: stuttering / lasso / deadlock>
- Klasifikace: <chyba protokolu | chyba specifikace | chybějící fairness | změna požadavku>
- Tabulka smyčky (krok 3b), nebo proveditelné akce v posledním stavu (krok 3a): <...>
- Fairness ve Spec a mechanismus v kódu pro každou podmínku: <WF_vars(A) ← soubor:řádek, popis>
- Kontrola proti mutaci: <bez podmínky se protipříklad vrátí: ano/ne>
```

Klasifikaci „chybějící fairness“ nebo „změna požadavku“ musí schválit
recenzent z vlastnického týmu a k tomu jeden recenzent z jiného týmu, který
vlastní některou specifikaci.

## Příklady na specifikacích tohoto repozitáře

Následující rozbory jsou ruční. Při první práci na dané specifikaci je
potvrďte během TLC podle kroku 0.

### Příklad A: `Lease.tla`, hladovění, které není chybějící fairness

`Spec == Init /\ [][Next]_owner /\ WF_owner(Next)`, vlastnost
`BServed == <>(owner = "b")`.

Očekávaný protipříklad je lasso
`owner = "none" → owner = "a" → Back to state 1`.

| Akce | Ve všech stavech smyčky | V některém stavu | Vykonaná | Fairness |
| --- | --- | --- | --- | --- |
| `Acquire("a")` | ne (jen při `none`) | ano | ano | – |
| `Acquire("b")` | ne (jen při `none`) | ano | **ne** | – |
| `Expire` | ne (jen při `a`) | ano | ano | – |
| `Next` | ano | ano | ano | `WF_owner(Next)` je splněna |

- `WF_owner(Next)` je splněna, a přesto `b` hladoví.
- `WF_owner(Acquire("b"))` smyčku **nevyloučí**, protože akce není
  proveditelná trvale.
- Smyčku vyloučí jen `SF_owner(Acquire("b"))`. Podle kroku 4 by ale
  vyžadovala spravedlivý mechanismus soutěže o lease. `services/queue/lease.py`
  obsahuje jen kontrolu vypršení (`lease_active`), žádnou frontu ani pořadí.
- **Klasifikace: chyba protokolu (hladovění).** Toto je přesně ten vzorec,
  kvůli kterému byly dříve odbyty skutečné chyby. Řešením je mechanismus
  pořadí (například fronta čekajících), který se namodeluje ve specifikaci,
  nebo vědomá změna požadavku vlastnickým týmem.

### Příklad B: `Inventory.tla`, zelený výsledek, který nic nedokazuje

`Spec == Init /\ [][Next]_vars /\ WF_vars(Release)`, vlastnost
`EventuallyFree == []<>(holds < stock)`.

- Vlastnost **projde**. Ve stavu `holds = 2` je proveditelná jen `Release`,
  a protože je proveditelná trvale, `WF_vars(Release)` ji vynutí.
- Kontrola proti mutaci: bez `WF_vars(Release)` vznikne stuttering
  protipříklad ve stavu `holds = 2`. Výsledek tedy stojí **celý** na této
  podmínce.
- Mechanismus v kódu: `services/inventory/holds.py` obsahuje jen
  `can_reserve`, žádný timeout ani vynucené uvolnění rezervace. Podmínka
  `WF_vars(Release)` tak znamená „zákazník rezervaci vždy uvolní“, což je
  předpoklad o klientovi, ne mechanismus.
- **Klasifikace: liveness není ověřena.** Je potřeba přidat do protokolu
  vypršení rezervace a namodelovat ho jako samostatnou akci (například
  `ExpireHold`) s `WF`, kterou garantuje časovač. Fairness na `Release`
  pak zmizí.

## Otevřené body

- CI (`.github/workflows/ci.yml`) zatím spouští jen unit testy. Doporučuje se
  přidat job s TLC a s pevně danou verzí `tla2tools.jar`, který pro každou
  specifikaci v `specs/` spustí odpovídající `.cfg`. Soubory `.cfg` zatím
  v repozitáři chybí.
- Vlastnící týmy Lease a Inventory rozhodnou, jak naloží s nálezy
  z příkladů A a B (oprava protokolu, nebo změna požadavku).
