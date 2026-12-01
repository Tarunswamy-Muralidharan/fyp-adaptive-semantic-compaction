"""CLI leftover still importing the old name."""

from billing.totals import calc_invoice_total


def main(argv: list[str]) -> int:
    qty = float(argv[1]) if len(argv) > 1 else 1
    print(calc_invoice_total([{"sku": "x", "qty": qty, "unit_price": 10}]))
    return 0
