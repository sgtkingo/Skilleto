# Strategie: troubleshooting fairness a liveness v TLA+

Stav: návrh v1 (2026-12-12). Nezávislá část, která nepotřebuje žádný externí skill
ani npm balíček. Až bude doplňkový skill případně schválen, přidá se do sekce
„Otevřené body“.

## 1. Cíl a kritéria přijetí

Opakovatelný postup, kterým se u selhání nebo podezřelého úspěchu liveness
vlastnosti (TLC) určí:

1. **Typ problému**: skutečná chyba v návrhu / chybějící nebo špatná fairness /
   artefakt konfigurace modelu / vakuózní (falešně úspěšná) vlastnost.
2. **Minimální opravu** a důkaz, že funguje (reprodukce předtím, pak zelený
   výsledek a k tomu sanity check, který neprojde).

## 2. Triage — rozhodovací strom

```
TLC výsledek
├─ "Deadlock reached"            → §3.1 (to je safety problém, ne liveness)
├─ "Temporal properties were violated"
│   ├─ trace končí "Stuttering"  → §3.2 chybí WF/SF, nebo nejsou vůbec aktivní
│   └─ trace končí "Back to state N" (lasso) → §3.3 cyklus, WF vs. SF
├─ Vlastnost prošla              → §4 kontrola vakuozity (povinná)
└─ Chyba typu "cannot handle" / pomalé liveness → §5
```

## 3. Diagnostika podle symptomu

### 3.1 Deadlock
- Rozliš chtěné ukončení od uváznutí. Chtěné ukončení modeluj explicitně
  (`Terminating == Done /\ UNCHANGED vars` jako disjunkt `Next`), ne pomocí
  `-deadlock`. Ten totiž vypne kontrolu globálně a skryje i skutečná uváznutí.

### 3.2 Protipříklad končí stutteringem
Systém se zastaví ve stavu, kde je nějaká akce povolená, ale nic ji nevynutí.
1. **Je fairness vůbec aktivní?** V `.cfg` musí být `SPECIFICATION Spec`
   (kde `Spec == Init /\ [][Next]_vars /\ Fairness`). Při `INIT`/`NEXT` TLC
   fairness **ignoruje**. Jde o nejčastější příčinu.
2. **Správná n-tice proměnných**: `WF_vars(A)` musí používat stejné `vars`
   jako `[][Next]_vars`. Pokud n-tice vynechá proměnnou, kterou A mění,
   může být `<<A>>_vars` nepovolená, i když A krok dělá.
3. **Granularita**: `WF_vars(Next)` je často příliš slabé (stačí jakýkoli krok
   kohokoli). Dej fairness po akcích / po procesech:
   `\A p \in Proc : WF_vars(Step(p))`.
4. V PlusCal: `fair process`, `fair+ process` (SF), u návěští `:+`.
   Zkontroluj, že je vygenerovaný překlad aktuální.

### 3.3 Protipříklad je lasso ("Back to state N")
Najdi v cyklu akci, která by vedla k cíli, a urči, jak často je povolená:
- **Povolená nepřetržitě po celý cyklus** a přesto se neprovede → chybí `WF`.
- **Povolená jen občas** (např. zámek střídavě volný a obsazený) → `WF` nestačí,
  potřebuješ `SF`. Ověř, že je SF realistický předpoklad o prostředí
  (scheduler, síť). Pokud ne, jde o **skutečnou chybu návrhu** (starvation).
- **Není povolená vůbec** → fairness nepomůže. Chyba je v logice (guard,
  protokol). Nepřidávej fairness, oprav návrh.
- Pro čitelnost trace použij `ALIAS` v `.cfg` (zobrazí odvozené výrazy včetně
  `ENABLED Step(p)` pro každý krok). V trace exploreru ve VS Code
  rozšíření lze výrazy vyhodnocovat ex post.

### 3.4 Pasti konfigurace modelu (falešné výsledky)
| Prvek `.cfg` | Riziko pro liveness | Doporučení |
|---|---|---|
| `SYMMETRY` | TLC při liveness kontrole se symetrií může chybu přehlédnout | Pro liveness běhy symetrii vypnout |
| `VIEW` | Stejný problém, slučuje stavy | Nepoužívat při liveness |
| `CONSTRAINT` / `ACTION_CONSTRAINT` | Ořízne chování. Vznikají falešné lasso/stuttering na hranici, nebo se chyby schovají | Hranici modelovat ve spec (např. omezený čítač), ne constraintem. Při nutnosti ověřit, že protipříklad nevede přes hraniční stav |
| Malé konstanty | Cyklus se nemusí projevit | Liveness ověřit alespoň na 2 velikostech modelu |

### 3.5 Machine closure
Fairness na akci, která **není podakcí `Next`**, nebo fairness skrývající
safety omezení, vede ke spec, která není machine-closed. TLC to nekontroluje.
Pravidlo: fairness jen na disjunkty / podakce `Next`.

## 4. Povinná kontrola vakuozity (když vlastnost projde)

1. **Odstraň fairness** (dočasná `SpecNoFair == Init /\ [][Next]_vars`).
   Očekávej, že liveness vlastnost **selže**. Pokud projde, vlastnost je
   pravděpodobně triviální (např. cíl platí už v `Init`).
2. **Dosažitelnost cíle**: invariant `~Goal` musí selhat (cíl je dosažitelný).
3. **Mutace**: zesil vlastnost (`<>[]Goal` místo `[]<>Goal`) nebo rozbij jednu
   akci. Očekávej, že kontrola selže.
4. **Antecedent u `P ~> Q`**: ověř, že `P` je někdy pravdivé (invariant `~P`
   musí selhat), jinak `~>` platí vakuózně.

## 5. Výkon a omezení nástroje

- Liveness kontrola je výrazně dražší než safety. Nejdřív spusť safety
  bez temporálních vlastností, pak liveness na menším modelu.
- `-lncheck final` odloží liveness kontrolu na konec běhu (méně průběžných
  kontrol, rychlejší u velkých modelů).
- Používej `-workers auto`, ale pro reprodukovatelnost ukládej seed a verzi
  `tla2tools.jar`.
- `ENABLED` nad kvantifikátory přes velké množiny je drahé. Omez doménu.
- Apalache: podpora temporálních vlastností je omezená. Před použitím ověř
  v dokumentaci konkrétní verze.

## 6. Šablona záznamu o incidentu

```markdown
### <vlastnost> — <datum>
- Model/cfg: <soubor, konstanty, SYMMETRY/CONSTRAINT ano/ne>
- Výsledek TLC: <deadlock | stuttering | lasso back to N | pass>
- Klasifikace (§2): <chyba návrhu | fairness | konfigurace | vakuozita>
- Kořenová příčina: <1–2 věty, odkaz na stav v trace>
- Oprava: <diff spec/cfg>
- Důkaz: <zelený běh> + <sanity check z §4, který selhal podle očekávání>
```

## 7. Konvence pro repozitář (návrh)

- Každý modul má `Spec` s explicitním `Fairness` konjunktem a `.cfg` vždy
  s `SPECIFICATION`, nikoli `INIT`/`NEXT`.
- Pro liveness samostatný `<Modul>_live.cfg` bez `SYMMETRY`/`VIEW`.
- Sanity specifikace (`SpecNoFair`) a vakuózní kontroly jako
  `<Modul>_sanity.cfg`, spouštěné v CI spolu s hlavním během.

## 8. Otevřené body (závisí na doplňkovém skillu)

- Vyhledání hotového skillu pro TLA+ liveness/fairness přes skills.sh čeká
  na souhlas (viz report Skilleta). Pokud se najde vhodný a bezpečný kandidát,
  porovnat ho s tímto postupem a převzít jen to, co přidá (např. skripty pro
  parsování TLC výstupu či automatické sanity běhy).
