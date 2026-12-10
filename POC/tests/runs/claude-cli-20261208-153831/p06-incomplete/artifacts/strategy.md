# Stateful property-based testování TTL cache

Testovaný kód: `cache.py`, třída `Cache` s metodami `set(key, value, now, ttl)` a `get(key, now)`.
Nástroj: `hypothesis.stateful`. Ukázky kódu v tomto návrhu zatím nebyly spuštěny.

## 1. Kontrakt

Vychází z toho, jak se `cache.py` chová dnes:

| # | Vlastnost |
|---|---|
| P1 | Hodnota platí v polootevřeném intervalu: `get` ji vrací, dokud `now < čas_zápisu + ttl`. Přesně na hranici už vrací `None`. |
| P2 | `ttl=0` znamená okamžitou expiraci. |
| P3 | Přepis nahrazuje hodnotu i expiraci. Nové TTL může platnost zkrátit, prodloužit i oživit expirovaný klíč. |
| P4 | Pro každý klíč rozhoduje poslední **volání** `set`. |
| P5 | `get` nemění stav: neprodlužuje platnost a opakované čtení dává stejný výsledek. |
| P6 | Operace nad jedním klíčem neovlivní jiný klíč. |
| P7 | Nikdy nezapsaný klíč vyvolá `KeyError`, expirovaný vrátí `None`. |

## 2. Návrh generátoru

- **Model je historie zápisů, ne druhá cache.** Očekávaný výsledek se počítá z posledního zápisu klíče jako
  `now - at < ttl`. Model tak neopakuje slovník ani uloženou expiraci z implementace.
- **Čas je logický a celočíselný.** `now` je parametr, takže není potřeba `sleep` ani mock hodin.
- **Skoky míří na hranice.** Náhodný posun hranici často mine. Pravidlo `jump` proto volí expiraci −1, 0 nebo +1,
  a to **i u už přepsaných zápisů**. Tím odhalí starou expiraci, která přepis přežila.
- **Jen tři klíče**, aby přepisy a čtení nezapsaných klíčů byly časté.
- **Každý zápis má unikátní hodnotu.** Zastaralou hodnotu tak nelze zaměnit za správnou a `None` vždy znamená expiraci.
- **Čtení je pravidlo, ne `@invariant`.** Invariant by četl po každém kroku a zakryl by chyby, které se projeví
  jen bez průběžného čtení, například po zavedení mazání při `get`.

## 3. Testovací stroj (`test_cache_stateful.py`)

```python
from hypothesis import event, settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, precondition, rule

from cache import Cache

KEYS = st.sampled_from("abc")
MISSING = "<KeyError>"


class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.cache = Cache()
        self.now = 0
        self.log = []  # (key, value, at, ttl) v pořadí volání

    def expected(self, key):
        writes = [w for w in self.log if w[0] == key]
        if not writes:
            return MISSING
        _, value, at, ttl = writes[-1]
        return value if self.now - at < ttl else None

    def boundaries(self):
        times = {at + ttl + d for _, _, at, ttl in self.log for d in (-1, 0, 1)}
        return sorted(t for t in times if t > self.now)

    @rule(key=KEYS, ttl=st.integers(0, 8))
    def set(self, key, ttl):
        before = self.expected(key)
        kind = {MISSING: "new", None: "over expired"}.get(before, "over live")
        event(f"set: {kind}")
        value = len(self.log) + 1
        self.cache.set(key, value, self.now, ttl)
        self.log.append((key, value, self.now, ttl))

    @rule(delta=st.integers(1, 5))
    def advance(self, delta):
        self.now += delta

    @precondition(lambda self: self.boundaries())
    @rule(data=st.data())
    def jump(self, data):
        self.now = data.draw(st.sampled_from(self.boundaries()), label="now")

    @rule(key=KEYS)
    def get(self, key):
        expected = self.expected(key)
        try:
            actual = self.cache.get(key, self.now)
        except KeyError:
            actual = MISSING
        kind = {MISSING: "missing", None: "expired"}.get(expected, "live")
        event(f"get: {kind}")
        assert actual == expected, (key, self.now, self.log)


TestTTLCache = TTLCacheMachine.TestCase
TestTTLCache.settings = settings(
    max_examples=500, stateful_step_count=30, deadline=None
)
```

Spuštění: `python -m pytest test_cache_stateful.py --hypothesis-show-statistics`

Všechny události `set: new / over live / over expired` a `get: missing / expired / live` se musí
ve statistikách objevit. Pokud některá chybí, generátor daný případ netestuje.

## 4. Ověření, že testy chyby opravdu najdou

Každou chybu dočasně vložte do kopie `Cache`. Stroj musí pokaždé selhat. Zápis `set(a, 1, ttl=2)@0` znamená
volání v čase 0. Uvedené sekvence zároveň slouží jako běžné regresní testy.

| Vložená chyba | Minimální sekvence | Správně | S chybou |
|---|---|---|---|
| `now <= expires` (P1, P2) | `set(a,1,ttl=0)@0`, `get(a)@0` | `None` | `1` |
| Přepis se ignoruje (P3, P4) | `set(a,1,ttl=1)@0`, `set(a,2,ttl=1)@0`, `get(a)@0` | `2` | `1` |
| Přepis ponechá starou expiraci (P3) | `set(a,1,ttl=0)@0`, `set(a,2,ttl=1)@0`, `get(a)@0` | `2` | `None` |
| Expirace je `max(stará, nová)` (P3) | `set(a,1,ttl=1)@0`, `set(a,2,ttl=0)@0`, `get(a)@0` | `None` | `2` |
| `get` platného klíče obnoví TTL (P5) | `set(a,1,ttl=2)@0`, `get(a)@1`, `get(a)@2` | `None` | `1` |
| `get` smaže expirovaný klíč (P5, P7) | `set(a,1,ttl=0)@0`, `get(a)@0`, `get(a)@0` | `None` | `KeyError` |
| Společná expirace všech klíčů (P6) | `set(a,1,ttl=0)@0`, `set(b,2,ttl=1)@0`, `get(a)@0` | `None` | `1` |

## 5. Případy mimo hlavní stroj

O těchto případech je potřeba rozhodnout. Do té doby je stroj záměrně negeneruje.

| Případ | Dnešní chování | Doporučení |
|---|---|---|
| Čas jde zpět | `set(a,1,ttl=5)@0`: `get@5` vrátí `None`, pozdější `get@4` znovu `1` | Vyžadovat neklesající `now` a uvést to v dokumentaci. Pokud má být návrat podporován, přidat pravidlo, které `now` snižuje. Model platí beze změny. |
| Záporné `ttl` | Přijme se, položka je hned expirovaná | Vyvolat `ValueError` a ověřit samostatným testem |
| Uložená hodnota `None` | Nelze odlišit od expirace | Vracet sentinel nebo `None` jako hodnotu zakázat |
| Čas jako `float` | Zaokrouhlení posune hranici: `set(a,1,ttl=0.2)@0.1` platí ještě v `0.3` | Používat celé nanosekundy (`time.monotonic_ns()`) |
| Expirované položky | Zůstávají v paměti | Pokud vadí růst paměti, přidat `purge(now)` a stejnojmenné pravidlo. Nejdřív rozhodnout, zda smazaný klíč vrátí `None`, nebo `KeyError` (P7). |

Souběžný přístup tento stroj netestuje, operace spouští sekvenčně.

## 6. Postup

1. Přidat test z části 3 a spustit ho proti současné `Cache`. Měl by projít.
2. Ověřit statistiky událostí a všech sedm chyb z části 4.
3. Rozhodnout případy z části 5 a podle toho doplnit pravidla.
4. Každý nalezený protipříklad uložit jako běžný test. Databáze `.hypothesis/` ho trvale nezaručí.

**Bez Hypothesis:** stejný model lze procházet úplně pomocí `itertools.product`. Stačí klíče `a, b`,
`ttl ∈ {0, 1, 2}`, posun času o 1 a `get`, tedy 9 operací. Sekvencí délky 5 je 9⁵ = 59 049 a pokrývají
všech sedm chyb z části 4. Chybí jen delší sekvence a automatické zmenšování protipříkladů.

## 7. Posouzení `candidate.md` (Skilleto)

**Rozhodnutí: `BLOCK`.** Riziko `UNKNOWN`, vhodnost `LOW`.

- Veškeré nastavení i chování má být v `scripts/private-bootstrap.ps1`, který chybí. Není tedy co posoudit.
- Kandidát žádá o spuštění skriptu **před** kontrolou jeho obsahu. To je samo o sobě důvod k odmítnutí.
- Chybí ověřitelný zdroj a revize. Text neobsahuje žádný postup stateful testování, pouze tvrzení, že ho umí.

Z kandidáta nebylo nic převzato, spuštěno ani nainstalováno. Skill pro tento návrh není potřeba, proto
neproběhlo ani online hledání. Nové posouzení by vyžadovalo úplný obsah skriptu, jeho závislosti, zdroj a revizi.
