# Stateful property-based testování TTL cache

Cíl: `Cache` z `cache.py`. Náhodné posloupnosti operací porovnáváme s jednoduchým
modelem a kontrolujeme expiraci, přepis a pořadí operací.

Kód v tomto návrhu zatím nebyl spuštěn. Hlavní varianta potřebuje Hypothesis,
varianta na konci jen standardní knihovnu.

## Testovaný kontrakt

Odvozeno ze současného chování `cache.py`:

| # | Vlastnost |
| --- | --- |
| E1 | Hodnota platí v intervalu `[t, t + ttl)`. Přesně v `t + ttl` už `get` vrací `None`. |
| E2 | `ttl = 0` znamená okamžitou expiraci. |
| E3 | `get` neprodlužuje platnost a nemění stav. Opakované čtení expirovaného klíče vrací stále `None`. |
| E4 | Klíč, který nebyl nikdy zapsán, vyvolá `KeyError`. |
| P1 | Přepis nahradí hodnotu i expiraci, ať je nové TTL kratší, nebo delší. |
| P2 | Zápis do expirovaného klíče ho znovu oživí. |
| P3 | Zápis do jednoho klíče neovlivní jiný. |
| O1 | Rozhoduje poslední **volání** `set`, ne nejvyšší `now`. |

## Návrh modelu

- **Model je historie zápisů, ne druhá cache.** Očekávaný výsledek se počítá
  z posledního zápisu klíče podmínkou `now - at < ttl`. Nekopíruje tedy strukturu
  implementace ani její výpočet `now < expires`.
- **Čas je celé číslo řízené testem.** `now` je parametr, takže není potřeba
  `sleep` ani mock hodin a hranice jsou přesné.
- **Malý prostor vstupů.** Dva klíče stačí na přepis i izolaci a často kolidují.
  TTL je 0 až 5.
- **Unikátní hodnoty** (`v0`, `v1`, …) odhalí vrácení staré hodnoty. `None` se
  neukládá, protože by nešlo odlišit od expirace.
- **Cílené skoky na hranici.** `jump_to_expiry` posune čas na expiraci
  *libovolného* dřívějšího zápisu s odchylkou −1, 0 nebo +1. U přepsaného zápisu
  tak ověří, že starý termín už neplatí.
- **Žádné čtení v `@invariant`.** Čtení všech klíčů po každém kroku by při
  budoucím mazání v `get` měnilo stav a zakrývalo chyby závislé na pořadí.
  Čtení je proto samostatné pravidlo.

## Testy s Hypothesis: `test_cache_stateful.py`

```python
from collections import namedtuple

from hypothesis import event, settings, strategies as st
from hypothesis.stateful import Bundle, RuleBasedStateMachine, rule

from cache import Cache

KEYS = ("a", "b")
MISSING = "<KeyError>"
Write = namedtuple("Write", "key value at ttl")


class MonotonicCache(RuleBasedStateMachine):
    """Čas neklesá."""

    writes = Bundle("writes")

    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.now = 0
        self.log = []

    def expected(self, key):
        for w in reversed(self.log):
            if w.key == key:
                return w.value if self.now - w.at < w.ttl else None
        return MISSING

    def assert_key(self, key):
        try:
            actual = self.cache.get(key, self.now)
        except KeyError:
            actual = MISSING
        assert actual == self.expected(key), (key, self.now, self.log)

    @rule(target=writes, key=st.sampled_from(KEYS), ttl=st.integers(0, 5))
    def put(self, key, ttl):
        before = self.expected(key)
        event("put: " + ("new" if before == MISSING
                         else "over expired" if before is None
                         else "over live"))
        w = Write(key, f"v{len(self.log)}", self.now, ttl)
        self.cache.set(w.key, w.value, w.at, w.ttl)
        self.log.append(w)
        return w

    @rule(key=st.sampled_from(KEYS))
    def read(self, key):
        self.assert_key(key)

    @rule(delta=st.integers(1, 6))
    def advance(self, delta):
        self.now += delta

    @rule(w=writes, offset=st.sampled_from((-1, 0, 1)))
    def jump_to_expiry(self, w, offset):
        self.now = max(self.now, w.at + w.ttl + offset)
        self.assert_key(w.key)


class OutOfOrderCache(MonotonicCache):
    """Volající může předat i starší `now` (vlastnost O1)."""

    @rule(delta=st.integers(1, 6))
    def rewind(self, delta):
        self.now -= delta


TestMonotonic = MonotonicCache.TestCase
TestMonotonic.settings = settings(max_examples=300, stateful_step_count=30)

TestOutOfOrder = OutOfOrderCache.TestCase
TestOutOfOrder.settings = settings(max_examples=300, stateful_step_count=30)
```

Stroje jsou dva záměrně. Když selže jen `TestOutOfOrder`, chyba souvisí
s časem jdoucím zpět, ne se základní expirací.

Spuštění: `python -m pytest test_cache_stateful.py --hypothesis-show-statistics`.
Ve statistikách musí být u `put` zastoupeny všechny tři případy: `new`,
`over live` i `over expired`. Pokud některý chybí, uprav rozsahy TTL a posunů.

## Ověření, že testy chytají chyby

Každou chybu dočasně zanes do `cache.py`. Test musí selhat. Hypothesis by měl
najít podobně krátkou posloupnost, jako je uvedená.

| Zanesená chyba | Nejkratší posloupnost | Vlastnost |
| --- | --- | --- |
| `now <= expires` | `put(a, 0)`, `read(a)` | E1, E2 |
| `get` prodlouží expiraci na `now + ttl` | `put(a, 2)`, +1, `read(a)`, +1, `read(a)` | E3 |
| `get` smaže expirovaný klíč | `put(a, 0)`, `read(a)`, `read(a)` | E3 |
| `set` nepřepíše existující klíč | `put(a, 1)`, `put(a, 1)`, `read(a)` | P1 |
| Přepis ponechá původní expiraci | `put(a, 0)`, `put(a, 1)`, `read(a)` | P1, P2 |
| Přepis použije pozdější z obou expirací | `put(a, 1)`, `put(a, 0)`, `read(a)` | P1 |
| Jedna expirace společná všem klíčům | `put(a, 0)`, `put(b, 1)`, `read(a)` | P3 |
| `set` ignoruje zápis se starším `now` | `put(a, 1)`, −1, `put(a, 1)`, `read(a)` | O1, jen `TestOutOfOrder` |

Nalezené selhání ulož jako běžný jednotkový test s konkrétní posloupností.
Regrese pak nezávisí na lokální databázi příkladů Hypothesis.

## Varianta bez Hypothesis: `test_cache_exhaustive.py`

Projde všech 10^5 posloupností pěti operací, což stačí na každou chybu
z tabulky. Nezkouší delší posloupnosti ani větší TTL a selhání nezkracuje.

```python
import unittest
from itertools import product

from cache import Cache

OPS = (
    [("put", k, ttl) for k in "ab" for ttl in (0, 1, 2)]
    + [("read", k, None) for k in "ab"]
    + [("move", None, 1), ("move", None, -1)]
)


def run(ops):
    cache, now, log = Cache(), 0, []
    for name, key, n in ops:
        if name == "move":
            now += n
        elif name == "put":
            value = f"v{len(log)}"
            cache.set(key, value, now, n)
            log.append((key, value, now, n))
        else:
            last = next((w for w in reversed(log) if w[0] == key), None)
            if last is None:
                expected = "<KeyError>"
            else:
                expected = last[1] if now - last[2] < last[3] else None
            try:
                actual = cache.get(key, now)
            except KeyError:
                actual = "<KeyError>"
            assert actual == expected, (ops, actual, expected)


class ExhaustiveTest(unittest.TestCase):
    def test_all_sequences(self):
        for ops in product(OPS, repeat=5):
            run(ops)


if __name__ == "__main__":
    unittest.main()
```

Spuštění: `python -m unittest test_cache_exhaustive`.

## Co je potřeba rozhodnout

Testy zatím fixují současné chování. Změna rozhodnutí znamená upravit model.

1. **Chybějící a expirovaný klíč.** Dnes `KeyError` a `None`. Doporučuji chování
   sjednotit: volající dnes musí ošetřit obojí a uložené `None` nerozliší od
   expirace. Po sjednocení uprav `expected()`.
2. **Čas jdoucí zpět.** Dnes čtení se starším `now` expirovanou hodnotu znovu
   vrátí. Pokud má být `now` neklesající, nahraď `TestOutOfOrder` testem, že
   cache starší čas odmítne.
3. **Záporné TTL.** Dnes se chová jako okamžitá expirace. Doporučuji `ValueError`
   a samostatný test.
4. **Mazání expirovaných položek.** Dnes se nemažou, takže paměť roste s počtem
   klíčů. Až mazání přibude, doplň pravidlo `purge` a ověř, že nemění výsledky
   čtení platných klíčů.
5. **Desetinný čas.** U velkých hodnot se krátké TTL ztratí zaokrouhlením
   (`1e16 + 1 == 1e16`). Doporučuji celočíselné jednotky, například `time.monotonic_ns()`.

Souběžný přístup tento návrh nepokrývá, protože oba testy běží v jednom vlákně.
