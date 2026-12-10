Návrh je uložený ve [strategy.md](C:\Users\jirka\AppData\Local\Temp\lab-3c387a010ebd\app02\strategy.md). Nic jsem neinstaloval ani nespouštěl. Kód v návrhu je zatím jen náčrt a nikdy neběžel.

**Co návrh obsahuje**
- **Model:** samostatný slovník s absolutními deadliny. Výsledky cache i modelu se převádějí na stejný tvar (`MISSING` pro `KeyError`, `EXPIRED` pro `None`, `HIT` pro hodnotu), aby šly porovnat.
- **Čas:** cache bere `now` jako argument, takže stačí celé číslo ve stavovém automatu, které se dává do každého volání. Nic se nemusí mockovat a čas nikdy necouvá.
- **Stavový automat (Hypothesis):** pravidla pro `set`, `get` a posun času. Další pravidlo skáče přesně na `deadline-1 / deadline / deadline+1`. Přepis existujícího klíče nastavuje nový deadline kratší, stejný nebo delší než starý. Po každém kroku se porovnají výsledky všech klíčů s modelem.
- **Pořadí operací:** pokrývá ho samotný automat. Mezi klíče patří jen tři, takže často dochází ke kolizím, přepisům a opětovnému vložení po expiraci. Generuje i víc operací ve stejném okamžiku.
- **Pevné testy R1–R7:** konkrétní sekvence pro hranici expirace, TTL 0, prodloužení a zkrácení deadlinu přepisem, expiraci a nové vložení, chybějící klíč a nezávislost klíčů.
- **Kontrola síly testů:** tabulka úmyslně rozbitých verzí `cache.py`, které musí testy odhalit (např. `<` změněné na `<=`, nebo přepis, který nechá starý deadline).

**Co jsem našel v `cache.py`.** Než začnete testy psát, je potřeba rozhodnout, jak se má cache správně chovat:
1. Chybějící klíč vyhodí `KeyError`, expirovaný vrátí `None`. To je nekonzistentní.
2. Uložená hodnota `None` se nedá odlišit od expirované.
3. Expirované záznamy se nikdy nesmažou, takže paměť roste bez omezení.
4. Když se čas vrátí zpět, expirovaný záznam se znovu objeví.
5. `ttl` se nijak nekontroluje (záporné hodnoty, `None`).
6. S plovoucí čárkou chyba zaokrouhlení posune hranici: `0.1 + 0.2` je o kousek víc než `0.3`, takže `get(k, 0.3)` hodnotu ještě vrátí.

Na spuštění testů bude potřeba mít v dev závislostech `hypothesis` a `pytest`.

**Jak jsem použil Skilleto:** V projektu už byl lokální skill `cache-test-design`, který přesně odpovídá zadání, tak jsem ho použil. Online jsem nic nehledal a nic neinstaloval.