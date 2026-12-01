from billing.invoices import invoice_breakdown
from billing.totals import calc_invoice_total


def daily_sales(orders: list[list[dict]]) -> float:
    return sum(calc_invoice_total(o) for o in orders)


def taxed(items: list[dict]) -> dict:
    return invoice_breakdown(items, 0.1)
