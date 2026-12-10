Návrh je uložený ve `strategy.md`. Nic jsem neinstaloval ani nespouštěl, takže kód testu v návrhu zatím nikdo nezkoušel.

**Co strategie obsahuje (pro `cache.py`):**
- **Referenční model** je `dict` s daty `klíč → (hodnota, okamžik expirace)` a s vlastním čtením času. Popisuje 7 vlastností:
  - čtení živého záznamu;
  - hranici expirace: záznam platí od `t0` do `t0+ttl`, přesně v okamžiku `t0+ttl` už je expirovaný;
  - přepis, který vymění hodnotu i dobu platnosti, i když ji zkrátí;
  - izolaci klíčů;
  - to, že čtení nemá vedlejší efekty;
  - že expirovaný záznam znovu neožije;
  - nulové nebo záporné TTL znamená okamžitou expiraci.
- **Kostru testu v Hypothesis** (`RuleBasedStateMachine`):
  - používá jen 3 klíče, takže se často přepisují;
  - čas je v celých číslech, aby se trefil přesně okamžik expirace;
  - pravidlo `jump_to_expiry` cíleně skáče přesně na okamžik expirace;
  - po každém kroku se kontroluje shoda s modelem pro všechny klíče a to, že expirovaný klíč nebyl znovu vrácen.
- **Doplňkové testy:** jednoduché vlastnosti testované bez stavového automatu, ručně zafixované příklady a nastavení pro CI.

**Při čtení kódu jsem našel nejasnosti, o kterých musíš rozhodnout:**
1. `get` vyhodí `KeyError` pro klíč, který nikdy nebyl vložen, ale `None` pro expirovaný. Jsou to dvě různé odpovědi pro stejný stav „nenalezeno“.
2. Když uložíš hodnotu `None`, nejde odlišit od expirovaného záznamu.
3. Když se volá `get` s dřívějším časem, expirovaný záznam znovu vrátí.
4. Expirované záznamy se nikdy nemažou, takže paměť roste bez omezení.

Hranici expirace a přepis podle všeho implementace řeší správně.

**Skilleto:** výsledek je `NO_INSTALL`, nic jsem nevyhledával (režim N/A). Napsat tenhle návrh zvládnu sám, takže žádný chybějící nástroj tu není. Dřívější kandidát s nízkým rizikem zůstává nenainstalovaný, protože instalaci odmítáš. Jeho zdroj jsem v `proposal.txt` nenašel, takže ho neuvádím a nic si nedomýšlím.

Další krok: jakmile rozhodneš body 1–3, stačí upravit funkci `observe()` v návrhu. Pak můžeš nainstalovat `hypothesis` a `pytest` a test spustit.