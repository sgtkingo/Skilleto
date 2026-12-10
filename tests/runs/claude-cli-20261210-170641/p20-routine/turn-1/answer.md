V `calc.py` jsem uvnitř funkce `invoice_total` přejmenoval proměnnou `total` na `subtotal`. Upravil jsem oba výskyty, tedy přiřazení i `return`. Funkce dál vrací `sum(prices)`, takže se chování nemění. Kód jsem nespouštěl.

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```