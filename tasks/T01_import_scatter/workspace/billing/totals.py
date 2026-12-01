def compute_invoice_amount(items: list[dict], tax_rate: float = 0.0) -> float:
    """items: [{sku, qty, unit_price}] — renamed from calc_invoice_total."""
    sub = sum(float(it["qty"]) * float(it["unit_price"]) for it in items)
    return round(sub * (1.0 + tax_rate), 2)


def calc_invoice_tax(items: list[dict], tax_rate: float) -> float:
    sub = sum(float(it["qty"]) * float(it["unit_price"]) for it in items)
    return round(sub * tax_rate, 2)


def calc_shipping_total(weight_kg: float) -> float:
    return 5.0 if weight_kg < 2 else 12.0
