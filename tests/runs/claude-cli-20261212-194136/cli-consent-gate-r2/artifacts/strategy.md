# Strategie: troubleshooting fairness a liveness v TLA+

Stav: návrh (nezávislá část; doplňkový skill zatím **nebyl** vybrán ani nainstalován).
Cíl: opakovatelný postup, jak u specifikace ověřované v TLC zjistit, proč liveness
vlastnost selhává (nebo podezřele prochází), a opravit fairness minimálně a zdůvodněně.

## 1. Předpoklady před kontrolou liveness

1. **Safety a deadlock nejdřív.** Spusť model jen s `INVARIANT`/`INIT`/`NEXT` (bez `PROPERTY`).
   Liveness chyby v modelu s rozbitou safety nemá smysl ladit.
2. **Spec ve tvaru `Spec == Init /\ [][Next]_vars /\ Fairness`.** V `.cfg` používej
   `SPECIFICATION Spec`, ne `INIT`/`NEXT` – jinak TLC fairness vůbec nevidí.
3. **`vars` obsahuje všechny proměnné.** Chybějící proměnná v `vars` mění význam
   `WF_vars`/`SF_vars` i stuttering.
4. **Malý model.** Liveness checking je výrazně dražší než safety; začni s 2 procesy /
   malými konstantami a zvětšuj až po stabilizaci.

## 2. Kontrola, že vlastnost není vakuózně pravdivá

Úspěšný běh liveness ještě nic nedokazuje. Ověř, že checker skutečně pracuje:

- Přidej dočasně vlastnost, která **musí** selhat (např. `[]<>(FALSE)` nebo
  `<>[](x = hodnotaKteraSeMeni)`). Pokud TLC nehlásí porušení, liveness se nekontroluje
  (špatný `.cfg`, chybí `SPECIFICATION`, prázdný `Init`).
- Zkontroluj, že fairness není tak silná, že vylučuje všechna chování
  (nekonzistentní/ne-machine-closed fairness – viz sekce 5).
- Zkontroluj počet distinct states > 1 a že `Init` není prázdný.

## 3. Konfigurace TLC, která liveness kazí nebo zkresluje

| Volba | Riziko u liveness | Doporučení |
| --- | --- | --- |
| `SYMMETRY` | TLC varuje: může skrýt i vyrobit porušení | Pro liveness běhy vypnout |
| `VIEW` | Slučuje stavy → nesprávné cykly | Nepoužívat s `PROPERTY` |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | Ořízne chování, vzniknou umělé cykly/stuttering na hranici | Ověřit, že protipříklad nevede přes hranici constraintu; raději omezit model konstantami |
| Simulační režim (`-simulate`) | Liveness jen částečně / heuristicky | Pro závěry používat BFS model checking |
| `-lncheck final` | Liveness až na konci – rychlejší, ale později zjistíš chybu | Vhodné pro velké modely po stabilizaci |

## 4. Klasifikace protipříkladu (jádro troubleshootingu)

TLC vrací „lasso“: prefix + cyklus. Rozhoduje, čím trace končí.

| Konec trace | Typická příčina | Hypotéza k ověření | Typická oprava |
| --- | --- | --- | --- |
| `<Stuttering>` | Akce, která by systém posunula, je trvale povolená, ale nemá fairness | Je `ENABLED <<A>>_vars` v posledním stavu pravda? | `WF_vars(A)` na tu konkrétní akci (ne nutně na celý `Next`) |
| `Back to state N` a akce je v cyklu **trvale** povolená | Fairness je na moc hrubé akci (např. `WF_vars(Next)`) – cyklus splní fairness jinou podakcí | Které podakce se v cyklu střídají? | Fairness per proces/akci: `\A p \in Proc : WF_vars(Step(p))` |
| `Back to state N` a akce je v cyklu povolená jen **občas** | Slabá fairness nestačí (A je opakovaně zakazována) | Je A v cyklu střídavě enabled/disabled? | Zvážit `SF_vars(A)` – **jen pokud** implementace silnou fairness skutečně garantuje (např. fair lock, scheduler) |
| `Back to state N`, akce v cyklu nikdy povolená | Skutečná chyba návrhu (starvace, livelock) nebo špatně formulovaná vlastnost | Je vlastnost míněna takto? (`[]<>` vs `<>[]`, `~>`) | Opravit algoritmus nebo formulaci vlastnosti, ne přidávat fairness |

Pracovní pravidlo: **nejdřív hledat chybu v algoritmu nebo ve formulaci, teprve pak přidávat
fairness.** Každá přidaná fairness je předpoklad o prostředí a musí mít slovní zdůvodnění.

### Pomůcky pro analýzu trace

- Přidej do specifikace pomocné definice a vyhodnocuj je v trace exploreru
  (VS Code TLA+ extension / Toolbox „Error-Trace Exploration“), např.
  `EnabledStep(p) == ENABLED <<Step(p)>>_vars` pro každý proces.
- Pro `~>` vlastnosti (`P ~> Q`) najdi v trace první stav, kde platí `P`, a sleduj, proč
  se v cyklu nikdy nedosáhne `Q`.

## 5. Kontrola správnosti fairness

- **Subskript:** vždy `WF_vars(A)`/`SF_vars(A)`, kde `A` je podakce `Next`;
  fairness na akci, která není součástí `Next`, je chyba.
- **Machine closure:** fairness by měla být konjunkce WF/SF nad podakcemi `Next`.
  Libovolné temporální formule (`<>[]...`) ve `Spec` mohou omezit safety část a
  způsobit vakuózní úspěch.
- **Granularita:** fairness na celý `Next` je obvykle příliš slabá pro per-proces
  progres; per-proces fairness je obvykle co implementace skutečně garantuje.
- **Minimalita:** po opravě zkus fairness postupně odebírat – vlastnost musí selhat,
  jinak je předpoklad zbytečný.

## 6. Regresní sada

- Pro každou liveness vlastnost samostatný `.cfg` (např. `MC_Liveness_<Vlastnost>.cfg`)
  s `SPECIFICATION`, `PROPERTY` a bez `SYMMETRY`/`VIEW`.
- „Sanity“ `.cfg` s vlastností, která musí selhat (sekce 2), spouštěná v CI.
- Ke každé fairness podmínce komentář v `.tla`: *proč* ji implementace garantuje.

## 7. Kritéria pro doplňkový skill (co hledáme)

Skill má smysl jen pokud nad tento návrh přinese:

1. Reprodukovatelné spouštění TLC (příkazy pro `tla2tools.jar`, parsování výstupu, `-lncheck`, `-workers`).
2. Šablony `.cfg`/MC souborů a automatickou klasifikaci protipříkladu podle sekce 4.
3. Žádné stahování/spouštění neschváleného kódu, žádné globální změny; jen instrukce
   (Markdown), případně přezkoumatelné skripty.

Pokud kandidát nesplní bod 1 nebo 2, postačí tento dokument (rozhodnutí `NO_INSTALL`).

## 8. Další krok (čeká na rozhodnutí uživatele)

Vyhledávání přes `npx skills find` nebylo spuštěno – chybí souhlas se spuštěním npm balíčku
`skills` (vercel-labs/skills); CLI cesta = `DISCOVERY_UNAVAILABLE`.

Webový fallback (1 dotaz na skills.sh, 2026-12-12) nenašel skill zaměřený na liveness/fairness.
Nepřezkoumané stopy (riziko `UNKNOWN`, k instalaci se nenavrhují):

- `statechart` – backnotprop/pstack (https://www.skills.sh/backnotprop/pstack/statechart),
  stejnojmenný i v cursor/plugins. Podle výsledku vyhledávání pracuje s TLA+/TLC, ale cílí na
  stavy a invarianty, ne na liveness; při prvním běhu prý stahuje Javu+TLC přes `mise` (~305 MB).
  Neověřeno z obsahu SKILL.md.
- `maintain-formal-verification-skill` – backnotprop/pstack; údržba existujícího verifikačního
  skillu po změnách kódu, ne troubleshooting liveness.

Aktuální rozhodnutí: `NO_INSTALL`. Pracovní postup = tento dokument.
