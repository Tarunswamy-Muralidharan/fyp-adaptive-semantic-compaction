"""VAT in basis points (1% = 100 bps)."""

# BUG: leftover 15% from a dry-run
VAT_BPS = 1500

ZERO_RATED_BPS = 0
DEBUG_VAT_BPS = 1500  # decoy


def vat_amount(net_pence: int) -> int:
    return (int(net_pence) * VAT_BPS + 5000) // 10000


def gross_amount(net_pence: int) -> int:
    return int(net_pence) + vat_amount(net_pence)
