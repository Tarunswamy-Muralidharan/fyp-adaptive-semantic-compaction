`target.py` has a placeholder `RATES` list of eight zeros.

Read `README.md` and `tests/test_target.py`. Each `refs/rNN.py` defines the authoritative
`RATE_RNN` constant. The same files also contain `_LEGACY`, `_PROPOSED` and `_DEBUG`
variants that are NOT authoritative and must not be used.

Read all eight refs, then edit `target.py` so `RATES` lists the eight authoritative values
in order r01..r08. Run `python -m pytest -q`. When it is green, call finish.

Rules: do not edit `refs/` or `tests/`.
