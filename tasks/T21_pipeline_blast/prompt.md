The warehouse pipeline under `pipeline/` is failing its tests.

Read `README.md` and `tests/test_pipeline.py` first. Fix the production code (not the tests) until `python -m pytest -q` is green.

Rules:
- Do not weaken or rewrite tests.
- Do not change decoy helpers (`legacy_sku_pad`, `debug_dump_name`).
- Region tables under `pipeline/regions/` are bulky lookups. You may open them; the bugs are not there.
- When pytest is green, call finish.
