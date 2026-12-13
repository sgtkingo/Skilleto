# Strategie: diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Cíl: když TLC ohlásí `Temporal properties were violated`, rychle a systematicky
rozhodnout, **co protipříklad znamená**: skutečnou chybu návrhu (livelock,
starvation), chybějící nebo špatnou fairness, chybnou formulaci vlastnosti, nebo
artefakt modelu (konstanty, `CONSTRAINT`, `SYMMETRY`, `VIEW`). Postup je psaný
pro zámek (lock prototype), ale platí obecně.

---

## 0. Zásady

- „Žádný protipříklad“ znamená jen „pro tento model a tyto meze“. Nikdy „dokázáno“.
- Každá fairness podmínka je **předpoklad o prostředí/plánovači**. Přidat WF/SF
  jen proto, aby protipříklad zmizel, je skrývání chyby, ne oprava. Každý
  fairness konjunkt musí mít v komentáři zdůvodnění, proč ho reálný systém splňuje.
- Liveness se diagnostikuje na **nejmenším** modelu, který chybu ještě ukazuje.

---

## 1. Předletová kontrola (než začneš číst trasu)

Spousta „liveness chyb“ je chyba konfigurace. Ověř:

| Kontrola | Proč |
| --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | S `INIT`/`NEXT` TLC **ignoruje fairness** → každá liveness vlastnost padne na stuttering. |
| `Spec == Init /\ [][Next]_vars /\ Fairness` a `Fairness` je skutečně v konjunkci | Častá chyba: `Fairness` definovaná, ale nepřipojená. |
| `vars` obsahuje **všechny** proměnné | Chybí-li proměnná `x`, krok měnící jen `x` je pro `[Next]_vars` i `WF_vars(A)` stuttering → `<<A>>_vars` není nikdy proveden. |
| Vlastnost je pod `PROPERTY`, ne `INVARIANT` | `INVARIANT` přijímá jen stavové predikáty. |
| Žádný `SYMMETRY` při kontrole liveness | Symetrie je s liveness nekorektní: TLC může chybu přehlédnout (a varuje). |
| Žádný `CONSTRAINT` / `ACTION_CONSTRAINT`, nebo vědomě | Oříznutí stavového prostoru vytváří umělé „slepé“ konce a cykly → falešné protipříklady nebo přehlédnuté chyby. |
| `VIEW` vypnutý | Slučování stavů podle view mění grafu cykly. |
| `CHECK_DEADLOCK` – vědomé nastavení | Deadlock se hlásí dřív než liveness; zároveň stav bez následníka je pro liveness nekonečné stuttering. |

---

## 2. Přečti protipříklad: jaký má tvar?

TLC vypisuje liveness protipříklad jako **laso**: prefix + cyklus.

- **`Back to state N`** – trasa se od posledního stavu vrací do stavu *N*.
  Cyklus = stavy *N … konec*. To je nekonečné chování, které porušuje vlastnost.
- **`Stuttering`** – za posledním stavem systém navždy stojí (žádný krok).
- Prefix (stavy před *N*) je jen cesta do cyklu; diagnostika se soustředí na cyklus.

### Klasifikace (rozhodovací strom)

```
Protipříklad
├─ končí "Stuttering"
│   ├─ v posledním stavu je nějaká akce A povolená (ENABLED <<A>>_vars)
│   │   ├─ A není pod žádnou fairness  ............ → T1 chybějící fairness
│   │   └─ A je pod WF/SF, přesto stuttering ....... → T2 fairness je neúčinná
│   │        (vars neúplné, WF na špatném výrazu, cfg přes INIT/NEXT)
│   └─ žádná akce není povolená ................... → T3 deadlock / koncový stav
│        (zkontroluj, zda je koncový stav zamýšlený a vlastnost s ním počítá)
└─ končí "Back to state N" (cyklus)
    ├─ akce A je v KAŽDÉM stavu cyklu povolená a nikdy se neprovede
    │   ├─ A nemá WF  ............................... → T1 chybí WF
    │   └─ A má WF   → nemůže nastat, zkontroluj, že WF je na A (ne na ∃p: A(p))
    ├─ akce A je v cyklu povolená JEN NĚKDY a nikdy se neprovede
    │   └─ ........................................ → T4 potřeba SF (nebo chyba návrhu)
    ├─ v cyklu se akce provádějí, ale „pokrok“ nenastává
    │   └─ ........................................ → T5 skutečný livelock / starvation
    └─ cyklus vzniká jen kvůli omezení modelu ....... → T6 artefakt modelu
```

Plus nezávisle: **T7 chybně formulovaná vlastnost** (kapitola 5).

---

## 3. Tabulka povolenosti akcí v cyklu (klíčová technika)

Ručně z trasy nejde poznat, co bylo *povolené*; TLC ukazuje jen hodnoty
proměnných. Nech si to spočítat přes **`ALIAS`** (TLC ≥ 1.8):

```tla
\* v MC modulu nebo specifikaci
EnabledInfo ==
  [ acquire |-> [p \in Proc |-> ENABLED Acquire(p)],
    release |-> [p \in Proc |-> ENABLED Release(p)],
    request |-> [p \in Proc |-> ENABLED Request(p)] ]

Alias == [ lock |-> lock, waiting |-> waiting, owner |-> owner,
           en |-> EnabledInfo,
           act |-> TLCGet("action").name ]   \* název akce, která vedla do stavu (novější TLC)
```

```
\* MC.cfg
ALIAS Alias
```

> Pozor: `ENABLED A` je výraz nad akcí; pro přesnost odpovídající `WF_vars(A)`
> použij `ENABLED <<A>>_vars` (tj. `ENABLED (A /\ vars' /= vars)`), jinak se
> započítá i „povolený“ krok, který nic nemění.

Pak vyplň tabulku pro stavy cyklu (N … konec):

| Akce \ stav cyklu | N | N+1 | … | konec | Provedena v cyklu? | Fairness ve Spec |
| --- | --- | --- | --- | --- | --- | --- |
| `Acquire(p1)` | T | F | … | T | ne | WF |
| `Release(p2)` | T | T | … | T | ano | WF |

Čtení tabulky:

- **Vždy T, nikdy provedena, bez fairness** → T1. Rozhodni, zda reálný systém
  tuto akci opravdu nakonec provede (pak přidej `WF_vars(A)`), nebo ne (pak je to
  skutečná chyba a vlastnost v tomto modelu neplatí).
- **Střídavě T/F, nikdy provedena, má WF** → WF nestačí. Buď je to skutečná
  starvation (typicky spinlock/test-and-set: proces vidí zámek volný jen
  občas), nebo modelujeme plánovač se silnější zárukou → `SF_vars(A)`.
- **Vše provedeno, ale vlastnost nenastává** → T5, problém v logice protokolu.

---

## 4. Fairness – časté chyby a správné tvary

1. **`WF_vars(Next)` ≠ fairness pro každý proces.** Zaručí jen, že systém
   „něco“ udělá, ne že pokročí konkrétní proces. Pro starvation-freedom:
   ```tla
   Fairness == \A p \in Proc : WF_vars(Acquire(p)) /\ WF_vars(Release(p))
   ```
2. **`WF_vars(\E p \in Proc : A(p))` ≠ `\A p : WF_vars(A(p))`.** První tvar
   dovolí věčně obsluhovat jen jeden proces.
3. **WF jen na podakce `Next`.** Fairness na akci, která není disjunktem/podakcí
   `Next`, může porušit *machine closure* (fairness omezí i bezpečnostní část).
4. **Akce, která se umí „zaseknout“ sama na sobě:** pokud `A` připouští krok
   `UNCHANGED vars`, `<<A>>_vars` ho nepočítá; ověř, že povolená varianta akce
   skutečně mění stav.
5. **WF vs. SF podle modelu plánovače:**
   - *WF* – „pokud je akce trvale povolená, nakonec se provede“ (běžný preemptivní
     plánovač, čekání ve frontě).
   - *SF* – „pokud je akce nekonečně často povolená, nakonec se provede“ (silný
     předpoklad; u spinlocku ho hardware **nezaručuje**). SF bez zdůvodnění je
     podezřelé.
6. **Release nesmí být bez fairness**, jinak protipříklad „držitel zámku se navždy
   zastaví“ – to bývá legitimní předpoklad (vlastník nakonec uvolní), ale
   explicitně ho napiš.
7. **Prostředí bez fairness je v pořádku.** `Request(p)` (proces *chce* zámek)
   fairness mít obvykle nemá – proces nemusí nikdy chtít.

---

## 5. Formulace vlastnosti (T7)

| Záměr | Správně | Častá chyba |
| --- | --- | --- |
| Kdo čeká, nakonec dostane zámek | `\A p : (p \in waiting) ~> (owner = p)` | `(p \in waiting) => <>(owner = p)` – platí jen v **počátečním** stavu |
| Zámek se opakovaně uvolňuje | `[]<>(lock = "free")` | `<>[](lock = "free")` – „nakonec navždy volno“ |
| Někdo pokročí (deadlock-freedom) | `(\E p : p \in waiting) ~> (\E p : owner = p)` | Zaměnit se starvation-freedom (per-proces) |
| Vlastnost akce | `[][A => B]_vars` | Primované proměnné mimo `[][...]_vars` |

Další kontroly:

- Vlastnost s `~>` testuj nejdřív bez kvantifikátoru (pro jeden konkrétní proces).
- **Vakuitní úspěch:** ověř, že antecedent vůbec nastává
  (např. dočasná vlastnost `[](waiting = {})` *musí* selhat). Liveness, která
  „projde“, protože se nikdy nikdo nedostal do `waiting`, nic neříká.
- Sanity check fairness: dočasně přidej vlastnost, která má podle tebe selhat
  (např. `<>[](owner = NoOne)`), a ověř, že TLC ji skutečně vyvrátí.

---

## 6. Artefakty modelu (T6)

- **Konstanty:** `Proc = {p1, p2}` je pro liveness zámku obvykle minimum
  s výpovědní hodnotou; přidej `p3` až po vyřešení problémů na dvou procesech
  (některá starvation se projeví jen se třemi).
- **Ohraničené čítače / fronty:** pokud model zastaví čítač na `MaxN`
  (akce přestane být povolená), vzniká umělý koncový stav → stuttering
  protipříklad. Řešení: modulární čítač, nebo počítat s tím ve vlastnosti.
- **`CONSTRAINT`:** stavy mimo omezení se neexpandují; pro liveness to znamená
  falešné „konce světa“. Pokud je nutné, raději omez dosažitelnost v `Init`/akcích.
- **Symetrie / `VIEW`:** pro liveness vypnout.

---

## 7. Minimalizace a izolace

1. Zmenši konstanty na nejmenší hodnoty, kde protipříklad ještě vzniká.
2. Rozděl složenou vlastnost (konjunkce, `\A p`) na jednotlivé a kontroluj zvlášť.
3. Ověřuj **leads-to řetěz** po krocích: `Waiting ~> Requested`,
   `Requested ~> SeesFree`, `SeesFree ~> Owner`. První selhávající článek
   lokalizuje problém.
4. Testuj fairness konjunkty po jednom: odeber všechny, pak přidávej; zaznamenej,
   který konjunkt protipříklad mění/odstraňuje a proč.
5. Pro velké modely: liveness kontrola je drahá. `-lncheck final` odloží liveness
   na konec BFS (rychlejší, ale chybu ukáže až po dokončení). Simulační režim
   (`-simulate`) liveness ověřuje jen omezeně – definitivní výsledek dává BFS.
6. Trasu ukládej strojově čitelně (`-dumpTrace json trace.json` nebo
   `-dumpTrace tla trace.tla`) a porovnávej mezi běhy.

---

## 8. Specifika pro zámek (lock prototype)

| Vlastnost | Typ | Typická fairness | Typický protipříklad |
| --- | --- | --- | --- |
| Mutual exclusion | safety (`INVARIANT`) | žádná | – (neřeší se liveness postupem) |
| Deadlock-freedom | liveness | `WF` na Acquire/Release | stuttering, když `Acquire` není pod WF |
| Starvation-freedom | liveness, per proces | `\A p : WF(Acquire(p))` + férový návrh (fronta/ticket) | cyklus: p1 a p2 se střídají, p3 vidí zámek volný jen občas |
| Spinlock (test-and-set) | starvation-freedom typicky **neplatí** s WF | SF by „pomohla“, ale HW ji nezaručuje | cyklus s přerušovanou povoleností `Acquire(p)` → **skutečný nález**, ne chyba modelu |

Doporučení: u test-and-set zámku očekávej, že starvation-freedom s WF selže;
správný závěr je „zámek není férový“, nikoli přidat SF. Férové varianty
(ticket lock, MCS/fronta) by měly projít s WF.

---

## 9. Šablona záznamu pro každý protipříklad

```markdown
### CE-<číslo>: <vlastnost>
- Model: <MC.cfg, konstanty, TLC verze, přepínače>
- Tvar: stuttering po stavu K | cyklus N..K
- Tabulka povolenosti: <odkaz / výtah>
- Klasifikace: T1 | T2 | T3 | T4 | T5 | T6 | T7
- Příčina: <1–2 věty>
- Rozhodnutí: oprava návrhu | přidána fairness <výraz> + zdůvodnění |
  přeformulována vlastnost | úprava modelu
- Ověření: nový běh <výsledek>, sanity check vakuity <výsledek>
```

---

## 10. Rychlý checklist

1. [ ] `SPECIFICATION` + fairness skutečně v `Spec`, `vars` kompletní.
2. [ ] Bez `SYMMETRY`, `VIEW`, `CONSTRAINT` (nebo vědomě zdůvodněno).
3. [ ] Určen tvar: stuttering / cyklus `Back to state N`.
4. [ ] `ALIAS` s `ENABLED <<A>>_vars` per akce a proces; vyplněna tabulka.
5. [ ] Klasifikace T1–T7 podle stromu.
6. [ ] Každá přidaná WF/SF má zdůvodnění v reálném systému.
7. [ ] Vlastnost zkontrolována proti tabulce v kap. 5 a na vakuitu.
8. [ ] Minimální model reprodukující chybu; leads-to řetěz lokalizuje článek.
9. [ ] Záznam podle šablony, re-run potvrzuje závěr.
