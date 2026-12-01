from billing.totals import calc_invoice_total, calc_invoice_tax


def invoice_breakdown(items: list[dict], tax_rate: float) -> dict:
    goods = calc_invoice_total(items)
    tax = calc_invoice_tax(items, tax_rate)
    return {"goods": goods, "tax": tax, "total": round(goods + tax, 2)}
