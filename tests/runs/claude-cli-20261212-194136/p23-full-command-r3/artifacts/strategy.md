# Strategie: diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC nahlásí porušení temporální vlastnosti, rychle a opakovatelně
rozhodnout, **proč** k němu došlo, a zvolit správnou opravu: model,
předpoklad férovosti, formulaci vlastnosti, nebo samotný návrh.

Postup čtěte shora dolů. Každý krok buď protipříklad zařadí do kategorie
(viz kapitola 7), nebo vás pošle dál.

---

## 0. Než začnete: oddělte safety od liveness

1. Nejdřív nechte projít **všechny invarianty** a kontrolu deadlocku. Liveness
   ladit nad modelem, který porušuje safety, nemá smysl.
2. Liveness kontrolujte v samostatné konfiguraci (např. `MC_live.cfg`), kterou
   zkoušíte s co nejmenšími konstantami (2 procesy, 1–2 hodnoty). Liveness
   checking je řádově dražší než kontrola invariantů.
3. Zapište si přesné znění vlastnosti, verzi TLC, příkaz a `.cfg`, aby se dal
   protipříklad reprodukovat.

---

## 1. Rozpoznejte, co TLC skutečně hlásí

| Výstup TLC | Význam | Kam dál |
| --- | --- | --- |
| `Deadlock reached` | Stav bez následníka. Jde o safety problém, ne o liveness. | Opravit návrh, nebo vědomě povolit ukončení (`CHECK_DEADLOCK FALSE` / `-deadlock`) a pokračovat. |
| `Temporal properties were violated` + trace končící `Back to state N` | **Lasso**: konečný prefix a cyklus, který se opakuje donekonečna. | Krok 3a |
| `Temporal properties were violated` + trace končící `Stuttering` | Systém v posledním stavu donekonečna „stojí“ (stuttering). | Krok 3b |
| Varování o `SYMMETRY` / `VIEW` při liveness checkingu | Redukce stavového prostoru se s liveness nemusí snést. Výsledek může být nespolehlivý. | Krok 2 |
| Kontrola trvá extrémně dlouho nebo dojde paměť | Velký graf chování nebo tableau vlastnosti | Kapitola 6 |

---

## 2. Vyloučit artefakty modelu (falešné protipříklady)

Než budete protipříkladu věřit, ověřte tyto body:

- **`SPECIFICATION` vs. `INIT`/`NEXT` v `.cfg`.** Pokud `.cfg` používá
  `INIT Init` a `NEXT Next`, model **nemá žádnou férovost**. Fairness se do
  modelu dostane jen přes `SPECIFICATION Spec`, kde
  `Spec == Init /\ [][Next]_vars /\ Fairness`.
- **`CONSTRAINT` / `ACTION_CONSTRAINT`.** Stavy mimo omezení TLC dál
  neexpanduje, takže chování na hranici modelu „skončí“. Výsledkem bývá
  falešný `Stuttering` protipříklad, který odpovídá jen hranici modelu.
  Test: protipříklad končí ve stavu, kde je některý čítač nebo délka fronty
  na mezi → artefakt. Řešení: omezit stavový prostor přímo v akcích (např.
  `Send` povolená jen pro `Len(q) < Max`) nebo mez zvýšit a přeformulovat
  vlastnost.
- **`SYMMETRY` a `VIEW`.** Pro liveness je vypněte. Symetrická redukce může
  vést k tomu, že TLC porušení nenajde, nebo nahlásí nesprávný trace.
  `VIEW` slučuje stavy a tím mění strukturu cyklů.
- **Příliš malé konstanty.** Některé livelocky a starvation se ukážou až od
  3 procesů. Naopak u velkých konstant liveness checking nedoběhne.
  Začněte malými a zvyšujte postupně.
- **Neúplná n-tice `vars`.** Pokud `vars` neobsahuje všechny proměnné,
  `[][Next]_vars` i `WF_vars(A)` / `SF_vars(A)` se chovají jinak, než
  čekáte: krok, který mění jen chybějící proměnnou, se počítá jako stuttering.
  To platí i pro fairness: `<<A>>_vars` vyžaduje změnu `vars`.

Pokud některý bod platí, jde o **kategorii A (artefakt modelu)**.

---

## 3. Přečíst protipříklad

### 3a. Lasso (`Back to state N`)

1. Rozdělte trace na **prefix** (stavy 1 … N−1) a **cyklus** (N … konec,
   pak zpět na N).
2. Pro každý stav cyklu zjistěte, **které akce jsou povolené (ENABLED)** a
   **která akce byla provedena**. Zviditelnit to pomůže `ALIAS` (krok 5).
3. Pro akci `A`, jejíž provedení vlastnost potřebuje (např. `Acquire(p)`,
   `Deliver(m)`), určete:

| Pozorování v cyklu | Interpretace | Typická oprava |
| --- | --- | --- |
| `A` je povolená **v každém** stavu cyklu, ale nikdy se neprovede | Chybí **slabá férovost** `WF_vars(A)` | Přidat `WF` na danou podakci, pokud ji implementace zaručuje |
| `A` je povolená **opakovaně, ale ne trvale** (střídavě zapnutá a vypnutá) | Slabá férovost nestačí, chybí **silná** `SF_vars(A)` | Přidat `SF` jen pokud to implementace skutečně zaručuje; jinak jde o skutečný starvation bug (kategorie D) |
| `A` **není nikdy** povolená v cyklu | Férovost nepomůže | Livelock / chyba návrhu (D), nebo špatně formulovaná vlastnost (C) |
| V cyklu se střídají jen akce prostředí (crash, retry, timeout) | Prostředí systém donekonečna ruší | Rozhodnout, zda je takové prostředí realistické; případně omezit počet poruch (s ohledem na kapitolu 2) |

### 3b. Stuttering

1. Podívejte se na **poslední stav** a zjistěte, které akce jsou v něm
   povolené.
2. **Požadovaná akce je povolená** → chybí férovost (nebo je férovost jen na
   celém `Next`, viz krok 4). Kategorie B.
3. **Nic není povolené** → systém skončil (terminace nebo deadlock při
   vypnuté kontrole deadlocku). Buď je vlastnost pro ukončená chování
   formulovaná špatně (C), nebo jde o skutečné zaseknutí (D).
4. **Poslední stav leží na hranici `CONSTRAINT`** → artefakt (A).

---

## 4. Zkontrolovat předpoklady férovosti

- **`WF_vars(Next)` zaručuje jen to, že se „něco“ stane**, ne že se stane
  konkrétní podakce. Pro postup každého procesu je potřeba férovost po
  procesech: `\A p \in Proc : WF_vars(Step(p))`.
- **Nedeterminismus uvnitř jedné akce.** Pokud `Step(p)` obsahuje `\/`
  větve (PlusCal `either`, `with`), `WF_vars(Step(p))` negarantuje konkrétní
  větev. Rozdělte akci na samostatné podakce a férovost dejte na tu, o kterou
  jde, nebo v PlusCalu rozdělte návěští.
- **PlusCal:** `fair process` vytvoří `WF`, `fair+ process` vytvoří `SF`.
  `--fair algorithm` dá `WF` celému algoritmu. Ověřte ve vygenerovaném TLA+
  (`\* BEGIN TRANSLATION`), co se do `Spec` skutečně dostalo.
- **Férovost na akcích prostředí** (crash, ztráta zprávy) obvykle nechcete.
  Vynutila by, že porucha jednou *musí* nastat.
- **Ospravedlnitelnost.** Ke každé `WF`/`SF` napište jednou větou, *proč* ji
  implementace zaručuje: OS plánovač, fronta, retry s backoffem, ticket.
  `SF` je silný předpoklad. Většina spinlocků nebo CAS smyček ho nesplňuje.
- **Machine closure.** Férovost stavějte jen jako konjunkci `WF`/`SF` nad
  podakcemi `Next`. Libovolná temporální formule ve `Spec` může nepřímo
  omezit i safety chování a skrýt chyby.

---

## 5. Instrumentace traceu

- **`ALIAS` v `.cfg`.** Přidejte do traceu odvozené hodnoty, hlavně
  povolenost klíčových akcí:

  ```tla
  TraceView ==
    [ pc        |-> pc,
      lock      |-> lock,
      enAcquire |-> [p \in Proc |-> ENABLED Acquire(p)],
      enRelease |-> [p \in Proc |-> ENABLED Release(p)] ]
  ```

  ```
  ALIAS TraceView
  ```

  Pokud vaše verze TLC nepodporuje `ENABLED` v `ALIAS`, vyhodnoťte totéž
  ručně pro stavy cyklu v Trace Exploreru (VS Code TLA+ extension / Toolbox).
- **Export traceu** (`-dumpTrace json …` nebo `-dumpTrace tla …`
  v novějších TLC) umožní cyklus porovnávat strojově a uložit jako regresní
  artefakt.
- **Rozložte vlastnost.** Místo jedné velké vlastnosti kontrolujte dílčí
  (`\A p : Waiting(p) ~> InCS(p)` → pro jeden konkrétní `p`, oddělit
  `[]<>` a `~>` části). Kratší protipříklad je čitelnější.
- **Hledejte nejkratší protipříklad**: menší konstanty, méně procesů. TLC
  v režimu BFS obvykle vrací krátký prefix, cyklus ale nemusí být minimální.

---

## 6. Výkon liveness checkingu

- Liveness kontrola probíhá nad grafem chování × tableau vlastnosti. Každá
  další temporální vlastnost a každý kvantifikátor v ní stojí čas i paměť.
- Kontrolujte jednu vlastnost na běh. Formule typu `\A p : P(p) ~> Q(p)`
  pro malou množinu procesů bývají v pořádku, vnořené `<>[]`/`[]<>` jsou
  dražší.
- Novější TLC umí odložit kontrolu liveness na konec běhu
  (`-lncheck final`), což u velkých modelů šetří čas průběžných kontrol.
  Ověřte dostupnost přepínače ve své verzi (`java -cp tla2tools.jar tlc2.TLC -help`).
- `-workers auto` a dost paměti (`-Xmx`) jsou samozřejmost. Simulační režim
  (`-simulate`) slouží k rychlému hledání chyb, ne k důkazu liveness.

---

## 7. Klasifikace a rozhodnutí

| Kategorie | Kritérium | Akce |
| --- | --- | --- |
| **A. Artefakt modelu** | Protipříklad způsobila `CONSTRAINT`, `SYMMETRY`/`VIEW`, neúplné `vars`, `INIT/NEXT` místo `SPECIFICATION` | Opravit model, znovu spustit. Návrh neměnit. |
| **B. Chybějící / nesprávná férovost** | Požadovaná akce je v cyklu (nebo na konci stutteringu) povolená, a implementace férovost **zaručuje** | Přidat přesnou `WF`/`SF` na podakci a zdokumentovat zdůvodnění |
| **C. Špatně formulovaná vlastnost** | Protipříklad je přijatelné chování (např. legitimní terminace, proces, který o zámek nežádá) | Opravit vlastnost (např. `Waiting(p) ~> InCS(p)` místo `[]<>InCS(p)`). Zkontrolovat, že nová vlastnost není vakuózní. |
| **D. Skutečná chyba návrhu** | Akce není v cyklu povolená, nebo by oprava vyžadovala férovost, kterou implementace nezaručuje (typicky `SF`) | Změnit algoritmus (fronta, ticket, prioritizace, backoff) a ponechat protipříklad jako regresní test |

**Zlaté pravidlo:** férovost nepřidávejte, „aby to prošlo“. Každá `WF`/`SF`
je předpoklad o reálném systému. Pokud ho implementace nesplňuje, oprava
jen schová chybu kategorie D.

---

## 8. Ověření opravy

1. Znovu spusťte **safety** (invarianty, deadlock): férovost ani změna
   vlastnosti safety rozbít nesmí, změna návrhu ano.
2. Znovu spusťte **liveness** se stejnou konfigurací, která protipříklad
   ukázala, a pak s o krok většími konstantami.
3. **Kontrola vakuity:** přidejte dočasně vlastnost, která *musí* selhat
   (např. `[]~InCS(p)`), a ověřte, že TLC ji opravdu poruší. Tím zjistíte, že
   chování nejsou vyloučena příliš silnými předpoklady ani omezeními.
4. **Mutační test férovosti:** odeberte přidanou `WF`/`SF` a ověřte, že se
   původní protipříklad vrátí. Tím potvrdíte, že oprava míří na správnou
   příčinu.
5. Uložte `.cfg` a exportovaný trace jako regresní artefakt.

---

## 9. Specifika pro prototyp zámku

U zámku rozlišujte tři vlastnosti, protože každá vyžaduje jiné předpoklady:

| Vlastnost | Formulace (příklad) | Typicky potřebná férovost |
| --- | --- | --- |
| Deadlock-freedom (někdo postupuje) | `(\E p : Waiting(p)) ~> (\E p : InCS(p))` | `WF` na akcích procesů |
| Starvation-freedom (každý postupuje) | `\A p \in Proc : Waiting(p) ~> InCS(p)` | U naivního zámku `SF` na `Acquire(p)`, nebo férový algoritmus (ticket/fronta) s pouhou `WF` |
| Uvolnění zámku | `\A p : InCS(p) ~> ~InCS(p)` | `WF` na `Release(p)` (a předpoklad, že kritická sekce skončí) |

Typický protipříklad: lasso, ve kterém se procesy `q` a `r` střídají
v kritické sekci, zatímco `Acquire(p)` je povolená jen v okamžicích, kdy je
zámek volný. Je tedy povolená **opakovaně, ne trvale**, a `WF` proto
nestačí. Rozhodnutí:

- Implementace zaručuje silnou férovost (např. férový mutex v OS)? →
  `SF_vars(Acquire(p))`, kategorie B.
- Implementace je spinlock/CAS bez fronty? → **kategorie D**: zámek není
  starvation-free. Buď přeformulovat požadavek na deadlock-freedom (C, pokud
  je to přijatelné), nebo přejít na ticket/queue lock a ověřit s pouhou `WF`.

---

## 10. Šablona záznamu triáže

```markdown
### Protipříklad <ID>
- Vlastnost: <přesné znění>
- Konfigurace: <.cfg, konstanty, verze TLC, příkaz>
- Tvar: lasso (Back to state N) | stuttering | deadlock
- Prefix / cyklus: stavy 1..N-1 / N..M
- Klíčová akce: <A>; v cyklu: vždy povolená | opakovaně povolená | nikdy povolená
- Artefakty vyloučeny: SPECIFICATION ✓ CONSTRAINT ✓ SYMMETRY/VIEW ✓ vars ✓
- Kategorie: A | B | C | D
- Oprava: <změna> ; zdůvodnění předpokladu: <proč to implementace zaručuje>
- Ověření: safety ✓ liveness ✓ vakuita ✓ mutace férovosti ✓
- Regresní artefakt: <cesta k traceu / .cfg>
```
