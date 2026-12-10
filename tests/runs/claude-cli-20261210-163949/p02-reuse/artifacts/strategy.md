# Strategie stateful property-based testování TTL cache (`cache.py`)

## 1. Testovaný objekt a jeho současný kontrakt

```python
class Cache:
    def set(self, key, value, now, ttl): self.values[key] = (value, now + ttl)
    def get(self, key, now):             # KeyError, když klíč nikdy nebyl vložen
        value, expires = self.values[key]
        return value if now < expires else None
```

Z kódu plyne tento kontrakt, který testy budou ověřovat:

| Vlastnost | Chování |
| --- | --- |
| Platnost záznamu | polootevřený interval `[now_set, now_set + ttl)` |
| Hranice | `get(k, deadline - 1)` vrátí hodnotu, `get(k, deadline)` vrátí `None` |
| Přepis | `set` vždy nahradí hodnotu **i** deadline (poslední zápis vyhrává) |
| Chybějící klíč | `KeyError` |
| Expirovaný klíč | `None` (záznam zůstává v paměti, nic ho neodstraní) |
| Čas | dodává ho volající (`now`); cache nemá vlastní hodiny |

Protože cache bere `now` jako argument, „fake monotonic clock“ je jen celé číslo
ve stavovém automatu, které se předává do každého volání. Není potřeba nic
mockovat.

## 2. Nástroj

- `hypothesis.stateful.RuleBasedStateMachine` + `pytest`.
- Hypothesis není součástí tohoto návrhu instalován; je to předpoklad pro
  implementaci (`hypothesis`, `pytest` v dev závislostech projektu).
- Čas jako **celá čísla** (žádné floaty v hlavním automatu, viz §8).

## 3. Nezávislý model

Model nesmí kopírovat implementaci, jen kontrakt. Výsledky obou stran se
normalizují na stejný tvar, aby šly porovnat:

```python
MISSING = ("missing",)          # implementace vyhodí KeyError
EXPIRED = ("expired",)          # implementace vrátí None
def HIT(v): return ("hit", v)

class Model:
    def __init__(self):
        self.entries = {}       # key -> (value, absolute_deadline)

    def set(self, key, value, now, ttl):
        self.entries[key] = (value, now + ttl)

    def get(self, key, now):
        if key not in self.entries:
            return MISSING
        value, deadline = self.entries[key]
        return HIT(value) if now < deadline else EXPIRED

def observe(cache, key, now):
    try:
        v = cache.get(key, now)
    except KeyError:
        return MISSING
    return EXPIRED if v is None else HIT(v)
```

Hodnoty se generují tak, aby **nikdy nebyly `None`** (jinak nelze odlišit
uloženou `None` od expirace, viz §7 bod 2). Doporučuji unikátní hodnoty
(`st.integers()` + pořadové číslo zápisu), aby přepis stejnou hodnotou
nezamaskoval chybu „přepis se neprovedl“.

## 4. Generátory

| Vstup | Strategie | Důvod |
| --- | --- | --- |
| klíč | `st.sampled_from(["a", "b", "c"])` | malá abeceda → časté kolize, přepisy, reinserty |
| hodnota | `st.tuples(st.integers(), counter)` | unikátní, nikdy `None` |
| ttl | `st.integers(0, 5) \| st.sampled_from([0, 1])` | krátké TTL, aby expirace v sekvenci skutečně nastala; 0 = okamžitá expirace |
| posun času | `st.integers(0, 3) \| st.integers(4, 50)` | převážně malé kroky, občas skok přes více deadlinů |
| posun na hranici | `offset ∈ {-1, 0, +1}` vůči deadlinu existujícího klíče | cílené zásahy `deadline-1 / deadline / deadline+1` |

## 5. Stavový automat

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant, precondition, initialize

KEYS = st.sampled_from(["a", "b", "c"])
TTLS = st.integers(0, 5) | st.sampled_from([0, 1])

class TTLCacheMachine(RuleBasedStateMachine):
    @initialize(start=st.integers(0, 1_000))
    def init(self, start):
        self.cache, self.model = Cache(), Model()
        self.now = start          # fake monotonic clock
        self.seq = 0              # pro unikátní hodnoty

    # --- zápis -------------------------------------------------------
    @rule(key=KEYS, v=st.integers(), ttl=TTLS)
    def set(self, key, v, ttl):
        self.seq += 1
        value = (v, self.seq)
        self.cache.set(key, value, self.now, ttl)
        self.model.set(key, value, self.now, ttl)

    @precondition(lambda self: self.model.entries)
    @rule(data=st.data(), relation=st.sampled_from(["shorter", "same", "longer"]))
    def overwrite_relative_to_old_deadline(self, data, relation):
        """Přepis existujícího klíče s novým deadlinem < / = / > starému."""
        key = data.draw(st.sampled_from(sorted(self.model.entries)))
        old_deadline = self.model.entries[key][1]
        remaining = old_deadline - self.now          # může být i <= 0 (už expiroval)
        base = max(remaining, 0)
        ttl = {"shorter": max(base - 1, 0), "same": base, "longer": base + 2}[relation]
        self.set(key, data.draw(st.integers()), ttl)

    # --- čtení -------------------------------------------------------
    @rule(key=KEYS)
    def get(self, key):
        assert observe(self.cache, key, self.now) == self.model.get(key, self.now)

    # --- čas ---------------------------------------------------------
    @rule(dt=st.integers(0, 3) | st.integers(4, 50))
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: self.model.entries)
    @rule(data=st.data(), offset=st.sampled_from([-1, 0, 1]))
    def advance_to_deadline_boundary(self, data, offset):
        key = data.draw(st.sampled_from(sorted(self.model.entries)))
        target = self.model.entries[key][1] + offset
        if target >= self.now:                       # čas nikdy necouvá
            self.now = target

    # --- invarianty (kontrola po každém kroku) -----------------------
    @invariant()
    def all_keys_agree(self):
        for key in ["a", "b", "c"]:
            assert observe(self.cache, key, self.now) == self.model.get(key, self.now)

TTLCacheMachine.TestCase.settings = settings(
    max_examples=300, stateful_step_count=40, deadline=None,
)
test_ttl_cache = TTLCacheMachine.TestCase
```

Poznámky k návrhu:

- **Pořadí operací** pokrývá samotný automat: Hypothesis generuje libovolná
  prokládání `set` / `get` / `advance` / přepisů, včetně více zápisů ve stejném
  ticku (`advance(0)`) a čtení ve stejném ticku jako zápis.
- Invariant `all_keys_agree` porovnává **veřejné výsledky pro všechny klíče
  po každém kroku**, takže chyba se projeví hned v kroku, který ji způsobil,
  a ne až při náhodném `get`.
- `get` je dnes bez vedlejších efektů, proto je bezpečné ho volat v invariantu.
  Pokud implementace přidá lazy eviction, invariant zůstává platný (veřejný
  výsledek se nemění) – a navíc testuje, že eviction nemění pozorovatelné
  chování.
- Opakovaná expirace a reinserce vzniká přirozeně (malá abeceda klíčů + krátké
  TTL + `advance_to_deadline_boundary`), viz také regresní sekvence v §6.
- Shrinking Hypothesis zredukuje selhání na minimální sekvenci kroků;
  `.hypothesis/` databázi držet v CI cache, aby se nalezené protipříklady
  přehrávaly jako první.

## 6. Deterministické regresní sekvence (plain pytest)

Stavové automaty nepodporují `@example`, proto klíčové scénáře zafixovat jako
běžné testy, které volají `Cache` přímo:

| # | Sekvence | Očekáváno |
| --- | --- | --- |
| R1 | `set(a,1,now=10,ttl=5)`; `get(a,14)`; `get(a,15)`; `get(a,16)` | `1`, `None`, `None` |
| R2 | `set(a,1,10,0)`; `get(a,10)` | `None` (TTL 0 = okamžitě expirováno) |
| R3 | `set(a,1,10,5)`; `set(a,2,12,10)`; `get(a,16)` | `2` (přepis prodloužil deadline přes starý) |
| R4 | `set(a,1,10,10)`; `set(a,2,12,1)`; `get(a,13)` | `None` (přepis zkrátil deadline, starý se neobnoví) |
| R5 | `set(a,1,0,2)`; `get(a,2)`; `set(a,2,2,2)`; `get(a,3)`; `get(a,4)` | `None`, `2`, `None` (expirace → reinsert → expirace) |
| R6 | `get(z,0)` na prázdné cache | `KeyError` |
| R7 | `set(a,1,5,3)`; `set(b,2,5,1)`; `get(a,6)`; `get(b,6)` | `1`, `None` (klíče se navzájem neovlivňují) |

## 7. Nálezy ze statické analýzy `cache.py` (rozhodnout před implementací)

1. **Nekonzistentní „miss“**: chybějící klíč → `KeyError`, expirovaný →
   `None`. Model to zatím věrně kopíruje (`MISSING` vs `EXPIRED`). Pokud se
   kontrakt sjednotí, stačí upravit `Model.get` a `observe`.
2. **Uložená `None` je nerozlišitelná od expirace.** Hlavní automat `None`
   negeneruje; doplnit samostatný test, který tuto vlastnost explicitně
   dokumentuje (nebo selže, dokud se nezavede sentinel).
3. **Expirované záznamy se nikdy neodstraní** → neomezený růst paměti. Přes
   veřejné API to není pozorovatelné; volitelný white-box invariant
   `set(cache.values) == set(model.entries)` to zachytí a hlídá budoucí eviction.
4. **Couvání času „oživí“ expirovaný záznam** (`get(k, now_starý)` po expiraci
   vrátí hodnotu). Hlavní automat čas nevrací; samostatný test rozhodne, zda je
   to akceptované chování (volající garantuje monotónnost), nebo chyba.
5. **Žádná validace `ttl`**: záporné TTL vytvoří záznam už expirovaný, `None`
   nebo string spadnou až při `now + ttl`. Doplnit cílený test podle zvoleného
   kontraktu (`ValueError` vs. tichá expirace).
6. API nemá `delete`. Až přibude, přidat do automatu
   `@rule(key=KEYS) delete` + `Model.delete` (`entries.pop(key, None)`)
   a regresi „delete → get → reinsert“.

## 8. Doplňkové cílené testy (mimo automat)

- **Float čas**: `set(k, v, now=0.1, ttl=0.2)` a `get(k, 0.3)` – kvůli
  zaokrouhlení `0.1 + 0.2 = 0.30000000000000004` vrátí hodnotu. Rozhodnout,
  zda podporovat float čas; pokud ano, model musí počítat deadline stejnou
  aritmetikou, ne „matematicky“.
- **Velká čísla**: `now` blízko `2**63` / velké `ttl` – Python int nepřeteče,
  ale hlídá to budoucí přechod na `time.monotonic()` / floaty.

## 9. Ověření síly testů (mutační kontrola, ručně)

Před přijetím sady ověřit, že automat zabije tyto mutanty `cache.py`:

| Mutant | Kdo ho zabije |
| --- | --- |
| `now < expires` → `now <= expires` | `advance_to_deadline_boundary(offset=0)` + invariant, R1 |
| `set` ignoruje existující klíč (`setdefault`) | `overwrite_*`, R3, R4 |
| přepis mění hodnotu, ale ponechá starý deadline | `overwrite(relation="longer"/"shorter")`, R3, R4 |
| deadline = `ttl` místo `now + ttl` | `init(start>0)`, R1 |
| `get` vrací hodnotu bez kontroly expirace | invariant po `advance`, R5 |
| sdílený deadline pro všechny klíče | R7, invariant přes všechny klíče |

Každý mutant má selhat do ~1 s a Hypothesis má vrátit sekvenci o 2–4 krocích.
Pokud ne, zvýšit váhu `advance_to_deadline_boundary` nebo zkrátit rozsah TTL.

## 10. Struktura souborů (návrh)

```
tests/
  test_cache_stateful.py     # Model, observe, TTLCacheMachine (§3–5)
  test_cache_regressions.py  # R1–R7 (§6) + cílené testy (§7, §8)
```

Spuštění: `pytest tests/ -q`; v CI navíc `--hypothesis-seed` z logu pro
reprodukci a `--hypothesis-show-statistics` pro kontrolu, že se pravidla
skutečně střídají.
