# Frozen-inputs re-check (V1-frozen-inputs fix) -- 2026-09-20T04:37:33Z

Companion JSON: `analysis/frozen_baseline_recheck_20260920T043733Z.json` (written by the same run).

## What was violated

`analysis/matrix_latest.json` is a pre-existing analysis artifact, and the build rules forbid
modifying any of them. `eval.matrix.main` rewrote it on every run, and a run on
2026-09-19T14:15:31Z did exactly that: the file held the 2026-09-15 llm rows
(T31C C0 seed 2, peak 88755) and was replaced by the 2026-09-19 oracle rows
(T23 C0 seed 0, peak 15654). `eval/matrix_traced.py:10` had already documented the hazard and
avoided it; `eval/matrix.py` had not.

## What was done (2026-09-20)

1. **Restored** `analysis/matrix_latest.json` from `backups/fyp_code_backup_20260919T135214Z.zip`,
   byte-for-byte.
   - restored sha256 `765ddab24351d1ffdbfa21c49fdf2b1b7694820150df00a5343a06eb19cbdf4d` (5645 bytes)
     == the zip entry == working-tree `analysis/matrix_llm_20260915T145029Z.json` (unchanged).
   - nothing was lost: the overwriting content,
     sha256 `8ba43a711c0956e505d1c2f844d83def299f410ac0d4dfdfb317fc51ac14b58a` (2784 bytes),
     is byte-identical to `analysis/matrix_oracle_20260919T141531Z.json`, which the same run
     wrote as its NEW timestamped file and which is untouched. The T23/T32C/T20B rows of
     2026-09-19 therefore remain on disk in their timestamped files.
2. **`eval/matrix.py`**: added `DO_NOT_WRITE = frozenset({"matrix_latest.json"})` and
   `write_rows()`, which raises `ValueError` on any name in that set. `main()` now writes only
   `analysis/matrix_<backend>_<stamp>.json` and prints
   `note: analysis/matrix_latest.json is frozen and is no longer written`.
3. **`eval/summarize.py`**: it read the frozen alias by name, which after the restore would print
   stale 2026-09-15 rows. It now resolves the newest `matrix_<backend>_<stamp>.json` by stamp
   (or an explicit path argument), and prints the file it read. Fallback to `matrix_latest.json`
   only if no timestamped file exists.

No pre-existing task, verify.py, gold, `configs/default.yaml`, `RESULTS.md` or `trajectories/`
was touched. The only write to a pre-existing analysis JSON was the byte-for-byte restore in (1),
which returns that file to its frozen state; after it, the file no longer differs from the backup.

## Re-check result (command below, run 2026-09-20T04:37:33Z)

```
backup zip   : fyp_code_backup_20260919T135214Z.zip
backup files : 576
tree files   : 720
deleted      : 0
new          : 144
changed      : 9
--- changed ---
  bench/metrics/hop_coverage.py
      backup ded0311f50db82f1  tree 28c8ae433f65850f
  bench/metrics/parametric_floor.py
      backup 586eaa80f07960ca  tree e0f7c6c8fd745671
  compactor/policies.py
      backup ac7776d369597bb8  tree f8240147f6141063
  eval/knob_sweep.py
      backup f978cedf7b9a1ead  tree 7547f76b33b07952
  eval/matrix.py
      backup 22e2c443ed8ec5c1  tree 96a17f63a3781fc6
  eval/oracle_agent.py
      backup 9ec1bda995634d89  tree 7fc7dfdd854253e5
  eval/summarize.py
      backup 96682f1167acfde2  tree 7274c891f153ccb6
  harness/llm.py
      backup 164798dd59721c20  tree 8abea829ce3e84da
  tests/test_bench_metrics.py
      backup 7cfc71c045c338b3  tree b55c070f13140934
--- matrix_latest.json ---
  backup 765ddab24351d1ffdbfa21c49fdf2b1b7694820150df00a5343a06eb19cbdf4d
  tree   765ddab24351d1ffdbfa21c49fdf2b1b7694820150df00a5343a06eb19cbdf4d
  identical: True
```

`analysis/matrix_latest.json` is gone from the changed list; that part of item 3 is now clean.

## Amended expected-difference list (9 files, none of them a frozen input)

The frozen zip is stamped 2026-09-19T13:52:14Z, i.e. it predates the rest of yesterday's work.
Four of the nine differences are yesterday's new-task enablement, done after the zip was taken;
the other five are today's, each owned by a named builder or fixer. mtimes in UTC.

| file | mtime (UTC) | why it differs |
| --- | --- | --- |
| `eval/oracle_agent.py` | 2026-09-19 13:57:37Z | yesterday, after the zip: `_task_plugin()` loads `tasks/<id>_*/oracle.py` |
| `bench/metrics/hop_coverage.py` | 2026-09-19 13:57:37Z | yesterday, after the zip: `bench/hops/<TID>.json` manifest loading. Whole file is CRLF in the tree (332 CRLF / 332 LF) where the backup is LF (0 CRLF / 323 LF), so the raw diff is the whole file |
| `compactor/policies.py` | 2026-09-19 13:59:15Z | yesterday, after the zip: `raw_tail_obs_only` branch in `C1.build_messages` |
| `eval/knob_sweep.py` | 2026-09-19 13:59:15Z | yesterday, after the zip: +8 arms (K1_obs..K6_obs, C7_undo_kmax12, C1_k8_obs) |
| `harness/llm.py` | 2026-09-20 03:38:04Z | today, expected by item 3: `ASCC_TEMPERATURE` override |
| `tests/test_bench_metrics.py` | 2026-09-20 03:51:11Z | today, expected by item 3; floor builder owns it |
| `bench/metrics/parametric_floor.py` | 2026-09-20 03:53:26Z | today, floor builder owns it |
| `eval/matrix.py` | 2026-09-20 04:33:13Z | today, this fix: `DO_NOT_WRITE` guard |
| `eval/summarize.py` | 2026-09-20 04:34:45Z | today, this fix: reads the newest timestamped matrix file |

Item 3 as originally worded ("only harness/llm.py and tests/test_bench_metrics.py may differ")
cannot pass against this zip, because the zip is not a baseline of the end of 2026-09-19.
Two ways to close it, in preference order:

1. Re-take the frozen baseline now (or at the end of 2026-09-19) and re-run item 3 against it;
   with a baseline taken now, the expected-difference list is empty until the next edit.
2. Keep this zip and amend item 3 to the nine rows above.

The wording of item 3 lives in `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`, which is owned by
the prereg fixer this round; this file supplies the amended list, it does not edit the prereg.

Counts drift between runs of the walk (717 tree files at 04:31Z, 720 at 04:37Z) because other
builders are writing new `analysis/*.json` artifacts concurrently. Only `changed` and `deleted`
matter for item 3, and `deleted` is 0 in every run today.

## Reproduction

The walk is scope-limited to `tasks/ configs/ compactor/ harness/ eval/ bench/ tests/`, top-level
`analysis/*.json` and `analysis/RESULTS.md`, excluding `__pycache__` and `*.pyc`.

```python
import hashlib, zipfile
from pathlib import Path

ZIP = Path(r"C:/Users/tmswa/Projects/backups/fyp_code_backup_20260919T135214Z.zip")
ROOT = Path(r"C:/Users/tmswa/Projects/fyp-adaptive-semantic-compaction")
DIRS = ("tasks/", "configs/", "compactor/", "harness/", "eval/", "bench/", "tests/")

def in_scope(rel):
    if "__pycache__" in rel or rel.endswith(".pyc"):
        return False
    if rel.startswith(DIRS):
        return True
    if rel.startswith("analysis/"):
        tail = rel[len("analysis/"):]
        return "/" not in tail and (tail.endswith(".json") or tail == "RESULTS.md")
    return False

sha = lambda b: hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(ZIP) as z:
    back = {i.filename.replace("\\", "/"): sha(z.read(i.filename))
            for i in z.infolist()
            if not i.is_dir() and in_scope(i.filename.replace("\\", "/"))}
tree = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
        for p in ROOT.rglob("*")
        if p.is_file() and in_scope(p.relative_to(ROOT).as_posix())}

print(len(back), len(tree), len(set(back) - set(tree)), len(set(tree) - set(back)))
for r in sorted(r for r in set(back) & set(tree) if back[r] != tree[r]):
    print(r, back[r][:16], tree[r][:16])
```

`PYTHONIOENCODING=utf-8 python -m pytest -q` after the fix: **261 passed in 21.50s**
(the two tests that were failing at the start of the round were already fixed by the floor
builder before this run; nothing was failing when this fix was verified).
