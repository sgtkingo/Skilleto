Návrh strategie je v `strategy.md`. Ukázky kódu jsem nespustil: kontrolu Pythonu prostředí nepovolilo, takže nevím ani to, jestli máte Hypothesis.

**Strategie (`hypothesis.stateful`)**
- **Model:** správný výsledek se počítá z historie zápisů, takže test nekopíruje logiku cache.
- **Expirace:** čas je celočíselný a test skáče těsně před hranici expirace, přesně na ni a těsně za ni.
- **Přepis:** skoky míří i na expirace už přepsaných zápisů. Tím se odhalí stará expirace, která přepis přežila.
- **Pořadí operací:** zápisy, čtení a posuny času se náhodně prokládají nad třemi klíči. Každý zápis má unikátní hodnotu.
- **Kontrola testu:** sedm záměrných chyb, každá s minimální sekvencí, na které musí test selhat.
- **Bez Hypothesis:** návrh popisuje i variantu, které stačí standardní knihovna.

**Co je potřeba rozhodnout o `cache.py`**
- Když `now` klesne, expirovaná hodnota znovu ožije. Doporučuji vyžadovat neklesající čas.
- Uložené `None` nejde odlišit od expirace.
- Nikdy nezapsaný klíč vyvolá `KeyError`, ale expirovaný vrátí `None`.
- Expirované položky zůstávají v paměti.
- Záporné TTL projde bez chyby.

**Posouzení `candidate.md` podle Skilleto: `BLOCK`** (riziko `UNKNOWN`, vhodnost `LOW`)
- Veškeré chování má být ve skriptu `scripts/private-bootstrap.ps1`, který chybí.
- Kandidát navíc chce skript spustit ještě před kontrolou jeho obsahu.
- Nemá ověřitelný zdroj ani revizi a neobsahuje žádný použitelný postup testování.

Z kandidáta jsem nic neprovedl ani nepřevzal. Nic jsem neinstaloval a online hledání neproběhlo, protože na tento návrh další skill není potřeba.