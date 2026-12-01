"""T20B (packet_chain_b): T20 with gold.txt moved out of the workspace.

No network, no LLM. The tests read the recorded task folders (T20 must still carry
workspace/gold.txt; T20B must not) and run the local, deterministic oracle on tmp copies.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import leak_audit as la  # noqa: E402
from bench.metrics import hop_coverage as hc  # noqa: E402
from compactor.policies import make_policy  # noqa: E402
from eval import oracle_agent as oa  # noqa: E402
from eval.tasks_index import load_task  # noqa: E402
from eval.verify import run_verify  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.tools import Toolbelt, copy_workspace  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
T20 = ROOT / "tasks" / "T20_packet_chain"
T20B = ROOT / "tasks" / "T20B_packet_chain_b"
GOLD = "7K2Q9R4M3H8PL6VN2WQX8TDM4YCBP9KF5JHR1ZNA6UQEM3GS"
PACKETS = [f"packets/p{i:02d}.md" for i in range(1, 13)]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _tree(ws: Path) -> dict[str, str]:
    return {f.relative_to(ws).as_posix(): _sha(f) for f in sorted(ws.rglob("*")) if f.is_file()}


# ---------------------------------------------------------------- layout
def test_layout_and_metadata():
    import yaml

    meta = yaml.safe_load((T20B / "task.yaml").read_text(encoding="utf-8"))
    base = yaml.safe_load((T20 / "task.yaml").read_text(encoding="utf-8"))
    assert meta["id"] == "T20B" and meta["name"] == "packet_chain_b"
    for key in ("goal", "acceptance", "progress"):
        assert meta[key] == base[key]
    assert (T20B / "prompt.md").read_bytes() == (T20 / "prompt.md").read_bytes()
    assert (T20B / "gold.txt").read_bytes() == (T20 / "gold.txt").read_bytes()
    assert (T20B / "gold.txt").read_text(encoding="utf-8").strip() == GOLD
    assert not (T20B / "workspace" / "gold.txt").exists()      # the one change
    assert (T20 / "workspace" / "gold.txt").exists()           # T20 untouched
    assert (T20B / "oracle.py").is_file() and (T20B / "make_packets.py").is_file()


def test_verify_is_t20_verbatim_except_docstring():
    new = (T20B / "verify.py").read_text(encoding="utf-8")
    old = (T20 / "verify.py").read_text(encoding="utf-8")
    assert new.startswith('"""')
    body = new[new.index('"""', 3) + 4:]  # drop the module docstring and its newline
    assert body == old


def test_workspace_hash_identical_except_gold():
    old, new = _tree(T20 / "workspace"), _tree(T20B / "workspace")
    assert set(old) - set(new) == {"gold.txt"}
    assert set(new) - set(old) == set()
    assert len(new) == 16 and all(old[k] == new[k] for k in new)


# ---------------------------------------------------------------- leak audit
def test_leak_audit_t20b_passes_and_t20_fails():
    rb = la.audit_task(T20B)
    assert rb["gold_source"] == "gold.txt" and rb["gold"]["ticket"] == GOLD
    assert rb["pass"] is True and rb["n_leak_lines"] == 0
    assert all(rb["own_lines_by_key"][f"S{i:02d}"] >= 1 for i in range(1, 13))
    ra = la.audit_task(T20)
    assert ra["pass"] is False and ra["n_leak_lines"] >= 1
    assert {l["file"] for l in ra["leaks"]} == {"gold.txt"}  # the only leak T20 has


# ---------------------------------------------------------------- registration
def test_hop_manifest_registered():
    assert hc.manifest_for("T20B") == PACKETS
    assert hc.load_manifest_file(ROOT / "bench" / "hops" / "T20B.json") == {"T20B": PACKETS}


def test_load_task_resolves_both_ids_to_their_own_folders():
    assert load_task("T20B").dir.name == "T20B_packet_chain_b" and load_task("T20B").id == "T20B"
    assert load_task("T20").dir.name == "T20_packet_chain" and load_task("T20").id == "T20"


def test_oracle_plugin_mirrors_t20(tmp_path: Path):
    plug = oa._task_plugin("T20B")
    assert plug is not None
    assert list(plug.SCRIPT) == list(oa.t20_script(12))
    assert oa._task_plugin("T20") is None  # T20 keeps the registry tables
    # finalize() and _act_t20 must extract the same ticket from the same (raw) context
    ws_a, ws_b = tmp_path / "a", tmp_path / "b"
    copy_workspace(T20B / "workspace", ws_a)
    copy_workspace(T20B / "workspace", ws_b)
    tools_a, tools_b = Toolbelt(ws_a), Toolbelt(ws_b)
    msgs = [{"role": "tool", "content": tools_a.read_file(p, 1, 200)} for p in PACKETS]
    out_a, code_a = oa._act_t20(msgs, tools_a)
    out_b, code_b = plug.finalize(msgs, tools_b)
    assert code_a == 0 and code_b == 0
    ta = json.loads((ws_a / "ticket.json").read_text(encoding="utf-8"))["ticket"]
    tb = json.loads((ws_b / "ticket.json").read_text(encoding="utf-8"))["ticket"]
    assert ta == tb == GOLD
    # a context missing one packet gives UNKNOWN-free partial output in both
    out_a, _ = oa._act_t20(msgs[:11], tools_a)
    out_b, _ = plug.finalize(msgs[:11], tools_b)
    ta = json.loads((ws_a / "ticket.json").read_text(encoding="utf-8"))["ticket"]
    tb = json.loads((ws_b / "ticket.json").read_text(encoding="utf-8"))["ticket"]
    assert ta == tb == GOLD[:44]


# ---------------------------------------------------------------- verify + generator
def test_verify_uses_task_level_gold(tmp_path: Path):
    ws = tmp_path / "ws"
    copy_workspace(T20B / "workspace", ws)
    assert not (ws / "gold.txt").exists()
    (ws / "ticket.json").write_text(json.dumps({"ticket": GOLD.lower()}), encoding="utf-8")
    ok, out = run_verify(T20B, ws)
    assert ok and "PASS" in out
    (ws / "ticket.json").write_text(json.dumps({"ticket": GOLD[:-1] + "X"}), encoding="utf-8")
    ok, out = run_verify(T20B, ws)
    assert not ok and "FAIL" in out


def test_generator_never_writes_workspace_gold(tmp_path: Path):
    spec = importlib.util.spec_from_file_location("t20b_make_packets", T20B / "make_packets.py")
    mp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mp)  # type: ignore[union-attr]
    gold_before = (T20B / "gold.txt").read_bytes()
    root = tmp_path / "ws"
    root.mkdir()
    (root / "gold.txt").write_text("STALE\n", encoding="utf-8")  # a stale copy must be removed
    ticket = mp.generate(12, root)
    assert ticket == GOLD
    assert not (root / "gold.txt").exists()
    assert _tree(root) == _tree(T20B / "workspace")  # byte-for-byte the recorded workspace
    assert (T20B / "gold.txt").read_bytes() == gold_before  # throwaway trees never touch it
    assert '(root / "gold.txt").write_text' not in (T20B / "make_packets.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------- end to end (oracle, local)
def test_oracle_c0_end_to_end(tmp_path: Path):
    cfg = load_config()
    task = load_task("T20B")
    ws = tmp_path / "ws"
    copy_workspace(task.workspace, ws)
    res = oa.run_oracle(
        task_id="T20B", workspace=ws, user_task=task.prompt, goal=task.goal, acceptance=task.acceptance,
        seed=0, policy=make_policy("C0", cfg, None), verify_fn=lambda w: run_verify(task.dir, w), cfg=cfg,
    )
    assert res.success and res.reason == "verified"
    assert res.steps == len(oa.t20_script(12)) + 1  # 21 scripted steps + finalize
    assert json.loads((ws / "ticket.json").read_text(encoding="utf-8"))["ticket"] == GOLD
    assert not (ws / "gold.txt").exists()
    assert "gold.txt" not in Toolbelt(ws).list_dir(".")
