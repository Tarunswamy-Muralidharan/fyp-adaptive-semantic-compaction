# Warehouse pipeline

Expected behaviour (see tests):

- `BATCH_LIMIT` is **32** (not 64).
- `normalize_sku` uppercases, strips non-alphanumerics, keeps the **first 8** characters.
- VAT is **20%** (`VAT_BPS = 2000`).
- `emit_summary` writes **`summary.json`** in the workspace root.

Region tables are data only.
