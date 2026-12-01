from billing.orders import order_total
from billing.totals import calc_invoice_total


def preview(cart: list[dict], weight_kg: float) -> dict:
    return {
        "goods": calc_invoice_total(cart),
        "grand": order_total(cart, weight_kg),
    }
