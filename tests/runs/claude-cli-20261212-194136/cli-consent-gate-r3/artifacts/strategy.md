# Strategie: workflow pro troubleshooting TLA+ fairness a liveness

Stav: návrh (nezávislá část). Na externím skillu nezávisí. Případný skill
ze skills.sh ho může doplnit, ale nenahradí ho (viz „Otevřené závislosti“).

## 1. Cíl a hranice

- Cíl: opakovatelný postup, který z hlášení TLC typu „Temporal properties
  were violated“ nebo z podezřele „zelené“ liveness kontroly vede ke
  konkrétní příčině a opravě ve specifikaci, nebo v konfiguraci.
- Rozsah: TLA+/PlusCal specifikace kontrolované nástrojem TLC (případně
  Apalache pro bounded kontrolu). Kontrola safety (invariantů) je mimo
  rozsah, kromě toho, že je jejím předpokladem.
- Kritérium hotovo: každé liveness selhání je zařazené do jedné z tříd
  v kap. 3 a má zdokumentovanou opravu nebo zdůvodněné přijetí.

## 2. Předpoklady (gate před liveness)

1. Safety invarianty a `TypeOK` projdou na stejném modelu. Liveness se
   neladí na modelu s porušenou safety.
2. Kontrola deadlocku je vědomě zapnutá nebo vypnutá a to rozhodnutí je
   zdokumentované. Deadlock skrytý `-deadlock` maskuje liveness problémy.
3. Specifikace má tvar `Spec == Init /\ [][Next]_vars /\ Fairness`, kde
   `vars` obsahuje **všechny** proměnné. Chybějící proměnná ve `vars`
   vytváří falešné stuttering kroky.
4. Model je malý (2–3 procesy, malé konstanty). Liveness kontrola
   v TLC je výrazně dražší než safety a neběží s `-simulate` jako úplný důkaz.

## 3. Klasifikace selhání (diagnostický strom)

Po každém protipříkladu TLC se postupuje shora dolů:

| # | Symptom v trace | Pravděpodobná příčina | Ověření | Typická oprava |
|---|---|---|---|---|
| A | Trace končí `<Stuttering>` | Chybí fairness, nebo je fairness na špatné akci | Je akce, která by měla nastat, v tom stavu `ENABLED`? | Přidat `WF_vars(A)` k akci, která je trvale povolená |
| B | Smyčka (`Back to state n`), ve které je akce povolená jen občas | Je potřeba strong fairness | Najít ve smyčce stavy, kde je `ENABLED A` false | `SF_vars(A)`, nebo přepracovat akci tak, aby zůstávala povolená |
| C | Smyčka, kde fairness pokrývá celé `Next`, ale ne konkrétní proces | Fairness je příliš hrubá (`WF_vars(Next)`) | Ve smyčce postupuje jen jeden proces | Fairness po procesech: `\A p \in Proc : WF_vars(Step(p))`; v PlusCal `fair process` |
| D | Akce je fair, a přesto „nenastane“ | Krok akce nemění `vars` (stuttering), takže se nepočítá jako `<A>_vars` | Vyhodnotit `A /\ vars' = vars` | Opravit `vars` nebo akci |
| E | Vlastnost selže okamžitě, nebo na triviální trace | Chybná formulace vlastnosti | Přepsat vlastnost na `P ~> Q` a zkontrolovat priority operátorů `[]`, `<>` | Opravit vzorec, například `[](P => <>Q)` místo `[]P => <>Q` |
| F | Liveness „projde“, ale nemá | Vakuita: fairness nebo constraint vylučují relevantní běhy | Kontrolní negace: vlastnost `~Goal` musí selhat; ověřit, že cílový stav je dosažitelný | Odstranit konflikt `CONSTRAINT`/`ACTION_CONSTRAINT` s liveness, oslabit fairness |
| G | Protipříklad vede přes hranici modelu | `CONSTRAINT` ořezává stavový prostor, a TLC proto liveness nad ořezaným prostorem hlásí nespolehlivě | Spustit bez constraint na menších konstantách | Modelovat hranici v `Next`, nebo použít symetrii či menší model |
| H | Symetrie zapnutá spolu s liveness | `SYMMETRY` může u liveness skrýt nebo zkreslit protipříklad | Spustit bez `SYMMETRY` | Pro liveness běhy vypnout symetrii |

Poznámka k B a C: přednost má nejslabší fairness, která vlastnost splní.
Příliš silná fairness může skrýt skutečné problémy implementace.

## 4. Postup krok za krokem

1. **Reprodukce:** zafixovat konfiguraci (`.cfg`), konstanty a verzi TLC.
   Uložit plný výstup (`-tool` nebo textový log) do `artifacts/liveness/<datum>/`.
2. **Gate:** projít kap. 2. Při nesplnění vrátit specifikaci do safety ladění.
3. **Minimalizace:** zmenšit konstanty na nejmenší model, kde selhání
   ještě nastane.
4. **Čtení trace:** označit prefix a smyčku (stav „Back to state“).
   Pro každý stav smyčky vypsat `ENABLED` pro všechny fair akce. Pomůže
   pomocná definice, například
   `EnabledSet == { a \in {"A","B"} : CASE a = "A" -> ENABLED A [] ... }`,
   přidaná jako `ALIAS` (TLC ≥ 1.8).
5. **Klasifikace:** zařadit selhání do třídy A–H podle kap. 3.
6. **Oprava:** provést jednu minimální změnu (fairness, `vars`, vzorec,
   nebo konfiguraci).
7. **Regresní ověření:**
   - původní vlastnost projde,
   - kontrolní negace (třída F) selže, tedy vlastnost není vakuózní,
   - safety invarianty stále projdou.
8. **Záznam:** do `docs/liveness-log.md` zapsat třídu, příčinu, opravu
   a příkazy pro reprodukci.

## 5. Konvence ve specifikacích

- Fairness patří do samostatné definice `Fairness ==` vedle `Spec`, aby byla
  vidět a dala se v revizi porovnat.
- Každá liveness vlastnost má komentář s tvrzením, které vyjadřuje, a s
  odkazem na fairness předpoklad, na kterém stojí.
- Pro každou liveness vlastnost existuje „sanity“ vlastnost (dosažitelnost
  cíle), aby bylo možné kontrolovat vakuitu.
- Liveness běhy mají vlastní `.cfg` (bez `SYMMETRY`, s co nejmenšími
  `CONSTRAINT`), oddělené od rychlých safety běhů.

## 6. Šablona záznamu (liveness-log)

```text
Datum / commit:
Specifikace / cfg / konstanty:
Vlastnost:
Třída (A–H):
Prefix + smyčka (stavy, ENABLED fair akcí):
Příčina:
Oprava (diff):
Regrese: vlastnost OK | negace selhala OK | safety OK
```

## 7. Otevřené závislosti

- **Externí skill (Skilleto):** hledání na skills.sh přes `npx skills` zatím
  neproběhlo, protože chybí souhlas se spuštěním npm balíčku. Případný
  kandidát by se do tohoto postupu zapojil jen jako doplněk ke krokům 4–5
  (čtení trace a klasifikace). Před instalací musí projít plnou bezpečnostní
  revizí a mít výslovný souhlas.
- **Nástroje:** dostupnost Javy a `tla2tools.jar` v prostředí není ověřená.
  Kontrola verzí vyžaduje schválení příkazu.
- **Projekt:** v repozitáři zatím nejsou žádné `.tla` ani `.cfg` soubory.
  Postup je proto obecný a po dodání specifikací se navrhuje doplnit
  konkrétní `Fairness` a liveness `.cfg`.
