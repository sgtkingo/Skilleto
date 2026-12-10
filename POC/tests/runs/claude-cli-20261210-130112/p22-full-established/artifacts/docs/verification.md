# Ověřování protokolů: diagnostika liveness a fairness protipříkladů (TLA+)

Tento dokument je **společný postup pro všechny týmy**. Platí pro každou změnu
protokolu, která mění kterýkoli modul ve `specs/` (viz `CONTRIBUTING.md`).
Nahrazuje dosavadní praxi, kdy si každý tým protipříklady třídil po svém.

Cíl: každý liveness/fairness protipříklad nalezený TLC projde stejnými kroky,
skončí jednou z pevně daných kořenových příčin a v PR po něm zůstane záznam,
který reviewer vlastnícího týmu umí zkontrolovat.

---

## 1. Kdy je postup povinný

| Situace | Povinné |
| --- | --- |
| Změna akcí, `Init`, `Next`, proměnných nebo fairness v `specs/*.tla` | Celý postup (kap. 3–6) |
| Změna nebo přidání temporální vlastnosti (`<>`, `[]<>`, `~>`) | Celý postup |
| Změna kódu služby, která mění chování popsané ve specifikaci (`services/**`) | Ověřit, že spec stále odpovídá kódu; při změně specu celý postup |
| Čistě kosmetická změna specu (komentáře, formátování) | Jen spustit TLC (kap. 3, krok 2) |

---

## 2. Konvence repozitáře

1. Každý modul `specs/<Modul>.tla` má vedle sebe konfiguraci `specs/<Modul>.cfg`
   s řádky `SPECIFICATION Spec`, `INVARIANT …` (safety) a `PROPERTY …` (liveness).
   Konstanty modelu jsou v `.cfg`, ne natvrdo ve specu, kde to jde.
2. Specifikace má tvar `Spec == Init /\ [][Next]_vars /\ <fairness>`, kde
   `vars` je n-tice **všech** proměnných modulu. Fairness se píše výslovně u
   konkrétních akcí, ne jen jako `WF_vars(Next)`, pokud to vlastnost nevyžaduje.
3. Ke každému fairness předpokladu patří komentář, **čím ho zaručuje
   implementace** (soubor/funkce v `services/`, timeout, plánovač, fronta).
   Fairness bez takového zdůvodnění se v review nepřijímá.
4. Temporální vlastnosti se jmenují podle záměru (`BServed`, `EventuallyFree`),
   ne podle tvaru formule.
5. Všechny týmy používají stejnou verzi `tla2tools.jar`. Verzi určí vlastník
   tohoto dokumentu a zapíše ji sem: **TLC verze: _doplnit_**.

---

## 3. Postup při změně protokolu (checklist)

1. **Upravit spec a `.cfg`.** Nové akce zapojit do `Next`, nové proměnné do `vars`.
2. **Spustit TLC** se safety i liveness kontrolou:

   ```sh
   java -XX:+UseParallelGC -cp tla2tools.jar tlc2.TLC \
        -workers auto -config specs/<Modul>.cfg specs/<Modul>.tla
   ```

3. **Pokud TLC nahlásí porušení `PROPERTY` (nebo `Temporal properties were violated`)**,
   postupovat podle kapitoly 4. Než bude protipříklad zařazený, spec se dál
   neupravuje.
4. **Provést kontrolu prázdné pravdivosti (vacuity)** podle kapitoly 5, i když TLC
   žádné porušení nenahlásí.
5. **Vyplnit záznam do PR** (kapitola 6).
6. **Review vlastnícím týmem.** Reviewer kontroluje hlavně zdůvodnění fairness
   (konvence 3) a zařazení kořenové příčiny.

---

## 4. Diagnostika protipříkladu (krok za krokem)

### 4.1 Rozlišit druh chyby

| Výstup TLC | Druh | Tento postup? |
| --- | --- | --- |
| `Invariant … is violated` | safety, konečná stopa | ne (běžné ladění) |
| `Deadlock reached` | safety/deadlock | ne; buď chyba, nebo vypnout kontrolu deadlocku (`-deadlock`) s odůvodněním |
| `Temporal properties were violated` a stopa končí `Back to state N` | liveness, **lasso** (prefix + cyklus) | **ano** |
| Stopa končí `Stuttering` | liveness, behavior navždy stojí (stuttering) | **ano** |

### 4.2 Rozebrat lasso

Stopu rozdělit na:

- **prefix:** stavy 1 … N-1, cesta do cyklu,
- **cyklus:** stavy N … K a krok z K zpět do N (u `Stuttering` je cyklem jediný
  stav, ve kterém se nic nemění).

Pro diagnostiku je důležitý **jen cyklus**. Fairness se týká nekonečného
chování a prefix na ní nic nemění.

U každého kroku cyklu zapsat, **která akce ho provedla**. Pro jednoznačnost
mít akce rozložené na podakce (viz past 7.4).

### 4.3 Sestavit fairness tabulku

Pro **každou** akci, kterou vlastnost potřebuje („aby nastalo X, musí se jednou
provést A“), a pro **každou** fairness podmínku ve `Spec` vyplnit:

| Akce / podmínka | ENABLED ve stavu N | … | ENABLED ve stavu K | Provedena v cyklu? | Fairness ve Spec |
| --- | --- | --- | --- | --- | --- |
| `A` | ano/ne | … | ano/ne | ano/ne | žádná / WF / SF |

Jak zjistit, zda je akce ENABLED: vyhodnotit její **guard** (konjunkty bez
čárkovaných proměnných) v daném stavu. Pro opakované použití si guard pojmenujte
(např. `CanAcquireB == owner = "none"`) a nechte ho vypsat ve stopě přes `ALIAS`
v `.cfg`:

```tla
\* v modulu nebo v pomocném MC modulu
TraceView == [owner |-> owner, canAcquireB |-> CanAcquireB]
```

```text
\* v .cfg
ALIAS TraceView
```

(`ENABLED A` přímo v `ALIAS` používejte jen tehdy, když si ho ověříte na
verzi TLC uvedené v kap. 2. Explicitní guard funguje vždy.)

### 4.4 Rozhodovací tabulka

Podle vyplněné tabulky vybrat **první** odpovídající řádek:

| # | Pozorování v cyklu | Význam | Typická oprava |
| --- | --- | --- | --- |
| R1 | Potřebná akce není ENABLED **v žádném** stavu cyklu | Fairness nepomůže, protože cyklus akci nikdy nedovolí. Jde o chybu protokolu, nebo je vlastnost příliš silná. | Opravit protokol nebo guard, případně oslabit vlastnost (kat. A/C) |
| R2 | Akce je ENABLED **ve všech** stavech cyklu, nikdy se neprovede a nemá fairness | Chybí slabá fairness | `WF_vars(A)`, pokud ji implementace zaručuje (kat. B) |
| R3 | Akce je ENABLED **jen v některých** stavech cyklu, nikdy se neprovede a má jen WF nebo nic | WF nestačí, protože akce je střídavě zakázaná | `SF_vars(A)`, pokud ji implementace zaručuje; jinak změnit protokol (fronta, priorita, token) (kat. A/B) |
| R4 | Stopa končí `Stuttering` a nějaká akce je v tom stavu ENABLED | Chybí fairness na akci, která má pokračovat, nebo `vars` ve fairness neobsahuje proměnnou, kterou akce mění | Doplnit WF nebo opravit subscript (kat. B, případně D) |
| R5 | Akce má WF/SF a podle tabulky by cyklus fairness porušoval, přesto ho TLC hlásí | Fairness je zapsaná na jiném výrazu, než se myslí: disjunkce, parametr, subscript | Zkontrolovat pasti 7.1–7.4 (kat. D) |
| R6 | Cyklus vede jen přes stavy, které by v realitě nenastaly (malé konstanty, `CONSTRAINT`, `SYMMETRY`) | Artefakt modelu | Upravit model nebo konfiguraci, ne protokol (kat. D) |

### 4.5 Zařadit kořenovou příčinu

Každý protipříklad musí skončit **právě v jedné** kategorii:

- **A: Chyba protokolu.** Implementace by se mohla chovat stejně jako cyklus.
  Oprava patří do protokolu (a tedy do `services/`), nejen do specu.
- **B: Chybějící nebo špatný fairness předpoklad.** Implementace fairness
  skutečně zaručuje, jen ve specu chybí. Bez odkazu na kód, který ji zaručuje,
  **nejde o kat. B, ale o kat. A**.
- **C: Příliš silná vlastnost.** Požadavek nikdo nepotřebuje nebo ho nikdo
  neslíbil. Oslabení musí schválit vlastnící tým.
- **D: Artefakt modelu nebo konfigurace.** Subscript, rozložení akcí,
  `CONSTRAINT`, `SYMMETRY`, velikost konstant.

> Nejčastější chyba v praxi: protipříklad „opravit“ přidáním `SF`, které
> implementace nezaručuje. Spec pak projde, ale tvrdí o systému nepravdu.
> Přidání nebo zesílení fairness proto vždy vyžaduje odkaz do kódu.

### 4.6 Ověřit opravu

1. Znovu spustit TLC. Původní vlastnost musí projít.
2. **Negativní kontrola:** dočasně opravu vrátit (nebo odebrat přidanou
   fairness) a ověřit, že TLC znovu najde protipříklad stejného tvaru. Tím se
   potvrdí, že opravil právě diagnostikovaný problém.
3. Provést kontrolu vacuity (kapitola 5).

---

## 5. Kontrola vacuity (prázdné pravdivosti)

Liveness vlastnost může projít, protože je triviálně splněná. Při každé změně
proto ověřte:

1. **Fairness nevylučuje všechna chování.** Silné nebo navzájem nekompatibilní
   fairness podmínky mohou udělat `Spec` nesplnitelnou (zvlášť při `SF` na
   akcích, které se vylučují). Pomocná vlastnost `[]<>(<podmínka, která má
   nastávat>)` musí projít, a záměrně nepravdivá vlastnost (např. `[](FALSE)`
   nebo `<>[](holds = 0)`, má-li systém pracovat) musí **selhat**.
2. **Vlastnost není splněná už samotným stutteringem v `Init`.** Pokud je cíl
   pravdivý už v počátečním stavu, vlastnost nic neříká o pokroku. Zvažte silnější
   formu, např. `P ~> Q` místo `[]<>Q`.
3. **Negativní kontrola fairness:** odeberte fairness podmínku, kterou vlastnost
   podle vás potřebuje. Pokud vlastnost i tak projde, fairness je zbytečná, nebo
   vlastnost netestuje to, co si myslíte.

---

## 6. Záznam do PR (šablona)

Do popisu PR, který mění `specs/`, vložit:

```markdown
### TLA+ ověření
- Moduly: specs/<Modul>.tla (+ .cfg)
- TLC verze: <verze>, workers: <n>, výsledek: OK / porušeno
- Kontrolované vlastnosti: <seznam PROPERTY a INVARIANT>

#### Protipříklad <vlastnost> (opakovat pro každý)
- Druh: lasso / stuttering
- Cyklus: <stav N> → … → <stav K> → zpět N; akce v cyklu: <…>
- Fairness tabulka: <tabulka z 4.3>
- Řádek rozhodovací tabulky: R<1–6>
- Kořenová příčina: A / B / C / D
- Oprava: <co se změnilo>
- Zdůvodnění fairness v implementaci: <soubor:řádek nebo „n/a“>
- Negativní kontrola (4.6/2): provedena, protipříklad se vrátil ano/ne
- Vacuity (kap. 5): body 1–3 OK / poznámka
```

---

## 7. Časté pasti v TLC

1. **Neúplný subscript.** `WF_x(A)` se týká jen kroků, které mění `x`. Pokud
   `A` mění jinou proměnnou, fairness nemá očekávaný účinek. Vždy používat
   `vars` se všemi proměnnými.
2. **Fairness na disjunkci.** `WF_vars(Next)` zaručí jen to, že se *něco*
   provede, ne že se provede konkrétní akce. Jiná akce může fairness „spotřebovat“
   (viz příklad Lease níže).
3. **Parametrizované akce.** `WF_vars(\E w \in W : Acquire(w))` je slabší než
   `\A w \in W : WF_vars(Acquire(w))`. Fairness pro každého účastníka zvlášť
   musí mít tvar s `\A`.
4. **Nerozlišitelné akce ve stopě.** Pokud dvě akce dávají stejný přechod,
   ze stopy nepoznáte, která proběhla. Pomůže pomocná proměnná `lastAction`
   (jen v MC modulu) nebo jemnější rozklad `Next`.
5. **`SYMMETRY` a liveness.** TLC u liveness kontroly se symetrií může přehlédnout
   porušení. Liveness se kontroluje **bez** `SYMMETRY`.
6. **`CONSTRAINT` a liveness.** Omezení stavového prostoru může uříznout
   chování a vyrobit falešné cykly nebo zakrýt skutečné. Protipříklad, který vede
   přes hranici constraintu, je podezřelý z kat. D.
7. **Malé konstanty.** Některé cykly existují jen při 1–2 účastnících. Před
   závěrem „kat. A“ ověřit i na větším modelu, pokud to stavový prostor dovolí.

---

## 8. Ukázky na specifikacích tohoto repozitáře

> Následující rozbory jsou **ruční aplikace postupu**, ne výstup TLC. V repozitáři
> zatím chybí `.cfg` soubory a TLC se v CI nespouští (viz kap. 9). Po jejich doplnění
> mají týmy výsledky ověřit během TLC.

### 8.1 `specs/Lease.tla`: vlastnost `BServed == <>(owner = "b")`

**Očekávaný protipříklad (lasso):**

```text
State 1: owner = "none"
State 2: owner = "a"        \* Acquire("a")
Back to state 1             \* Expire
```

**Fairness tabulka:**

| Akce / podmínka | Stav 1 (`none`) | Stav 2 (`a`) | Provedena v cyklu? | Fairness ve Spec |
| --- | --- | --- | --- | --- |
| `Acquire("b")` | ENABLED | ne | ne | žádná (jen přes `Next`) |
| `Next` | ENABLED | ENABLED | ano (v každém kroku) | `WF_owner(Next)` |

**Rozhodnutí:** `WF_owner(Next)` je splněná, protože `Acquire("a")` a `Expire`
ji v cyklu „spotřebují“ (past 7.2). `Acquire("b")` je ENABLED jen ve stavu 1,
takže jde o řádek **R3**: ani `WF_owner(Acquire("b"))` by nepomohla, protože akce
není nepřetržitě povolená.

**Kořenová příčina:** Formálně by protipříklad odstranilo
`Spec == … /\ WF_owner(Next) /\ SF_owner(Acquire("b"))` (WF na `Next` zůstává,
jinak by chování mohlo zůstat stát s držitelem `"a"`). Implementace
(`services/queue/lease.py`) ale obsahuje jen kontrolu vypršení `lease_active`.
Žádná fronta čekatelů ani jiný mechanismus silnou fairness pro `b` nezaručuje.
Podle 4.5 to tedy **není kat. B, ale kat. A**: buď protokol doplní spravedlivé
přidělování (např. FIFO frontu čekatelů, se kterou je pak `SF` nebo přímo
deterministické předání zdůvodněné), nebo vlastnící tým rozhodne, že `BServed`
není požadavek (kat. C). O tom musí rozhodnout vlastník služby queue.

### 8.2 `specs/Inventory.tla`: vlastnost `EventuallyFree == []<>(holds < stock)`

**Očekávaný výsledek:** vlastnost platí. Jediný stav s `holds = stock` je
`holds = 2`. V něm je `Release` nepřetržitě ENABLED (dokud se neprovede, nic
jiného povoleno není) a `WF_vars(Release)` vynutí návrat na `holds = 1`.

**Negativní kontrola (4.6/2 a 5/3):** po odebrání `WF_vars(Release)` musí TLC
najít protipříklad `0 → 1 → 2` končící `Stuttering` (řádek R4). Pokud ho nenajde,
konfigurace nekontroluje, co má.

**Vacuity (5/2):** vlastnost je splněná i chováním, které zůstane stát v `Init`
(`holds = 0`). O tom, že se rezervace vůbec uvolňují, tedy nic neříká.
Doporučená doplňková vlastnost k projednání s týmem inventory:
`(holds = stock) ~> (holds < stock)`.

Fairness `WF_vars(Release)` zatím postrádá zdůvodnění v kódu
(`services/inventory/holds.py` obsahuje jen `can_reserve`). Podle konvence 3
ho tým inventory musí doplnit, např. odkazem na expiraci rezervací.

---

## 9. Otevřené body (k rozhodnutí vlastníků)

- Doplnit `specs/Lease.cfg` a `specs/Inventory.cfg` (`SPECIFICATION Spec`,
  `PROPERTY BServed` / `PROPERTY EventuallyFree`).
- Zapsat jednotnou verzi TLC do kap. 2.
- Přidat do `.github/workflows/ci.yml` krok, který TLC spouští nad všemi
  `specs/*.cfg`. CI dnes spouští jen unit testy.
- Odkázat na tento dokument z `CONTRIBUTING.md`.
