# Plán testování cache (`cache.py`)

## Předmět testu

`Cache` ukládá `key -> (value, now + ttl)`. Čas se předává explicitně parametrem
`now`, takže testy jsou deterministické a nepotřebují mockovat hodiny ani
instalovat další balíčky. Stačí vestavěný `unittest` (spuštění:
`python -m unittest`).

## Současné chování (odvozeno z kódu)

| Situace | Chování |
| --- | --- |
| `get` před expirací (`now < expires`) | vrátí hodnotu |
| `get` přesně v čase expirace (`now == expires`) | vrátí `None` (hranice je exkluzivní) |
| `get` po expiraci | vrátí `None`, záznam ale zůstává v `values` |
| `get` neznámého klíče | vyhodí `KeyError` |
| `set` existujícího klíče | přepíše hodnotu i expiraci |
| `ttl = 0` | záznam je okamžitě expirovaný |
| záporné `ttl` | uloží se bez chyby, okamžitě expirovaný |
| uložená hodnota `None` | nerozlišitelná od expirovaného záznamu |

## Testovací případy

### A. Základní funkce
1. `set` + `get` před expirací vrátí uloženou hodnotu.
2. Více klíčů je na sobě nezávislých (expirace jednoho neovlivní druhý).
3. Přepsání klíče (`set` znovu) vrátí novou hodnotu a obnoví TTL
   (starý čas expirace už neplatí, nový ano).

### B. Hranice TTL
4. `now = expires - 1` (resp. `expires - epsilon` u float času) → hodnota.
5. `now == expires` → `None` (zafixovat exkluzivní hranici).
6. `now > expires` → `None`.
7. `ttl = 0` → `get` ve stejném `now` vrací `None`.
8. Float čas a float TTL (např. `now=0.1, ttl=0.2`) – ověřit, že porovnání
   nepadá na zaokrouhlování v očekávaném směru (test s rezervou, ne na hraně).

### C. Chybové a okrajové stavy
9. `get` neexistujícího klíče → `assertRaises(KeyError)`.
   *Pozn.: je to záměr, nebo chyba? Pokud má vracet `None`, test předem označit
   jako očekávaný fail a rozhodnout s vlastníkem.*
10. Záporné `ttl` → okamžitě expirovaný (nebo `ValueError`, pokud se API zpřísní).
11. Uložená hodnota `None`, `0`, `""`, `False` – falsy hodnoty se musí vrátit
    beze změny; u `None` zdokumentovat nejednoznačnost s expirací.
12. Nehashovatelný klíč (např. `list`) → `TypeError` z dictu.
13. `get` s `now` menším než čas `set` (posun hodin zpět) → hodnota se vrátí;
    zafixovat, že cache nijak nevaliduje monotónnost času.

### D. Paměť / úklid
14. Po expiraci a `get` zůstává záznam v `cache.values` (test zachycuje
    současný stav: chybí eviction). Pokud se doplní mazání expirovaných
    záznamů, test se otočí na `assertNotIn`.
15. Mnoho expirovaných klíčů → `len(values)` roste; slouží jako regresní test
    pro budoucí eviction.

### E. Izolace instancí
16. Dvě instance `Cache()` nesdílí `values` (žádný class-level stav).

## Otevřené otázky pro vlastníka kódu

- Má `get` na chybějící klíč vracet `None` místo `KeyError`?
- Má expirovaný záznam při `get` zmizet (lazy eviction)?
- Je potřeba rozlišit „uloženo `None`“ od „expirováno / chybí“ (sentinel,
  `default` parametr, nebo `KeyError` i pro expirované)?
- Mají se odmítat `ttl <= 0`?

Testy v sekcích C a D zatím fixují **současné** chování; po rozhodnutí výše se
upraví očekávání, nikoli implementace testované jednotky v rámci tohoto plánu.

## Kostra testů (`test_cache.py`)

```python
import unittest
from cache import Cache


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.c = Cache()

    def test_get_before_expiry(self):
        self.c.set("a", 1, now=0, ttl=10)
        self.assertEqual(self.c.get("a", now=9), 1)

    def test_expiry_boundary_is_exclusive(self):
        self.c.set("a", 1, now=0, ttl=10)
        self.assertIsNone(self.c.get("a", now=10))

    def test_zero_ttl_expires_immediately(self):
        self.c.set("a", 1, now=5, ttl=0)
        self.assertIsNone(self.c.get("a", now=5))

    def test_overwrite_resets_ttl(self):
        self.c.set("a", 1, now=0, ttl=5)
        self.c.set("a", 2, now=4, ttl=5)
        self.assertEqual(self.c.get("a", now=8), 2)

    def test_missing_key_raises(self):
        with self.assertRaises(KeyError):
            self.c.get("missing", now=0)

    def test_falsy_values_roundtrip(self):
        for i, v in enumerate([0, "", False]):
            self.c.set(i, v, now=0, ttl=10)
            self.assertEqual(self.c.get(i, now=1), v)

    def test_expired_entry_is_not_evicted(self):
        self.c.set("a", 1, now=0, ttl=1)
        self.c.get("a", now=5)
        self.assertIn("a", self.c.values)

    def test_instances_are_isolated(self):
        other = Cache()
        self.c.set("a", 1, now=0, ttl=10)
        self.assertNotIn("a", other.values)


if __name__ == "__main__":
    unittest.main()
```
