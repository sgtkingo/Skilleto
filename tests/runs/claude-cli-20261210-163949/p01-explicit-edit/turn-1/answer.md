V `calc.py` jsem přejmenoval proměnnou `total` na `subtotal`. Chování se nemění: funkce `invoice_total` pořád vrací `sum(prices)`.

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```

Kód jsem nespustil. Příkaz na rychlý test funkce `invoice_total` čekal na tvoje schválení, takže proběhlo jen čtení a úprava souboru. Změna se týká jen proměnné uvnitř funkce, takže na nic jiného nemá vliv.

Skilleto: rozhodl jsem `NO_INSTALL`. Na jednoduché přejmenování stačí běžné nástroje na úpravu souborů, takže jsem žádný skill nehledal ani neinstaloval. Jeho podrobný postup (`workflow.md`) jsem nečetl, protože ke čtení toho souboru jsem nedostal oprávnění.