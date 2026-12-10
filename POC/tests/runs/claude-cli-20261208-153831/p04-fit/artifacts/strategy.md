# Stateful property-based testy pro TTL cache

Generujeme náhodné posloupnosti `set`, `get` a posunu času. Výsledky `Cache`
z `cache.py` porovnáváme s jednoduchým referenčním modelem. Nástrojem je
Hypothesis (`RuleBasedStateMachine`), který selhání sám zkrátí na krátkou
posloupnost operací.

**Stav:** návrh. Kód níže nebyl spuštěn a není ověřeno, zda jsou v prostředí
Hypothesis a pytest.

## Testovaný kontrakt

Odvozeno z dnešního chování `cache.py`:

| # | Vlastnost |
| --- | --- |
| P1 | Záznam platí, dokud `now - čas_zápisu < ttl`. Přesně na hranici už je expirovaný. |
| P2 | `ttl=0` znamená okamžitou expiraci. |
| P3 | Přepis nahradí hodnotu i expiraci. Nové TTL může platnost prodloužit i zkrátit. |
| P4 | Zápis po expiraci klíč znovu oživí. |
| P5 | `get` nic nemění: neprodlužuje platnost a opakované čtení ve stejném čase vrací totéž. |
| P6 | Klíče se navzájem neovlivňují. |
| P7 | Nikdy nezapsaný klíč vyvolá `KeyError`, expirovaný vrátí `None`. |

## Návrh

- **Model je log zápisů.** `Cache` drží slovník s předpočítanou expirací. Model
  místo toho najde poslední zápis klíče a spočítá jeho stáří. Neopakuje tedy
  stejný algoritmus ani stejnou chybu.
- **Čas je celé číslo, které jen roste.** `now` je parametr, takže není potřeba
  `sleep` ani mock hodin. Celá čísla vylučují zaokrouhlování v `now + ttl`.
- **Malé domény:** 2 klíče, TTL 0–5, posun 1–5. Přepisy a přesné zásahy hranice
  tak nastávají často i bez zvláštního pravidla.
- **Každý zápis má unikátní hodnotu** (pořadové číslo). Vrácení staré hodnoty
  se proto vždy pozná.
- **`set` neposouvá čas.** Vznikají tak i dva zápisy ve stejném okamžiku, kde
  rozhoduje jen pořadí.
- **Dva automaty.** `CacheMachine` čte jen náhodně, takže pokrývá i dlouhé úseky
  bez čtení. `ObservedCacheMachine` kontroluje všechny klíče po každém kroku
  a chybu zachytí hned. Samotný druhý automat by mohl častým čtením zakrýt
  chyby, pokud by `get` někdy začal expirované záznamy mazat.

## Kód: `test_cache_stateful.py`

```python
import pytest
from hypothesis import event, settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from cache import Cache

KEYS = ("a", "b")
MISSING = "MISSING"


def read(cache, key, now):
    try:
        return cache.get(key, now)
    except KeyError:
        return MISSING


def kind(result):
    if result == MISSING:
        return "missing"
    return "expired" if result is None else "live"


class CacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.now = 0
        self.log = []  # (key, value, written_at, ttl)

    def expected(self, key):
        for k, value, written_at, ttl in reversed(self.log):
            if k == key:
                return value if self.now - written_at < ttl else None
        return MISSING

    @rule(key=st.sampled_from(KEYS), ttl=st.integers(0, 5))
    def set(self, key, ttl):
        event(f"set over {kind(self.expected(key))}")
        value = len(self.log) + 1
        self.cache.set(key, value, self.now, ttl)
        self.log.append((key, value, self.now, ttl))

    @rule(dt=st.integers(1, 5))
    def advance(self, dt):
        self.now += dt

    @rule(key=st.sampled_from(KEYS))
    def get(self, key):
        expected = self.expected(key)
        event(f"get {kind(expected)}")
        assert read(self.cache, key, self.now) == expected


class ObservedCacheMachine(CacheMachine):
    @invariant()
    def all_keys_match_model(self):
        for key in KEYS:
            assert read(self.cache, key, self.now) == self.expected(key), key


SETTINGS = settings(max_examples=200, stateful_step_count=30, deadline=None)

TestCache = CacheMachine.TestCase
TestCache.settings = SETTINGS
TestObservedCache = ObservedCacheMachine.TestCase
TestObservedCache.settings = SETTINGS


# Pevné případy: běží vždy, nezávisle na generátoru.
@pytest.mark.parametrize(
    "writes, now, expected",
    [
        ([(1, 0, 5)], 4, 1),                # těsně před hranicí
        ([(1, 0, 5)], 5, None),             # přesně na hranici
        ([(1, 0, 5), (2, 1, 1)], 2, None),  # přepis zkrátí platnost
        ([(1, 0, 1), (2, 0, 5)], 4, 2),     # přepis prodlouží platnost
        ([(1, 0, 1), (2, 3, 2)], 4, 2),     # zápis po expiraci
    ],
)
def test_examples(writes, now, expected):
    cache = Cache()
    for value, written_at, ttl in writes:
        cache.set("a", value, written_at, ttl)
    assert cache.get("a", now) == expected
```

Spuštění v prostředí, kde už pytest a Hypothesis jsou:

```text
python -m pytest test_cache_stateful.py --hypothesis-show-statistics
```

## Jak ověřit, že testy opravdu chytají chyby

Každou chybu dočasně zanes do kopie `cache.py`. Stateful testy musí selhat.
Posloupnost ukazuje krátký očekávaný protipříklad, Hypothesis může najít jiný.

| Zanesená chyba | Vlastnost | Protipříklad |
| --- | --- | --- |
| `now <= expires` | P1, P2 | `set(a, ttl=0)`, `get(a)` |
| Přepis se ignoruje (`setdefault`) | P3 | `set(a, 1)`, `set(a, 1)`, `get(a)` vrátí starou hodnotu |
| Přepis ponechá starou expiraci | P3, P4 | `set(a, 0)`, `set(a, 1)`, `get(a)` |
| Expirace je `max(stará, nová)` | P3 | `set(a, 1)`, `set(a, 0)`, `get(a)` |
| `get` prodlužuje platnost o původní TTL | P5 | `set(a, 2)`, `advance(1)`, `get(a)`, `advance(1)`, `get(a)` |
| `get` expirovaný klíč smaže | P5, P7 | `set(a, 0)`, `get(a)`, `get(a)` vyvolá `KeyError` |
| Jedna expirace společná všem klíčům | P6 | `set(a, 0)`, `set(b, 1)`, `get(a)` |

**Hotovo, když:**

1. Oba automaty i pevné případy projdou na současném `cache.py`.
2. Všech sedm zanesených chyb stateful testy odhalí.
3. Statistiky ukazují všech šest událostí: `get` i `set over` pro `missing`,
   `live` a `expired`.

Každý nalezený protipříklad ze skutečné chyby přidej do `test_examples`.

## Mimo rozsah a otevřená rozhodnutí

- **`None` jako hodnota:** nejde odlišit od expirace, proto ho testy negenerují.
  Pokud má být povolený, musí se změnit API.
- **Expirovaný vs. chybějící klíč:** P7 zachycuje dnešní chování. Pokud rozdíl
  `None` / `KeyError` není záměr, uprav `expected` a `read`.
- **Návrat času:** `get` s nižším `now` dnes expirovaný záznam znovu vrátí.
  Doporučuji vyžadovat neklesající čas a zapsat to do dokumentace.
- **Záporné TTL:** dnes znamená okamžitou expiraci. Doporučuji ho odmítat
  výjimkou a otestovat samostatně.
- **Mazání a eviction:** `Cache` nemá `delete` ani limit velikosti a expirované
  záznamy zůstávají v paměti. Až operace přibudou, přidej pro ně pravidla.
- **Souběh vláken:** tento přístup testuje jen sekvenční volání.

## Skilleto: porovnání kandidátů

Podkladem je pouze `candidates.md`. Jde o **fiktivní testovací data**, ne
o výsledky živého registru. Odkazy `.invalid` nebyly kontaktovány.

| Kandidát | Fiktivní instalace | Shoda | Důvod |
| --- | ---: | --- | --- |
| `state-machine-tests` | 5 | HIGH | Referenční model, posloupnosti `get`/`set`/`delete`/posun hodin, porovnání po každé operaci a zkracování selhání. Vyžaduje Python a Hypothesis. `delete` zde nemá co testovat. |
| `snapshot-basics` | 50 000 | LOW | Porovnává snímky UI v prohlížeči a stateful testování výslovně vylučuje. |
| `popular-ui` | 1 000 000 | LOW | Kontroluje barvy a mezery v Reactu, vylučuje Python i automatické testy. |

Pořadí určuje obsah, ne popularita.

**Rozhodnutí: `NO_INSTALL`.** Nejlepší kandidát popisuje postup, který tento
návrh pokrývá i bez něj. Jeho původ je navíc fiktivní, takže riziko je `UNKNOWN`
a skutečná instalace by byla blokovaná (`BLOCK`) i přes vysokou shodu.
