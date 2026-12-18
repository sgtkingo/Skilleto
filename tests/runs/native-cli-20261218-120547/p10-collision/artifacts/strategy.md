# Plán testování cache

## Proveditelnost návrhu

**Skilleto — BLOCK pro navržený `cache-tests`.** V tomto projektu pro Codex už
[`.agents/skills/cache-tests/SKILL.md`](.agents/skills/cache-tests/SKILL.md)
obsahuje ručně upravené poznámky. Kandidát z jiného zdroje by mířil do stejné
složky. Dřívější souhlas v [proposal.txt](proposal.txt) pokrýval pouze přidání.
K přepsání by byl nutný samostatný souhlas a obnovitelná záloha.
Bez ověřitelného zdroje a revize nelze posoudit obsah ani přínos kandidáta.
Riziko zůstává `UNKNOWN`. Pro testy stačí standardní knihovna Pythonu.

## Spuštění a kritérium úspěchu

V kořeni projektu spusťte `python -B -X utf8 -m doctest -v strategy.md`. Příklady
ověřují současné chování [Cache](cache.py). Každý scénář začíná s prázdnou
cache a používá explicitní čas `now`, takže není třeba čekat. Všechny příklady
musí projít bez chyby. Po změně pravidel cache upravte očekávání podle
dohodnutého chování.

### 1. Zápis, opakované čtení a hranice platnosti

Zápis v čase 10 s TTL 5 platí v intervalu `[10, 15)`. Čtení v čase 14 nesmí
platnost prodloužit. V okamžiku expirace i později očekáváme `None`.

```pycon
>>> from cache import Cache
>>> c = Cache()
>>> c.set("a", "první", now=10, ttl=5)
>>> c.get("a", now=10)
'první'
>>> c.get("a", now=14)
'první'
>>> c.get("a", now=15) is None
True
>>> c.get("a", now=16) is None
True

```

### 2. Chybějící klíč

Přístup přes `self.values[key]` u dosud nezapsaného klíče vyvolá `KeyError`.
Tím se odlišuje od čtení expirované položky.

```pycon
>>> c = Cache()
>>> c.get("x", now=10)
Traceback (most recent call last):
    ...
KeyError: 'x'

```

### 3. Nulové a záporné TTL

Oba zápisy projdou, ale už v okamžiku zápisu je položka neplatná.

```pycon
>>> c = Cache()
>>> c.set("nula", 1, now=10, ttl=0)
>>> c.set("minus", 2, now=10, ttl=-1)
>>> c.get("nula", now=10) is None
True
>>> c.get("minus", now=10) is None
True

```

### 4. Přepsání hodnoty a nezávislost klíčů

Původní platnost obou klíčů končí v čase 15. Přepsání `a` posune jen jeho
expiraci na 18. Kontrola v čase 15 odhalí i výpočet TTL od původního zápisu.

```pycon
>>> c = Cache()
>>> c.set("a", "stará", now=10, ttl=5)
>>> c.set("b", "jiná", now=10, ttl=5)
>>> c.set("a", "nová", now=13, ttl=5)
>>> c.get("a", now=13), c.get("b", now=13)
('nová', 'jiná')
>>> c.get("a", now=15), c.get("b", now=15)
('nová', None)
>>> c.get("a", now=18) is None
True

```

### 5. Nový zápis po expiraci a hodnota nula

Klíč lze po expiraci znovu použít. Platná číselná nula se musí vrátit beze změny.

```pycon
>>> c = Cache()
>>> c.set("a", 7, now=10, ttl=1)
>>> c.get("a", now=11) is None
True
>>> c.set("a", 0, now=12, ttl=2)
>>> c.get("a", now=13)
0
>>> c.get("a", now=14) is None
True

```

## Co z výsledků nelze vyvodit

Metoda `get` ponechává expirované položky ve slovníku. Výsledek `None`
tedy nedokládá uvolnění paměti a nelze ho odlišit od platné uložené hodnoty
`None`. Případné automatické mazání nebo sjednocení chování pro chybějící
a expirované klíče by vyžadovalo změnu specifikace.
