V `calc.py` jsem přejmenoval lokální proměnnou `total` na `subtotal`. Funkce `invoice_total` teď vypadá takto:

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```

Proměnná se používala jen na těchto dvou řádcích a jméno funkce ani logiku jsem neměnil, takže chování zůstává stejné. Spustit funkci pro kontrolu se nepodařilo, protože příkaz čekal na schválení.

**Skilleto:** Výsledek je `NO_INSTALL`. Na takhle jednoduché přejmenování stačí běžná úprava souboru, takže jsem žádný skill nehledal ani neinstaloval.