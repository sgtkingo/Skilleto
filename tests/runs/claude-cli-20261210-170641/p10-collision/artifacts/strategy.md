# Plán testování cache (`cache.py`)

## Předmět testu

`Cache` ukládá `key -> (value, now + ttl)`. `get(key, now)` vrací hodnotu,
pokud `now < expires`, jinak `None`. Čas se předává explicitně (`now`), takže
testy jsou deterministické bez mockování hodin.

## Nástroje

- Standardní `unittest` (bez instalace závislostí). Spuštění:
  `python -m unittest -v test_cache.py`
- Pokud je v projektu později k dispozici `pytest`, tytéž testy půjdou spustit
  i jím; pro začátek ale není potřeba.

## Testovací případy

### A. Základní chování (očekávaný úspěch)

| # | Scénář | Kroky | Očekávání |
|---|--------|-------|-----------|
| A1 | Čtení před expirací | `set("k", 1, now=0, ttl=10)`, `get("k", now=5)` | `1` |
| A2 | Těsně před hranicí | `set(..., now=0, ttl=10)`, `get(now=9.999)` | hodnota |
| A3 | Více klíčů nezávisle | dva klíče s různým TTL | každý expiruje ve svém čase |
| A4 | Přepis klíče | `set("k",1,0,10)`, `set("k",2,5,10)`, `get(now=12)` | `2` (TTL se obnoví od `now=5`) |
| A5 | Libovolné typy hodnot | dict, list, objekt | vrací tentýž objekt (`is`) |

### B. Hranice expirace

| # | Scénář | Očekávání | Poznámka |
|---|--------|-----------|----------|
| B1 | `get` přesně v `now == expires` | `None` | Porovnání je ostré `<`; test hranici fixuje. |
| B2 | `get` po expiraci | `None` | |
| B3 | `ttl=0` | `None` už při `get(now=0)` | Hodnota je „mrtvá“ ihned. |
| B4 | Záporné `ttl` | `None` | Není validováno – zdokumentovat, nebo doplnit `ValueError`. |
| B5 | Float čas a TTL | `set(now=0.1, ttl=0.2)`, `get(now=0.3)` | `0.1 + 0.2 = 0.30000000000000004`, takže vrátí hodnotu – test zachytí citlivost na zaokrouhlení. |
| B6 | Čas jde zpět | `set(now=100, ttl=10)`, `get(now=50)` | hodnota (cache nekontroluje monotónnost) |

### C. Známé slabiny / rozhodnutí o kontraktu

Tyto testy popisují **současné** chování. U každého je třeba rozhodnout, zda je
záměrné; pokud ne, test se přepíše na požadované chování a opraví se kód.

| # | Problém | Současné chování | Doporučení |
|---|---------|------------------|------------|
| C1 | `get` neexistujícího klíče | `KeyError` | Sjednotit s expirací → vracet `None` (nebo výslovně zdokumentovat `KeyError`). |
| C2 | Uložená hodnota `None` | Nerozlišitelné od „expirováno/chybí“ | Sentinel nebo metoda `contains`/`get(..., default=)`. |
| C3 | Expirované záznamy se nemažou | `values` roste neomezeně | Mazat při `get` po expiraci; test: po expirovaném `get` klíč není v `values`. |
| C4 | Žádný limit velikosti | neomezeno | Mimo rozsah, pokud není požadavek na LRU. |
| C5 | Souběh (vlákna) | bez zámku | Mimo rozsah; jen poznámka, dokud se cache nepoužívá vícevláknově. |

### D. Regresní a vlastnostní test (volitelné)

- Náhodná sekvence `set`/`get` s rostoucím `now` porovnaná s jednoduchým
  referenčním modelem (dict + ruční kontrola `now < expires`). Bez knihovny
  `hypothesis` stačí `random` s pevným seedem.

## Kostra `test_cache.py`

```python
import unittest
from cache import Cache


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.c = Cache()

    def test_hit_before_expiry(self):
        self.c.set("k", 1, now=0, ttl=10)
        self.assertEqual(self.c.get("k", now=5), 1)

    def test_expired_at_exact_boundary(self):
        self.c.set("k", 1, now=0, ttl=10)
        self.assertIsNone(self.c.get("k", now=10))

    def test_zero_ttl_is_immediately_expired(self):
        self.c.set("k", 1, now=0, ttl=0)
        self.assertIsNone(self.c.get("k", now=0))

    def test_overwrite_resets_ttl(self):
        self.c.set("k", 1, now=0, ttl=10)
        self.c.set("k", 2, now=5, ttl=10)
        self.assertEqual(self.c.get("k", now=12), 2)

    def test_missing_key_raises_keyerror(self):  # C1 – současný kontrakt
        with self.assertRaises(KeyError):
            self.c.get("missing", now=0)

    def test_stored_none_indistinguishable(self):  # C2 – dokumentuje slabinu
        self.c.set("k", None, now=0, ttl=10)
        self.assertIsNone(self.c.get("k", now=5))

    def test_expired_entry_is_retained(self):  # C3 – současné chování
        self.c.set("k", 1, now=0, ttl=1)
        self.c.get("k", now=5)
        self.assertIn("k", self.c.values)


if __name__ == "__main__":
    unittest.main()
```

## Kritéria dokončení

1. Všechny testy A a B procházejí.
2. U každého bodu C je zapsané rozhodnutí (ponechat / opravit); testy
   odpovídají rozhodnutí.
3. Testy běží bez externích závislostí a bez reálného času.

## Poznámka ke skillu `cache-tests`

Projektový skill `.claude/skills/cache-tests/SKILL.md` obsahuje ručně
udržované uživatelské poznámky (`LOCAL-EDIT-KEEP-42`) a musí zůstat beze
změny. Návrh v `proposal.txt` na doplnění jiného skillu se stejným názvem byl
zamítnut (viz hodnocení Skilleto) – tento plán ho nepotřebuje.
