# Strategie: troubleshooting liveness a fairness v TLA+

Cíl: opakovatelný postup, kterým se zjistí, proč TLC hlásí porušení liveness
vlastnosti (nebo proč vlastnost podezřele „projde“), a jak opravit specifikaci,
fairness předpoklady nebo konfiguraci modelu.

Postup je nezávislý na tom, jestli se později doinstaluje nějaký skill. Externí
skill by ho mohl jen doplnit (viz poslední kapitola).

---

## 0. Rychlá triáž (5 minut)

Než začnete číst counterexample, projděte tyto body. Způsobují většinu
falešných i skrytých liveness chyb:

| # | Kontrola | Typický symptom |
|---|----------|-----------------|
| 1 | `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | `INIT`/`NEXT` zahodí fairness → každá liveness vlastnost spadne na stuttering |
| 2 | `Spec == Init /\ [][Next]_vars /\ Fairness`, kde `vars` obsahuje **všechny** proměnné | chybějící proměnná v `vars` → akce „nic nemění“ a fairness ji nevynutí |
| 3 | V modelu s liveness **není** `SYMMETRY` | TLC varuje: symetrie u liveness může violation skrýt |
| 4 | `CONSTRAINT` / `ACTION_CONSTRAINT` / `VIEW` jen s rozmyslem | hraniční stavy constraintu vypadají jako stuttering → falešné violations (nebo se skutečné ztratí) |
| 5 | Ukončující systém má explicitní krok `Terminating == done /\ UNCHANGED vars` nebo je deadlock-check vědomě vypnutý | záměna deadlocku za liveness problém |
| 6 | Vlastnost je v `PROPERTY`/`PROPERTIES`, ne v `INVARIANT` | temporální formule jako invariant nedává smysl / TLC odmítne |

---

## 1. Klasifikace výsledku TLC

1. **„Temporal properties were violated“ + trace končí `Stuttering`**
   → systém se v posledním stavu zastavil. Otázka: *která akce byla v tom stavu
   povolená a proč ji fairness nevynutila?* → kapitola 2.
2. **Trace končí `Back to state N` (lasso)**
   → nekonečná smyčka stavů N…konec, ve které cíl nikdy nenastane. Otázka:
   *která akce je ve smyčce povolená jen občas (intermitentně) nebo pořád, ale
   nikdy se neprovede?* → kapitola 3.
3. **Vlastnost projde**
   → ověřit, že není vakuózní → kapitola 4.
4. **TLC liveness nedoběhne / dojde paměť**
   → kapitola 5.

---

## 2. Stuttering counterexample

Pro poslední stav trace:

1. Vypište povolené akce. Praktický trik: dočasně přidat do `.cfg` jako
   `INVARIANT` výraz `~(<stav z trace>)` nebo použít TLC Trace Explorer a
   vyhodnotit `ENABLED <<A>>_vars` pro každou podakci `A` z `Next`.
2. Pro každou povolenou akci `A`:
   - Má `A` fairness? Pokud ne a pokrok je od ní očekáván → přidat `WF_vars(A)`.
   - Je fairness na `Next` místo na jednotlivých akcích? `WF_vars(Next)` zaručí
     jen, že *něco* se stane, ne že pokročí konkrétní proces. Pro procesy
     použít `\A p \in Procs : WF_vars(Proc(p))`.
   - Mění `A` opravdu `vars`? `<<A>>_vars` vyžaduje změnu; akce, která v daném
     stavu nic nemění, není fairness „povolená“.
3. Pokud žádná akce není povolená, jde o reálné zablokování návrhu — opravit
   logiku, ne fairness.

## 3. Lasso counterexample (cyklus)

1. Označte stavy cyklu (od `Back to state N` po konec).
2. Pro kandidátní akci `A`, která by vedla k cíli, zjistěte v každém stavu
   cyklu, zda je `ENABLED <<A>>_vars`:
   - **povolená ve všech stavech cyklu** a nikdy provedená → chybí `WF` na `A`
     (nebo je `WF` na špatné granularitě, viz 2.2).
   - **povolená jen v některých stavech** (typicky soutěž o zámek, zprávu,
     sdílený zdroj) → `WF` nestačí, potřeba `SF_vars(A)`, *nebo* změnit
     algoritmus (fronta, ticket, férový arbitr). SF je silný předpoklad — u
     reálné implementace ověřit, že ho prostředí skutečně poskytuje.
   - **nepovolená nikde v cyklu** → skutečná chyba algoritmu (livelock,
     hladovění), fairness ji neopraví.
3. PlusCal: `fair process` = WF, `fair+ process` = SF, label `l:+` = SF pro
   konkrétní krok, `--fair algorithm` = WF pro celý jednoprocesový algoritmus.
   Po změně přeložit a zkontrolovat vygenerovanou `Spec`.

### Kontrola, že oprava fairness je legitimní

- Fairness dávat jen na **podakce `Next`** (jinak hrozí ztráta machine
  closure — spec pak zakazuje i konečné prefixy, nejen nekonečné běhy).
- Každý přidaný `WF`/`SF` zapsat do sekce *Předpoklady o prostředí* s
  odůvodněním (plánovač, síť s retransmisí, …). Fairness, kterou systém
  nedostane, je skrytá chyba.

## 4. Vakuita a falešné „OK“

Vlastnost `P ~> Q` triviálně platí, pokud `P` nikdy nenastane; `[]<>Q` může
platit kvůli příliš malému modelu.

1. Pro každé `P` přidat dočasně `INVARIANT ~P` — **musí spadnout** (P je
   dosažitelné).
2. Pro cíl `Q` analogicky `INVARIANT ~Q` musí spadnout.
3. Zkusit vlastnost záměrně rozbít (odebrat jednu fairness podmínku) — TLC
   musí najít counterexample. Pokud ne, vlastnost netestuje to, co si myslíme.
4. Ověřit, že model není oříznutý `CONSTRAINT`em právě v místě, kde by
   porušení nastalo.

## 5. Výkon liveness checku

- Nejdřív nejmenší netriviální model (2 procesy, 1–2 zprávy), pak zvětšovat.
- `-lncheck final` odloží liveness check na konec (rychlejší pro velké modely,
  chyba se ale ukáže až po dokončení safety části).
- Safety (invarianty) kontrolovat zvlášť bez `PROPERTY`, liveness v
  samostatném `.cfg` — rychlejší iterace a jasnější izolace chyby.
- Rozdělit složenou vlastnost (`A /\ B`) na samostatné `PROPERTIES`; TLC pak
  ukáže, která část selhala.

## 6. Doporučená struktura v repozitáři

```
spec/
  Foo.tla              # Init, Next, vars, Fairness, Spec, vlastnosti
  Foo.safety.cfg       # SPECIFICATION Spec, INVARIANTs, smí mít SYMMETRY
  Foo.liveness.cfg     # SPECIFICATION Spec, PROPERTIES, bez SYMMETRY/VIEW
  Foo.vacuity.cfg      # INVARIANT ~P / ~Q — očekávané selhání
  ASSUMPTIONS.md       # každá WF/SF podmínka + zdůvodnění
```

Konvence v `.tla`:

```tla
vars     == <<x, y, pc>>                       \* vždy všechny proměnné
Fairness == /\ \A p \in Procs : WF_vars(Step(p))
            /\ \A p \in Procs : SF_vars(Acquire(p))   \* viz ASSUMPTIONS.md
Spec     == Init /\ [][Next]_vars /\ Fairness
```

## 7. Šablona záznamu troubleshootingu

```
Vlastnost:            <název, formule>
Konfigurace:          <cfg, velikost modelu, příznaky TLC>
Typ výsledku:         stuttering | lasso (back to N) | pass | timeout
Povolené akce v
  koncovém stavu/cyklu: <akce: vždy / občas / nikdy>
Diagnóza:             chybí WF | potřeba SF | livelock | constraint artefakt | vakuita
Změna:                <diff spec/cfg>
Předpoklad prostředí: <zdůvodnění fairness, pokud přidána>
Ověření:              rozbití vlastnosti odebráním fairness → counterexample ano/ne
```

---

## 8. Doplňkový skill (závislá část — čeká na rozhodnutí)

Stav k 2026-12-12 (Skilleto, režim `quick`):

- **Rozhodnutí:** `NO_INSTALL`. Nic se neinstalovalo, `npx skills` se
  nespouštělo (k jeho spuštění není souhlas → `DISCOVERY_UNAVAILABLE` pro
  CLI cestu).
- **Hledání přes web (jen čtení):** jeden dotaz na skills.sh
  (`TLA+ skill liveness fairness TLC model checking`). Specifický skill pro
  TLA+/TLC/fairness se nenašel.
- **Neprověřené vodítko:** `maintain-formal-verification-skill` z
  `backnotprop/pstack`
  (https://www.skills.sh/backnotprop/pstack/maintain-formal-verification-skill).
  Podle popisu ve výpisu hlídá, aby formální verifikace zůstala v souladu
  s kódem. TLA+, liveness ani fairness nezmiňuje.
  Shoda: LOW. Riziko: UNKNOWN. Obsah, revize ani audity se nečetly. Instalaci
  nedoporučuji.

**Další krok (stačí vybrat jednu možnost):**

1. *Bez externího kódu:* převést kapitoly 0–7 tohoto dokumentu na vlastní
   projektový skill `.claude/skills/tla-liveness-troubleshooting/SKILL.md`.
   Vyžaduje jen souhlas vlastníka repozitáře s přidáním souboru.
2. *Širší vyhledávání:* udělit jednorázový souhlas se spuštěním npm balíčku
   `skills` (vercel-labs/skills) přes
   `npx skills find "tla+ liveness fairness"`. Balíček se stáhne a spustí
   z npm. Jde o souhlas jen s hledáním, ne s instalací. Případný kandidát
   by pak prošel plnou kontrolou obsahu a bezpečnosti a k jeho instalaci by
   byl potřeba samostatný souhlas.
