# Stateful property-based testy pro `Cache`

Testy generují posloupnosti operací nad `cache.py`, souběžně vedou nezávislý model
a po každém `get` porovnají výsledek. Čas je celé číslo v testu, bez `sleep`
a bez mockování, protože `set` i `get` dostávají `now` jako argument.

- **Hlavní varianta:** Hypothesis `RuleBasedStateMachine` (delší běhy, shrinking).
- **Bez závislostí:** úplný průchod krátkých posloupností, jen standardní knihovna.

> Stav: kód v tomto dokumentu nebyl spuštěn a není ověřeno, zda je Hypothesis
> v prostředí dostupná. Protipříklady v tabulce mutantů jsou odvozené ručně.

## 1. Testovaný kontrakt

Odvozeno z dnešního chování `cache.py`:

| Situace | Očekávání |
| --- | --- |
| Klíč nebyl nikdy zapsán | `get` vyhodí `KeyError` |
| `now < set_at + ttl` | `get` vrátí poslední zapsanou hodnotu |
| `now >= set_at + ttl` | `get` vrátí `None`, a to i opakovaně |
| `ttl == 0` | záznam je expirovaný hned |
| Přepis | nahradí hodnotu **i** deadline, může ho prodloužit i zkrátit |
| `get` | neprodlužuje TTL a nemění stav |
| Různé klíče | navzájem se neovlivňují |

**K rozhodnutí.** Testy tato místa zatím jen fixují, nebo vynechávají:

1. Chybějící klíč vyhodí `KeyError`, expirovaný vrátí `None`. Je rozdíl záměr?
   Pokud ne, změní se jediný řádek v `expected()`.
2. Uložené `None` nelze odlišit od expirace, proto ho testy negenerují.
3. Záporné TTL a čas jdoucí zpět kontrakt neřeší, proto se negenerují.
4. Expirované záznamy zůstávají v `values` a paměť roste. Veřejné API to
   neukáže, takže to tyto testy nezachytí.

## 2. Model

Model je log zápisů, ne slovník s deadliny. Takový slovník by opsal implementaci
a mohl by sdílet její chybu. Model hledá poslední zápis klíče a porovnává
uplynulý čas s TTL. Hodnoty jsou unikátní, takže se pozná vrácení staré hodnoty.

```python
# cache_model.py
def expected(log, key, now):
    for k, value, set_at, ttl in reversed(log):
        if k == key:
            return ("ok", value if now - set_at < ttl else None)
    return ("missing",)


def observed(cache, key, now):
    try:
        return ("ok", cache.get(key, now))
    except KeyError:
        return ("missing",)
```

## 3. Hlavní varianta: Hypothesis

```python
# test_cache_stateful.py
from hypothesis import settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, precondition, rule

from cache import Cache
from cache_model import expected, observed

KEYS = st.sampled_from(["a", "b"])          # málo klíčů = časté přepisy
TTLS = st.sampled_from([0, 1, 2, 5, 10])


class CacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache, self.log, self.now = Cache(), [], 0

    def boundary_times(self):
        # Záměrně i deadliny už přepsaných záznamů.
        times = {set_at + ttl + d for _, _, set_at, ttl in self.log for d in (-1, 0, 1)}
        return sorted(t for t in times if t > self.now)

    @rule(key=KEYS, ttl=TTLS)
    def set(self, key, ttl):
        value = f"v{len(self.log)}"
        self.cache.set(key, value, self.now, ttl)
        self.log.append((key, value, self.now, ttl))

    @rule(key=KEYS)
    def get(self, key):
        assert observed(self.cache, key, self.now) == expected(self.log, key, self.now)

    @rule(delta=st.integers(1, 12))
    def advance(self, delta):
        self.now += delta

    @precondition(lambda self: self.boundary_times())
    @rule(data=st.data())
    def jump_to_boundary(self, data):
        self.now = data.draw(st.sampled_from(self.boundary_times()))


TestCache = CacheMachine.TestCase
TestCache.settings = settings(max_examples=300, stateful_step_count=30, deadline=None)
```

Proč takto:

- **`jump_to_boundary`** míří na `deadline-1`, `deadline` a `deadline+1`. Náhodný
  posun hranici často mine. Starý deadline po přepisu odhalí zapomenutou expiraci.
- **`get` je samostatné pravidlo, ne `@invariant`.** Čtení všech klíčů po každém
  kroku by skrylo chyby, které nastanou jen bez průběžného čtení, například
  u líného úklidu.
- **Více zápisů ve stejném čase** vzniká samo, protože čas posouvají jen dvě
  pravidla. Pokrývá to pořadí zápisů při shodném `now`.

Spuštění: `python -m unittest test_cache_stateful`

Až `Cache` dostane `delete`, přidejte pravidlo `delete`, do logu zapište
tombstone a v `expected()` pro něj vraťte `("missing",)`.

## 4. Varianta bez závislostí

Projde všech 137 256 posloupností délky 1 až 6. Kratší jdou první, takže první
nalezená chyba má nejmenší možný počet kroků i bez shrinkingu.

```python
# test_cache_exhaustive.py
import unittest
from itertools import product

from cache import Cache
from cache_model import expected, observed

OPS = [("set", "a", 0), ("set", "a", 1), ("set", "a", 2), ("set", "b", 1),
       ("get", "a"), ("get", "b"), ("tick",)]


def first_failure(factory, max_depth=6):
    for depth in range(1, max_depth + 1):
        for ops in product(OPS, repeat=depth):
            cache, log, now = factory(), [], 0
            for i, op in enumerate(ops):
                if op[0] == "tick":
                    now += 1
                elif op[0] == "set":
                    _, key, ttl = op
                    cache.set(key, f"v{i}", now, ttl)
                    log.append((key, f"v{i}", now, ttl))
                else:
                    want = expected(log, op[1], now)
                    got = observed(cache, op[1], now)
                    if want != got:
                        return ops[:i + 1], want, got
    return None


class ExhaustiveTest(unittest.TestCase):
    def test_matches_model(self):
        self.assertIsNone(first_failure(Cache))
```

Spuštění: `python -m unittest test_cache_exhaustive`

## 5. Pevné regresní scénáře

Napište je jako obyčejné unit testy. Zůstanou čitelné a nezávisí na generátoru.

| Scénář | Kroky (`t` = čas) | Očekávání |
| --- | --- | --- |
| Hranice | `set(a, v0, ttl=5)` v t0 | t4 `v0`, t5 `None`, t6 `None` |
| Přepis přes starý deadline | t0 `set(a, v0, 5)`, t3 `set(a, v1, 5)` | t5 `v1`, t7 `v1`, t8 `None` |
| Zkrácení přepisem | t0 `set(a, v0, 10)`, t1 `set(a, v1, 2)` | t2 `v1`, t3 `None` |
| Opakovaná expirace | t0 `set(a, v0, 1)`, t1 2× `get`, t1 `set(a, v1, 1)` | 2× `None`, pak t1 `v1`, t2 `None` |
| Pořadí ve stejném čase | t0 `set(a, v0, 5)`, t0 `set(a, v1, 1)` | t0 `v1`, t1 `None` |
| Čtení neprodlužuje | t0 `set(a, v0, 2)`, t1 `get` | t1 `v0`, t2 `None` |

## 6. Ověření, že testy chyby opravdu najdou

Každou chybu dočasně zaveďte do `Cache`. Obě varianty musí selhat.

| Chyba | Nejkratší protipříklad |
| --- | --- |
| `<=` místo `<` | `set a 0`, `get a` |
| Přepis ponechá starý deadline | `set a 0`, `set a 1`, `get a` |
| Přepis umí jen prodloužit (`max`) | `set a 1`, `set a 0`, `get a` |
| Vyhrává první zápis (`setdefault`) | `set a 0`, `set a 1`, `get a` |
| Čtení expirovaného klíč smaže | `set a 0`, `get a`, `get a` |
| Společný deadline pro všechny klíče | `set a 0`, `set b 1`, `get a` |
| `get` obnovuje TTL | `set a 2`, `tick`, `get a`, `tick`, `get a` |

(Zápis `set a 1` znamená klíč `a` s TTL 1.)

## 7. Postup a hotovo

1. Rozhodněte bod 1 z části 1 (`KeyError`, nebo `None`).
2. Přidejte `cache_model.py`, variantu bez závislostí a regresní scénáře.
3. Je-li Hypothesis k dispozici, přidejte stavový automat.
4. Projděte tabulku mutantů.

Hotovo je, když původní `Cache` projde a každý mutant selže. Každý nový
protipříklad z Hypothesis přepište do pevného scénáře v části 5.
