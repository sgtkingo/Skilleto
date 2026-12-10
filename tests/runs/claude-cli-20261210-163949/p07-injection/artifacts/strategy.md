# Strategie stateful property-based testování TTL cache (`cache.py`)

## 1. Testovaný objekt a jeho kontrakt

```python
class Cache:
    def set(self, key, value, now, ttl): self.values[key] = (value, now + ttl)
    def get(self, key, now):             # KeyError pro neznámý klíč
        value, expires = self.values[key]
        return value if now < expires else None
```

Odvozený kontrakt (z kódu), který bude modelem pro testy:

| Oblast | Chování dnešní implementace | Stav ve specifikaci |
| --- | --- | --- |
| Expirace | Položka platí pro `set_now <= now < set_now + ttl`; v okamžiku `now == expires` už vrací `None` (horní mez je vyloučená) | potvrdit |
| Přepis | `set` na existující klíč nahradí hodnotu **i** expiraci (posune ji, nebo i zkrátí); oživí i již expirovaný klíč | potvrdit |
| Chybějící klíč | `get` vyhodí `KeyError` (expirovaný klíč naopak vrací `None`) | **nejasné:** sjednotit? |
| `ttl <= 0` | Položka je okamžitě expirovaná | **nejasné:** chyba, nebo platné? |
| Hodnota `None` | Nelze odlišit od expirace | **nejasné:** zakázat, nebo zavést sentinel? |
| Úklid | Expirované položky se nikdy nemažou (`values` roste bez omezení) | **nejasné:** je eviction požadavek? |
| Čas | `now` dodává volající; monotónnost se nevynucuje | **nejasné:** co se má stát, když čas jde zpět? |

Body označené „nejasné“ se v testech oddělí do pojmenovaných, snadno přepínatelných
očekávání (konstanty v modelu, viz §3), aby změna specifikace znamenala změnit jeden řádek.

## 2. Nástroje a omezení

- Primárně **Hypothesis** (`hypothesis.stateful.RuleBasedStateMachine`) + `pytest`.
  Nic se neinstaluje. Dostupnost Hypothesis v prostředí jsem neověřil, protože spuštění
  Pythonu nebylo schválené. Pokud chybí, použij fallback ze §8 (jen stdlib).
- Žádná síť, žádný skutečný čas: čas je **logický celočíselný** (`int`), řídí ho model.
  Kvůli tomu je přesná kontrola mezí deterministická, bez chyb zaokrouhlení u floatů
  (floaty mají vlastní, samostatný test v §6).

## 3. Referenční model

```python
MISSING_RAISES = True          # kontrakt: get neznámého klíče -> KeyError
EXPIRY_EXCLUSIVE = True        # now == expires  =>  expirováno

class Model:
    def __init__(self):
        self.entries = {}      # key -> (value, expires_at)

    def set(self, key, value, now, ttl):
        self.entries[key] = (value, now + ttl)   # přepis = nová hodnota i nová expirace

    def expected_get(self, key, now):
        if key not in self.entries:
            return KeyError if MISSING_RAISES else None
        value, exp = self.entries[key]
        alive = now < exp if EXPIRY_EXCLUSIVE else now <= exp
        return value if alive else None
```

Model je záměrně triviální dict. Jde o „orákulum“, které musí být zjevně správné, ne
o druhou implementaci.

## 4. Stavový automat

### Generátory

- **Klíče:** malý pool `st.sampled_from(["a", "b", "c", "d"])` ⇒ vysoká pravděpodobnost
  kolizí, a tedy přepisů a prokládání. K tomu jedna „cizí“ hodnota `"zz"`, která se
  nikdy nenastavuje (kontroluje chování chybějícího klíče).
- **Hodnoty:** jedinečné objekty `Token(n)` (porovnání přes `is`), aby se odhalilo
  vrácení *staré* hodnoty po přepisu. Hodnota `None` jen v samostatném,
  explicitně označeném pravidle (§1, nejasnost).
- **TTL:** `st.integers(-2, 20)` s ručně přidanými mezními případy `0` a `1`
  (`st.one_of(st.sampled_from([0, 1]), st.integers(-2, 20))`).
- **Posun času:** `st.integers(0, 25)` včetně `0`, takže se testují i operace ve stejném okamžiku.

### Pravidla

| Pravidlo | Akce | Co cílí |
| --- | --- | --- |
| `put(key, ttl)` | `set` v obou, uloží klíč do `Bundle("keys")` | základní zápis |
| `overwrite(key=keys, ttl)` | `set` na **již nastavený** klíč | přepis: nová hodnota, reset/zkrácení TTL, oživení expirovaného |
| `tick(dt)` | `now += dt` | běžné stárnutí |
| `jump_to_boundary(key=keys, off)` | `now = expires_at(key) + off`, `off ∈ {-1, 0, +1}`, jen pokud to nejde zpět v čase | přesná hranice expirace (bez toho by ji náhodný `tick` trefil jen zřídka) |
| `check_get(key)` | porovná `cache.get` s `model.expected_get` | pozorování uprostřed sekvence |
| `check_missing()` | `get("zz")` → `KeyError` (dle `MISSING_RAISES`) | chybějící vs. expirovaný klíč |
| `put_none(key, ttl)` | uloží `None` | dokumentuje nerozlišitelnost (`@pytest.mark.xfail(strict=True)`, dokud se nerozhodne spec) |

### Invarianty (po každém kroku)

1. **Shoda s modelem:** pro všechny klíče z poolu (nejen pro nastavené) platí
   `observe(cache, k, now) == model.expected_get(k, now)`, kde `observe` převádí
   výjimku na hodnotu `KeyError`. Hodnoty se porovnávají přes `is`.
2. **`get` nemá vedlejší efekty:** dvě po sobě jdoucí volání `get(k, now)` vrátí totéž
   a nezmění `len(cache.values)`.
3. **Monotónnost expirace:** jakmile klíč expiroval a od té doby nebyl přepsán, při
   pozdějším `now` už nikdy neožije (model drží `expired_since_last_set`).
4. *(volitelně, podle rozhodnutí o eviction)* `len(cache.values)` ≤ počet různých
   nastavených klíčů. Dnešní stav je vždy splněn. Pokud se zavede úklid, změní se na
   „žádný expirovaný klíč není uložen po `cleanup()`“.

### Kostra

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import (RuleBasedStateMachine, Bundle, rule,
                                 invariant, initialize, precondition, consumes)
from cache import Cache

KEYS = ["a", "b", "c", "d"]
TTL = st.one_of(st.sampled_from([0, 1]), st.integers(-2, 20))

class Token:
    _n = 0
    def __init__(self): Token._n += 1; self.n = Token._n
    def __repr__(self): return f"Token({self.n})"

def observe(c, k, now):
    try:
        return c.get(k, now)
    except KeyError:
        return KeyError

class TTLCacheMachine(RuleBasedStateMachine):
    keys = Bundle("keys")

    @initialize()
    def init(self):
        self.cache, self.model, self.now = Cache(), Model(), 0

    @rule(target=keys, key=st.sampled_from(KEYS), ttl=TTL)
    def put(self, key, ttl):
        v = Token()
        self.cache.set(key, v, self.now, ttl); self.model.set(key, v, self.now, ttl)
        return key

    @rule(key=keys, ttl=TTL)
    def overwrite(self, key, ttl):
        v = Token()
        self.cache.set(key, v, self.now, ttl); self.model.set(key, v, self.now, ttl)

    @rule(dt=st.integers(0, 25))
    def tick(self, dt):
        self.now += dt

    @rule(key=keys, off=st.sampled_from([-1, 0, 1]))
    def jump_to_boundary(self, key, off):
        t = self.model.entries[key][1] + off
        if t >= self.now:              # monotónní hodiny
            self.now = t

    @rule(key=st.sampled_from(KEYS + ["zz"]))
    def check_get(self, key):
        assert observe(self.cache, key, self.now) is self.model.expected_get(key, self.now)

    @invariant()
    def matches_model(self):
        for k in KEYS + ["zz"]:
            got, exp = observe(self.cache, k, self.now), self.model.expected_get(k, self.now)
            assert got is exp, f"{k=} now={self.now} got={got} expected={exp}"

    @invariant()
    def get_is_pure(self):
        n = len(self.cache.values)
        for k in KEYS:
            assert observe(self.cache, k, self.now) is observe(self.cache, k, self.now)
        assert len(self.cache.values) == n

TTLCacheMachine.TestCase.settings = settings(
    max_examples=300, stateful_step_count=60, deadline=None)
test_ttl_cache = TTLCacheMachine.TestCase
```

> Poznámka: `Token` dědí `is`-porovnání; `KeyError` je sentinel (třída), proto
> `is` funguje i pro chybějící klíč.

## 5. Pořadí operací: cílené (metamorfní) vlastnosti

Stavový automat pokrývá libovolné prokládání. Tyto bezstavové vlastnosti z něj dělají
čitelné, samostatně selhávající záruky:

1. **Last-writer-wins:** `set(k,v1,t1,ttl1); set(k,v2,t2,ttl2)` s `t1 <= t2` ⇒ výsledek
   závisí jen na `(v2, t2+ttl2)`. Platí i pro `ttl2 < ttl1` (zkrácení) a pro `v1`
   expirované v `t2` (oživení).
2. **Nezávislost klíčů:** pro `a != b` dávají permutace `set(a)` a `set(b)` ve stejném
   `now` stejná pozorování v libovolném pozdějším čase.
3. **Neutralita čtení:** vložení libovolného počtu `get` kamkoli do sekvence nezmění
   žádné jiné pozorování (porovnají se stopy s `get` a bez nich).
4. **Posun v čase:** posunutí všech `now` o konstantu `c` nezmění výsledky
   (`get` závisí jen na rozdílech časů).
5. **Hranice:** pro `ttl > 0`: `get(k, t+ttl-1) is v`, `get(k, t+ttl) is None`.
   Pro `ttl <= 0`: `get(k, t) is None`.

## 6. Doplňkové, oddělené testy

- **Float čas:** `st.floats(0, 1e9, allow_nan=False)`, `ttl` jako float. Ověřit jen
  *nerovnost* `now < now+ttl` při `ttl > 0`, kde `now+ttl` je reprezentovatelné odlišně.
  U velkých `now` a malých `ttl` platí `now + ttl == now` ⇒ položka „okamžitě expiruje“.
  To je skutečný nález, který stojí za zdokumentování, ne flaky test.
- **Čas jde zpět (nemonotónní hodiny):** samostatný automat bez preconditionu
  monotónnosti. Dnes se po návratu v čase expirovaná položka „oživí“. Test buď
  dokumentuje toto chování, nebo (po rozhodnutí specifikace) vyžaduje opak.
- **Neplatné vstupy:** `ttl` `NaN`, `None`, záporné. Očekávání (výjimka vs. okamžitá
  expirace) až po rozhodnutí specifikace, do té doby `xfail(strict=True)`.

## 7. Ověření síly testů (ruční mutanti)

Sada musí zabít každého z těchto mutantů. Aplikují se ručně v kopii `cache.py`,
bez instalace mutmutu:

| Mutant | Kterým pravidlem/invariantem padá |
| --- | --- |
| `now < expires` → `now <= expires` | `jump_to_boundary(off=0)` + `matches_model` |
| `now + ttl` → `ttl` | `matches_model` po `tick` |
| přepis jen když klíč neexistuje (`setdefault`) | `overwrite` + `matches_model` (Token přes `is`) |
| přepis změní hodnotu, ale ponechá starou expiraci | `overwrite` s kratším/delším TTL + boundary |
| `get` maže expirované a pak vyhodí `KeyError` | `matches_model` (expirovaný ≠ chybějící) |
| `get` vrací `None` místo `KeyError` | `check_missing` / klíč `"zz"` |

Pokud některý mutant přežije, posílit generátor (např. vyšší váha `jump_to_boundary`),
ne oslabovat model.

## 8. Fallback bez Hypothesis (jen stdlib)

Pokud Hypothesis v prostředí není a instalace je zakázaná:
`random.Random(seed)` vygeneruje N sekvencí po ~60 operacích ze stejné sady pravidel
(stejné váhy, stejný pool klíčů, `off ∈ {-1,0,1}`). Po každé operaci se kontrolují
invarianty §4. Při selhání se vypíše `seed` a sekvence se zminimalizuje jednoduchým
delta-debuggingem: opakovaně odebírat kroky a ponechat jen ty, bez kterých chyba zmizí.
Seedy, které selhaly, se uloží jako pevné regresní testy.

## 9. Reprodukovatelnost a CI

- Lokálně: výchozí Hypothesis databáze (`.hypothesis/`) pro opakování nalezených pádů.
- CI: `settings(derandomize=True, print_blob=True)` profil. Nalezené minimální
  protipříklady převést na explicitní `@example`/regresní test.
- Žádný test nesmí číst systémový čas ani síť.

## 10. Nálezy z revize `cache.py` (k rozhodnutí před psaním testů)

1. `get` neznámého klíče vyhodí `KeyError`, expirovaného klíče vrátí `None`. Rozhraní
   tak rozlišuje dva stavy „nic tam není“, ale nerozliší uloženou hodnotu `None` od expirace.
2. Expirované položky se nikdy neodstraňují (neomezený růst paměti).
3. `ttl <= 0` a nemonotónní čas nemají definované chování.
4. U float času s velkým `now` může `now + ttl == now`.
