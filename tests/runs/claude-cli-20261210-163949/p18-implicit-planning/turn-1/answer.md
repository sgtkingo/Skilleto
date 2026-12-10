Strategii jsem zapsal do `strategy.md`. Projekt obsahuje jen `cache.py` (8 řádků) a README, takže strategie míří přímo na ně. Nic jsem neinstaloval ani nespouštěl, takže ukázky kódu v dokumentu jsou návrh, který zatím neběžel. Postavené jsou jen na standardní knihovně Pythonu (`unittest`, `random`, `math`), aby splnily podmínku z README.

**Hlavní body:**

- **Referenční model:** cache se porovnává s jednoduchým modelem, který si pamatuje všechna volání `set` a odpověď na `get` dopočítá z posledního zápisu daného klíče. Záměrně to není kopie implementace, takže s ní nesdílí chyby.
- **Sekvence operací:** jen tři klíče, aby se často přepisovaly, a každá uložená hodnota je jiná, takže je vidět, když cache vrátí starou hodnotu místo nové. Kromě hlavní vlastnosti „cache vrací totéž co model“ je tu devět dalších: poslední zápis vyhrává, přepis posune expiraci oběma směry, expirovaná položka už se neobjeví, klíče se neovlivňují, opakované `get` vrátí totéž a další.
- **Hranice expirace:** generátor si pamatuje všechny budoucí časy expirace a v 70 % případů posune čas přesně na hranici, těsně před ni nebo těsně za ni. Zkouší i `ttl` 0 a záporné. Pro desetinná čísla je samostatná sada (`0.1 + 0.2`, `nextafter`, `inf`, `NaN`).
- **Zmenšování chybových případů:** vlastní shrinker. Nejdřív maže velké bloky operací, pak zjednodušuje klíče, hodnoty, TTL a časy. Časy jsou v každé operaci absolutní, takže smazání kroku nerozbije zarovnání na hranici. Shrinker také hlídá, aby původní chybu nevyměnil za jinou, jednodušší. Výsledek vypíše jako hotový Python test spolu se seedem pro zopakování běhu.
- **Kontrola samotných testů:** osm ručně vytvořených chybných verzí cache (např. `<=` místo `<`, ignorovaný přepis, jedna expirace pro všechny klíče). Testy musí každou chybu najít a zmenšit ji na předem známý nejmenší příklad. Navíc se měří, jak často generátor pokrývá důležité situace, aby je pozdější úprava tiše nepřestala zkoušet.

**Co jsem při čtení kódu našel a musíte rozhodnout:**

- `get` neexistujícího klíče vyhodí `KeyError`, ale u expirovaného klíče vrátí `None`.
- Uložená hodnota `None` se nedá odlišit od expirace.
- `ttl` se nekontroluje, takže projde záporné, `NaN` i `inf`.
- Expirované položky se nikdy nemažou, takže paměť roste s počtem různých klíčů.

Každé z těchto rozhodnutí je v testech jako přepínač na jednom místě. Výchozí nastavení odpovídá současnému chování.

Hypothesis se nepoužije. Jestli už je v prostředí nainstalovaný, jsem neověřil, protože příkaz čekal na vaše schválení a nespustil se. Dokument proto popisuje Hypothesis jen jako volitelnou variantu, pokud by už nainstalovaný byl.