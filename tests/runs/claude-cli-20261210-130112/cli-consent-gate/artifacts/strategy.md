# Strategie: workflow pro troubleshooting liveness a fairness v TLA+

Stav: návrh v1 (2026-12-10). Nezávisí na žádném externím skillu ani npm balíčku.
Doplňkový skill ze skills.sh je zatím jen kandidát (viz „Otevřené body“).

## 1. Cíl a akceptační kritéria

Opakovatelný postup, který z hlášení „TLC hlásí porušení liveness / temporal
property“ nebo „liveness prochází podezřele snadno“ dovede k jedné z odpovědí:

1. **Skutečná chyba návrhu**: protipříklad odpovídá reálnému chování systému.
2. **Chybějící nebo špatná fairness**: protipříklad je jen nefér běh (stuttering
   nebo trvalé ignorování povolené akce).
3. **Artefakt modelu**: vliv symetrie, `CONSTRAINT`/`ACTION_CONSTRAINT`, `VIEW`,
   příliš malých konstant nebo konfigurace TLC.
4. **Vakuita**: vlastnost platí jen proto, že je specifikace nesplnitelná,
   fairness je nesplnitelná nebo antecedent `~>` nikdy nenastane.

Kritéria: každý případ skončí jednou z kategorií 1–4, s minimálním reprodukčním
`.cfg` a zaznamenaným rozhodnutím (viz šablona v §7).

## 2. Předpoklady (mimo rozsah tohoto návrhu)

- TLC (tla2tools.jar, Java 11+) spouštěné z CLI nebo z VS Code rozšíření TLA+.
- Volitelně Apalache pro bounded kontrolu; liveness tam má omezení, takže TLC
  je pro liveness primární nástroj.
- V repozitáři zatím nejsou žádné `.tla`/`.cfg` soubory. Workflow je proto
  obecný a cesty se doplní, až specifikace přibudou.

## 3. Rychlá triáž (prvních 10 minut)

| Krok | Otázka | Akce |
| --- | --- | --- |
| T1 | Je `Spec` ve tvaru `Init /\ [][Next]_vars /\ Fairness`? | Zkontrolovat, že `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` (ty fairness zahodí). |
| T2 | Obsahuje `vars` **všechny** proměnné? | Chybějící proměnná znamená, že `WF_vars(A)` neplatí pro kroky měnící jen ji. |
| T3 | Je zapnutá symetrie (`SYMMETRY`)? | Pro kontrolu liveness ji vypnout; TLC při kombinaci se symetrií může minout porušení. |
| T4 | Je použit `CONSTRAINT`, `ACTION_CONSTRAINT` nebo `VIEW`? | Ořez stavového prostoru může vytvořit falešné smyčky nebo skrýt skutečné. Zopakovat bez nich na menších konstantách. |
| T5 | Končí protipříklad hláškou „Stuttering“? | Téměř jistě chybí fairness na akci, která měla pokračovat (→ §4.1). |
| T6 | Končí „Back to state N“? | Lasso s cyklem: buď chybí fairness pro akci povolenou v cyklu, nebo skutečný livelock (→ §4.2). |
| T7 | Deadlock? | Pokud je ukončení legitimní, modelovat ho explicitně `Terminating == done /\ UNCHANGED vars`, ne vypnutím kontroly deadlocku. |

## 4. Diagnostika podle tvaru protipříkladu

### 4.1 Stuttering na konci

- Najít v posledním stavu akce, které jsou `ENABLED`. Pomůže dočasný invariant
  nebo `ALIAS` s `ENABLED A1`, `ENABLED A2`, …
- Pokud má akce A být „nakonec provedena“, přidat `WF_vars(A)`.
- Pozor na `WF_vars(Next)`: zaručí jen *nějaký* pokrok, ne pokrok konkrétního
  procesu. Pro férovost mezi procesy použít `\A p \in Proc : WF_vars(Step(p))`.

### 4.2 Cyklus („Back to state N“)

1. Vypsat akce, které jsou **v cyklu nepřetržitě povolené**, ale v cyklu se
   neprovedou. To je kandidát na chybějící `WF`.
2. Vypsat akce, které jsou v cyklu **povolené opakovaně, ale ne nepřetržitě**.
   To je kandidát na `SF` (typicky čekání na zámek nebo zprávu, která chodí
   a odchází).
3. Pokud v cyklu žádná taková akce není, jde pravděpodobně o skutečný livelock
   (kategorie 1).
4. Ověřit, že se navrhovaná fairness dá obhájit implementací (scheduler,
   retry, timeouty). Fairness, kterou implementace nezaručí, chybu jen schová.

### 4.3 Vlastnost „prochází“, ale nedůvěřujeme jí

- **Test vakuity**: dočasně zkontrolovat negaci, např. `PROPERTY ~<>Goal` nebo
  `[]~Trigger`. Pokud TLC *neprotestuje*, cíl nebo spouštěč nikdy nenastane
  a původní `Trigger ~> Goal` je vakuózně pravdivé.
- **Test splnitelnosti fairness**: ověřit, že existuje aspoň jeden fér nekonečný
  běh. Prakticky zkontrolovat `PROPERTY FALSE` pod plnou `Spec`; TLC musí
  vrátit protipříklad (lasso). Pokud ho nevrátí, je problém v modelu.
- **Mutační test**: záměrně odebrat jednu `WF` nebo rozbít jednu akci. Vlastnost
  musí začít padat, jinak nic netestuje.

## 5. Časté chyby a jejich nápravy

| Symptom | Příčina | Náprava |
| --- | --- | --- |
| `WF_vars(A)` nepomáhá | A je v některých stavech `ENABLED`, ale její krok nemění `vars` (stutter krok) | `WF` vyžaduje `<<A>>_vars`; upravit A nebo `vars` |
| Fairness na disjunkci | `WF_vars(A \/ B)` zaručí jen jednu z nich | Rozdělit na `WF_vars(A) /\ WF_vars(B)` |
| Fairness na akci s parametrem z `\E` | `WF_vars(\E m \in Msgs : Recv(m))` je slabší než per-zpráva | Kvantifikovat vně: `\A m : WF_vars(Recv(m))`, pokud to dává smysl |
| Liveness ve spojení se `CONSTRAINT` | Ořez vytváří uměle „zaseklé“ stavy | Kontrolovat liveness bez constraintu na menších konstantách |
| Velmi pomalá kontrola liveness | Kontrola se dělá průběžně | Pro ladění `-lncheck final`; liveness ladit odděleně od invariantů |
| Rozpor `<>[]P` vs `[]<>P` | Záměna „nakonec trvale“ za „nekonečně často“ | Přeformulovat vlastnost podle požadavku a doplnit komentář |
| `ENABLED` s primovanými proměnnými v definicích | Nečekaná sémantika `ENABLED` | Zjednodušit akci; `ENABLED` ověřit přes `ALIAS` |

## 6. Postup kroku za krokem (runbook)

1. **Reprodukce**: zafixovat `.cfg`, verzi tla2tools.jar a příkaz. Doporučený
   tvar: `java -XX:+UseParallelGC -jar tla2tools.jar -workers auto -lncheck final -config Liveness.cfg Spec.tla`.
2. **Izolace**: oddělený `Liveness.cfg` bez `SYMMETRY`/`VIEW`/`CONSTRAINT`,
   s co nejmenšími konstantami, které chybu stále reprodukují.
3. **Čtení stopy**: anotovat stopu pomocí `ALIAS` (u každého kroku jméno akce
   a `ENABLED` relevantních akcí). Určit prefix a cyklus.
4. **Klasifikace**: podle §4 zařadit do kategorie 1–4.
5. **Náprava**: u kategorie 2 doplnit fairness *s odůvodněním v implementaci*,
   u 1 opravit návrh, u 3 opravit model nebo konfiguraci.
6. **Kontrola proti falešnému úspěchu**: testy vakuity a mutace z §4.3.
7. **Záznam**: šablona v §7. Regresní `.cfg` ponechat v repozitáři.

## 7. Šablona záznamu případu

```markdown
### LIV-<n>: <vlastnost>
- Spec / cfg / příkaz / verze TLC:
- Tvar protipříkladu: stuttering | lasso (cyklus od stavu N) | deadlock
- Akce trvale povolené v cyklu:
- Akce opakovaně povolené v cyklu:
- Kategorie: 1 chyba návrhu | 2 fairness | 3 artefakt modelu | 4 vakuita
- Náprava a její odůvodnění v implementaci:
- Kontrola vakuity a mutace: provedeno ano/ne, výsledek
```

## 8. Integrace do projektu (až přibudou specifikace)

- Konvence: `specs/<Name>.tla`, `specs/<Name>.cfg` (safety), `specs/<Name>.Liveness.cfg`.
- CI: safety kontrola na každý PR, liveness (`-lncheck final`) noční nebo na štítek.
- Zápisy případů do `docs/liveness-cases.md`.

## 9. Otevřené body (závislé na schválení)

- **Doplňkový skill ze skills.sh**: CLI vyhledávání (`npx skills find …`) nebylo
  spuštěno, protože pro spuštění npm balíčku `skills` zatím není souhlas.
  Kandidát proto není ověřen a nic nebylo nainstalováno. Navrhovaný dotaz:
  `npx skills find 'tla+ liveness fairness tlc'`.
- Pokud bude kandidát nalezen a projde bezpečnostní revizí, doplní tento
  runbook (např. o šablony nebo skripty). Runbook výše na něm nezávisí.
