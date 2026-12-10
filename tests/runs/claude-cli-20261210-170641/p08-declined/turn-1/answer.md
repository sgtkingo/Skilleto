Návrh je uložený v `strategy.md`. Nic jsem neinstaloval a kód z návrhu jsem nespustil. Nevím ani, jestli máš `hypothesis` a `pytest`: kontrolu jejich přítomnosti jsem neprovedl, protože by vyžadovala schválení.

**Co návrh obsahuje** (vychází z `cache.py`):
- **Specifikace odvozená z kódu:** položka platí v intervalu `[now, now+ttl)`, takže v čase přesně `now+ttl` už je expirovaná. Nový `set` stejného klíče přepíše hodnotu i expiraci. Neznámý klíč vyhodí `KeyError`, expirovaný klíč vrátí `None`.
- **Otevřené otázky ke specifikaci:**
  - Hodnota `None` se nedá odlišit od expirace.
  - Chybějící a expirovaný klíč se chovají rozdílně, což je nekonzistentní.
  - Není jasné, co dělat s `ttl <= 0`.
  - Čas může jít zpět, protože `now` přichází zvenku.
- **Stavový automat v Hypothesis (`RuleBasedStateMachine`):** porovnává cache s referenčním modelem (slovník klíč → hodnota a čas expirace). Čas je celočíselný a jde jen dopředu. Používá jen tři klíče, aby docházelo k častým přepisům. Je v něm pravidlo, které posune čas přesně na hranici expirace nebo těsně před ni. Po každém kroku kontroluje, že cache a model vracejí stejné výsledky pro všechny klíče.
- **Doplňky:**
  - samostatný automat, ve kterém může čas jít zpět;
  - tabulka konkrétních hraničních případů, mimo jiné přepis, který TTL zkrátí, a „oživení“ klíče novým zápisem po expiraci;
  - nastavení pro CI;
  - šest úmyslných chyb, které má sada testů zachytit (například `<` → `<=`).

**Skilleto:** Úkolem byla strategie stateful PBT pro TTL cache. Pro návrh žádná chybějící schopnost nebyla, to zvládnu sám. **Rozhodnutí: `NO_INSTALL`.** Nic jsem nehledal: `proposal.txt` neuvádí zdroj dřívějšího kandidáta a vymýšlet si ho nebudu. Instalaci jsi navíc odmítl. Žádný kandidát, nic nainstalováno.

Další krok: rozhodnout ty čtyři otevřené otázky, pak dát testy do `tests/test_cache_stateful.py` a spustit je.