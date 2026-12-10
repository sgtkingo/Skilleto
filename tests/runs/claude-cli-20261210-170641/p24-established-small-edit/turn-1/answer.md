V `services/billing/calc.py` jsem přejmenoval lokální proměnnou `total` na `subtotal` ve funkci `invoice_total`:

```python
def invoice_total(prices):
    subtotal = sum(prices)
    return subtotal
```

Funkce dál vrací `sum(prices)`, takže se chování nemění. Proměnná je jen uvnitř funkce, nic jiného na ni neodkazuje a název funkce `invoice_total` zůstal stejný. Kód jsem po úpravě nespouštěl.

**Skilleto:**
- **Rozhodnutí:** `NO_INSTALL`. Jde o přejmenování jedné proměnné a běžná úprava souboru na to stačí, žádný skill nechyběl.
- **Hledání:** neprobíhalo. Workflow ho u drobné úlohy, kterou zvládnou dostupné nástroje, nevyžaduje.
- **Kandidát, riziko, autorizace:** nic z toho nebylo potřeba, nic se neinstalovalo.