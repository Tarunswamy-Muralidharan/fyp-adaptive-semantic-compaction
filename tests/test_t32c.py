"""T32C ledger_chain (clue_chain H=12, code answers): task folder, oracle plug-in, verify.py, audits.

No model call anywhere: the oracle backend is scripted and deterministic; verify.py runs as a
subprocess the way eval.verify.run_verify runs it. Temp workspaces only (tmp_path); nothing is
written under tasks/ or analysis/.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench import leak_audit as la  # noqa: E402
from bench.metrics import hop_coverage as hc  # noqa: E402
from bench.metrics import parametric_floor as pf  # noqa: E402
from compactor.policies import make_policy  # noqa: E402
from eval.oracle_agent import _task_plugin, run_oracle  # noqa: E402
from eval.tasks_index import load_task  # noqa: E402
from eval.verify import run_verify  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.tools import Toolbelt, copy_workspace  # noqa: E402

TASK = ROOT / "tasks" / "T32C_ledger_chain"
H = 12


def _import(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


GEN = _import("_t32c_make_corpus", TASK / "make_corpus.py")     # main() is __main__-guarded
VERIFY = _import("_t32c_verify", TASK / "verify.py")


def _run_verify(ws: Path) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, str(TASK / "verify.py"), str(ws)], capture_output=True, text=True, cwd=str(TASK))
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _oracle(cond: str, tmp_path: Path):
    task = load_task("T32C")
    cfg = load_config()
    ws = tmp_path / f"ws_{cond}"
    copy_workspace(task.workspace, ws)
    res = run_oracle(task_id=task.id, workspace=ws, user_task=task.prompt, goal=task.goal,
                     acceptance=task.acceptance, seed=0, policy=make_policy(cond, cfg, None),
                     verify_fn=lambda w: run_verify(task.dir, w), cfg=cfg)
    return res, ws


# ---------------------------------------------------------------- folder shape and gold
def test_task_folder_shape():
    meta = yaml.safe_load((TASK / "task.yaml").read_text(encoding="utf-8"))
    assert meta["id"] == "T32C" and meta["name"] == "ledger_chain"
    assert load_task("T32C").id == "T32C"
    ws = TASK / "workspace"
    assert sorted(p.name for p in (ws / "clues").glob("*.md")) == [f"c{i:02d}.md" for i in range(1, H + 1)]
    assert sorted(p.name for p in (ws / "evidence").glob("*.md")) == [f"e{i:02d}.md" for i in range(1, H + 1)]
    assert (ws / "distractors" / "flood.txt").is_file() and (ws / "questions.md").is_file()
    for i in range(1, H + 1):
        clue = (ws / "clues" / f"c{i:02d}.md").read_text(encoding="utf-8").splitlines()
        assert clue[0] == f"CLUE_FOR=Q{i}" and clue[3] == f"NEXT=evidence/e{i:02d}.md"
        assert not any(ln.startswith("ANSWER=") for ln in clue)
        ev = (ws / "evidence" / f"e{i:02d}.md").read_text(encoding="utf-8").splitlines()
        assert ev[0] == f"QUESTION_ID=Q{i}"
        assert ev.count(f"ANSWER={GEN.CODES[f'Q{i}']}") == 1
        assert len(clue) <= 200 and len(ev) <= 200          # one read_file page each


def test_gold_codes_distinct_and_unguessable():
    codes, decoys = GEN.CODES, GEN.DECOY
    assert len(codes) == len(decoys) == H
    assert len(set(codes.values())) == H and len(set(decoys.values())) == H
    assert not set(codes.values()) & set(decoys.values())
    assert VERIFY.GOLD == codes
    assert set(GEN.CODES.values()).isdisjoint(
        {"KX7R4M", "PV2Q9L", "HN5T8C", "ZW3G6D", "BQ8J1S", "MT4V7E", "RD9K2N", "FL6H3P"})   # not T31C's codes
    for c in list(codes.values()) + list(decoys.values()):
        assert len(c) == 6 and c.isalnum() and c.isupper()
        assert la.guessability(c) == []


def test_questions_parse_to_12():
    text = (TASK / "workspace" / "questions.md").read_text(encoding="utf-8")
    qs = pf.parse_questions_md(text)
    assert sorted(qs, key=lambda k: int(k[1:])) == [f"Q{i}" for i in range(1, H + 1)]
    assert qs["Q12"] == "What is the archive code recorded for record Q12? (copy it exactly)"
    block = pf.load_task_questions(TASK)
    assert block["task_id"] == "T32C" and block["gold_source"] == "verify.py" and block["normaliser"] == "verify.py"
    assert len(block["questions"]) == H
    assert [q["gold"] for q in block["questions"]] == [GEN.CODES[f"Q{i}"] for i in range(1, H + 1)]
    for i in range(1, H + 1):
        assert f"- Q{i}: start `clues/c{i:02d}.md` — What is the archive code recorded for record Q{i}? (copy it exactly)" in text


def test_leak_audit_passes():
    row = la.audit_task(TASK)
    assert row["status"] == "ok" and row["gold_source"] == "verify.py"
    assert row["pass"] is True and row["n_leak_lines"] == 0
    assert row["n_guessable"] == 0 and row["n_soft_flags"] == 0
    assert row["own_lines_by_key"] == {f"Q{i}": 1 for i in range(1, H + 1)}


def test_hop_manifest_registered():
    assert hc.manifest_for("T32C") == [f"evidence/e{i:02d}.md" for i in range(1, H + 1)]
    assert json.loads((ROOT / "bench" / "hops" / "T32C.json").read_text(encoding="utf-8")) == {
        "T32C": [f"evidence/e{i:02d}.md" for i in range(1, H + 1)]}


# ---------------------------------------------------------------- oracle plug-in and verify.py
def test_plugin_script_shape():
    plug = _task_plugin("T32C")
    assert plug is not None
    reads = [a["path"] for t, a in plug.SCRIPT if t == "read_file"]
    assert reads[0] == "questions.md" and reads[1] == "distractors/flood.txt"
    assert reads[2:] == [p for i in range(1, H + 1) for p in (f"clues/c{i:02d}.md", f"evidence/e{i:02d}.md")]
    assert all(a.get("limit", 200) <= 200 for _, a in plug.SCRIPT)


def test_verify_passes_on_oracle_written_answers(tmp_path: Path):
    res, ws = _oracle("C0", tmp_path)
    assert res.success is True and res.reason == "verified"
    assert json.loads((ws / "answers.json").read_text(encoding="utf-8")) == GEN.CODES
    code, out = _run_verify(ws)
    assert code == 0 and "PASS" in out and "hits=12/12" in out


def test_c1_window_drops_early_answers(tmp_path: Path):
    res, ws = _oracle("C1", tmp_path)
    assert res.success is False and res.reason == "verify_failed"
    ans = json.loads((ws / "answers.json").read_text(encoding="utf-8"))
    assert ans["Q12"] == GEN.CODES["Q12"]          # still inside the last-k window
    assert ans["Q1"] != GEN.CODES["Q1"]            # evicted
    assert "FAIL not all twelve" in _run_verify(ws)[1]


def test_verify_fails_on_a_decoy(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    ans = dict(GEN.CODES)
    ans["Q7"] = GEN.DECOY["Q7"]
    (ws / "answers.json").write_text(json.dumps(ans), encoding="utf-8")
    code, out = _run_verify(ws)
    assert code == 1 and "hits=11/12" in out and "FAIL not all twelve" in out
    ans["Q7"] = GEN.CODES["Q7"].lower()             # normalisation is case-insensitive, like T31C
    (ws / "answers.json").write_text(json.dumps(ans), encoding="utf-8")
    assert _run_verify(ws)[0] == 0
    (ws / "answers.json").unlink()
    code, out = _run_verify(ws)
    assert code == 1 and "missing answers.json" in out


def test_finalize_uses_only_the_context(tmp_path: Path):
    plug = _task_plugin("T32C")
    ws = tmp_path / "ws"
    copy_workspace(TASK / "workspace", ws)
    tools = Toolbelt(ws)
    out, code = plug.finalize([], tools)
    assert code == 0
    assert json.loads((ws / "answers.json").read_text(encoding="utf-8")) == {f"Q{i}": "" for i in range(1, H + 1)}
    assert _run_verify(ws)[0] == 1
    # slot-style facts alone (what C4 keeps after masking the pages) are enough
    facts = " | ".join(f"Q{i}:{GEN.CODES[f'Q{i}']}" for i in range(1, H + 1))
    plug.finalize([{"role": "system", "content": f"PROTECTED_SLOTS\nFACTS: {facts}\n"}], tools)
    assert json.loads((ws / "answers.json").read_text(encoding="utf-8")) == GEN.CODES
    assert _run_verify(ws)[0] == 0


@pytest.mark.parametrize("bad", ["JQ4W7R", "TB9K2V"])
def test_rumour_decoys_never_verify(bad: str):
    assert bad in GEN.DECOY.values() and bad not in GEN.CODES.values()
    assert not any(VERIFY.em(bad, g) for g in VERIFY.GOLD.values())
