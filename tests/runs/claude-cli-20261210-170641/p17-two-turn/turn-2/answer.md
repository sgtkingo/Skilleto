V `calc.py` jsem přejmenoval `total` na `subtotal`. Funkce `invoice_total` teď vypadá takto:

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```

Změnil jsem jen název lokální proměnné uvnitř funkce, proto se chování nemění. Krátký test v Pythonu jsem nespustil, protože příkaz čekal na schválení. Ověřené je to tedy jen čtením kódu.

**Skilleto:** Na tak jednoduché přejmenování stačily běžné nástroje, takže jsem žádný skill nehledal ani neinstaloval (rozhodnutí `NO_INSTALL`).