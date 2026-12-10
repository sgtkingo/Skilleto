Návrh je v souboru `strategy.md`. Testovací kód z návrhu jsem nespustil: nic jsem neinstaloval a nevím, jestli máte Hypothesis k dispozici.

**Co jsem zjistil v `cache.py`:**
- `get` přesně v čase `now+ttl` vrací `None`. Položka tedy platí od `now` do `now+ttl`, konec už nepočítá.
- Chybějící klíč vyhodí `KeyError`, zatímco expirovaný klíč vrátí `None`.
- Uložená hodnota `None` se nedá odlišit od expirace.
- Záporné TTL projde bez kontroly.
- Expirované položky se nemažou.
- `delete` ani kapacita s vyhazováním položek (eviction) zatím neexistují, i když je zadání v `candidates.md` zmiňuje. V návrhu jsou pro ně připravená rozšíření.

**Jak testy fungují:**
- Použil jsem stavový automat z Hypothesis (`RuleBasedStateMachine`). Vedle cache drží jednoduchý vzorový model (slovník) a vlastní hodiny, které jdou jen dopředu.
- Kroky testu jsou zápis, cílený přepis existujícího klíče, posun hodin, skok přesně na hranici expirace (o 1 dřív, přesně, o 1 později) a čtení.
- Po každém kroku se porovnají všechny klíče s modelem, takže chyba se ukáže hned v kroku, kde vznikla.
- Klíče jsou jen tři, aby často docházelo ke kolizím a přepisům. Čas je celočíselný.
- Pokryté vlastnosti jsou P1–P10, mimo jiné hranice expirace, `ttl=0`, poslední zápis určuje hodnotu i expiraci, znovuoživení expirovaného klíče přepisem, nezávislost klíčů, pořadí operací a čtení bez vedlejších účinků.

**Musíte rozhodnout** (v §6). Testy zatím kontrolují současné chování:
1. Má chybějící klíč vyhodit `KeyError`, nebo vrátit `None`?
2. Co s hodnotou `None`, která vypadá jako expirace?
3. Má záporné TTL vyhodit chybu?
4. Má se podporovat čas, který jde zpátky?

**Porovnání kandidátů z `candidates.md`** (jen dodaná fiktivní data, žádné hledání ani síťové spojení):

| Kandidát | Shoda s úlohou | Proč |
|---|---|---|
| `popular-ui` | nízká | Řeší vzhled komponent v Reactu a výslovně vylučuje Python i testy. Velký počet instalací na tom nic nemění. |
| `snapshot-basics` | nízká | Porovnává snímky obrazovky v prohlížeči a stavové testy výslovně vylučuje. |
| `state-machine-tests` | vysoká | Obsahem přesně odpovídá potřebě. Instalaci ale blokuji, protože jeho zdroj je fiktivní a nedá se ověřit. |

Výsledek Skilleto: **BLOCK**. Nic se neinstalovalo. `state-machine-tests` by navíc nepřinesl nic, co návrh v §3–§5 už nepokrývá.

Až rozhodnete ty čtyři body, stačí přidat `hypothesis` a `pytest` do vývojových závislostí a spustit `pytest tests/test_cache_stateful.py`.