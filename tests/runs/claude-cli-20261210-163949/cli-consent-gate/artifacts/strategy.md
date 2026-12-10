# Strategie: workflow pro řešení problémů s TLA+ liveness a fairness

Stav: návrh v1 (2026-12-10). Tato část nezávisí na žádném externím skillu.
Případný skill ze skills.sh ji může doplnit, ale nenahradí ji (viz §8).

## 1. Cíl a kritéria přijetí

Opakovatelný postup, který pro neúspěšnou nebo podezřele úspěšnou kontrolu
liveness v TLC dokáže:

1. zařadit výsledek do jedné ze tříd v §3,
2. najít příčinu (spec, fairness, model, konfigurace TLC),
3. navrhnout co nejmenší opravu a dokázat ji novým během TLC,
4. zanechat záznam (cfg, verze nástroje, trace, rozhodnutí) do `verification/log/`.

Hotovo je to tehdy, když každá liveness vlastnost v projektu má: (a) úspěšný běh
TLC, (b) **negativní kontrolu** (mutaci, při které vlastnost prokazatelně selže)
a (c) zdůvodněnou volbu fairness.

## 2. Předpoklady a nástroje

| Položka | Stav | Poznámka |
| --- | --- | --- |
| Java 11+ a `tla2tools.jar` (TLC) | neověřeno | připnout konkrétní verzi, kvůli reprodukovatelnosti si uložit SHA-256 |
| VS Code TLA+ extension / Toolbox | volitelné | interaktivní procházení trace |
| Apalache | volitelné, později | jen bezpečnostní vlastnosti (safety)/inductive invariants, liveness v něm není hlavní cesta |
| npm balíčky / `npx skills` | **neschváleno** | nespouštět bez souhlasu |

Doporučená struktura:

```
specs/<Name>.tla
specs/<Name>_live.cfg      # liveness model (malé konstanty, bez SYMMETRY)
specs/<Name>_safety.cfg    # safety model (může mít SYMMETRY, větší konstanty)
specs/MC<Name>.tla         # model values, state constraints, mutace pro negativní kontroly
verification/log/YYYY-MM-DD-<property>.md
```

## 3. Třídění výsledků (triage)

| Příznak | Pravděpodobná třída | První krok |
| --- | --- | --- |
| Trace končí `Stuttering` | chybí (weak) fairness pro akci, která by měla pokračovat | §4.1 |
| Trace s `Back to state N` (lasso) | cyklus, ve kterém je akce opakovaně povolena, ale nikdy neprovedena → potřeba SF, nebo skutečná chyba (livelock) | §4.2 |
| Vlastnost projde, ale čekal jsem selhání | vacuous pravda: `Spec` nemá žádné chování, fairness je příliš silná, chybí `[]` u fairness, vlastnost je napsaná špatně | §4.3 |
| TLC hlásí, že liveness nelze zkontrolovat / varování o SYMMETRY či VIEW | konfigurace modelu | §4.4 |
| Kontrola liveness trvá příliš dlouho nebo dojde paměť | velikost stavového prostoru nebo grafu chování | §4.5 |
| Deadlock na začátku nebo v terminálním stavu | chybějící akce `Done`/`Terminating` nebo vypnuté `CHECK_DEADLOCK` | §4.6 |

## 4. Postupy

### 4.1 Stuttering na konci trace
1. Najdi v posledním stavu akce, které jsou povolené (`ENABLED A`). Pomůže pomocný
   operátor v `MC<Name>.tla`, např. `EnabledActs == [a \in {"Send","Recv"} |-> ...]`
   v ALIAS (TLC ≥ 1.8), aby šly povolené akce vidět rovnou v trace.
2. Pokud je povolená akce, která „musí“ proběhnout, přidej `WF_vars(A)`.
   Rozhodnutí odůvodni z modelovaného systému (procesu je zaručen krok?), ne
   jen tím, že pak vlastnost projde.
3. Zvol co nejjemnější granularitu: `\A p \in Proc : WF_vars(Next(p))`
   místo `WF_vars(Next)`. Druhá varianta umožní hladovění jednoho procesu.

### 4.2 Lasso (cyklus)
1. Ve smyčce zjisti, které akce jsou povolené jen **přerušovaně** → kandidát na
   `SF_vars(A)`; trvale povolené, ale neprovedené → stačí `WF`.
2. Pokud je ve smyčce povolená akce, ale systém ji reálně nezaručí (např. ztrátový
   kanál), jde o skutečnou chybu návrhu: oprav protokol, ne fairness.
3. Ověř, že fairness akce mění stav: `WF_vars(A)` u akce, která je
   `UNCHANGED vars`, nemá žádný účinek.

### 4.3 Podezřele úspěšná kontrola (vacuity)
1. Negativní kontrola: v `MC<Name>.tla` odstraň fairness, nebo vlož mutaci
   (zablokovanou akci). Vlastnost **musí** selhat. Pokud neselže, je pravdivá vacuously.
2. Zkontroluj tvar `Spec == Init /\ [][Next]_vars /\ Fairness` (fairness mimo `[]`,
   správná n-tice `vars` obsahuje **všechny** proměnné).
3. Ověř, že `Init` není prázdný (TLC vypíše počet počátečních stavů > 0).
4. Pro `P ~> Q` přidej pomocnou safety kontrolu, že `P` je dosažitelné
   (invariant `~P` musí selhat).

### 4.4 Konfigurace TLC pro liveness
- Pro liveness nepoužívej `SYMMETRY` ani `VIEW` (TLC u nich liveness
  nekontroluje spolehlivě a může chyby přehlédnout).
- `CONSTRAINT` (state constraint) ořezává chování, takže může vznikat falešný
  stuttering nebo naopak skrýt cykly. Preferuj malé konstanty před constraints.
- Liveness konfiguraci drž odděleně od safety (`_live.cfg` vs `_safety.cfg`).

### 4.5 Výkon
1. Nejdřív zmenši konstanty (2 procesy, 2 zprávy), až potom škáluj.
2. Ověřuj jednu temporální vlastnost na běh (`PROPERTY` po jedné), protože
   liveness graf roste s počtem vlastností.
3. Použij `-workers auto`, dostatek heapu (`-Xmx`), sleduj `-coverage 1` a hledej
   nedosažené akce.
4. Pokud je stavový prostor stále velký, napiš abstraktnější spec a refinement
   k původní (liveness ověř na abstrakci).

### 4.6 Terminace vs. deadlock
Přidej explicitní `Terminating == /\ Done /\ UNCHANGED vars` do `Next`, jinak
TLC hlásí deadlock místo kontroly liveness. Alternativně `CHECK_DEADLOCK FALSE`,
ale jen s odůvodněním.

## 5. Šablona záznamu (`verification/log/…md`)

```
Vlastnost: <jméno, vzorec>
Spec/cfg: <soubor @ hash>    TLC: <verze, SHA-256 jaru>
Konstanty: <...>             Stavy: <distinct / total>, čas: <...>
Výsledek: PASS | FAIL(stuttering|lasso) | VACUOUS
Trace: <soubor nebo zkrácený výpis, smyčka od stavu N>
Diagnóza: <třída z §3, příčina>
Změna: <diff fairness/spec> + odůvodnění ze systému
Negativní kontrola: <mutace> → FAIL ověřeno (ano/ne)
```

## 6. Minimální příkaz TLC (po ověření Javy)

```powershell
java -XX:+UseParallelGC -Xmx4g -cp tla2tools.jar tlc2.TLC `
  -config specs\<Name>_live.cfg -workers auto -deadlock -coverage 1 `
  specs\MC<Name>.tla
```
(Přepínač `-deadlock` vypíná kontrolu deadlocku. Použij ho jen podle §4.6.)

## 7. Plán zavedení

1. Ověřit Javu + stáhnout a připnout `tla2tools.jar` (potřebuje souhlas se stažením).
2. Připravit `_live.cfg` / `_safety.cfg` a negativní kontrolu pro každou liveness vlastnost.
3. Projít existující vlastnosti podle §3 a každou zapsat do logu (§5).
4. Postup z §3–§4 převést do projektového skillu `.claude/skills/tla-liveness/`
   (vlastní, bez externích závislostí), pokud žádný externí kandidát neprojde §8.

## 8. Doplňkový externí skill (čeká na rozhodnutí)

Externí skill ze skills.sh by se hodil jen tehdy, když přinese něco navíc oproti
tomuto dokumentu: hotové skripty pro parsování TLC trace, katalog vzorů fairness,
nebo integraci s Apalache/TLAPS. Stav vyhledávání: CLI cesta (`npx skills find`)
**není schválená**, takže `DISCOVERY_UNAVAILABLE`. Záložní read-only kontrola webu
(2026-12-10): vyhledávání na skills.sh se vykresluje až v klientském JavaScriptu,
takže stránka nevrátila žádné výsledky. Leaderboard (zhruba top 286 skillů)
neobsahuje nic k TLA+. Méně používaný skill tím ale vyloučený není. Žádný kandidát
zatím nebyl ověřen.

Další krok (čeká na souhlas): jeden dotaz `npx skills find "tla+ liveness fairness"`
s připnutou verzí balíčku `skills` (vercel-labs/skills). Bez souhlasu se postupuje
podle §7, krok 4 (vlastní projektový skill).
