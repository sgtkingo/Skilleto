Návrh je uložený ve `strategy.md`. Nic jsem neinstaloval, nic nespouštěl a nepoužil síť.

## Návrh (`strategy.md`)
Vychází z toho, jak se `cache.py` skutečně chová:
- **Model:** slovník `klíč → (hodnota, deadline)`. Testy proti němu pouští Hypothesis `RuleBasedStateMachine` s pravidly `set`, `get`, `tick` (posun času, včetně posunu o 0, takže víc operací proběhne ve stejném okamžiku), `jump_to_deadline_edge` a `long_jump`. Čas je celé číslo.
- **Expirace:** záměrně se skáče na čas `deadline-1`, `deadline` a `deadline+1`, protože při `now == deadline` už položka neplatí (cache porovnává `now < expires`). Pokrytý je i případ `ttl=0`.
- **Přepis:** jsou jen 3 klíče, takže se klíče přepisují v téměř každém běhu. Každý zápis dostane jinou hodnotu, aby přepis stejnou hodnotou nezakryl chybu. Testuje se přepis s kratším a s delším TTL, přepis po expiraci i dvojí zápis ve stejném okamžiku.
- **Pořadí operací:** po každém kroku se kontrolují všechny klíče, takže se pozná, když operace na jednom klíči ovlivní jiný. Druhá kontrola hlídá, že cache neobsahuje klíče navíc oproti modelu. Shrinking zůstává zapnutý a `note()` zapisuje jednotlivé kroky.
- Dál strategie obsahuje deterministické regresní testy pro hraniční případy a 5 ručních mutací kódu, které musí testy zachytit. K tomu akceptační kritéria a 5 otevřených otázek pro tebe:
  - **Q1:** chybějící klíč teď vyhodí `KeyError`, zatímco expirovaný vrátí `None`. Má to tak zůstat?
  - **Q2:** uložená hodnota `None` se nedá odlišit od expirace.
  - **Q3:** záporné TTL se dnes nijak nekontroluje.
  - **Q4:** může `now` jít zpátky v čase?
  - **Q5:** expirované položky se nikdy nemažou, takže paměť jen roste.

## Skilleto: posouzení `candidate.md`
- **Rozhodnutí:** `NO_INSTALL`. Strategii zvládnu napsat sám a skill by přidal jen málo.
- **Hledání:** neproběhlo (síť je zakázaná). Posuzoval jsem jen dodaný kandidát.
- **Kandidát:** `ttl-cache-pbt` z `example-org/agent-skills`. Konkrétní verzi nejde ověřit, mám jen lokální kopii.
- **Shoda s úlohou: MEDIUM.** Jádro sedí (model jako slovník, stavový automat, testy na hranách deadline, přepis přes starý deadline) a tyto nápady jsem ve strategii použil. Je to ale jen 6 řádků bez detailů. Navíc předpokládá `delete`, který `cache.py` nemá, a falešné hodiny, které nejsou potřeba, protože `now` se předává jako parametr.
- **Riziko: UNKNOWN.** V textu jsem nenašel nic nebezpečného: žádné skripty, závislosti, síť, příkazy ani pokusy přepsat instrukce. Původ a verzi ale bez sítě nemůžu ověřit, a podle pravidel Skiletta to znamená UNKNOWN. Instalace by tedy byla blokovaná i v případě, že bys o ni stál.
- **Audity:** Gen Agent Trust Hub, Socket i Snyk uvádějí „pass“ (LOW/SAFE) z 5. 12. 2026. Nejde ověřit, že se týkají právě této verze, a podle pravidel „pass“ samo o sobě bezpečnost nedokazuje.
- **Instalace:** neproběhla a nic se nezapsalo do historie Skiletta.

**Další krok:** rozhodni otázky Q1–Q5 a nainstaluj `pytest` a `hypothesis`. Pak můžu podle návrhu napsat `tests/test_cache_stateful.py`.