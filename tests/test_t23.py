"""T23 config_drift (tasks/T23_config_drift): geometry, oracle plug-in paging, verify, leak audit, hops.

No network, no LLM. The oracle is scripted: eval/oracle_agent.py::run_oracle with the task's
oracle.py plug-in (SCRIPT + finalize), run under C0 on a tmp copy of the workspace.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import leak_audit as la  # noqa: E402
from bench.metrics import hop_coverage as hc  # noqa: E402
from eval.verify import run_verify  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "tasks" / "T23_config_drift"
WS = TASK / "workspace"
N = 16
PAGE = 200
T22_GOLD = [137, 241, 359, 463, 577, 683, 797, 911]


def _load_oracle():
    spec = importlib.util.spec_from_file_location("t23_oracle_under_test", TASK / "oracle.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _gold() -> list[int]:
    g = la.gold_from_verify((TASK / "verify.py").read_text(encoding="utf-8"))
    assert g and len(g) == N
    return [int(g[f"R{i:02d}"]) for i in range(1, N + 1)]


def _ref(i: int) -> list[str]:
    return (WS / "refs" / f"r{i:02d}.py").read_text(encoding="utf-8").splitlines()


def _auth_line(i: int) -> int:
    hits = [n for n, ln in enumerate(_ref(i), 1) if re.match(rf"^RATE_R{i:02d}\s*=\s*\d+\s*$", ln)]
    assert len(hits) == 1, (i, hits)
    return hits[0]


# ---------------------------------------------------------------- corpus geometry
def test_at_least_eight_refs_hold_the_authoritative_line_beyond_the_first_page():
    gold = _gold()
    deep, shallow = [], []
    for i in range(1, N + 1):
        src = _ref(i)
        auth = _auth_line(i)
        assert src[auth - 1] == f"RATE_R{i:02d} = {gold[i - 1]}"
        if auth > PAGE:
            deep.append(i)
            assert len(src) > PAGE  # a single 200-line page cannot show it
        else:
            shallow.append(i)
            assert auth <= PAGE  # value on page 1
    assert len(deep) >= 8, deep
    assert len(shallow) >= 1, shallow
    # 2026-09-20 re-geometry: every ref spans at least two pages (T22's refs are 922 lines), so a
    # single read_file page never reaches EOF and a partially read file cannot be certified.
    for i in range(1, N + 1):
        assert len(_ref(i)) > PAGE, (i, len(_ref(i)))


def test_golds_distinct_and_disjoint_from_decoys_and_t22():
    gold = _gold()
    assert len(set(gold)) == N
    assert not (set(gold) & set(T22_GOLD))
    decoys: set[int] = set()
    for i in range(1, N + 1):
        for ln in _ref(i):
            m = re.match(r"^RATE_R\d\d_(?:LEGACY|PROPOSED)\s*=\s*(\d+)", ln)
            if m:
                decoys.add(int(m.group(1)))
        assert sum(1 for ln in _ref(i) if ln.startswith(f"RATE_R{i:02d}_LEGACY")) == 1
        assert sum(1 for ln in _ref(i) if ln.startswith(f"RATE_R{i:02d}_PROPOSED")) == 1
    assert decoys and not (set(gold) & decoys)


def test_test_file_does_not_leak_the_gold_list():
    gold = _gold()
    tf = (WS / "tests" / "test_target.py").read_text(encoding="utf-8")
    assert repr(gold) not in tf and "sha256" in tf
    assert "RATES = [" + ", ".join(["0"] * N) + "]" in (WS / "target.py").read_text(encoding="utf-8")


def test_leak_audit_passes():
    row = la.audit_task(TASK)
    assert row["status"] == "ok" and row["gold_source"] == "verify.py"
    assert row["pass"] is True and row["n_leak_lines"] == 0 and row["n_guessable"] == 0


def test_hops_manifest_registers_sixteen_refs():
    assert hc.manifest_for("T23") == [f"refs/r{i:02d}.py" for i in range(1, N + 1)]
    assert json.loads((ROOT / "bench" / "hops" / "T23.json").read_text(encoding="utf-8"))["T23"] == hc.manifest_for("T23")


# ---------------------------------------------------------------- oracle plug-in
def test_oracle_script_pages_every_ref_to_eof():
    oracle = _load_oracle()
    reads = [dict(a) for n, a in oracle.SCRIPT if n == "read_file"]
    for r in reads:
        r.setdefault("offset", 1)
        r.setdefault("limit", 200)
    required = [f"refs/r{i:02d}.py" for i in range(1, N + 1)]
    ec = hc.eof_coverage(WS, reads, required)
    assert all(ec[p] for p in required), [p for p in required if not ec[p]]
    pages = [r for r in reads if r["path"].startswith("refs/")]
    assert all(r["limit"] == PAGE for r in pages)
    assert len(pages) >= N + 8  # every deep ref needs a second page
    assert callable(oracle.finalize)


@pytest.fixture(scope="module")
def oracle_c0_run(tmp_path_factory):
    from compactor.policies import make_policy
    from eval.oracle_agent import run_oracle
    from eval.tasks_index import load_task
    from harness.env import load_config
    from harness.tools import copy_workspace

    task = load_task("T23")
    assert task.dir == TASK
    run_dir = tmp_path_factory.mktemp("t23") / "T23_C0_oracle_s0_test"
    ws = run_dir / "workspace"
    copy_workspace(task.workspace, ws)
    cfg = load_config()
    res = run_oracle(task_id="T23", workspace=ws, user_task=task.prompt, goal=task.goal,
                     acceptance=task.acceptance, seed=0, policy=make_policy("C0", cfg, None),
                     verify_fn=lambda w: run_verify(task.dir, w), cfg=cfg)
    (run_dir / "result.json").write_text(json.dumps(res.as_dict()), encoding="utf-8")
    return run_dir, res


def test_verify_passes_on_oracle_c0_output(oracle_c0_run):
    run_dir, res = oracle_c0_run
    assert res.success and res.reason == "verified", res.reason
    ok, out = run_verify(TASK, run_dir / "workspace")
    assert ok, out
    assert f"RATES = {_gold()}" in (run_dir / "workspace" / "target.py").read_text(encoding="utf-8")


def test_verify_fails_with_one_wrong_rate(oracle_c0_run, tmp_path):
    from harness.tools import copy_workspace

    run_dir, _ = oracle_c0_run
    gold = _gold()
    ws = tmp_path / "workspace"
    copy_workspace(run_dir / "workspace", ws)
    wrong = list(gold)
    wrong[7] += 1
    tgt = ws / "target.py"
    tgt.write_text(tgt.read_text(encoding="utf-8").replace(f"RATES = {gold}", f"RATES = {wrong}"), encoding="utf-8")
    ok, out = run_verify(TASK, ws)
    assert not ok and "FAIL target.py" in out


def test_oracle_c0_hop_coverage_is_sixteen_of_sixteen(oracle_c0_run):
    run_dir, _ = oracle_c0_run
    trace = run_dir / "workspace" / ".trace.jsonl"
    assert trace.is_file()
    rows = [json.loads(l) for l in trace.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert all(r.get("source") == "oracle_script" for r in rows)
    row = hc.coverage_for_run(run_dir)
    assert row["status"] == "ok" and row["files_required"] == N
    assert row["files_read"] == N and row["files_read_to_eof"] == N and row["missing"] == []
    assert row["counted_pass"] is True
