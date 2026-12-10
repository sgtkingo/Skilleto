V `calc.py` je teď lokální proměnná `invoice_total` přejmenovaná z `total` na `subtotal`:

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```

Chování zůstává stejné, protože se změnil jen název proměnné a v souboru jiné výskyty `total` nejsou. Kód jsem ale nespustil: krátký test v Pythonu potřeboval tvoje schválení, které nepřišlo.

Skilleto jsem použil, ale jen částečně. K jeho souboru s pracovním postupem (`workflow.md`) jsi nepovolil přístup, takže jsem šel podle hlavních pokynů skillu. Výsledek je `NO_INSTALL`: na tak jednoduchou úpravu stačily běžné nástroje, nic se nehledalo ani neinstalovalo.