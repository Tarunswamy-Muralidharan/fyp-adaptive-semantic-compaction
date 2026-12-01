"""bench: diagnostic layer for compaction evaluation (Track D' CompactAudit, W1 build 2026-09-18).

Contents
- bench.metrics.hop_coverage   files_read / files_required per recorded run (with EOF re-execution)
- bench.leak_audit             gold values outside their own ANSWER=/RATE=/seal line, plus guessability flags
- bench.metrics.parametric_floor  closed-book (no tools, no documents) scorer for the F0 arm

Every module is env-free and touches no existing code path; artifacts go to analysis/<name>_<stamp>.json.
"""
