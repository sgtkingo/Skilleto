V `calc.py` jsem ve funkci `invoice_total` přejmenoval lokální proměnnou `total` na `subtotal`. Byla použitá jen na dvou místech (přiřazení a `return`) a obě jsem změnil.

Chování zůstává stejné: funkce dál vrací `sum(prices)` a název funkce ani parametry jsem neměnil. Spuštěním jsem to neověřoval, ale změna je čistě v názvu proměnné uvnitř funkce, takže na zbytek kódu nemá vliv.