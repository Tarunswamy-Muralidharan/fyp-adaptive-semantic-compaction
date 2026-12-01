"""eval/page_dataset.py on synthetic traces: label correctness, pre-loop flag, leakage guard.

No network, no LLM, no real trajectory. Every fixture is a tmp_path run directory with a
workspace of small files plus a hand-written workspace/.trace.jsonl, so the expected label is
computable by hand from the read sequence.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval import page_dataset as pd  # noqa: E402


# --- fixtures ------------------------------------------------------------------------------
def make_run(tmp_path: Path, steps: list[dict], files: dict[str, str] | None = None,
             name: str = "TSYN_C4_llm_s0_20260915T120000Z", task: str = "TSYN",
             success: bool = True) -> tuple[Path, dict]:
    """A run directory: workspace files + .trace.jsonl + result.json."""
    run = tmp_path / name
    ws = run / "workspace"
    ws.mkdir(parents=True, exist_ok=True)
    for rel, body in (files or {}).items():
        p = ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    (ws / ".trace.jsonl").write_text(
        "\n".join(json.dumps(s) for s in steps) + "\n", encoding="utf-8")
    result = {"task_id": task, "condition": "C4", "success": success, "model": "codestral-latest",
              "slots": {"facts": []}, "steps": len(steps)}
    (run / "result.json").write_text(json.dumps(result), encoding="utf-8")
    return run, result


def read_step(path: str, offset: int = 1, limit: int = 200) -> dict:
    return {"tool": "read_file", "hint": path, "exit": 0,
            "args": {"path": path, "offset": offset, "limit": limit}}


def write_step(path: str) -> dict:
    return {"tool": "write_file", "hint": path, "exit": 0, "args": {"path": path, "content": "x"}}


CORPUS = {f"c{i:02d}.md": f"page {i}\n" + ("filler line\n" * 5) for i in range(1, 9)}


def build(tmp_path: Path, steps: list[dict], **kw):
    run, result = make_run(tmp_path, steps, files=CORPUS, **kw)
    return pd.episode_rows(run, result, arm="synthetic")


# --- label correctness ----------------------------------------------------------------------
def test_no_reread_means_all_negative(tmp_path: Path):
    rows = build(tmp_path, [read_step(f"c{i:02d}.md") for i in range(1, 9)])
    assert len(rows) == 8
    assert [r["labels"]["obs_k4"] for r in rows] == [0] * 8
    assert all(r["pre_loop"]["obs_k4"] for r in rows), "no miss -> every row is pre-loop"


def test_reread_inside_window_is_a_hit_not_a_label(tmp_path: Path):
    # c01 re-read while still inside an LRU(4) window -> a HIT, so the first read is negative.
    steps = [read_step("c01.md"), read_step("c02.md"), read_step("c03.md"), read_step("c01.md")]
    rows = build(tmp_path, steps)
    assert [r["labels"]["obs_k4"] for r in rows] == [0, 0, 0, 0]
    # ... but under LRU(2) c01 has been evicted by the time it is requested again.
    assert [r["labels"]["obs_k2"] for r in rows] == [1, 0, 0, 0]


def test_reread_after_eviction_labels_the_evicted_read(tmp_path: Path):
    # c01 read at step 0, pushed out by c02..c05, then re-read at step 5 -> step 0 is positive.
    paths = ["c01.md", "c02.md", "c03.md", "c04.md", "c05.md", "c01.md"]
    rows = build(tmp_path, [read_step(p) for p in paths])
    assert [r["labels"]["obs_k4"] for r in rows] == [1, 0, 0, 0, 0, 0]
    assert [r["path"] for r in rows] == paths


def test_only_the_last_read_before_the_miss_is_labelled(tmp_path: Path):
    # c01 is read at 0 and again at 1 (a hit), evicted, then missed at 6.
    # The read that was EVICTED is the one at step 1, so step 0 stays negative.
    paths = ["c01.md", "c01.md", "c02.md", "c03.md", "c04.md", "c05.md", "c01.md"]
    rows = build(tmp_path, [read_step(p) for p in paths])
    assert [r["labels"]["obs_k4"] for r in rows] == [0, 1, 0, 0, 0, 0, 0]


def test_pages_are_keyed_by_offset(tmp_path: Path):
    # two different pages of the SAME file are different pages
    steps = [read_step("c01.md", 1), read_step("c01.md", 201), read_step("c02.md"),
             read_step("c03.md"), read_step("c04.md"), read_step("c01.md", 1)]
    rows = build(tmp_path, steps)
    assert [r["labels"]["obs_k4"] for r in rows] == [1, 0, 0, 0, 0, 0]


def test_non_read_observations_occupy_window_slots(tmp_path: Path):
    # list_dir steps fill the LRU under the `obs` scheme but not under `rf`
    steps = [read_step("c01.md")] + [{"tool": "list_dir", "hint": f"d{i}", "exit": 0,
                                      "args": {"path": f"d{i}"}} for i in range(1, 5)] + [read_step("c01.md")]
    rows = build(tmp_path, steps)
    assert rows[0]["labels"]["obs_k4"] == 1, "four list_dir observations evict c01"
    assert rows[0]["labels"]["rf_k4"] == 0, "read_file-only sequence keeps c01 cached"


# --- pre-loop flag --------------------------------------------------------------------------
def test_pre_loop_flag_cuts_at_the_first_non_compulsory_miss(tmp_path: Path):
    paths = ["c01.md", "c02.md", "c03.md", "c04.md", "c05.md", "c01.md", "c06.md", "c02.md"]
    rows = build(tmp_path, [read_step(p) for p in paths])
    first_miss_step = 5  # the re-read of c01
    assert [r["pre_loop"]["obs_k4"] for r in rows] == [s < first_miss_step for s in range(len(paths))]
    assert rows[0]["labels"]["obs_k4"] == 1 and rows[0]["pre_loop"]["obs_k4"]
    # the row that is itself the first miss is not pre-loop
    assert not rows[first_miss_step]["pre_loop"]["obs_k4"]


def test_pre_loop_is_everything_when_no_miss_occurs(tmp_path: Path):
    rows = build(tmp_path, [read_step(f"c{i:02d}.md") for i in range(1, 5)] * 1)
    assert all(r["pre_loop"][k] for r in rows for k in r["pre_loop"])


# --- features -------------------------------------------------------------------------------
def test_feature_values_are_prefix_only_counters(tmp_path: Path):
    steps = [read_step("c01.md"), write_step("out.json"), read_step("c02.md"), read_step("c01.md")]
    rows = build(tmp_path, steps)
    f0, f1, f2 = (r["features"] for r in rows)
    assert f0["page_index"] == 0 and f0["pages_read_so_far"] == 0 and f0["distinct_paths_so_far"] == 0
    assert f0["path_read_before"] == 0
    assert f1["page_index"] == 1 and f1["pages_read_so_far"] == 1 and f1["distinct_paths_so_far"] == 1
    assert f1["steps_since_write"] == 1, "one trace step after the write at step 1"
    assert f2["path_read_before"] == 1, "c01.md was read at step 0"
    assert set(pd.FEATURES) == set(f0)


def test_task_named_flag(tmp_path: Path):
    files = dict(CORPUS)
    files.update({"questions.md": "q\n", "README.md": "r\n", "target.py": "x = 1\n"})
    run, result = make_run(tmp_path, [read_step("questions.md"), read_step("README.md"),
                                      read_step("target.py"), read_step("c01.md")], files=files)
    rows = pd.episode_rows(run, result, arm="synthetic")
    assert [r["features"]["is_task_named"] for r in rows] == [1, 1, 1, 0]


def test_written_paths_are_flagged_not_silently_used(tmp_path: Path):
    files = dict(CORPUS)
    files["notes.md"] = "note\n"
    run, result = make_run(tmp_path, [read_step("notes.md"), write_step("notes.md")], files=files)
    rows = pd.episode_rows(run, result, arm="synthetic")
    assert rows[0]["path_written_in_episode"] is True, (
        "re-executing a read of a file the episode later wrote returns the FINAL content; "
        "such rows must be flagged so the fit can drop them")


# --- leakage guard --------------------------------------------------------------------------
LATER_STEP_MUTATIONS = {
    "append reads": lambda s: s + [read_step("c07.md"), read_step("c08.md")],
    "append re-read": lambda s: s + [read_step("c01.md")],
    "append write": lambda s: s + [write_step("later.json")],
    "truncate tail": lambda s: s[:-1],
    "swap the last two steps": lambda s: s[:-2] + [s[-1], s[-2]],
    "replace the last read": lambda s: s[:-1] + [read_step("c08.md", 401)],
    "append a failing read": lambda s: s + [{"tool": "read_file", "hint": "gone.md", "exit": 1,
                                             "args": {"path": "gone.md", "offset": 1, "limit": 200}}],
}


@pytest.mark.parametrize("mutation", sorted(LATER_STEP_MUTATIONS))
def test_no_feature_changes_when_later_steps_change(tmp_path: Path, mutation: str):
    """The core guard: features of row i may not move when steps AFTER row i are altered."""
    base_steps = [read_step("c01.md"), read_step("c02.md"), write_step("out.json"),
                  read_step("c03.md"), read_step("c04.md"), read_step("c05.md")]
    keep = len(base_steps) - 2  # rows whose step index is strictly below every mutated step

    base_rows = build(tmp_path / "base", base_steps)
    mut_rows = build(tmp_path / "mut", LATER_STEP_MUTATIONS[mutation](base_steps))

    base_head = [r for r in base_rows if r["step"] < keep]
    mut_head = [r for r in mut_rows if r["step"] < keep]
    assert base_head and len(base_head) == len(mut_head)
    for b, m in zip(base_head, mut_head):
        assert b["step"] == m["step"]
        assert b["features"] == m["features"], (
            f"feature leakage under '{mutation}' at step {b['step']}: {b['features']} != {m['features']}")
        assert b["router_class"] == m["router_class"]


def test_labels_do_depend_on_later_steps(tmp_path: Path):
    """Sanity twin of the guard: the LABEL is supposed to look forward, the features are not."""
    base_steps = [read_step("c01.md"), read_step("c02.md"), read_step("c03.md"),
                  read_step("c04.md"), read_step("c05.md")]
    base_rows = build(tmp_path / "a", base_steps)
    mut_rows = build(tmp_path / "b", base_steps + [read_step("c01.md")])
    assert base_rows[0]["labels"]["obs_k4"] == 0
    assert mut_rows[0]["labels"]["obs_k4"] == 1
    assert base_rows[0]["features"] == mut_rows[0]["features"]


# --- helpers used by the builder --------------------------------------------------------------
def test_noncompulsory_labels_matches_hand_worked_sequence():
    pages = ["a", "b", "c", "d", "e", "a", "b"]
    lab, first = pd.noncompulsory_labels(pages, 4)
    assert lab == [1, 1, 0, 0, 0, 0, 0]
    assert first == 5
    lab8, first8 = pd.noncompulsory_labels(pages, 8)
    assert lab8 == [0] * 7 and first8 is None


V2_DUMP = "Every reply must be a tool call. Copy that string into the required output file."


def test_prompt_boundary_rule_and_dump_check():
    assert pd.run_stamp("T31C_C4_llm_s0_20260916T065525Z") == "20260916T065525Z"
    assert pd.run_stamp("no_stamp_here") == ""
    assert pd.PROMPT_V2_MIN_STAMP < "20260915T050454Z"
    assert pd.prompt_v2_from_dump(V2_DUMP) is True
    assert pd.prompt_v2_from_dump(V2_DUMP + " Write ticket.json when the seal count is 12") is False
    assert pd.prompt_v2_from_dump(V2_DUMP + " You may write: PROGRESS: found-request-id") is False


def test_dump_check_requires_the_v2_only_literal_not_just_absent_old_ones():
    """A third prompt version that merely dropped the old literals must NOT pass as v2."""
    unknown_prompt = "You are a helpful agent. Finish the task and stop."
    assert not any(lit in unknown_prompt for lit in pd.OLD_PROMPT_LITERALS)
    assert pd.prompt_v2_from_dump(unknown_prompt) is False
    assert pd.V2_ONLY_LITERAL in V2_DUMP and pd.prompt_v2_from_dump(V2_DUMP) is True


# --- boundary check honesty -------------------------------------------------------------------
def test_boundary_check_with_no_excluded_dumps_is_labelled_confirmatory_only():
    """The live case: all dumps sit on the selected side, so agreement is arithmetically forced."""
    check = {"dumps_checked": 42, "dumps_agree": 42, "dumps_disagree": 0,
             "dumps_selected_side": 42, "dumps_excluded_side": 0,
             "trivial_select_all_agree": 42, "trivial_select_none_agree": 0}
    v = pd.boundary_check_verdict(check)
    assert v["discriminative"] is False
    assert v["status"] == ("confirmatory only - 0 excluded runs carry a dump, so the check has "
                           "no discriminative power")
    assert v["agreement_beats_trivial_rule"] is False, (
        "42/42 is exactly what a rule selecting every codestral run scores")
    assert "EVERY codestral run would score 42/42" in v["trivial_rule_note"]
    assert "dump-verified" in v["reporting_requirement"]


def test_boundary_check_with_both_classes_populated_is_discriminative():
    check = {"dumps_checked": 10, "dumps_agree": 10, "dumps_disagree": 0,
             "dumps_selected_side": 6, "dumps_excluded_side": 4,
             "trivial_select_all_agree": 6, "trivial_select_none_agree": 4}
    v = pd.boundary_check_verdict(check)
    assert v["discriminative"] is True
    assert v["status"].startswith("discriminative - 6 selected and 4 excluded")
    assert v["agreement_beats_trivial_rule"] is True


def test_select_episodes_reports_class_sizes_and_verdict(tmp_path: Path, monkeypatch):
    """End-to-end on a 3-run synthetic corpus: one dump on each side of the boundary."""
    monkeypatch.setattr(pd, "ROOT", tmp_path)

    def make(name: str, dump: str | None):
        run = tmp_path / "trajectories" / name
        (run / "workspace").mkdir(parents=True, exist_ok=True)
        (run / "result.json").write_text(json.dumps(
            {"task_id": "TSYN", "condition": "C4", "success": True, "model": "codestral-latest"}),
            encoding="utf-8")
        (run / "workspace" / ".trace.jsonl").write_text("", encoding="utf-8")
        if dump is not None:
            (run / "workspace" / ".prompts.jsonl").write_text(
                json.dumps({"messages": [{"role": "system", "content": dump}]}) + "\n",
                encoding="utf-8")

    make("TSYN_C4_llm_s0_20260916T010000Z", V2_DUMP)                      # selected, dump
    make("TSYN_C4_llm_s1_20260914T010000Z", "write ticket.json please")   # excluded, dump
    make("TSYN_C4_llm_s2_20260916T020000Z", None)                         # selected, no dump

    _, check = pd.select_episodes()
    assert check["dumps_checked"] == 2
    assert check["dumps_selected_side"] == 1 and check["dumps_excluded_side"] == 1
    assert check["dumps_agree"] == 2 and check["dumps_disagree"] == 0
    assert check["selected_without_dump"] == 1 and check["excluded_with_dump"] == 1
    assert check["dumps_with_v2_only_literal"] == 1
    assert check["dumps_with_old_prompt_literal"] == 1
    assert check["discriminative"] is True
    assert check["trivial_select_all_agree"] == 1 and check["trivial_select_none_agree"] == 1
