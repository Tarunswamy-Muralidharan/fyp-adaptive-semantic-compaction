from .totals import calc_invoice_total, calc_shipping_total


def order_total(items: list[dict], weight_kg: float) -> float:
    goods = calc_invoice_total(items)
    return goods + calc_shipping_total(weight_kg)
