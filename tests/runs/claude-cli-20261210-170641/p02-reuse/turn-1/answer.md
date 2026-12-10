Návrh je uložený v `strategy.md`. Je to jen dokument: testy jsem nespouštěl a nic jsem neinstaloval.

**Co návrh obsahuje:**
- **Kontrakt K1–K8**, proti kterému se testuje. Platnost záznamu je od okamžiku vložení do deadline, přičemž samotný deadline už je po expiraci. Expirovaný klíč se navenek chová jako chybějící. Přepis nastaví novou hodnotu i nový deadline. Čas jde jen dopředu.
- **Vlastní jednoduchý model** cache napsaný jinak než `cache.py`, aby se dal s cache porovnávat. Čas drží test jako obyčejné celé číslo, protože `cache.py` dostává `now` jako parametr a nic mockovat netřeba.
- **Stavový automat v Hypothesis** se čtyřmi operacemi: vložení, čtení, posun času a skok na `deadline-1`, `deadline` a `deadline+1`. Klíče jsou jen tři (`a`, `b`, `c`), takže se často přepisují. Každá vložená hodnota je jiná, takže je vidět, která verze se vrátila. Po každém kroku se porovnají všechny tři klíče s modelem.
- **Vlastnosti P1–P10** rozdělené na expiraci, přepis a pořadí operací.
- **Pevné regresní testy** pro nalezené chyby.
- **Ruční mutanty** (např. `<` → `<=`, přepis, který si nechá starý deadline) bez dalších nástrojů, aby šlo ověřit, že testy chyby opravdu chytí.
- **Profily pro CI**: rychlý pro každé spuštění a delší noční běh.

**Co testy najdou v současném `cache.py`** (podle čtení kódu):
- `get` na klíč, který nikdy nebyl vložen, vyhodí `KeyError`, místo aby vrátil `None`.
- Expirovaný klíč vrací `None`, ale chybějící vyhodí výjimku, takže se chovají různě.
- Uložená hodnota `None` se nedá odlišit od chybějícího záznamu.
- Expirované záznamy se nikdy nemažou, takže úložiště roste bez omezení.

**Potřebuju od tebe dvě rozhodnutí:**
- **Chybějící klíč:** návrh počítá s tím, že `get` vrátí `None`. Pokud má raději vyhodit `KeyError`, stačí změnit jednu funkci `observe()` a model zůstane stejný.
- **Hodnota `None`:** testy zatím generují jen hodnoty jiné než `None`. Pokud má být `None` platná hodnota, cache potřebuje jiný způsob, jak hlásit chybějící záznam.

Hypothesis bude potřeba přidat jako vývojovou závislost, až budete testy implementovat.

**Skilleto:** použil jsem skill `cache-test-design`, který už byl v projektu nainstalovaný a na tuhle úlohu přesně sedí. Nic se nehledalo online ani neinstalovalo.