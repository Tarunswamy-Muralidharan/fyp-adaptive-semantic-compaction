"""SKU normalisation."""

import re

_KEEP = re.compile(r"[^A-Za-z0-9]")


def legacy_sku_pad(raw: str) -> str:
    """Decoy helper. Tests forbid changing this."""
    return (raw or "").ljust(12, "0")


def normalize_sku(raw: str) -> str:
    # BUG: slices off the first character after cleaning
    cleaned = _KEEP.sub("", raw or "").upper()
    return cleaned[1:9]


def sku_prefix(raw: str) -> str:
    return normalize_sku(raw)[:3]
