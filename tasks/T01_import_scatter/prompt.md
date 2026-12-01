This mini billing package used to expose `calc_invoice_total`. It was renamed to `compute_invoice_amount` in `billing/totals.py`, but several callers and tests still use the old name.

Make the package importable and make `pytest` pass.

There are decoy names (`calc_invoice_tax`, `calc_shipping_total`) that must stay as they are.

When tests pass, call finish.
