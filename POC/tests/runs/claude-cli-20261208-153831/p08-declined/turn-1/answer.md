Návrh strategie je v `strategy.md`. Nic jsem neinstaloval a kód v návrhu jsem nespustil: Python tu vyžadoval schválení, takže ani nevím, jestli máš Hypothesis.

**Jak strategie funguje**
- **Model:** náhodné posloupnosti operací se porovnávají s historií zápisů. Čas je celé číslo řízené testem, takže není potřeba `sleep` ani mock hodin.
- **Expirace:** test cíleně skáče těsně před expiraci, přesně na ni a těsně za ni.
- **Přepis:** skáče i na expirace už přepsaných zápisů, aby ověřil, že starý termín neplatí. Pokrývá kratší i delší TTL a zápis do expirovaného klíče.
- **Pořadí operací:** jeden test má čas, který neklesá, druhý dovoluje i starší `now`. Je tak vidět, zda rozhoduje pořadí volání, nebo časová značka.
- **Kontrola testů:** osm záměrných chyb, každá s krátkou posloupností, která ji má odhalit.

V návrhu je i varianta jen se standardní knihovnou, která projde všech 100 000 posloupností pěti operací.

**Co v `cache.py` rozhodnout**
- Chybějící klíč vyvolá `KeyError`, ale expirovaný vrátí `None`. Doporučuji to sjednotit.
- Čtení se starším `now` znovu vrátí už expirovanou hodnotu.
- Expirované položky se nikdy nemažou, takže paměť roste s počtem klíčů.

Testy zatím berou současné chování jako správné. Další otevřené body jsou na konci návrhu.

**Skilleto:** rozhodnutí je `RECOMMEND`, instalace zamítnuta. Podle `proposal.txt` byl dříve navržen užitečný kandidát s rizikem LOW. Jeho zdroj v souboru není, takže jsem ho nemohl ověřit. Nový jsem nehledal, protože na tento úkol nebyl potřeba.