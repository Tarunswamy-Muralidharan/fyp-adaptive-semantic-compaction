from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compactor.policies import Step, make_policy  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.slots import SlotStore  # noqa: E402


def _state(obs_only: bool):
    cfg = load_config()
    cfg.setdefault("adaptive", {})["raw_tail_obs_only"] = obs_only
    p = make_policy("C4", cfg, None)
    s = SlotStore()
    s.seed("g", "a", "r")
    st = p.init_state("sys", "task", s)
    seq = [("read_file", "p01"), ("write_file", "n"), ("read_file", "p02"), ("write_file", "n"), ("read_file", "p03"), ("write_file", "n")]
    for i, (t, path) in enumerate(seq):
        st.steps.append(Step("x", t, {"path": path}, "out " * 50, 0, f"c{i}"))
    return p, st


def test_default_tail_is_last_k_steps():
    p, st = _state(False)
    assert p._raw_cut(st) == len(st.steps) - p.k_raw


def test_obs_only_tail_keeps_last_k_observations():
    p, st = _state(True)
    cut = p._raw_cut(st)
    tail = st.steps[cut:]
    assert sum(1 for s in tail if s.tool_name == "read_file") == p.k_raw
    assert tail[0].tool_name == "read_file"
