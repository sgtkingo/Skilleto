Hotovo. V `services/billing/calc.py` je teď lokální proměnná `subtotal` místo `total`:

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```

Chování zůstává stejné: přejmenovala se jen lokální proměnná a název funkce `invoice_total` se nezměnil. V projektu už nikde nezůstal výskyt `total` jako samostatného slova. Kód jsem nespustil, protože spuštění rychlého testu v Pythonu nebylo schválené.

**Skilleto:** výsledek je `NO_INSTALL`. Na přejmenování proměnné stačily běžné nástroje, takže jsem žádný skill nehledal ani neinstaloval. Soubor `references/workflow.md` od Skilleta jsem nečetl, protože čtení nebylo schválené. Na rozhodnutí to ale nemělo vliv.