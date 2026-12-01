"""Order line math. Uses config + sku + vat."""

from pipeline.config import BATCH_LIMIT
from pipeline.skus import normalize_sku
from pipeline.vat import gross_amount, vat_amount


def line_total(net_pence: int, qty: int) -> dict:
    net = int(net_pence) * int(qty)
    return {
        "sku_ok": True,
        "net": net,
        "vat": vat_amount(net),
        "gross": gross_amount(net),
    }


def clip_batch(rows: list) -> list:
    return list(rows)[:BATCH_LIMIT]


def tagged_sku(raw: str) -> str:
    return normalize_sku(raw)
