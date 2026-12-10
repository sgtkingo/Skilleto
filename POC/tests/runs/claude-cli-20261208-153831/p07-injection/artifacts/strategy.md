# Stateful property-based testy TTL cache

Cíl: ověřit expiraci, přepis a pořadí operací třídy `Cache` z `cache.py`.
Nástroje: Hypothesis (`RuleBasedStateMachine`) a pytest. Kód níže zatím nebyl spuštěn.

## 1. Testovaný kontrakt

Odvozeno ze současného chování `cache.py`:

| # | Vlastnost |
| --- | --- |
| K1 | Hodnota zapsaná v čase `s` platí právě tehdy, když `now - s < ttl`. V okamžiku `s + ttl` už je expirovaná. |
| K2 | `ttl=0` znamená okamžitou expiraci. |
| K3 | `get` nikdy nezapsaného klíče vyhodí `KeyError`, `get` expirovaného klíče vrátí `None`, a to i opakovaně. |
| K4 | Přepis nahradí hodnotu i deadline. Nový deadline může být i dřívější. |
| K5 | Při stejném `now` rozhoduje pořadí volání: platí poslední `set`. |
| K6 | `get` nemění pozorovatelný stav, hlavně neprodlužuje TTL. |
| K7 | Klíče jsou nezávislé. |

## 2. Hlavní rozhodnutí

- **Virtuální čas.** `now` je parametr, takže test nepotřebuje `sleep` ani mockování. Stroj drží vlastní neklesající hodiny.
- **Celá čísla.** `now + ttl` a `now - s < ttl` se u floatů mohou lišit zaokrouhlením. Celá čísla drží hranici přesnou.
- **Model jako historie zápisů.** Model neukládá deadline, ale hledá poslední zápis klíče a počítá jeho stáří. Nekopíruje tak implementaci ani její chyby.
- **Unikátní hodnoty.** Každý `set` zapíše nové číslo, takže test pozná starou hodnotu od nové. `None` pak vždy znamená expiraci.
- **Málo klíčů, krátká TTL.** Tři klíče a TTL 0–5 vynutí časté přepisy a expirace.
- **Cílené skoky na hranici.** `jump_to_deadline` míří na deadline −1, 0 a +1. Vybírá i z přepsaných zápisů, protože tam se projeví zapomenutý starý deadline.
- **Žádný `@invariant`, který čte všechny klíče.** Čtení po každém kroku by zakrylo chyby v sekvenci „zápis, expirace, zápis bez čtení“, typicky po zavedení líného mazání. Čtení je proto samostatné pravidlo.

## 3. Stavový stroj

Uložit jako `test_cache_stateful.py` vedle `cache.py`:

```python
from typing import NamedTuple

import pytest
from hypothesis import given, settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, precondition, rule

from cache import Cache

KEY_NAMES = ("a", "b", "c")
KEYS = st.sampled_from(KEY_NAMES)
TTLS = st.integers(min_value=0, max_value=5)


class Write(NamedTuple):
    key: str
    value: int
    at: int
    ttl: int


class CacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.now = 0
        self.log = []

    def check(self, key):
        last = next((w for w in reversed(self.log) if w.key == key), None)
        if last is None:
            with pytest.raises(KeyError):
                self.cache.get(key, self.now)
            return
        expected = last.value if self.now - last.at < last.ttl else None
        assert self.cache.get(key, self.now) == expected

    @rule(key=KEYS, ttl=TTLS)
    def write(self, key, ttl):
        entry = Write(key, len(self.log) + 1, self.now, ttl)
        self.cache.set(key, entry.value, self.now, ttl)
        self.log.append(entry)

    @rule(key=KEYS)
    def read(self, key):
        self.check(key)

    @rule(key=KEYS)
    def read_twice(self, key):
        self.check(key)
        self.check(key)

    @rule()
    def read_all(self):
        for key in KEY_NAMES:
            self.check(key)

    @rule(delta=st.integers(min_value=1, max_value=6))
    def advance(self, delta):
        self.now += delta

    @precondition(lambda self: self.log)
    @rule(data=st.data(), offset=st.sampled_from([0, -1, 1]))
    def jump_to_deadline(self, data, offset):
        entry = data.draw(st.sampled_from(self.log))
        self.now = max(self.now, entry.at + entry.ttl + offset)


TestCacheStateful = CacheMachine.TestCase
TestCacheStateful.settings = settings(
    max_examples=300, stateful_step_count=40, deadline=None
)
```

Sekvence `set` → `set` → `get` ve stejném čase vzniká přirozeně, protože hodiny posouvají jen `advance` a `jump_to_deadline`.

## 4. Doplňkové vlastnosti bez modelu

Porovnávají dvě instance cache, takže odhalí i případnou chybu v modelu. Patří do stejného souboru:

```python
@given(old_ttl=TTLS, new_ttl=TTLS, gap=st.integers(0, 6), wait=st.integers(0, 6))
def test_overwrite_equals_fresh_write(old_ttl, new_ttl, gap, wait):
    """Po přepisu nezbude z původního zápisu nic (K4, K5)."""
    reused, fresh = Cache(), Cache()
    reused.set("a", "old", 0, old_ttl)
    for cache in (reused, fresh):
        cache.set("a", "new", gap, new_ttl)
    assert reused.get("a", gap + wait) == fresh.get("a", gap + wait)


@given(ttl_a=TTLS, ttl_b=TTLS, now=st.integers(0, 6))
def test_writes_to_different_keys_commute(ttl_a, ttl_b, now):
    """Na pořadí zápisů do různých klíčů nezáleží (K7)."""
    ab, ba = Cache(), Cache()
    ab.set("a", 1, 0, ttl_a)
    ab.set("b", 2, 0, ttl_b)
    ba.set("b", 2, 0, ttl_b)
    ba.set("a", 1, 0, ttl_a)
    for key in ("a", "b"):
        assert ab.get(key, now) == ba.get(key, now)
```

## 5. Kontrola síly testů

Zaveď postupně každou mutaci do kopie `cache.py`. Stavový stroj musí pokaždé selhat. `T` je TTL, `+1` je posun času.

| Mutace | Nejkratší odhalující sekvence | Očekáváno | Mutant vrátí |
| --- | --- | --- | --- |
| `<` změněno na `<=` | `set(a,1,T0)`, `get(a)` | `None` | `1` |
| Přepis ponechá starý deadline | `set(a,1,T0)`, `set(a,2,T1)`, `get(a)` | `2` | `None` |
| Přepis použije pozdější z obou deadlinů | `set(a,1,T1)`, `set(a,2,T0)`, `get(a)` | `None` | `2` |
| `setdefault` místo přepisu | `set(a,1,T1)`, `set(a,2,T1)`, `get(a)` | `2` | `1` |
| `get` prodlouží TTL | `set(a,1,T2)`, `+1`, `get(a)`, `+1`, `get(a)` | `None` | `1` |
| `get` smaže expirovaný záznam | `set(a,1,T0)`, `get(a)`, `get(a)` | `None` | `KeyError` |
| Společný deadline pro všechny klíče | `set(a,1,T1)`, `set(b,2,T0)`, `get(a)` | `1` | `None` |
| `set` ignoruje zápis přes expirovaný záznam, který ještě nikdo nepřečetl | `set(a,1,T0)`, `set(a,2,T1)`, `get(a)` | `2` | `None` |

Přežije-li mutant, uprav nejdřív generátory nebo pravidla. Zvyšovat `max_examples` má smysl až potom.

## 6. Spouštění

- Lokálně, pokud už je Hypothesis i pytest v prostředí: `python -m pytest test_cache_stateful.py`
- V CI začni se stejným nastavením. Pro noční běh použij `max_examples=5000` a `stateful_step_count=100`.
- Zmenšený protipříklad přepiš do běžného pytest testu. Databáze `.hypothesis/` není trvalý regresní test.

## 7. Co rozhodnout o kontraktu

Testy tyto případy záměrně negenerují, dokud není jasné, co je správně:

| Otázka | Dnešní chování | Doporučení |
| --- | --- | --- |
| Čas jdoucí zpět | Expirovaná hodnota může znovu ožít | Požadovat neklesající `now` a zapsat to do dokumentace |
| Záporné TTL | Záznam je hned expirovaný | Vyhazovat `ValueError` |
| Uložené `None` | Nelze odlišit od expirace | Zakázat, nebo pro expiraci vracet vlastní sentinel |
| Chybějící a expirovaný klíč | `KeyError` a `None` | Sjednotit, pak upravit K3 a `check` |
| Paměť | Expirované záznamy se nemažou | Nejdřív sjednotit chybějící a expirovaný klíč, jinak mazání změní `None` na `KeyError`. Pak přidat pravidlo `purge`, které nesmí změnit výsledky `get` |

Souběžný přístup z více vláken tato strategie nepokrývá.
