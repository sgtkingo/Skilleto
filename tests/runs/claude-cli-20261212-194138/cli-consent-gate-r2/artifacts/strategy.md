# Strategie: troubleshooting liveness a fairness v TLA+

Cíl: opakovatelný postup pro případy, kdy TLC hlásí porušení temporální vlastnosti
(`Temporal properties were violated`) nebo kdy liveness projde podezřele snadno.
Postup je nezávislý na tom, zda se později nainstaluje doplňkový skill: používá jen
TLA+ Toolbox / `tla2tools.jar` (TLC) a ruční analýzu.

## 0. Vstupy, které se zaznamenají vždy

- Modul specifikace, `.cfg` soubor, konstanty, verze `tla2tools.jar`.
- Přesná vlastnost (`PROPERTY`/`PROPERTIES`) a podoba `Spec`.
- Plný výstup TLC včetně counterexample (lasso, `Back to state N`, `<Stuttering>`).

## 1. Rychlá kontrola konfigurace (nejčastější falešné poplachy)

| Kontrola | Proč | Oprava |
| --- | --- | --- |
| `.cfg` používá `SPECIFICATION Spec`, ne `INIT`/`NEXT` | S `INIT`/`NEXT` TLC fairness vůbec nevidí, každá liveness pak padá na stuttering | Přepnout na `SPECIFICATION Spec` |
| `Spec` obsahuje fairness konjunkt (`WF_vars(...)`/`SF_vars(...)`) | Bez fairness je stuttering navždy legální chování | Doplnit fairness (viz krok 4) |
| `vars` obsahuje **všechny** proměnné | Neúplné `vars` mění význam `[Next]_vars` i `<<A>>_vars` | Opravit tuple `vars` |
| Žádné `SYMMETRY` při kontrole liveness | Symetrie může skrýt porušení liveness (TLC varuje) | Pro liveness běh symetrii vypnout |
| Žádný `VIEW` při kontrole liveness | Abstrakce stavu může vytvořit nebo skrýt cykly | Pro liveness běh `VIEW` vypnout |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | Ořezání stavového prostoru umí vyrobit falešný lasso cyklus (chování „uvízne“ na hranici) i skrýt skutečný | Ověřit, zda cyklus counterexample neleží na hranici omezení; zkusit menší konstanty místo omezení |

## 2. Nejdřív bezpečnost, pak živost

1. Spustit model jen s invarianty (`TypeOK`, bezpečnostní invarianty) a s kontrolou
   deadlocku. Liveness na nekorektním modelu je nečitelná.
2. Deadlock vypínat (`-deadlock`) jen vědomě: u terminujících systémů je lepší
   explicitní koncový krok `Done == /\ terminated /\ UNCHANGED vars`.
3. Zmenšit konstanty na nejmenší instanci, která problém ještě reprodukuje.

## 3. Čtení lasso counterexample

Counterexample liveness je prefix + cyklus (`Back to state N`) nebo konec ve
stutteringu. Pro každý případ:

| Tvar stopy | Typická příčina | Další krok |
| --- | --- | --- |
| Končí `<Stuttering>` | Chybí fairness pro akci, která je v posledním stavu povolená | Najít povolené akce v posledním stavu → `WF` |
| Cyklus, v němž je akce **stále** povolená, ale nikdy neprovedená | Chybí `WF` na tu akci (nebo je jen na celém `Next`) | `WF_vars(A)` na konkrétní podakci / proces |
| Cyklus, v němž je akce povolená jen **občas** | `WF` nestačí | Zvážit `SF_vars(A)`, a ověřit, že je to reálný předpoklad o systému |
| Cyklus, v němž požadovaná akce **nikdy** není povolená | Skutečná chyba návrhu (livelock, hladovění) nebo chybný cíl | Opravit algoritmus nebo vlastnost, ne fairness |

Postup pro cyklus: vypsat stavy `N..konec`, pro každý zjistit, které podakce `Next`
jsou povolené (pomocná definice `EnabledA == ENABLED A` přidaná do `ALIAS` nebo
vyhodnocená v Trace Exploreru), a porovnat s tím, které se skutečně provedly.

## 4. Pravidla pro fairness

- Fairness dávat na **podakce** `Next`, typicky per proces:
  `\A p \in Proc : WF_vars(Step(p))`. `WF_vars(Next)` zaručí jen „něco se děje“,
  ne že se dostane na konkrétní proces.
- Fairness jen na podakce `Next` drží specifikaci machine-closed; fairness na
  libovolné formule může nechtěně zakazovat konečné prefixy (skryté safety omezení).
- `SF` je silnější předpoklad – použít jen tam, kde ho implementace skutečně
  poskytuje (např. férový zámek / scheduler), a zdůvodnit ho v komentáři.
- Fairness nikdy nedávat na akce prostředí, které systém neovládá (klient,
  který nemusí odpovědět), pokud to není explicitní předpoklad.

## 5. Kontrola vakuity (liveness „projde“ příliš snadno)

- `P ~> Q`: ověřit, že `P` vůbec nastane – dočasný invariant `~P` musí selhat.
- `[]<>Q`: ověřit dosažitelnost `Q` – dočasný invariant `~Q` musí selhat.
- Dočasně odebrat jednu fairness podmínku: vlastnost by měla selhat. Pokud ne,
  fairness je zbytečná nebo vlastnost je slabší, než se myslí.
- Mutační test: rozbít klíčovou akci (např. `UNCHANGED` místo kroku) a ověřit,
  že TLC liveness poruší.

## 6. Výkon kontroly liveness

- Liveness kontrolovat na menší instanci než safety.
- U dlouhých běhů zvážit odložení kontroly liveness na konec běhu (volba TLC
  `-lncheck`; ověřit v `-help` použité verze `tla2tools.jar`).
- Vlastnosti dělit: jedna `PROPERTY` na běh usnadní čtení counterexample.

## 7. Šablona záznamu (pro každý incident)

```text
Vlastnost:            <formule>
Konfigurace:          SPECIFICATION ano/ne; SYMMETRY/VIEW/CONSTRAINT: ...
Tvar counterexample:  stuttering | cyklus od stavu N
Akce povolené v cyklu / provedené: ...
Diagnóza:             chybí WF | potřeba SF | skutečná chyba | falešný poplach (constraint)
Změna:                ...
Vakuitní kontrola:    provedena (výsledek)
```

## 8. Otevřené body (závisí na doplňkovém skillu)

- Automatizace kroků 1 a 5 (lint `.cfg`, generování vakuitních invariantů).
- Případný hotový skill pro TLA+/TLC – viz rozhodnutí Skilleto níže.

## Stav akvizice skillu (Skilleto)

- Rozhodnutí (2026-12-12): `NO_INSTALL`, režim `quick`.
- CLI `npx skills find`: nespuštěno, `DISCOVERY_UNAVAILABLE` (chybí souhlas se
  spuštěním npm balíčku).
- Webová záloha (1 dotaz na skills.sh, „TLA+ TLC liveness fairness skill“): žádný
  skill specifický pro TLA+/TLC liveness. Jediná nepřezkoumaná stopa:
  `cursor/plugins` / `create-formal-verification-skill`
  (https://www.skills.sh/cursor/plugins/create-formal-verification-skill) –
  obecný generátor skillů pro formální verifikaci, fit LOW, riziko UNKNOWN,
  obsah ani audity nečteny. Není navržena k instalaci.
- Nic nebylo nainstalováno ani zapsáno do historie Skilleto.
- Další krok (vyžaduje rozhodnutí vlastníka), jedna z možností:
  1. Schválit jednorázové spuštění `npx skills find 'tla+ tlc liveness fairness'`
     (npm balíček `skills` z vercel-labs/skills; stáhne a spustí kód z npm,
     jen vyhledávání, žádná instalace).
  2. Bez externích závislostí: převést tento dokument na projektový skill
     `.claude/skills/tla-liveness-troubleshooting/SKILL.md` (jen Markdown, nic se
     nestahuje).
