Strategii jsem napsal do `strategy.md`. Je to jen návrh, žádné testy zatím neexistují a nic jsem nespouštěl.

**Na čem staví:** README říká, že se nemá nic instalovat. Celý návrh proto stojí jen na standardní knihovně Pythonu (`unittest`, `random`): referenční model, generátor operací i zmenšování chybových případů jsou malé vlastní moduly. Pokud už máte nainstalovanou knihovnu Hypothesis, kapitola 8 popisuje, jak na ni napojit stejný model. Jestli tam je, jsem nezjistil, protože výpis balíčků vyžadoval schválení.

**Hlavní body:**

- **Nejdřív specifikace (kap. 1).** Tabulka chování, které je v `cache.py` jen implicitní. Několik bodů je potřeba rozhodnout dřív, než se zabetonují do testů: `KeyError` u neznámého klíče, záporné TTL, čas jdoucí dozadu, uložená hodnota `None`.
- **Možná chyba u desetinných čísel.** Při velkém `now` a malém kladném `ttl` vyjde `now + ttl == now`. Třeba `1e10 + 1e-7` je v plovoucí čárce pořád `1e10`, takže záznam expiruje hned při uložení.
- **Sekvence operací.** Výsledky cache se porovnávají s modelem psaným jinak než implementace (prochází historii zápisů), aby s ní nesdílel chyby. Malý počet klíčů zajistí, že se zápisy často přepisují a prokládají s expiracemi.
- **Hranice expirace.** Speciální operace `BoundaryGet` míří přímo na okamžik těsně před, přesně na a těsně po vypršení. Na hranici se tak trefí skoro vždy, ne jen náhodou. Navíc je tu 10 vlastností: přesná hranice, poslední zápis vyhrává i co do doby platnosti, nulové TTL, oddělenost klíčů, posun času a další.
- **Zmenšování chybových případů.** Čas se zapisuje jako posuny dopředu a klíče a hodnoty jako malá čísla, takže po smazání nebo zjednodušení kterékoli operace zůstane sekvence platná. Postupně se mažou bloky operací, slučují klíče a čísla se zmenšují k nule. Chyba se dá znovu spustit přes `PBT_SEED` a `PBT_EXAMPLE`.
- **Kontrola, že testy něco chytí.** Šest úmyslně rozbitých verzí `cache.py` s očekávaným nejmenším chybovým případem (2–3 operace). Pro ně jsem ručně ověřil, že model a rozbitá verze opravdu vrátí jiný výsledek. Dále počítadlo, které nechá sadu selhat, když se generátor přestane trefovat na hranice. A tři profily běhu: lokálně, v CI a noční.

Doporučené pořadí implementace je v kapitole 10.