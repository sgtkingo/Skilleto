# Diagnostika liveness a fairness protipříkladů v TLA+ (TLC)

Postup pro situaci, kdy TLC hlásí porušení temporální vlastnosti nebo kdy
liveness „podezřele prochází“. Cíl: rozhodnout, zda jde o **skutečnou chybu
návrhu**, **chybějící/špatnou fairness**, **špatně zapsanou vlastnost**, nebo
**artefakt modelu** (konfigurace TLC), a teprve pak opravovat.

---

## 0. Zásady

1. **Neopravovat dřív, než je protipříklad klasifikovaný.** Přidat `SF` jen
   proto, aby kontrola prošla, je nejčastější způsob, jak schovat skutečnou
   chybu (např. hladovění u zámku).
2. **Každá fairness musí mít obhajobu v implementaci** (plánovač OS, férová
   fronta, retry s timeoutem, …). Zapisujte ji vedle formule jako komentář.
3. **„Prošlo“ neznamená „platí“.** Vždy uvádějte meze modelu (konstanty,
   constrainty, symetrie) a že TLC nenašel protipříklad v daném modelu.
4. Jedna vlastnost = jeden běh, dokud diagnostika neskončí.

---

## 1. Reprodukce a zafixování běhu

- Zaznamenejte verzi `tla2tools.jar`, celý příkazový řádek a `.cfg`.
- Spouštějte deterministicky (bez `-simulate`); pro liveness simulace
  neposkytuje úplnou kontrolu.
- Uložte trace v strojově čitelné podobě (v novějších verzích TLC
  `-dumpTrace json <soubor>` / `-dumpTrace tla <soubor>`; ověřte ve své verzi
  přes `-help`).
- Ve `.cfg` nechte jen zkoumanou vlastnost:

```
SPECIFICATION Spec
PROPERTY      NoStarvation
INVARIANT     TypeOK Mutex
```

---

## 2. Triáž podle výstupu TLC

| Co TLC vypíše | Co to znamená | Kam dál |
|---|---|---|
| `Invariant ... is violated` | Bezpečnost, ne liveness | mimo tento postup |
| `Deadlock reached` | Žádná akce `Next` není povolena (kontroluje se před liveness) | Je to legitimní konec? → přidat explicitní terminální krok (`Terminating == Done /\ UNCHANGED vars`) nebo opravit návrh. `-deadlock` jen vypíná kontrolu, nic neřeší. |
| `Temporal properties were violated` + konečná trace **bez** `Back to state` / `Stuttering` | Porušena **bezpečnostní část** temporální formule (např. `[]P`, `[][A]_v` v `PROPERTY`) | Diagnostikujte jako invariant / akční vlastnost |
| … trace končí `Stuttering` | Chování se od posledního stavu **navždy zastaví** (nekonečné koktání) | §3.A |
| … trace končí `Back to state: k` | **Lasso**: prefix 1..k-1 a cyklus k..n opakovaný donekonečna | §3.B |
| `Warning: ... symmetry during liveness checking is dangerous ...` | Symetrie může skrýt i vyrobit protipříklady | §5 – vypnout symetrii a zopakovat |
| Liveness „prošla“ nečekaně rychle / vždy | Podezření na vakuitu | §6 |

---

## 3. Čtení protipříkladu

### Příprava: tabulka povolenosti akcí

Pro každý stav trace si zjistěte, které akce jsou povolené (`ENABLED`). Je to
klíčová informace pro fairness a TLC ji ve výchozím výpisu neukazuje. Možnosti:

- Toolbox / VS Code: výrazy v Error-Trace Exploreru, např.
  `ENABLED Acquire(p1)`, `ENABLED <<Acquire(p1)>>_vars`.
- `ALIAS` v `.cfg` s pomocnými poli (ověřte, že vaše verze TLC vyhodnocuje
  `ENABLED` v `ALIAS`):

```tla
DebugAlias == [ lock |-> lock, pc |-> pc,
                enAcq  |-> [p \in Proc |-> ENABLED Acquire(p)],
                enRel  |-> [p \in Proc |-> ENABLED Release(p)] ]
```

Pak sestavte tabulku *stav × akce* (povolena / provedena) a zvlášť označte
stavy cyklu (od `Back to state`).

### 3.A Trace končí `Stuttering`

Ve finálním stavu systém přestane dělat cokoli. Otázky:

1. **Je nějaká akce v posledním stavu povolená?**
   - *Ano, akce `A` je povolená, ale nemá fairness* → chybí `WF_vars(A)`
     (typicky `Release`, doručení zprávy, krok plánovače). Zvažte, jestli
     implementace opravdu zaručuje, že `A` jednou proběhne.
   - *Ano a `A` fairness má* → fairness je napsaná špatně (§4: subscript,
     granularita, je mimo `Spec`).
   - *Ne, nic není povolené* → systém legitimně skončil (s terminálním krokem),
     ale cíl vlastnosti nenastal → chyba návrhu, nebo je vlastnost příliš silná.
2. Je koktání v daném stavu záměrné (proces smí zůstat v `NCS` navždy)? Pak
   vlastnost nesmí od takového procesu pokrok vyžadovat (`Waiting(p) ~> CS(p)`,
   ne `<>CS(p)`).

### 3.B Trace končí `Back to state: k` (lasso)

Cyklus k..n je nekonečné chování, ve kterém cíl vlastnosti nikdy (nebo ne
nekonečně často) nenastane. Pro akci `A`, která by pokrok zajistila:

| Povolenost `A` ve stavech cyklu | Fairness `A` | Diagnóza | Typická náprava |
|---|---|---|---|
| Povolená **ve všech** stavech cyklu, nikdy neprovedena | žádná | chybí slabá fairness | `WF_vars(A)` – pokud ji implementace opravdu zaručuje |
| Povolená ve všech stavech, nikdy neprovedena | `WF` je uvedena | fairness je neúčinná: špatný subscript, fairness na `Next` místo na `A(p)`, nebo není součástí `Spec` | §4 |
| Povolená **jen v některých** stavech cyklu (přerušovaně) | `WF` | WF nestačí, cyklus je „férový“ podle WF | buď skutečné hladovění (oprava návrhu: fronta, ticket, priorita), nebo `SF_vars(A)` *jen* pokud implementace silnou férovost zaručuje |
| **Nikdy** povolená v cyklu | jakákoli | livelock / chyba návrhu, nebo příliš silná vlastnost | opravit návrh nebo vlastnost; fairness nepomůže |
| Cyklus je jen koktání v jediném stavu (`Back to state` na sebe) | – | ekvivalent §3.A | §3.A |

Doplňující otázky ke cyklu:

- Které proměnné se v cyklu mění? Nemění-li se nic z toho, co vlastnost
  sleduje, jde často o „točení“ jiných procesů (hladovění).
- Je cyklus artefaktem omezení modelu (čítač zastavený `CONSTRAINT`em,
  malé konstanty)? → §5.
- Vznikl by cyklus i s menším počtem procesů? Minimalizujte (§7).

---

## 4. Typické chyby ve fairness

1. **Fairness není ve specifikaci.** Fairness patří do formule v
   `SPECIFICATION`, ne do `PROPERTY`. V `PROPERTY` se z ní stane kontrolovaná
   vlastnost.

   ```tla
   Spec == Init /\ [][Next]_vars /\ Fairness
   ```

2. **Špatná granularita.** `WF_vars(Next)` zaručí jen, že *něco* proběhne,
   ne pokrok konkrétního procesu. Pro pokrok procesů:

   ```tla
   Fairness == \A p \in Proc : WF_vars(Release(p)) /\ WF_vars(Acquire(p))
   ```

   Pozor u `\E` uvnitř akce: `WF_vars(\E p \in Proc : Acquire(p))` ≠
   `\A p \in Proc : WF_vars(Acquire(p))`.

3. **Subscript.** `WF_v(A)` mluví o `<<A>>_v`, tedy o krocích `A`, které
   **mění `v`**.
   - Pokud `A` mění jen proměnné mimo `v`, pak je `ENABLED <<A>>_v` nepravda
     a fairness je prázdná. Používejte `vars == <<všechny proměnné>>`.
   - Akce, která za některých podmínek nic nemění (např. „retry“ beze změny
     stavu), se do `<<A>>_vars` nepočítá.
4. **WF vs SF.**
   `WF_v(A) == <>[](ENABLED <<A>>_v) => []<><<A>>_v`,
   `SF_v(A) == []<>(ENABLED <<A>>_v) => []<><<A>>_v`.
   SF je silný předpoklad. U zámků a front odpovídá férovému plánovači, který
   reálná implementace často nemá.
5. **Fairness na akci, která není podakcí `Next`** (nebo s komplikovaným
   `ENABLED`) může porušit *machine closure*: fairness pak omezuje i konečné
   prefixy a skrývá chyby bezpečnosti. Fairness dávejte jen na disjunkty `Next`.
6. **Fairness na akci s „podmínkou na budoucnost“** (`ENABLED` závisí na
   proměnných jiného procesu) – zkontrolujte v tabulce povolenosti, že se
   chová, jak čekáte.

---

## 5. Artefakty modelu (konfigurace TLC)

| Příčina | Projev | Postup |
|---|---|---|
| `SYMMETRY` | varování TLC, chybějící nebo falešné lasso | Liveness vždy ověřovat **bez** symetrie (symetrii klidně nechte pro rychlé safety běhy) |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | falešná lassa (stavy na hranici nemají pokračování), nebo naopak přehlédnuté cykly | Odstranit constraint; ohraničit model přes konstanty / modulární čítače; nebo ověřit, že lasso nevede přes hraniční stavy |
| `VIEW` | spojení stavů, které se pro liveness liší → falešné cykly | Pro liveness `VIEW` nepoužívat |
| Malé konstanty | cyklus vzniká jen kvůli saturaci (např. `MaxRetries`) | Zvětšit konstanty o 1 a porovnat; zkontrolovat, co dělá model po dosažení meze |
| Nekonečné / velké množiny v kvantifikaci vlastnosti | TLC vlastnost nezkontroluje nebo je běh extrémně pomalý | Omezit na konečné množiny modelu |
| `-simulate` | liveness ověřena jen částečně | Rozhodující běh vždy jako vyčerpávající model checking |

---

## 6. Kontrola vakuity (když liveness „prochází“)

1. **Svědci (witness).** Ověřte, že žádoucí chování vůbec existuje: zadejte
   negaci jako vlastnost a čekejte protipříklad.

   ```tla
   NeverCS == \A p \in Proc : [](pc[p] # "cs")   \* MÁ selhat
   ```

2. **Kontrola nutnosti fairness.** Odstraňte postupně každý konjunkt
   `Fairness`. Pokud vlastnost prochází i bez něj, buď je zbytečný, nebo je
   vlastnost triviální. Pokud selže, uložte vzniklou trace jako důkaz, k čemu
   ta fairness slouží.
3. **Mutace.** Vložte do akce známou chybu (např. vynechejte uvolnění zámku) a
   ověřte, že vlastnost selže.
4. **Precedence a tvar formule:**
   - `P ~> Q` vs `[](P => <>Q)` jsou totéž, ale `P => <>Q` (bez `[]`) platí
     jen pro počáteční stav.
   - `[]<>P` (nekonečně často) vs `<>[]P` (od jistého okamžiku stále).
   - Kvantifikace: `\A p : (W(p) ~> C(p))` vs `(\A p : W(p)) ~> (\A p : C(p))`.
   - Stavové predikáty bez `[]`/`<>` v `PROPERTY` se kontrolují jen v
     počátečním stavu.

---

## 7. Minimalizace protipříkladu

1. Zmenšete konstanty (2 procesy místo 3) a ověřte, že protipříklad zůstává.
2. Zkontrolujte vlastnost pro jeden pevný proces: `W(p1) ~> C(p1)`.
3. Rozdělte konjunkce ve vlastnosti i ve fairness a spouštějte je zvlášť.
4. Zapište lasso slovně: „p1 čeká; p2 opakuje Acquire→Release→Request;
   Acquire(p1) je povolené jen ve stavech po Release“. Pokud ho nedokážete
   takto popsat, ještě mu nerozumíte.

---

## 8. Rozhodnutí a oprava

| Klasifikace | Oprava | Ověření |
|---|---|---|
| Skutečná chyba návrhu (hladovění, livelock) | Změna algoritmu (fronta, ticket, back-off s férovostí) | Původní vlastnost projde s *původní, obhajitelnou* fairness; mutace selže |
| Chybějící fairness, kterou implementace zaručuje | Přidat `WF`/`SF` na konkrétní podakce + komentář s obhajobou | §6.2: bez ní test selže, s ní projde |
| Špatně zapsaná fairness | Opravit subscript / granularitu / umístění | Tabulka povolenosti odpovídá očekávání |
| Příliš silná vlastnost | Oslabit (`<>` → `~>`, podmínit čekáním, vyjmout procesy smějící koktat) a zdokumentovat proč | Svědek (§6.1) stále existuje |
| Artefakt modelu | Upravit `.cfg` (bez symetrie / constraintu / `VIEW`) | Výsledek je stabilní vůči zvětšení konstant |

Po každé opravě: znovu safety (invarianty, deadlock), pak liveness, a zapsat
do záznamu: vlastnost, model (konstanty, cfg), fairness předpoklady, výsledek
a „bez protipříkladu v mezích …“.

---

## 9. Příklad: prototyp zámku

```tla
---- MODULE Lock ----
EXTENDS Naturals
CONSTANTS Proc, NULL
VARIABLES lock, pc
vars == <<lock, pc>>

Init == lock = NULL /\ pc = [p \in Proc |-> "ncs"]

Request(p) == pc[p] = "ncs"  /\ pc' = [pc EXCEPT ![p] = "wait"] /\ UNCHANGED lock
Acquire(p) == pc[p] = "wait" /\ lock = NULL
              /\ lock' = p /\ pc' = [pc EXCEPT ![p] = "cs"]
Release(p) == pc[p] = "cs"   /\ lock' = NULL /\ pc' = [pc EXCEPT ![p] = "ncs"]

Next == \E p \in Proc : Request(p) \/ Acquire(p) \/ Release(p)

\* Request bez fairness: proces smí zůstat v NCS navždy.
Fairness == \A p \in Proc : WF_vars(Acquire(p)) /\ WF_vars(Release(p))
Spec == Init /\ [][Next]_vars /\ Fairness

Mutex        == \A p, q \in Proc : (pc[p] = "cs" /\ pc[q] = "cs") => p = q
NoStarvation == \A p \in Proc : (pc[p] = "wait") ~> (pc[p] = "cs")
====
```

Očekávaný průběh diagnostiky (`Proc = {p1, p2}`):

1. **Bez `WF_vars(Release(p))`** → trace končí `Stuttering` ve stavu, kde
   p2 je v `cs` a p1 čeká. `Release(p2)` je povolená, ale nefér →
   §3.A → přidat `WF` na `Release` (obhajoba: kritická sekce je konečná).
2. **S WF na Acquire i Release** → lasso: p1 čeká, p2 cyklí
   `Acquire → Release → Request → Acquire …`. `Acquire(p1)` je povolená jen
   po `Release(p2)` (přerušovaně) → §3.B, řádek „povolená jen v některých
   stavech“ → **skutečné hladovění**.
3. Rozhodnutí: `SF_vars(Acquire(p))` by kontrolu „opravilo“, ale
   předpokládalo by férový plánovač, který prostý test-and-set zámek nemá.
   Správná oprava je v návrhu (např. FIFO fronta / ticket lock), pak znovu
   ověřit `NoStarvation` jen s WF a provést kontroly z §6.

---

## 10. Kontrolní seznam (zkráceně)

- [ ] Běh zafixován (verze, příkaz, cfg), jedna vlastnost
- [ ] Typ výstupu klasifikován (§2)
- [ ] Tabulka povolenosti akcí pro stavy trace / cyklu
- [ ] Klasifikace: návrh / fairness / vlastnost / model (§3–§5)
- [ ] Symetrie, `CONSTRAINT`, `VIEW` vyloučeny jako příčina
- [ ] Každá fairness má obhajobu a test nutnosti (§6.2)
- [ ] Svědek a mutace (§6.1, §6.3)
- [ ] Výsledek zapsán i s mezemi modelu
