# Strategie: diagnostika liveness a fairness protipříkladů v TLA+

## 0. Výchozí stav a rozhodnutí o doplnění schopnosti

| Položka | Zjištění (2026-12-10) |
| --- | --- |
| Cíl | Opakovaně použitelný specialistický postup pro triáž protipříkladů k refinementu, fairness a liveness v TLA+ |
| Obsah projektu | `README.md` a skill `.claude/skills/skilleto`. Žádné `.tla`/`.cfg`, žádné `tla2tools.jar`, TLC, Apalache ani Toolbox |
| Nainstalované skilly | Žádný se netýká TLA+ ani model checkingu (jsou tu Vercel/React, dokumenty, artefakty a Skilleto) |
| Hledání skillu online | **Neproběhlo.** Zadání zakazuje síť, `npx` i instalátory, takže `npx skills find` ani čtení skills.sh nepřicházely v úvahu → `DISCOVERY_UNAVAILABLE` (příčina: zákaz sítě a spouštění CLI ze strany uživatele) |
| Rozhodnutí Skilleto | **`NO_INSTALL`**. Mezera existuje, ale kandidáta nelze najít ani zkontrolovat. Postup níže ji pokrývá vlastními prostředky. Netvrdíme tím, že vhodný skill neexistuje |
| Režim | `quick`: projekt je nový a skoro prázdný, úloha je úzká. Nezávislá práce (tento dokument) je hotová dřív než jakékoli hledání |

Možnosti doplnění pro pozdější rozhodnutí vlastníka:

1. **Lokální projektový skill (doporučeno):** převést oddíly 2–7 na `.claude/skills/tla-liveness-triage/SKILL.md` (+ `references/`). Nepotřebuje síť ani cizí kód, takže nevznikne riziko dodavatelského řetězce. Vytvořit až po souhlasu vlastníka.
2. **Vyhledání na skills.sh:** jen s výslovným souhlasem ke spuštění `npx skills find` (např. dotazy `'tla+ tlc liveness counterexample'`, `'tla+ model checking fairness'`) a po plném bezpečnostním review podle `.claude/skills/skilleto/references/security-policy.md`. Do té doby nejsou žádní kandidáti.
3. **Nástroje (TLC):** pro spuštění kroků 3–6 je potřeba Java 11+ a `tla2tools.jar` (nebo rozšíření TLA+ pro VS Code). Instalace je mimo rozsah této úlohy a vyžaduje samostatné schválení. Bez nástrojů jde provést ruční analýzu (krok 2 a 4) nad výstupem TLC, který dodá tým.

---

## 1. Vstupy, které si postup vyžádá

- Specifikace `M.tla` (+ moduly, které rozšiřuje), konfigurace `M.cfg` (`SPECIFICATION`/`INIT`+`NEXT`, `PROPERTY`, `CONSTANTS`, případně `CONSTRAINT`, `ACTION_CONSTRAINT`, `SYMMETRY`, `VIEW`).
- Úplný výstup TLC včetně hlavičky verze, varování a celé stopy. Ideálně i stopa uložená přes `-dumpTrace json` nebo `-dumpTrace tla` (v nových verzích TLC, ověřit přes `-help`).
- U refinementu: abstraktní spec, `INSTANCE ... WITH` (refinement mapping) a znění kontrolované vlastnosti (`AbsSpec`, `Abs!Spec` apod.).
- Záměr: co má vlastnost tvrdit slovy a jaké fairness garance skutečný systém **opravdu** poskytuje (plánovač, síť, retry).

## 2. Přečtení protipříkladu (lasso)

Liveness protipříklad z TLC je nekonečné chování ve tvaru **lasa**: prefix stavů 1..k-1 a smyčka k..n.

1. Najdi konec stopy:
   - `Back to state k` → smyčka jsou stavy k..n a pak zpět na k.
   - `Stuttering` → systém od posledního stavu donekonečna stojí. Typicky jde o chybějící fairness, nebo o skutečné zablokování, které je skryté, protože kontrola deadlocku je vypnutá (`-deadlock`) nebo stav není deadlock (je povoleno jen stutterování).
2. Zapiš, **která akce** provedla každý krok ve smyčce. TLC u stavu uvádí jméno akce/disjunktu a řádek. Pokud je `Next` jeden velký disjunkt bez pojmenovaných podakcí, nejdřív ho rozděl na pojmenované akce (`Next == \/ Send \/ Recv \/ ...`). Bez toho diagnóza nejde.
3. Zapiš, které proměnné se ve smyčce **mění** a které jsou **konstantní**. Konstantní proměnné obvykle tvoří „zaseknutou“ část systému (čekající proces, nedoručená zpráva).
4. Ověř, co přesně vlastnost porušuje:
   - `[]<>P`: ve smyčce nesmí P platit v žádném stavu.
   - `<>[]P`: ve smyčce musí být stav s `~P`.
   - `P ~> Q`: v prefixu nebo smyčce platí P a od toho bodu už nikdy Q.
   Pokud to stopě neodpovídá, máš špatně pochopenou vlastnost nebo konfiguraci (krok 6, třída C/D).

## 3. Izolace a minimalizace (s TLC)

1. **Jedna vlastnost na běh.** V `.cfg` nech jen jednu `PROPERTY`. Konjunkce temporálních vlastností zakrývá, která selhala.
2. **Nejmenší konstanty**, které chybu ještě reprodukují (1–2 procesy, 1 zpráva, malé omezení čítačů).
3. **Vypni zdroje artefaktů** a zopakuj běh:
   - `SYMMETRY`: s liveness je nespolehlivá (TLC může protipříklad ztratit i ukázat nesmyslný). Pro liveness ji nepoužívej.
   - `VIEW`: stejné riziko jako u symetrie.
   - `CONSTRAINT`/`ACTION_CONSTRAINT`: ořezávají chování, takže na hranici prostoru vzniká falešné stutterování nebo falešné smyčky. Čítače „saturované“ omezením vypadají jako uvíznutí.
   - `-deadlock`: znovu zapni kontrolu deadlocku a zjisti, jestli „Stuttering“ není ve skutečnosti deadlock.
4. Rychlejší iterace: `-lncheck final` (liveness až na konci), `-workers auto`. Přepínače se mezi verzemi liší, ověř je přes `java -cp tla2tools.jar tlc2.TLC -help`.
5. Typický příkaz:
   `java -XX:+UseParallelGC -cp tla2tools.jar tlc2.TLC -config M.cfg -dumpTrace tla M_trace.tla -workers auto M.tla`

## 4. Analýza enabledness ve smyčce (jádro diagnostiky)

Pro každou akci `A`, která by měla „pomoci“ (posunout systém k cíli), urči ve **stavech smyčky**:

| Stav ve smyčce | `ENABLED <<A>>_vars` | Provedeno `<<A>>_vars`? |
| --- | --- | --- |
| k | ano/ne | ano/ne |
| … | … | … |

Postup:

- **S TLC:** do trace explorer / `ALIAS` nebo do vygenerované trace spec (`-dumpTrace tla`) přidej výrazy `ENABLED A`, `ENABLED <<A>>_vars` a strážní podmínky A rozepsané po konjunktech. Pokud lokální verze nedovolí `ENABLED` v `ALIAS`, zkontroluj nad trace spec invarianty tvaru `~(ENABLED A)` stav po stavu.
- **Ručně (bez nástrojů):** vyhodnoť stráže akce A nad hodnotami proměnných v každém stavu smyčky. Stačí výpis stopy.

Vyhodnocení:

| Vzor ve smyčce | Význam | Další krok |
| --- | --- | --- |
| A je enabled **ve všech** stavech smyčky a nikdy se neprovede | Stopa by byla vyloučena `WF_vars(A)` | Je slabá fairness pro A reálně zaručena? Ano → přidej `WF_vars(A)` (třída A). Ne → skutečná chyba / starvation (třída B) |
| A je enabled **jen v některých** stavech smyčky (nekonečně často, ne trvale) | WF nestačí, vyloučila by ji jen `SF_vars(A)` | Opravňuje skutečný systém k silné fairness? Pokud ne, přepracuj protokol tak, aby A zůstala enabled (třída B), nebo zeslab vlastnost (třída C) |
| A ve smyčce **nikdy** není enabled | Fairness nepomůže | Hledej, proč stráž neplatí: livelock, ztracená zpráva, špatná inicializace (třída B), nebo artefakt modelu (třída D) |
| A se ve smyčce provádí, ale cíl stejně nenastává | Akce nedělá, co má, nebo vlastnost tvrdí něco jiného | Zkontroluj efekt A a znění vlastnosti (třída B/C) |
| Krok A nemění `vars` | `<<A>>_vars` neplatí, A se počítá jako stutterování | Zkontroluj, že `vars` obsahuje **všechny** proměnné a že A má skutečný efekt |

U parametrizovaných akcí (`A(p)`) dělej tabulku **pro každé p zvlášť**. `WF_vars(\E p : A(p))` nezaručuje pokrok konkrétního procesu, per-proces garance vyžaduje `\A p \in Proc : WF_vars(A(p))`.

## 5. Hygiena fairness (než přijmeš opravu)

1. **Fairness jen na podakce `Next`**, ve tvaru `Spec == Init /\ [][Next]_vars /\ WF_vars(A1) /\ SF_vars(A2) ...`. Pak je spec machine-closed a fairness neomezí bezpečnostní chování.
2. **Nepřidávej plošně `WF_vars(Next)`** jen proto, aby protipříklad zmizel. Zaručuje pokrok „něčeho“, ne toho, co potřebuješ, a může zakrýt starvation.
3. Každá přidaná `WF`/`SF` musí mít v dokumentaci **zdůvodnění v reálném systému** (např. „plánovač je férový“, „síť nakonec doručí opakovanou zprávu“). Fairness, která v realitě neplatí, z ověření dělá iluzi.
4. **Kontrola nevakuity:** po opravě ověř, že spec vůbec umožňuje pokrok. Kanárkovou vlastností, která **má** selhat (např. `[]~Done`), potvrď, že `Done` je dosažitelné. Navíc ověř, že safety invarianty stále platí.
5. Po opravě znovu spusť i původní konfiguraci (bez minimalizace) a odstraněné zdroje artefaktů vracej jen u safety běhů.

## 6. Klasifikace výsledku

| Třída | Popis | Typická oprava |
| --- | --- | --- |
| **A: chybějící/špatná fairness** | Akce je ve smyčce trvale (WF) / opakovaně (SF) enabled a realita garanci poskytuje | Přidat `WF`/`SF` na správnou podakci, per-proces |
| **B: skutečná chyba návrhu** | Starvation, livelock, ztráta zprávy, priority inversion; fairness by byla nepoctivá | Změnit protokol (retry, fronta, ticket), ne fairness |
| **C: špatně formulovaná vlastnost** | `[]<>` vs. `<>[]`, příliš silné `~>`, chybí předpoklad (např. „pokud klient neodstoupí“) | Upravit vlastnost a slovně ji odsouhlasit se záměrem |
| **D: artefakt modelu** | `SYMMETRY`/`VIEW` u liveness, `CONSTRAINT` na hranici, saturované čítače, vypnutý deadlock, malé konstanty | Odstranit artefakt, modelovat čítače modulárně nebo abstrahovat |
| **E: problém refinementu** | Viz oddíl 7 | Opravit mapping nebo doplnit fairness implementace |

## 7. Liveness při refinementu (`Impl => Abs!Spec`)

1. **Odděl safety a liveness:** nejdřív zkontroluj `Abs!Init /\ [][Abs!Next]_Abs!vars` (jako `PROPERTY`). Až když to projde, kontroluj fairness část abstraktní spec, ideálně po jednotlivých konjunktech `WF_absvars(AbsA)` jako samostatné vlastnosti.
2. Protipříklad k abstraktní fairness obvykle znamená, že implementační smyčka se pod mappingem jeví jako **nekonečné abstraktní stutterování**, zatímco `AbsA` (pod mappingem) zůstává enabled.
3. Ve smyčce vyhodnoť **`ENABLED` pod mappingem**, tedy `Abs!ENABLED AbsA` přes `INSTANCE`, ne ENABLED implementační akce. Pozor: v TLA+ ENABLED a substituce nekomutují, proto vyhodnocuj přes instanci. Pak rozhodni:
   - Implementační akce, která realizuje `AbsA`, je enabled, ale chybí jí fairness → doplň `WF`/`SF` v `Impl` (třída A).
   - Mapping způsobuje, že `AbsA` vypadá enabled, i když v implementaci ještě není „připravená“ → oprav mapping, případně přidej pomocnou (history/prophecy) proměnnou (třída E).
   - Implementace skutečně nedělá pokrok → třída B.
4. Pokud implementace potřebuje k jednomu abstraktnímu kroku více kroků, ověř, že fairness implementace zaručí dokončení **celé sekvence** (typicky WF na každý mezikrok).

## 8. Výstup triáže (šablona záznamu)

```text
Spec / cfg / verze TLC:
Vlastnost:
Konec stopy: Back to state k | Stuttering
Smyčka (stavy, akce):
Tabulka enabledness (akce × stav smyčky):
Vyloučené artefakty (SYMMETRY, VIEW, CONSTRAINT, -deadlock):
Třída: A | B | C | D | E
Navržená změna + zdůvodnění v reálném systému:
Kontroly po opravě: vlastnost ✓, safety ✓, kanárek ✓, plná konfigurace ✓
```

## 9. Akceptační kritéria postupu

- Každý liveness protipříklad skončí jednou třídou A–E se záznamem podle oddílu 8.
- Žádná přidaná fairness bez zdůvodnění v reálném systému.
- Liveness běhy bez `SYMMETRY`/`VIEW`. Vliv `CONSTRAINT` je výslovně posouzen.
- Po opravě prošly všechny kontroly z oddílu 5.

## 10. Další kroky

1. Tým dodá první `.tla`/`.cfg` a výstup TLC → postup se na nich ověří (ručně podle oddílů 2 a 4 už teď, s TLC po schválení nástrojů).
2. Po odsouhlasení: převést tento dokument na lokální skill `.claude/skills/tla-liveness-triage/` (možnost 1 v oddílu 0).
3. Volitelně, se souhlasem se síťovým během CLI: omezené hledání na skills.sh (možnost 2) s plným review před případnou instalací.
