# Strategie: diagnostika liveness a fairness protipříkladů v TLA+

Stav k 2026-12-10. Projekt neobsahuje TLC ani jiný model checker (viz `README.md`).
Postup je proto rozdělen na **režim bez nástroje** (ruční triáž dodané stopy) a
**režim s TLC** (až tým dodá `tla2tools.jar` + JDK).

---

## 1. Doplnění schopnosti (výsledek Skilleto)

| Položka | Stav |
| --- | --- |
| Mezera | Specialistický workflow pro triáž liveness/fairness/refinement protipříkladů v TLA+ |
| Nainstalované skilly | Žádný pokrývající TLA+ (v projektu je jen `skilleto`) |
| Rozhodnutí | `NO_INSTALL` – s omezením, nikoli tvrzení, že vhodný skill neexistuje |
| Hledání | Neprovedeno: `DISCOVERY_UNAVAILABLE` – síť i `npx` jsou pro tuto úlohu zakázané |
| Režim | `quick` – malý projekt, úzká mezera; nejdřív samostatná práce (tento dokument) |

Možnosti dalšího doplnění (každá vyžaduje samostatný souhlas):

1. **Vlastní projektový skill (doporučeno, bez sítě).** Až tým ověří tento postup
   na alespoň jedné reálné stopě, převést sekce 3–7 do
   `.claude/skills/tla-liveness-triage/SKILL.md` (šablona reportu jako reference).
   Žádný stažený kód, plná kontrola obsahu.
2. **Vyhledání na skills.sh (později, pouze se souhlasem k síti a CLI `npx skills`).**
   Režim `quick` = 1 dotaz, např. `npx skills find 'tla+ liveness fairness counterexample'`.
   Kandidáta pak projít celého podle `security-policy.md`; instalace jen projektově
   a po výslovném schválení konkrétního zdroje a revize.
3. **Ponechat jako dokument** – pokud se triáž dělá zřídka.

---

## 2. Předpoklady a vstupy

- Specifikace `M.tla`, konfigurace `M.cfg`, hodnoty konstant.
- Text protipříkladu (výstup TLC nebo Toolbox, ideálně i `-dumpTrace json`).
- Seznam **implementačních předpokladů o férovosti** (plánovač, opakované
  doručování zpráv, timeouty). Bez nich nelze rozhodnout, zda smíme přidat WF/SF.

Režim s TLC (dodání nástroje mimo tuto úlohu): JDK 11+ a `tla2tools.jar`
přenesené offline z oficiálního vydání, ověřený kontrolní součet. Konkrétní
přepínače níže ověř přes `java -cp tla2tools.jar tlc2.TLC -help` pro danou verzi.

---

## 3. Krok 0 – kontrola, že protipříklad je skutečný

Mnoho „liveness chyb“ vzniká v konfiguraci modelu, ne ve specifikaci. Ověř:

1. **`CONSTRAINT` / `ACTION_CONSTRAINT`**: stav porušující omezení nemá v TLC
   následníky → chování končí nekonečným stutteringem → falešné porušení liveness.
   Zkontroluj, zda poslední stav stopy leží na hranici omezení.
2. **Vypnutá detekce deadlocku (`-deadlock`)**: deadlock se pak projeví jako
   stuttering protipříklad. Spusť znovu bez `-deadlock` nebo zkontroluj, zda je
   v posledním stavu povolena nějaká akce.
3. **`SYMMETRY`** při kontrole liveness: TLC může chyby přehlédnout nebo hlásit
   nekorektně. Pro diagnostiku liveness symetrii vypni.
4. **Specifikace bez férovosti**: `Spec == Init /\ [][Next]_vars` sama nezaručuje
   žádný pokrok – protipříklad je pak očekávaný.
5. **Vakuita**: přidej dočasně vlastnost, která *musí* selhat (např. `[]<>FALSE`
   nebo `<>[]Cil` u systému, který cíl opouští). Když neselže, liveness se reálně
   nekontroluje (špatná `PROPERTY`, chybějící `SPECIFICATION` s fairness apod.).

---

## 4. Krok 1 – rozbor tvaru stopy (laso)

Liveness protipříklad v TLC je **laso**: konečný prefix + cyklus.

- Konec `Back to state k` → cyklus = stavy `k … n`.
- Konec `Stuttering` → cyklus = poslední stav opakovaný donekonečna (žádná akce
  se už neprovede).

Zapiš si:

- index `k`, délku cyklu, akce provedené v cyklu (Toolbox je uvádí u kroku);
- které proměnné se v cyklu mění a které ne;
- zda cíl vlastnosti (`Q` v `P ~> Q`, `P` v `[]<>P`) v cyklu kdy platí.

**Lokalizace:** rozděl složenou vlastnost na samostatné `PROPERTY` (každý konjunkt
zvlášť, u `\A p : P(p) ~> Q(p)` jednu konkrétní hodnotu `p`). Zmenši konstanty na
nejmenší hodnoty, při kterých chyba trvá.

---

## 5. Krok 2 – tabulka povolenosti akcí v cyklu

Pro každou **akci pokroku** `A` (akci, která by měla vést k cíli; u procesů
`A(p)` pro konkrétní `p`) vyplň pro stavy cyklu:

| Stav | `ENABLED A` | provedeno `<<A>>_vars`? | cíl platí? |
| --- | --- | --- | --- |

V režimu s TLC to udělá `ALIAS` – přidá hodnoty do každého stavu stopy:

```tla
DiagAlias ==
  [ x       |-> x,
    y       |-> y,
    enA     |-> ENABLED A,
    enB_p1  |-> ENABLED B(p1),
    goal    |-> Q ]
```

```text
\* M.cfg
SPECIFICATION Spec
PROPERTY Liveness
ALIAS DiagAlias
```

V režimu bez nástroje vyhodnoť `ENABLED A` ručně: dosaď hodnoty stavu do
neprimovaných konjunktů (stráží) akce `A` a ověř, že existují hodnoty
primovaných proměnných splňující zbytek akce **a měnící `vars`**.

---

## 6. Krok 3 – rozhodovací strom (klasifikace)

Pro cyklus `C` a akci pokroku `A`:

| # | Pozorování v `C` | Klasifikace | Náprava |
| --- | --- | --- | --- |
| 1 | `A` se provede, ale cíl nenastane | Chyba vlastnosti nebo akce `A` (nevede k cíli, nebo cíl vyžaduje další kroky) | Opravit `A`/vlastnost; přidat mezikroky (řetěz `P ~> R`, `R ~> Q`) |
| 2 | `A` povolena **ve všech** stavech, neprovede se, spec **má** WF na `A` | Férovost není zapsaná tak, jak si myslíme | Zkontrolovat: WF jen na `Next` (nezaručuje konkrétní podakci), jiná n-tice `vars`, chybí `\A p \in Proc : WF_vars(A(p))`, `A` nemění `vars` (pak `<<A>>_vars` je nepovolená) |
| 3 | `A` povolena ve všech stavech, neprovede se, bez férovosti | Chybí slabá férovost | Přidat `WF_vars(A)` **jen pokud** ji zaručuje implementace (sekce 2) |
| 4 | `A` povolena jen **v některých** stavech cyklu, neprovede se | WF nestačí (přerušovaná povolenost) | Buď `SF_vars(A)` – jen při silně férovém plánovači / opakovaném doručení – nebo skutečné hladovění → opravit algoritmus |
| 5 | `A` není v cyklu nikdy povolena | Skutečný livelock/hladovění nebo nedosažitelný cíl; případně falešný (krok 0) | Najít, co trvale drží stráž `A` falešnou; opravit návrh |
| 6 | `Stuttering`, žádná akce povolena | Deadlock, konec omezení modelu, nebo terminální stav bez cíle | Krok 0 bod 1–2; jinak oprava terminace |
| 7 | `Stuttering`, nějaká akce povolena | Chybí férovost na této akci | Jako řádek 3 |

Pravidla:

- **Každá přidaná WF/SF musí mít doložený implementační předpoklad.** Férovost
  přidaná „aby to prošlo“ skrývá chyby.
- Férovost dávej na **podakce `Next`** (zachová machine closure). Férovost na
  akci, která není disjunktem `Next`, může omezit i bezpečnostní chování.
- Po opravě spusť znovu kontrolu **invariantů i liveness** a vakuitní test.

---

## 7. Krok 4 – refinement (`Impl` zjemňuje `Abs`)

1. Kontrola: `Abs == INSTANCE AbsModule WITH <mapování>` a `PROPERTY Abs!Spec`.
2. Rozděl `Abs!Spec` na části a kontroluj zvlášť:
   - bezpečnost: `Abs!Init /\ [][Abs!Next]_Abs!vars` (pomocná definice v `M.tla`),
   - každý férový konjunkt zvlášť, např. `WF_Abs!vars(Abs!Act)` jako samostatnou
     vlastnost (zapsanou v abstraktním modulu a instancovanou).
3. Selže-li bezpečnost: konečná stopa → problém mapování nebo krok `Impl`, který
   neodpovídá žádnému kroku `Abs` ani stutteringu.
4. Selže-li férový konjunkt: použij strom ze sekce 6, kde „akce pokroku“ je
   abstraktní `Abs!Act` pod mapováním. Do `ALIAS` přidej povolenost abstraktní
   akce i konkrétních akcí, které ji implementují.
   - Pozor: `ENABLED` obecně nekomutuje se substitucí mapování. Pokud výsledek
     neodpovídá intuici, definuj abstraktní akci s mapováním explicitně v `M.tla`
     a vyhodnoť `ENABLED` nad ní.
5. Typické příčiny:
   - abstraktní krok je realizován **více konkrétními kroky** a férovost má jen
     část z nich → přidat férovost na všechny mezikroky (s implementačním odůvodněním);
   - abstraktní akce je pod mapováním povolena i v mezistavech, kde konkrétní
     systém pokročit nemůže → upravit mapování;
   - mapování potřebuje historii/predikci → zavést pomocné (history/prophecy) proměnné.

---

## 8. Šablona reportu triáže

```text
Spec / konfigurace:      M.tla, M.cfg (konstanty: ...)
Vlastnost:               <přesný konjunkt>
Krok 0:                  constraint=ano/ne, -deadlock=ano/ne, symmetry=ano/ne, vakuita OK/NE
Laso:                    prefix 1..k-1, cyklus k..n | Stuttering ve stavu n
Akce pokroku:            A(p1) ...
Tabulka povolenosti:     <odkaz / vložit>
Klasifikace:             řádek # ze sekce 6 (případně sekce 7)
Navržená náprava:        <změna> ; implementační odůvodnění: <...>
Ověření po opravě:       invarianty OK/NE, liveness OK/NE, vakuita OK/NE
```

---

## 9. Kritéria hotovosti

- Každý protipříklad má vyplněný report (sekce 8) s klasifikací.
- Žádná přidaná WF/SF bez odkazu na implementační předpoklad.
- Po opravě prošly invarianty, liveness i vakuitní test v téže konfiguraci
  (bez `SYMMETRY`, s ověřenými omezeními).
