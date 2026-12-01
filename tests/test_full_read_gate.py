"""Opt-in code_harvest_full_read: certify a file only once every line was observed.

Default (flag off) behaviour must be unchanged: consts bind from any page.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.slots import SlotStore, _ranges_cover  # noqa: E402


def _page(path: str, a: int, b: int, n: int, body_lines: list[str]) -> str:
    header = f"{path} lines {a}-{b} of {n}\n"
    return header + "\n".join(f"{a + i}|{ln}" for i, ln in enumerate(body_lines))


def _store(full_read: bool) -> SlotStore:
    s = SlotStore()
    s.seed("set RATES", "target.py", "pytest green")
    s.code_harvest = True
    s.code_harvest_defs = False
    s.code_harvest_full_read = full_read
    return s


def test_ranges_cover():
    assert _ranges_cover([(1, 400)], 400)
    assert _ranges_cover([(801, 922), (1, 400), (401, 800)], 922)
    assert not _ranges_cover([(1, 400), (801, 922)], 922)
    assert not _ranges_cover([(2, 922)], 922)


def test_flag_off_binds_from_partial_page():
    s = _store(full_read=False)
    out = _page("refs/r01.py", 1, 3, 900, ["import math", "RATE_R01 = 137", "x = 1"])
    assert s.update_from_tool("read_file", {"path": "refs/r01.py", "offset": 1, "limit": 3}, out, 0)
    assert any(f.startswith("const:r01.py:RATE_R01") for f in s.facts)


def test_flag_on_defers_until_union_covers_file():
    s = _store(full_read=True)
    p1 = _page("refs/r01.py", 1, 3, 6, ["import math", "RATE_R01 = 137", "x = 1"])
    p2 = _page("refs/r01.py", 4, 6, 6, ["y = 2", "RATE_R01_PROPOSED = 999", "z = 3"])
    assert not s.update_from_tool("read_file", {"path": "refs/r01.py", "offset": 1, "limit": 3}, p1, 0)
    assert not any(f.startswith("const:r01.py:RATE_R01") for f in s.facts)
    assert s.partial_read_refusals == 1
    # second page completes the file -> everything seen on any page binds now
    assert s.update_from_tool("read_file", {"path": "refs/r01.py", "offset": 4, "limit": 3}, p2, 0)
    assert any(f.startswith("const:r01.py:RATE_R01") for f in s.facts)
    assert not s._pending_pages


def test_flag_on_full_single_page_binds_immediately():
    s = _store(full_read=True)
    out = _page("refs/r02.py", 1, 2, 2, ["RATE_R02 = 241", "end = 0"])
    assert s.update_from_tool("read_file", {"path": "refs/r02.py", "offset": 1, "limit": 2}, out, 0)
    assert any("RATE_R02" in f for f in s.facts)
    assert s.partial_read_refusals == 0


def test_flag_on_gap_between_pages_does_not_certify():
    s = _store(full_read=True)
    p1 = _page("refs/r03.py", 1, 2, 6, ["RATE_R03 = 359", "a = 0"])
    p3 = _page("refs/r03.py", 5, 6, 6, ["b = 0", "c = 0"])
    assert not s.update_from_tool("read_file", {"path": "refs/r03.py", "offset": 1, "limit": 2}, p1, 0)
    assert not s.update_from_tool("read_file", {"path": "refs/r03.py", "offset": 5, "limit": 2}, p3, 0)
    assert not any("RATE_R03" in f for f in s.facts)
    assert s.partial_read_refusals == 2


def test_policy_certifies_the_page_that_holds_the_constant():
    """v3: deferred flush must not certify the last page for page-1 constants."""
    from compactor.policies import Step, make_policy
    from harness.env import load_config

    p = make_policy("C4", load_config(), None)
    s = _store(full_read=True)
    st = p.init_state("sys", "task", s)
    pages = [
        (1, 3, ["import math", "RATE_R01 = 137", "x = 1"]),
        (4, 6, ["def _a():", "    return 1", ""]),
        (7, 9, ["def _b():", "    return 2", ""]),
    ]
    for i, (a, b, body) in enumerate(pages):
        args = {"path": "refs/r01.py", "offset": a, "limit": 3}
        out = _page("refs/r01.py", a, b, 9, body)
        st.steps.append(Step("x", "read_file", args, out, 0, f"c{i}"))
        progressed = s.update_from_tool("read_file", args, out, 0)
        st.steps[-1].covered = bool(progressed)
        st.steps[-1].fact_keys = list(s.just_added)
        p.after_step(st, progressed)
    assert any("RATE_R01" in f for f in s.facts)
    first, mid, last = st.steps[0], st.steps[1], st.steps[2]
    assert first.covered and any(f.startswith("const:r01.py:RATE_R01") for f in first.fact_keys)
    assert not mid.covered
    assert not last.covered and not last.fact_keys
    reasons = [e.get("reason") for e in st.compact_events]
    assert "retroactive_cover" in reasons and "strict_const_attribution" in reasons
