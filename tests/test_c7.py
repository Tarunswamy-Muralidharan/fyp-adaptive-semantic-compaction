from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compactor.policies import Step, make_policy  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.slots import SlotStore  # noqa: E402


def _policy(undo: bool):
    cfg = load_config()
    a = cfg.setdefault("adaptive", {})
    a["k_raw"] = 2
    a["c7_undo"] = undo
    a["raw_tail_obs_only"] = undo
    a["c7_w"] = 2
    p = make_policy("C7", cfg, None)
    s = SlotStore()
    s.seed("g", "a", "r")
    st = p.init_state("sys", "task", s)
    return p, st


def _step(st, p, tool, path, i, big=True):
    out = ("line " * 400) if big else "wrote " + path
    st.steps.append(Step("x", tool, {"path": path, "offset": 1, "limit": 200}, out, 0, f"c{i}"))
    p.after_step(st, False)


def test_c7_off_never_changes_window():
    p, st = _policy(False)
    for i, path in enumerate(["a", "b", "c", "a", "b", "a"]):
        _step(st, p, "read_file", path, i)
    assert p.k_obs == p.k_raw
    assert not [e for e in st.compact_events if e["reason"] in {"miss_widen", "narrow", "nudge_widen"}]


def test_c7_miss_widens_and_pins():
    p, st = _policy(True)
    for i, path in enumerate(["a", "b", "c", "d"]):
        _step(st, p, "read_file", path, i)
    assert p.k_obs == 2
    _step(st, p, "read_file", "a", 10)  # a left the 2-observation window -> miss
    assert p.k_obs == 3
    ev = [e for e in st.compact_events if e["reason"] == "miss_widen"]
    assert ev and ev[-1]["path"] == "a"
    assert st.steps[-1].compacted is False


def test_c7_hit_inside_window_is_not_a_miss():
    p, st = _policy(True)
    for i, path in enumerate(["a", "b", "a"]):
        _step(st, p, "read_file", path, i)
    assert p.k_obs == 2
    assert not [e for e in st.compact_events if e["reason"] == "miss_widen"]


def test_c7_narrows_after_miss_free_actions():
    p, st = _policy(True)
    for i, path in enumerate(["a", "b", "c", "a"]):
        _step(st, p, "read_file", path, i)
    assert p.k_obs == 3
    _step(st, p, "write_file", "out", 20, big=False)
    _step(st, p, "write_file", "out", 21, big=False)
    assert p.k_obs == 2
    assert [e for e in st.compact_events if e["reason"] == "narrow"]


def test_c7_never_below_k_raw():
    p, st = _policy(True)
    for i in range(6):
        _step(st, p, "write_file", "out", i, big=False)
    assert p.k_obs == p.k_raw
