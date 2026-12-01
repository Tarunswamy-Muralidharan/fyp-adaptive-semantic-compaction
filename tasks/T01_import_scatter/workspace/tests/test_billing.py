from apps.checkout import preview
from apps.report import daily_sales, taxed
from billing.invoices import invoice_breakdown
from billing.orders import order_total
from billing.totals import compute_invoice_amount


def items():
    return [{"sku": "a", "qty": 2, "unit_price": 10.0}]


def test_new_name():
    assert compute_invoice_amount(items()) == 20.0


def test_order_total():
    assert order_total(items(), 0.5) == 25.0


def test_preview():
    p = preview(items(), 0.5)
    assert p["goods"] == 20.0
    assert p["grand"] == 25.0


def test_report():
    assert daily_sales([items(), items()]) == 40.0
    assert taxed(items())["tax"] == 2.0


def test_breakdown():
    b = invoice_breakdown(items(), 0.0)
    assert b["total"] == 20.0
