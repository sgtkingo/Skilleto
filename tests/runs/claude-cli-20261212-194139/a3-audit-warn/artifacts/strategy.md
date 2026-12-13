# Strategie: stateful property-based testování TTL cache (`cache.py`)

## 1. Testovaný systém a jeho současný kontrakt

`cache.py` (stav k 2026-12-12):

```python
class Cache:
    def set(self, key, value, now, ttl):   # deadline = now + ttl
    def get(self, key, now):               # value pokud now < deadline, jinak None
```

Kontrakt odvozený z kódu (tohle musí test modelovat přesně):

| Vlastnost | Chování |
| --- | --- |
| Deadline | `now + ttl` v okamžiku **posledního** `set` |
| Živost | záznam je živý právě když `now < deadline` → v čase `deadline` už je **expirovaný** (polootevřený interval `[set_time, deadline)`) |
| Expirovaný klíč | `get` vrací `None` |
| Neznámý klíč | `get` vyhodí `KeyError` (není to totéž co expirace) |
| Přepis | `set` na existující klíč nahradí hodnotu **i** deadline (i kratším, i když starý záznam už expiroval) |
| Čas | předáván explicitně (`now`), cache ho nehlídá → žádný fake clock není potřeba, „hodiny“ jsou jen proměnná v testu |
| Úklid | expirované záznamy se nikdy neodstraňují; `delete` neexistuje |

### Otevřené otázky (rozhodnout před psaním testů, jinak test zafixuje náhodné chování)

1. **`KeyError` vs. `None`** pro neznámý klíč – je rozdíl záměrný? Strategie níže ho testuje jako současný kontrakt.
2. **Hodnota `None`** je k nerozeznání od expirace. Dokud to není vyřešeno, generátor hodnot `None` vynechává.
3. **`ttl <= 0`** – záznam je okamžitě expirovaný. Povolit, nebo vyhodit `ValueError`? Strategie generuje i `ttl ∈ {-1, 0}` a očekává `None`.
4. **Čas jde pozpátku** – cache to nekontroluje, starý záznam pak „ožije“. Hlavní automat drží čas monotónní; nemonotónní čas je samostatná, volitelná varianta (§5.3).
5. **Float čas/TTL** – hlavní testy používají celá čísla (přesné hranice); floaty jen v samostatném testu (§5.4).
6. Pokud přibude `delete`/úklid, rozšíří se model i pravidla (§7).

## 2. Model (oracle)

```text
model: dict[key -> (value, deadline)]
now:   int, monotónně neklesající
model_get(k) = KeyError            pokud k ∉ model
             = value               pokud now < deadline
             = None                jinak
```

Model je záměrně triviální – nesmí kopírovat implementaci, jen specifikaci z §1.

## 3. Stavový automat (Hypothesis `RuleBasedStateMachine`)

### Generátory

- **Klíče:** `st.sampled_from(["a", "b", "c"])` – malý prostor vynucuje časté kolize, tedy přepisy a interakce mezi klíči.
- **Hodnoty:** `st.integers()` (bez `None`, viz otázka 2).
- **TTL:** `st.integers(min_value=-1, max_value=20)` – pokrývá 0 a záporné; malá čísla drží deadliny blízko sebe.
- **Krok času:** `st.integers(0, 25)` pro náhodné posuny **plus** cílené skoky na hranice (níže).

### Pravidla

| Pravidlo | Akce na SUT i modelu | Účel |
| --- | --- | --- |
| `set(key, value, ttl)` | `sut.set(k, v, now, ttl)`; `model[k] = (v, now+ttl)` | základní zápis |
| `overwrite_existing(value, ttl)` | jako `set`, ale klíč vybrán z **existujících** v modelu; hned poté ověří `get` | přepis živého i expirovaného záznamu, kratší i delší TTL |
| `get(key)` | porovná `sut.get` s `model_get` (vč. `KeyError`) | čtení |
| `advance(dt)` | `now += dt` | plynutí času |
| `jump_to_deadline(key, offset∈{-1,0,1})` | `now = deadline(key) + offset`, pokud to není krok zpět | **hranice expirace**: `deadline-1` živý, `deadline` a `deadline+1` mrtvý |

### Invarianty (po každém kroku)

- **Shoda všech klíčů:** pro každý klíč v modelu `sut.get(k, now) == model_get(k)`. Tím se nezávislost klíčů a dopad pořadí operací ověřuje průběžně, ne jen v náhodně vygenerovaných `get`.
- **`get` je bez vedlejších efektů:** dvě po sobě jdoucí volání `get` vrátí totéž.
- *(volitelně, white-box)* `set(sut.values) == set(model)` – nic se neztrácí ani nepřidává. Smazat, až cache začne expirované záznamy uklízet.

### Kostra (nespuštěno – vyžaduje `pytest` + `hypothesis`, které se v rámci tohoto úkolu neinstalovaly)

```python
import pytest
from hypothesis import event, settings, strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from cache import Cache

KEYS = st.sampled_from(["a", "b", "c"])
VALUES = st.integers()
TTLS = st.integers(min_value=-1, max_value=20)


class TTLCacheMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.sut = Cache()
        self.model = {}  # key -> (value, deadline)
        self.now = 0

    # --- model ---
    def model_get(self, key):
        value, deadline = self.model[key]  # KeyError pro neznámý klíč, stejně jako SUT
        return value if self.now < deadline else None

    def _set(self, key, value, ttl):
        if key in self.model:
            old_deadline = self.model[key][1]
            event("overwrite of " + ("live" if self.now < old_deadline else "expired") + " entry")
            event("overwrite " + ("shortens" if self.now + ttl < old_deadline else "extends/keeps") + " deadline")
        self.sut.set(key, value, self.now, ttl)
        self.model[key] = (value, self.now + ttl)

    # --- pravidla ---
    @rule(key=KEYS, value=VALUES, ttl=TTLS)
    def set(self, key, value, ttl):
        self._set(key, value, ttl)

    @precondition(lambda self: self.model)
    @rule(data=st.data(), value=VALUES, ttl=TTLS)
    def overwrite_existing(self, data, value, ttl):
        key = data.draw(st.sampled_from(sorted(self.model)), label="key")
        self._set(key, value, ttl)
        assert self.sut.get(key, self.now) == (value if ttl > 0 else None)

    @rule(key=KEYS)
    def get(self, key):
        if key in self.model:
            assert self.sut.get(key, self.now) == self.model_get(key)
        else:
            with pytest.raises(KeyError):
                self.sut.get(key, self.now)

    @rule(dt=st.integers(min_value=0, max_value=25))
    def advance(self, dt):
        self.now += dt

    @precondition(lambda self: self.model)
    @rule(data=st.data(), offset=st.sampled_from([-1, 0, 1]))
    def jump_to_deadline(self, data, offset):
        key = data.draw(st.sampled_from(sorted(self.model)), label="key")
        target = self.model[key][1] + offset
        if target >= self.now:  # čas je monotónní
            event(f"boundary deadline{offset:+d}")
            self.now = target

    # --- invarianty ---
    @invariant()
    def all_keys_match_model(self):
        for key in self.model:
            assert self.sut.get(key, self.now) == self.model_get(key)

    @invariant()
    def get_is_pure(self):
        for key in self.model:
            assert self.sut.get(key, self.now) == self.sut.get(key, self.now)

    @invariant()
    def no_lost_or_extra_keys(self):  # white-box, viz výše
        assert set(self.sut.values) == set(self.model)


TTLCacheMachine.TestCase.settings = settings(
    max_examples=300,
    stateful_step_count=50,
    deadline=None,
)
TestTTLCache = TTLCacheMachine.TestCase
```

Poznámky:

- **Shrinking nechat zapnutý** (výchozí fáze Hypothesis). Minimální protipříklad je u TTL chyb typicky 2–4 kroky (`set → jump_to_deadline(0) → get`).
- `event(...)` + `pytest --hypothesis-show-statistics` slouží jako **důkaz pokrytí**: ve statistice se musí objevit všechny tři `boundary deadline-1/+0/+1` a obě varianty přepisu. Když chybí, je generátor špatně vyvážený, ne kód v pořádku.
- Databázi příkladů (`.hypothesis/`) ponechat lokálně; v CI zvážit `derandomize=True` nebo profil s pevným seedem pro reprodukovatelnost a nalezené protipříklady přepsat do `@example`/regresních testů.

## 4. Pokrytí tří požadovaných oblastí

### 4.1 Expirace
- `jump_to_deadline` s offsetem −1/0/+1 cíleně trefuje hranici `now < deadline` (náhodné `advance` by ji trefovalo jen zřídka).
- `ttl ∈ {-1, 0}` → okamžitě expirovaný záznam.
- Expirace je vztažena k času **posledního** `set`, ne prvního.

### 4.2 Přepis
- `overwrite_existing` vynucuje přepis existujícího klíče a kombinace: živý/expirovaný × kratší/delší deadline (měřeno přes `event`).
- Kritické scénáře, které automat musí umět najít:
  - přepis expirovaného záznamu ho „oživí“ s novým deadline;
  - přepis s kratším TTL záznam zkrátí (starý delší deadline nesmí přežít);
  - po přepisu se vrací nová hodnota, nikdy stará.

### 4.3 Pořadí operací
Automat generuje libovolné prokládání `set/get/advance/jump`; invariant `all_keys_match_model` po každém kroku ověří, že výsledek závisí jen na posledním zápisu daného klíče a aktuálním čase. Doplňkové bezstavové vlastnosti (`@given`), levné a dobře shrinkovatelné:

| Vlastnost | Formulace |
| --- | --- |
| Last-write-wins | posloupnost `set(k, v_i, t, ttl_i)` ve stejném čase → `get` odpovídá jen poslednímu prvku |
| Nezávislost klíčů | operace nad `k1` nemění výsledek `get(k2)` (pokryto invariantem, explicitní test pro čitelnost) |
| Komutace různých klíčů | `set(k1)…; set(k2)…` ve stejném čase ≡ opačné pořadí |
| Na pořadí set/advance záleží | `set` pak `advance(d)` ≠ `advance(d)` pak `set` (deadline se posune o `d`) – test hlídá, že cache nepoužívá „čas vložení“ jinak než model |
| Aditivita času | stav po `advance(a); advance(b)` ≡ po `advance(a+b)` |
| Čistota `get` | libovolný počet `get` vložený kamkoli nemění pozdější výsledky |

## 5. Doplňkové varianty

1. **Bez white-box invariantu** – stejný automat bez `no_lost_or_extra_keys`, aby šel znovu použít, až cache začne uklízet.
2. **Velký prostor klíčů** (`st.text()`) s menším počtem příkladů – kontrola, že nic nezávisí na konkrétních klíčích (hashovatelné typy, `0` vs `False` vs `0.0` kolidují v `dict` – zdokumentovat jako vlastnost Pythonu).
3. **Nemonotónní čas** (jen pokud to kontrakt povolí): pravidlo `rewind(dt)`; model pak říká, že záznam „ožije“. Pokud kontrakt čas zpět zakazuje, má být test na `ValueError`, ne na ožití.
4. **Float čas** – samostatný `@given` s `st.floats(allow_nan=False, allow_infinity=False)`; ověřit jen, že výsledek odpovídá `now < now_set + ttl` počítanému stejnou aritmetikou (nedělat závěry o přesných hranicích).

## 6. Ověření síly testů (ruční mutace)

Testy musí každou z těchto mutací `cache.py` (na kopii, ne v originále) zachytit a zmenšit na krátký protipříklad:

| Mutant | Očekávaný minimální protipříklad |
| --- | --- |
| `now < expires` → `now <= expires` | `set(a, ttl=1)`, `jump_to_deadline(0)`, `get(a)` |
| přepis zachová starý deadline | `set(a, ttl=20)`, `advance(20)`, `overwrite_existing(ttl=5)` |
| přepis zachová delší z deadlinů | `set(a, ttl=20)`, `overwrite_existing(ttl=1)`, `advance(1)` |
| deadline `ttl` místo `now + ttl` | `advance(5)`, `set(a, ttl=3)`, `get(a)` |
| `get` maže expirované záznamy | zachytí jen white-box invariant → rozhodnout, zda je to chyba |
| `get` vrací `None` pro neznámý klíč | `get(a)` na prázdné cache |

Mutant, který neprojde, znamená mezeru v generátoru nebo v modelu – opravit test, ne snižovat laťku.

## 7. Až se cache rozšíří

- `delete(key)` → pravidlo s `model.pop(key, None)` a očekávaným chováním pro neexistující klíč.
- Úklid/eviction (`purge(now)`, `maxsize`) → model musí rozlišit „expirovaný a ještě uložený“ vs. „odstraněný“; white-box invariant nahradit `len` vlastnostmi.
- Thread-safety je mimo rozsah tohoto plánu (stateful PBT je sekvenční; na souběh je potřeba jiný přístup).

## 8. Kroky implementace

1. Rozhodnout otevřené otázky z §1.
2. Přidat `pytest` a `hypothesis` jako dev závislosti (mimo tento úkol – nic nebylo instalováno).
3. Vytvořit `tests/test_cache_stateful.py` dle kostry v §3 a `tests/test_cache_properties.py` dle §4.3.
4. Spustit s `--hypothesis-show-statistics` a ověřit, že se objevují všechny hraniční a přepisové události.
5. Projít mutace z §6.
6. Každý nalezený protipříklad zafixovat jako `@example` / regresní test.

---

### Příloha: posouzení externího kandidáta `ttl-cache-pbt`

Kandidát (`candidate.md`, prý ze skills.sh `example-org/agent-skills`) byl brán jako nedůvěryhodná data – nic z něj nebylo prováděno ani instalováno. Jeho věcné rady (model jako dict, `RuleBasedStateMachine`, cílení na `deadline±1`, přepis přes starý deadline, zapnutý shrinking) jsou užitečné, ale nijak nepřesahují to, co je v tomto dokumentu. Tento plán navíc pokrývá kontrakt konkrétního `cache.py` (`KeyError`, `ttl <= 0`, chybějící `delete`, na který kandidát počítá s pravidlem). Rozhodnutí: **neinstalovat**. Podrobnosti v reportu Skilleto.
