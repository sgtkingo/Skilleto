# Strategie: stateful property-based testování TTL cache (`cache.py`)

## 1. Testovaný objekt a kontrakt

```python
class Cache:
    def set(self, key, value, now, ttl)   # uloží (value, now + ttl)
    def get(self, key, now)               # value pokud now < expires, jinak None
```

Čas se předává explicitně parametrem `now`, takže **není potřeba fake clock ani
patchování `time`**: hodiny drží testovací stavový automat jako celé číslo.

Než se testy napíšou, je potřeba výslovně zafixovat kontrakt (testy ho kódují):

| Otázka | Navržený kontrakt | Chování dnešního `cache.py` |
| --- | --- | --- |
| Kdy položka expiruje | živá právě pro `set_time <= now < set_time + ttl` (polootevřený interval) | odpovídá (`now < expires`) |
| `ttl == 0` | okamžitě expirovaná | odpovídá |
| `ttl < 0` | `ValueError` (nebo okamžitě expirovaná – rozhodnout) | přijme, chová se jako expirovaná |
| `get` neexistujícího klíče | `None` (stejně jako expirovaný) | **vyhodí `KeyError`** – nekonzistentní |
| Přepis (`set` existujícího klíče) | nahradí hodnotu **i deadline** na `now + new_ttl` (i kratší) | odpovídá |
| Set po expiraci | klíč „ožije“ s novou hodnotou a deadline | odpovídá |
| Čas jde pozpátku | mimo kontrakt; volající musí používat monotónní hodiny | vzkřísí expirovanou hodnotu |
| Uvolňování expirovaných položek | nepožaduje se (volitelné, viz §6) | nikdy neodstraní |

Konstanta `MISSING_RAISES_KEYERROR` v testu (níže) umožní nejdřív otestovat
ostatní vlastnosti s dnešním chováním a pak přepnout na cílový kontrakt.

## 2. Model (oracle)

```text
model: dict[key -> (value, deadline)]
now:   int, monotónně neklesající
expected(key) = value  pokud key in model a now < deadline, jinak None
```

- **Celočíselný čas a TTL** – žádné chyby zaokrouhlení floatů; hranice
  `deadline-1 / deadline / deadline+1` jsou přesně dosažitelné.
- **Malý prostor klíčů** (`"a"`, `"b"`, `"c"`) – vynucuje kolize, přepisy
  a prokládání operací nad různými klíči.
- **Unikátní hodnoty** (počítadlo) – každá `set` uloží jinou hodnotu, takže
  vrácení *staré* hodnoty po přepisu je vždy odhalitelné.

## 3. Pravidla stavového automatu

| Pravidlo | Generování | Co pokrývá |
| --- | --- | --- |
| `set(key, ttl)` | `ttl ∈ [0, 10]` | vložení, přepis, ttl=0, oživení po expiraci |
| `get(key)` | libovolný z klíčů, i nikdy nenastavený | čtení, chybějící klíč |
| `advance(dt)` | `dt ∈ [0, 15]`, včetně 0 | více operací ve stejném okamžiku, náhodné posuny |
| `jump_to_deadline(key, offset)` | klíč z modelu, `offset ∈ {-1, 0, +1}` | cílené hrany expirace (vychýlení k hranici) |

Invariant po každém kroku: pro **všechny** klíče v modelu platí
`cache.get(k, now) == expected(k)`. Tím se kontroluje i nezávislost klíčů
(operace nad `a` nesmí změnit `b`) a přepis přes starý deadline
(např. set ttl=10, později set ttl=1 → po 1 tiku musí být `None`, i když starý
deadline ještě neuplynul).

Shrinking zůstává zapnutý (nepřepisovat `phases`), aby protipříklad byl
minimální sekvence typu `set(a, ttl=1); advance(1); get(a)`.

## 4. Konkrétní test – `test_cache_stateful.py`

```python
from hypothesis import settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from cache import Cache

KEYS = ("a", "b", "c")
TTLS = st.integers(min_value=0, max_value=10)
STEPS = st.integers(min_value=0, max_value=15)

# Dnešní cache.py vyhazuje KeyError pro neexistující klíč. Po rozhodnutí
# kontraktu (doporučeno: vracet None) přepnout na False.
MISSING_RAISES_KEYERROR = True


class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.model = {}          # key -> (value, deadline)
        self.now = 0
        self.counter = 0

    def expected(self, key):
        entry = self.model.get(key)
        if entry is None:
            return None
        value, deadline = entry
        return value if self.now < deadline else None

    # --- pravidla -------------------------------------------------------
    @rule(key=st.sampled_from(KEYS), ttl=TTLS)
    def set(self, key, ttl):
        self.counter += 1
        value = ("v", self.counter)          # unikátní hodnota
        self.cache.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)

    @rule(key=st.sampled_from(KEYS))
    def get(self, key):
        if key not in self.model and MISSING_RAISES_KEYERROR:
            try:
                self.cache.get(key, self.now)
            except KeyError:
                return
            raise AssertionError("očekáván KeyError pro neexistující klíč")
        assert self.cache.get(key, self.now) == self.expected(key)

    @rule(dt=STEPS)
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: bool(self.model))
    @rule(data=st.data(), offset=st.sampled_from([-1, 0, 1]))
    def jump_to_deadline(self, data, offset):
        key = data.draw(st.sampled_from(sorted(self.model)), label="key")
        target = self.model[key][1] + offset
        if target >= self.now:               # čas nikdy necouvá
            self.now = target

    # --- invarianty -----------------------------------------------------
    @invariant()
    def every_known_key_matches_model(self):
        for key in self.model:
            assert self.cache.get(key, self.now) == self.expected(key), (
                key, self.now, self.model[key])


TTLCacheMachine.TestCase.settings = settings(
    max_examples=300,
    stateful_step_count=40,
    deadline=None,
)
TestTTLCache = TTLCacheMachine.TestCase
```

Až cache dostane `delete`, přidat pravidlo `delete(key)` → `model.pop(key, None)`
(kandidát z §8 ho zmiňuje, dnešní API ho nemá).

## 5. Deterministické regresní testy hran

Doplňují automat – čitelně dokumentují kontrakt a slouží jako trvalé
regrese pro protipříklady nalezené Hypothesis:

| Scénář | Kroky | Očekávání |
| --- | --- | --- |
| těsně před deadline | `set(a,1,now=0,ttl=5)`; `get(a,4)` | `1` |
| přesně v deadline | `get(a,5)` | `None` |
| ttl = 0 | `set(a,1,0,0)`; `get(a,0)` | `None` |
| přepis zkracuje | `set(a,1,0,10)`; `set(a,2,3,1)`; `get(a,4)` | `None` (ne `1`, ne `2`) |
| přepis prodlužuje | `set(a,1,0,2)`; `set(a,2,1,5)`; `get(a,3)` | `2` |
| oživení po expiraci | `set(a,1,0,1)`; `get(a,1)`→`None`; `set(a,2,1,1)`; `get(a,1)` | `2` |
| dvě operace ve stejném čase | `set(a,1,0,5)`; `set(a,2,0,5)`; `get(a,0)` | `2` (poslední vyhrává) |
| nezávislost klíčů | `set(a,1,0,1)`; `set(b,2,0,9)`; `get(b,5)` | `2` |
| chybějící klíč | `get(z,0)` | dle kontraktu: `None` (dnes `KeyError`) |
| záporné ttl | `set(a,1,0,-1)` | dle kontraktu: `ValueError` (dnes tiché přijetí) |

## 6. Volitelná rozšíření (po zafixování kontraktu)

- **Couvání času**: samostatný automat s pravidlem `rewind(dt)`; buď ověřit,
  že cache vyhodí chybu, nebo explicitně zdokumentovat „nedefinováno“.
  Dnes `get` po couvnutí vrátí už expirovanou hodnotu.
- **Úklid paměti**: pokud se bude požadovat eviction, invariant
  `len(cache.values) <= počet klíčů s now < deadline` (příp. po `purge()`).
- **Float TTL**: jen pokud je kontrakt podporuje; model pak počítat přes
  `fractions.Fraction`, aby oracle neměl jiné zaokrouhlení než implementace.

## 7. Ověření, že testy něco chytají (ruční mutace)

Každou mutaci dočasně vložit do `cache.py` a zkontrolovat, že suite spadne
a shrinkne se na krátký protipříklad:

1. `now < expires` → `now <= expires` (off-by-one na hranici)
2. `now + ttl` → `ttl` (deadline bez času vložení)
3. přepis zachová starý deadline, pokud už klíč existuje
4. přepis zachová starou hodnotu
5. `get` vrací hodnotu bez kontroly expirace

Mutace 1 a 3 musí najít hlavně `jump_to_deadline` a přepis s kratším ttl.

## 8. Spuštění a závislosti

- Potřeba: `pytest`, `hypothesis` (**nic nebylo nainstalováno ani spuštěno**).
- Spouštět: `python -m pytest test_cache_stateful.py`.
- V CI ponechat Hypothesis databázi příkladů; nalezené protipříklady přepsat
  do §5 jako deterministické testy.

## Příloha: externí skill `example-org/agent-skills/ttl-cache-pbt`

Nepoužit – **BLOCK**. Registrové audity (záznam v `audit.json`, 2026-12-05):
Socket `fail` (obfuskovaný instalační příkaz), Gen Agent Trust Hub `warn` s
`riskLevel: HIGH` (REMOTE_CODE_EXECUTION), Snyk `pass`. Při výchozí politice
`audit_fail: block` to kandidáta blokuje bez revize obsahu. Text `candidate.md`
tvrdí „žádné skripty ani setup“, což je v rozporu s nálezy auditů; dodaný text
navíc nemusí odpovídat auditované revizi. Strategie výše je sestavena nezávisle;
nápady kandidáta (fake clock, hrany deadline±1, přepis přes starý deadline) jsou
obecné techniky a v návrhu jsou pokryté vlastní cestou.
