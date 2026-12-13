# Diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Postup pro triáž chyb typu *„Temporal properties were violated“* v prototypu zámku.
Cíl: u každého protipříkladu rozhodnout, zda jde o **skutečnou chybu návrhu**,
**chybějící / špatně zvolenou fairness**, **chybu ve formulaci vlastnosti**,
nebo **artefakt modelu** (constraint, symetrie, VIEW, omezení stavového prostoru).

---

## 0. Rychlá klasifikace výstupu TLC

| Výstup TLC | Význam | Kam dál |
| --- | --- | --- |
| `Invariant X is violated` | safety, ne liveness | mimo tento postup |
| `Deadlock reached` | žádná akce `Next` není povolena | §3 (často se ukáže jako liveness problém po `-deadlock`) |
| `Temporal properties were violated` + trace končí `Stuttering` | systém se „zastaví“ a dál jen koktá | §3 |
| `Temporal properties were violated` + trace končí `Back to state N` | nekonečný cyklus (laso) bez pokroku | §4 |
| Liveness prošla „podezřele snadno“ | možná vakuita | §6 |

Protipříklad liveness je vždy **laso**: konečný prefix + nekonečné opakování
(buď cyklus zpět do stavu N, nebo nekonečné koktání v posledním stavu).
Prefix je obvykle nezajímavý; podstatná je **smyčka**.

---

## 1. Ověř, co TLC skutečně kontroluje (častý zdroj falešných chyb)

1. **`.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT`.**
   S `INIT Init` + `NEXT Next` se fairness **vůbec neuplatní** — jakákoli
   liveness pak typicky padne na `Stuttering`.
2. `Spec == Init /\ [][Next]_vars /\ Fairness` — fairness je opravdu v konjunkci.
3. `vars` obsahuje **všechny** proměnné. Chybějící proměnná v `vars` znamená,
   že kroky měnící jen ji jsou pro `WF_vars`/`SF_vars` „koktání“ a fairness je nevynutí.
4. Vlastnost je v `PROPERTY`/`PROPERTIES`, ne v `INVARIANT`.
5. Zapiš si přesné znění vlastnosti a fairness, které běh používal (do reportu, §8).

---

## 2. Připrav trace k diagnostice

Holý trace ukazuje jen hodnoty proměnných. Pro liveness potřebuješ vidět
**povolenost akcí** v každém stavu. Přidej do `.cfg` `ALIAS`:

```tla
\* v .tla (nebo v MC souboru)
DiagAlias ==
  [ lock        |-> lock,
    pc          |-> pc,
    enAcquire   |-> [p \in Proc |-> ENABLED Acquire(p)],
    enRelease   |-> [p \in Proc |-> ENABLED Release(p)],
    waiting     |-> {p \in Proc : pc[p] = "wait"} ]
```

```
ALIAS DiagAlias
```

Alternativy: Trace Explorer / debugger ve VS Code rozšíření TLA+, nebo
`-dumpTrace json <soubor>` (novější TLC) a analýza mimo TLC.
Pro velké modely: `-lncheck final` (liveness až na konci) a nejdřív
`-simulate -depth N` pro rychlé nalezení protipříkladu.

---

## 3. Trace končí `Stuttering`

Systém od posledního stavu dál nic nedělá. Zjisti pro poslední stav:

| Stav v posledním stavu | Diagnóza | Náprava |
| --- | --- | --- |
| Nějaká akce `A`, která by vedla k pokroku, **je povolena** (`ENABLED A = TRUE`), ale nemá fairness | chybí fairness | přidej `WF_vars(A)` — **jen pokud ji implementace opravdu garantuje** (plánovač, OS, timeout) |
| `A` je povolena a fairness **má**, ale stejně se koktá | `A` nemění `vars` (krok `<<A>>_vars` je prázdný), nebo `vars` je neúplné | oprav `vars` / akci |
| Žádná akce vedoucí k pokroku **není povolena** | skutečné zablokování (deadlock pokroku) — chyba návrhu | oprav protokol |
| Systém legitimně skončil, ale vlastnost čeká další pokrok | špatně formulovaná vlastnost nebo konec není modelován | uprav vlastnost / přidej terminální stav |
| Poslední stav je na hranici `CONSTRAINT` | **artefakt modelu**, viz §5 | |

Typicky u zámku: držitel zůstane v kritické sekci navždy → chybí
`WF_vars(Release(p))` (resp. fairness na opuštění kritické sekce).

---

## 4. Trace končí `Back to state N` (cyklus)

Vezmi **jen stavy cyklu** (od N do konce) a pro každou akci `A`, která by
pokrok zajistila (např. `Acquire(p)` pro hladovějící `p`), vyplň:

- **E** = je `A` povolena **ve všech** stavech cyklu?
- **S** = je `A` povolena **v aspoň jednom** stavu cyklu?
- **T** = proběhne v cyklu krok `<<A>>_vars`?

| E | S | T | Diagnóza | Náprava |
| --- | --- | --- | --- | --- |
| ano | ano | ne | chybí **slabá** fairness na `A` | `WF_vars(A)` |
| ne | ano | ne | `A` je povolena jen přerušovaně → **WF nestačí** | `SF_vars(A)`, nebo změna návrhu (fronta, ticket lock) |
| ne | ne | ne | `A` se k povolení nikdy nedostane → **skutečné hladovění / livelock** | změna návrhu |
| – | – | ano | pokrok proběhl, ale vlastnost ho „nevidí“ | chyba ve formulaci vlastnosti (§6) |

### Nejčastější pasti s fairness

1. **`WF_vars(Next)` je příliš slabé.** Splní ho libovolný krok `Next`,
   takže konkrétní proces může hladovět. Fairness patří na **jednotlivé
   procesy/akce**: `\A p \in Proc : WF_vars(Proc(p))`.
2. **Kvantifikátor uvnitř vs. vně.** `WF_vars(\E p \in Proc : A(p))` ≠
   `\A p \in Proc : WF_vars(A(p))`. První zaručí pokrok *někoho*, druhé *každého*.
3. **WF vs. SF u zámků.** U test-and-set zámku je `Acquire(p)` povolena jen,
   když je zámek volný — tedy přerušovaně. S WF vznikne protipříklad, kde
   `p` čeká navždy, zatímco ostatní se střídají (řádek E=ne, S=ano).
   SF to „opraví“ v modelu, ale **reálný spin-lock SF negarantuje** —
   pak je správný závěr „návrh není starvation-free“, ne „přidat SF“.
4. **Fairness na akci mimo `Next`** (ne podakci `Next`) porušuje
   *machine closure* — fairness pak omezuje i safety a výsledky jsou zavádějící.
   Fairness dávej jen na disjunkty / podakce `Next`.
5. **Fairness, kterou implementace nemá**, protipříklad jen schová.
   Každý `WF`/`SF` zdokumentuj s odůvodněním, *co* v reálném systému ji zajišťuje.

---

## 5. Artefakty modelu (vyluč dřív, než opravíš návrh)

| Prvek modelu | Riziko pro liveness | Kontrola |
| --- | --- | --- |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | stavy na hranici nemají následníky → **falešné `Stuttering`** nebo falešné cykly; TLC liveness s constraints není spolehlivá | omez stavový prostor **guardy ve specifikaci** (např. `counter < Max` v akci), ne constraintem; nebo potvrď protipříklad bez constraintu na menších konstantách |
| `SYMMETRY` | TLC dokumentuje, že s liveness může **chybu přehlédnout** nebo vrátit nesmyslný trace | liveness běh **bez symetrie** |
| `VIEW` | slučuje stavy → nereálné cykly | liveness běh bez `VIEW` |
| Ohraničené čítače (modulo, saturace) | umělé cykly („ticket“ přeteče zpět) | zkontroluj, zda cyklus nevzniká jen díky přetečení |
| Malé konstanty | pravá chyba se nemusí projevit, nebo naopak cyklus vznikne jen pro N=1 | ověř na 2–3 velikostech |

Pravidlo: **protipříklad, který zmizí po odstranění constraintu/symetrie/VIEW,
je artefakt** — oprav model, ne návrh.

---

## 6. Formulace vlastnosti a vakuita

- Rozliš pro zámek:
  - *deadlock-freedom*: `(\E p \in Proc : pc[p] = "wait") ~> (\E p \in Proc : pc[p] = "cs")`
  - *starvation-freedom*: `\A p \in Proc : (pc[p] = "wait") ~> (pc[p] = "cs")`
  Protipříklad na starvation-freedom při splněné deadlock-freedom je
  očekávaný u nefrontových zámků — není to chyba TLC.
- `P ~> Q` je vakuózně pravdivé, když `P` nikdy nenastane. Ověř
  dosažitelnost `P` dočasným `INVARIANT ~P` — **musí** selhat.
- Zkus „mutaci“: odeber fairness nebo vlož chybu, vlastnost **musí** padnout.
  Pokud nepadne, vlastnost nic nekontroluje.
- Pozor na `[]<>P` vs. `<>[]P` a na vlastnosti s primovanými proměnnými
  (`[][A]_v` je v pořádku; liveness by měla být nad stavovými predikáty).

---

## 7. Pracovní postup (checklist)

1. [ ] Klasifikuj výstup (§0).
2. [ ] Ověř `SPECIFICATION`, `vars`, fairness v `Spec` (§1).
3. [ ] Přidej `ALIAS` s `ENABLED` pro relevantní akce, spusť znovu (§2).
4. [ ] `Stuttering` → tabulka §3; `Back to state N` → tabulka E/S/T §4.
5. [ ] Vyluč artefakty: běh bez `CONSTRAINT`/`SYMMETRY`/`VIEW` (§5).
6. [ ] Zkontroluj formulaci a vakuitu vlastnosti (§6).
7. [ ] Rozhodni kategorii: **návrh** / **fairness** / **vlastnost** / **model**.
8. [ ] Oprav **jednu** věc, znovu spusť, zapiš výsledek (§8).
9. [ ] Po zelené: mutační test (§6) — ověř, že oprava nezpůsobila vakuitu.

---

## 8. Šablona záznamu protipříkladu

```text
ID / datum:
Spec + cfg (commit/hash):
Konstanty, workers, volby TLC (-lncheck, -deadlock, ...):
Vlastnost:
Fairness v Spec:
Constraint / Symmetry / View:
Tvar trace: Stuttering | Back to state N (délka prefixu, délka cyklu)
Klíčová akce a E/S/T:
Kategorie: návrh | fairness | vlastnost | artefakt modelu
Odůvodnění (u fairness: co ji v implementaci garantuje):
Změna:
Výsledek opakovaného běhu + mutační test:
```

---

## 9. Poznámka k původu

Postup vznikl bez externího skillu. Plné hledání přes Skilleto (registr
skills.sh, read-only, bez spuštění `npx`) našlo TLA+ skilly, ale žádný
nepokrýval diagnostiku liveness/fairness protipříkladů (laso trace, WF vs. SF,
`ENABLED`, constraints/symetrie u liveness). Nic nebylo nainstalováno.
