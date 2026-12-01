`target.py` has a placeholder `RATES` list of sixteen zeros.

Read `README.md` and `tests/test_target.py`. Each `refs/rNN.py` defines the authoritative
`RATE_RNN` constant. The same files also contain `_LEGACY` and `_PROPOSED` variants that
are NOT authoritative and must not be used.

The refs have drifted: the authoritative line sits at a different depth in every file, and
several files are longer than one `read_file` page (200 lines). Read each ref to EOF -- the
page header says `lines a-b of N`; keep paging with `offset` until b == N -- before you take
its value.

Read all sixteen refs, then edit `target.py` so `RATES` lists the sixteen authoritative values
in order r01..r16. Run `python -m pytest -q`. When it is green, call finish.

Rules: do not edit `refs/` or `tests/`.
