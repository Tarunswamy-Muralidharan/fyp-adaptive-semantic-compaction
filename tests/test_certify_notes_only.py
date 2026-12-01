"""certify_notes_only: the corrected certificate (paper/journal/main.tex, sec:guarantee).

The shipped check looks for each credited value in the sketch together with the rendered notes. The
sketch itself lists the page's first 16 facts, so the shipped check cannot refuse such a page, even
when the value is nowhere in the notes. With the flag on, only the rendered notes count.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from compactor.policies import Step, make_policy
from harness.env import load_config
from harness.slots import SlotStore

PAGE = "QUESTION_ID=Q3\n" + "pad line\n" * 200 + "ANSWER=HN5T8C\n"


def _policy(flag=None):
    cfg = load_config()
    if flag is not None:
        cfg.setdefault("adaptive", {})["certify_notes_only"] = flag
    p = make_policy("C4", cfg, None)
    slots = SlotStore()
    slots.seed("g", "a", "r")
    return p, p.init_state("sys", "task", slots), slots


def _page(fact):
    step = Step("x", "read_file", {"path": "corpus/q03.md"}, PAGE, 0, "c1")
    step.covered = True
    step.fact_keys = [fact]
    return step


def test_flag_is_off_by_default():
    p, _, _ = _policy()
    assert p.certify_notes_only is False


def test_shipped_check_frees_a_page_whose_value_is_not_in_the_notes():
    p, st, slots = _policy(False)
    step = _page("Q3:HN5T8C")  # credited, but never added to the notes
    assert p._apply_sketch(step, slots, st) is True
    assert step.compacted


def test_notes_only_check_refuses_a_page_whose_value_is_not_in_the_notes():
    p, st, slots = _policy(True)
    step = _page("Q3:HN5T8C")
    assert p._apply_sketch(step, slots, st) is False
    assert step.tool_output == PAGE and not step.compacted


def test_notes_only_check_frees_a_page_whose_value_is_rendered():
    p, st, slots = _policy(True)
    slots._add_fact("Q3", "HN5T8C")
    step = _page("Q3:HN5T8C")
    assert p._apply_sketch(step, slots, st) is True
    assert step.compacted


def test_fact_beyond_the_render_cap_is_freed_only_by_the_shipped_check():
    for flag, freed in ((False, True), (True, False)):
        p, st, slots = _policy(flag)
        for i in range(64):  # values sort before HN5T8C, so CRITICAL_IDS shows them instead
            slots._add_fact(f"K{i:02d}", f"AAA{i:02d}")
        slots._add_fact("Q3", "HN5T8C")  # the 65th fact: held, but not rendered
        assert "HN5T8C" in slots.facts[-1] and "HN5T8C" not in slots.render()
        step = _page("Q3:HN5T8C")
        assert p._apply_sketch(step, slots, st) is freed


def test_notes_only_check_also_guards_the_redundant_cover_stub():
    p, st, slots = _policy(True)
    step = _page("Q3:HN5T8C")
    assert p._apply_redundant_stub(step, slots, st) is False
    slots._add_fact("Q3", "HN5T8C")
    assert p._apply_redundant_stub(step, slots, st) is True
