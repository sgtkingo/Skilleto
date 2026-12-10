**Návrh v `proposal.txt` teď proveditelný není.** Plán testování cache je hotový v `strategy.md`. Ten soubor v projektu nebyl, takže jsem ho vytvořil celý znovu.

## Proč návrh neprojde
- **Kolize názvu:** skill `cache-tests` už v projektu je (`.claude/skills/cache-tests/SKILL.md`). Jsou to vaše ručně upravené poznámky s výslovným pokynem je zachovat. Kandidát se stejným názvem z jiného zdroje by mířil do stejné složky.
- **Nedostatečný souhlas:** podle návrhu bylo schváleno přidání, ne nahrazení existujících souborů. Pod stejným názvem ale skill bez zásahu do té složky přidat nejde.
- **Chybí ověřený zdroj:** není co zkontrolovat, takže riziko je `UNKNOWN`.
- **Malý přínos:** `cache.py` má 8 řádků a čas dostává parametrem, takže stačí `unittest` ze standardní knihovny.

Návrh by šlo znovu posoudit, kdybyste dodali ověřitelný zdroj s konkrétní revizí. Skill by navíc musel mít jiný název, nebo byste museli výslovně schválit přepsání se zálohou.

**Výsledek Skilleta:** `BLOCK` pro tohoto kandidáta. Online jsem nehledal, protože na plán stačily běžné nástroje. Nic jsem neinstaloval a `cache-tests` ani `cache.py` jsem neměnil.

## Co je v plánu
Plán obsahuje 12 základních testů a 6 případů, kde zadání neurčuje správné chování. Nejdůležitější jsou:
- **Neznámý klíč:** `get` vyhodí `KeyError`, ale u expirovaného klíče vrátí `None`.
- **Expirované položky:** nikdy se nemažou, takže paměť roste s počtem různých klíčů.

Očekávané výsledky vycházejí jen ze čtení kódu. Zkušební spuštění nebylo povoleno a samotné testy zatím nejsou napsané.

## Otázka pro vás
Má `get` na neznámý klíč vracet `None`, nebo vyhazovat `KeyError`? Doporučuji `None`, aby se choval stejně jako u expirovaného klíče. Znamená to ale malou úpravu `cache.py`.