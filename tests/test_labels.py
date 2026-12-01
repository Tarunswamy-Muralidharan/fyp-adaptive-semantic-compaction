"""Unit tests for bench/labels.py on synthetic result.json + .trace.jsonl fixtures (no model, no I/O beyond tmp_path)."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import labels  # noqa: E402


def _result(task="T31C", success=False, reason="verify_failed", facts=None, tool_trace=None, **extra):
    r = {
        "task_id": task, "condition": "C4", "seed": 0, "success": success, "reason": reason, "steps": 10,
        "peak_tokens": 100, "total_tokens": 1000, "model": "codestral-latest", "backend": "llm",
        "slots": {"facts": list(facts or [])}, "tool_trace": list(tool_trace or []),
    }
    r.update(extra)
    return r


def _read(path, offset=1, assistant=""):
    return {"tool": "read_file", "hint": path, "exit": 0, "args": {"path": path, "offset": offset, "limit": 200},
            "assistant": assistant, "pt": 100, "est": 90}


def _write(path="notes/answers.txt", assistant=""):
    return {"tool": "write_file", "hint": path, "exit": 0, "args": {"path": path, "content": "x"}, "assistant": assistant}


def _nudge():
    return {"tool": "nudge", "assistant": "I will now read the file.", "pt": 10, "est": 9}


def _evidence_rows(n=8):
    rows = [_read("questions.md")]
    for i in range(1, n + 1):
        rows += [_read(f"clues/c{i:02d}.md"), _read(f"evidence/e{i:02d}.md"), _write()]
    return rows


Q8 = [f"Q{i}:ABC{i}" for i in range(1, 9)] + [f"Q{i}.next:evidence/e{i:02d}.md" for i in range(1, 9)]


def _run_dir(tmp_path, name, result, rows=None):
    d = tmp_path / name
    (d / "workspace").mkdir(parents=True)
    (d / "result.json").write_text(json.dumps(result), encoding="utf-8")
    if rows is not None:
        (d / "workspace" / ".trace.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return d


# ---------------------------------------------------------------- one label per signature

def test_pass_beats_everything():
    rows = [_read("a.md")] * 6 + [_nudge()] * 5
    out = labels.label_result(_result(success=True, reason="llm_error:APIConnectionError:x+late_verify_pass"), rows)
    assert out["label"] == "PASS"
    assert out["signals"]["loop"] and out["signals"]["parrot"] and out["signals"]["transport"]


def test_transport_markers():
    for reason in ("llm_error:APIConnectionError:Connection error.", "llm_error:RateLimitError:Error code: 429",
                   "x 429 y", "llm_error:APITimeoutError:Request timed out."):
        assert labels.label_result(_result(reason=reason), _evidence_rows()) ["label"] == "TRANSPORT"


def test_loop_by_reread_fraction():
    rows = [_read("questions.md"), _read("clues/c01.md"), _read("evidence/e01.md"),
            _read("clues/c01.md"), _read("evidence/e01.md"), _read("clues/c02.md")]  # 2/6 re-reads = 33%
    out = labels.label_result(_result(reason="max_steps"), rows)
    assert out["label"] == "LOOP"
    assert out["signals"]["n_rereads"] == 2 and out["signals"]["reread_frac"] == 0.3333


def test_loop_by_path_repeats_even_at_different_offsets():
    rows = [_read("big.log", offset=o) for o in (1, 201, 401, 601)] + [_read(f"f{i}.md") for i in range(10)]
    out = labels.label_result(_result(reason="watchdog_tokens"), rows)
    assert out["label"] == "LOOP" and out["signals"]["max_path_reads"] == 4 and out["signals"]["n_rereads"] == 0


def test_no_loop_below_min_reads():
    rows = [_read("a.md"), _read("a.md")]  # 50% but only 2 reads
    assert labels.signals(_result(), rows)["loop"] is False


def test_parrot_by_consecutive_nudges():
    rows = _evidence_rows() + [_nudge(), _nudge(), _nudge()]
    assert labels.label_result(_result(task="T31C", reason="max_steps", facts=Q8), rows)["label"] == "PARROT"
    rows2 = _evidence_rows() + [_nudge(), _nudge(), _read("clues/c01.md"), _nudge()]
    assert labels.signals(_result(), rows2)["nudge_run"] == 2


def test_parrot_by_prompt_literal_only_on_foreign_tasks():
    rows = _evidence_rows() + [_write(assistant="PROGRESS: found-request-id")]
    out = labels.label_result(_result(task="T22", reason="max_steps"), rows)
    assert out["label"] == "PARROT" and out["signals"]["literals"] == ["found-request-id"]
    rows_t20 = [_read("packets/p01.md", assistant="I will write ticket.json next")]
    assert labels.signals(_result(task="T20"), rows_t20)["literals"] == []
    rows_t22 = [_read("refs/r01.py", assistant="I will write ticket.json next")]
    assert labels.signals(_result(task="T22"), rows_t22)["literals"] == ["ticket.json"]


def test_parrot_by_fabricated_tool_row():
    rows = _evidence_rows() + [{"tool": "wrote notes/answers.txt (103 chars)", "hint": "", "exit": 0}]
    out = labels.label_result(_result(task="T31C", facts=Q8), rows)
    assert out["label"] == "PARROT" and out["signals"]["fabricated_rows"] == 1


def test_stop_early_needs_verify_failed_and_missing_hops():
    rows = _evidence_rows(4)
    out = labels.label_result(_result(task="T31C", facts=Q8[:4]), rows)
    assert out["label"] == "STOP_EARLY"
    assert out["signals"]["hops_read"] == 4 and out["signals"]["hops_required"] == 8
    # same trace under a cap: not the agent's decision, so RESOURCE
    assert labels.label_result(_result(task="T31C", reason="watchdog_tokens", facts=Q8[:4]), rows)["label"] == "RESOURCE"


def test_channel_when_all_facts_held():
    out = labels.label_result(_result(task="T31C", facts=Q8), _evidence_rows())
    assert out["label"] == "CHANNEL" and out["signals"]["facts_present"] == 8


def test_information_when_facts_missing():
    out = labels.label_result(_result(task="T30C", facts=Q8[:5]), [_read(f"corpus/q{i:02d}.md") for i in range(1, 9)])
    assert out["label"] == "INFORMATION" and out["signals"]["hops_read"] == 8


def test_t22_const_facts_ignore_legacy_variants():
    facts = ["const:target.py:RATES:[0, 0]"] + [f"const:r{i:02d}.py:RATE_R{i:02d}_LEGACY:9" for i in range(1, 9)]
    rows = [_read(f"refs/r{i:02d}.py") for i in range(1, 9)]
    assert labels.label_result(_result(task="T22", facts=facts), rows)["label"] == "INFORMATION"
    facts += [f"const:r{i:02d}.py:RATE_R{i:02d}:{100 + i}" for i in range(1, 9)]
    assert labels.label_result(_result(task="T22", facts=facts), rows)["label"] == "CHANNEL"


def test_t20_seal_facts_extension():
    facts = [f"p{i:02d}.md:AB{i:02d}" for i in range(1, 13)] + [f"p{i:02d}.md.next:p{i + 1:02d}.md" for i in range(1, 12)]
    rows = [_read(f"packets/p{i:02d}.md") for i in range(1, 13)]
    out = labels.label_result(_result(task="T20", facts=facts), rows)
    assert out["label"] == "CHANNEL" and out["signals"]["facts_present"] == 12 and out["signals"]["hops_read"] == 12


def test_resource_without_loop_and_other_residual():
    rows = [_read(f"pipeline/f{i}.py") for i in range(6)]
    assert labels.label_result(_result(task="T21", reason="max_steps"), rows)["label"] == "RESOURCE"
    assert labels.label_result(_result(task="T21", reason="cap_exceeded"), rows)["label"] == "RESOURCE"
    assert labels.label_result(_result(task="T21", reason="verify_failed"), rows)["label"] == "OTHER"


def test_precedence_order_is_documented_and_applied():
    # 2026-09-20: GRADED added before the OTHER residual (tasks whose verify.py returns a score,
    # not a verdict: a partial-credit ACON item is not a failure mode).
    assert labels.PRECEDENCE == ["PASS", "TRANSPORT", "LOOP", "PARROT", "STOP_EARLY", "CHANNEL",
                                 "INFORMATION", "RESOURCE", "GRADED", "OTHER"]
    # loop + parrot + missing hops + verify_failed -> LOOP wins
    rows = [_read("clues/c01.md")] * 5 + [_nudge()] * 3
    assert labels.label_result(_result(task="T31C"), rows)["label"] == "LOOP"
    # parrot + missing hops + verify_failed -> PARROT wins
    rows = _evidence_rows(3) + [_nudge()] * 3
    assert labels.label_result(_result(task="T31C"), rows)["label"] == "PARROT"
    # all facts but hops short -> STOP_EARLY before CHANNEL
    assert labels.label_result(_result(task="T31C", facts=Q8), _evidence_rows(2))["label"] == "STOP_EARLY"


# ---------------------------------------------------------------- artifact fallbacks

def test_old_trace_without_args_uses_hint_and_offset_one():
    rows = [{"tool": "read_file", "hint": "clues/c01.md", "exit": 0}] * 4
    s = labels.signals(_result(task="T31C"), rows)
    assert s["n_reads"] == 4 and s["max_path_reads"] == 4 and s["loop"] and s["reads_source"] == "trace"


def test_no_trace_falls_back_to_tool_trace_and_slots_facts():
    tt = ["read_file questions.md"] + [f"read_file evidence/e{i:02d}.md" for i in range(1, 9)] + ["nudge"] * 3
    r = _result(task="T31", tool_trace=tt)
    del r["slots"]
    r["slots_facts"] = Q8
    out = labels.label_result(r, None)
    assert out["signals"]["reads_source"] == "tool_trace" and out["signals"]["hops_read"] == 8
    assert out["signals"]["facts_present"] == 8 and out["signals"]["nudge_run"] == 3
    assert out["label"] == "PARROT"


def test_unknown_hops_cannot_stop_early():
    r = _result(task="T31C", facts=Q8[:3])
    out = labels.label_result(r, None)  # no trace, empty tool_trace
    assert out["signals"]["hops_read"] is None and out["label"] == "INFORMATION"


# ---------------------------------------------------------------- end to end on a synthetic trajectories/ tree

def test_label_all_and_report(tmp_path):
    root = tmp_path / "trajectories"
    _run_dir(root, "T31C_C4_llm_s0_A", _result(success=True, reason="verified"), _evidence_rows())
    _run_dir(root, "T31C_C4_llm_s0_B", _result(facts=Q8[:4]), _evidence_rows(4))
    _run_dir(root, "T22_C4_llm_s0_C", _result(task="T22", reason="max_steps"), [_read("refs/r01.py")] * 5)
    (root / "T31C_C4_llm_s0_NORESULT" / "workspace").mkdir(parents=True)  # skipped: no result.json
    (root / "stray.txt").write_text("x", encoding="utf-8")
    out_dir = tmp_path / "analysis"
    out_dir.mkdir()
    (out_dir / "knob_sweep_20260101T000000Z.json").write_text(json.dumps({"rows": [
        {"task": "T31C", "arm": "K4_shipped_kraw4", "run_dir": str(root / "T31C_C4_llm_s0_B")}]}), encoding="utf-8")

    rows = labels.label_all(root, labels.arm_map(out_dir))
    assert [r["run"] for r in rows] == ["T22_C4_llm_s0_C", "T31C_C4_llm_s0_A", "T31C_C4_llm_s0_B"]
    assert [r["label"] for r in rows] == ["LOOP", "PASS", "STOP_EARLY"]
    assert [r["arm"] for r in rows] == ["C4", "C4", "K4_shipped_kraw4"]

    assert labels.main(["--root", str(root), "--out", str(out_dir), "--stamp", "TEST"]) == 0
    payload = json.loads((out_dir / "failure_labels_TEST.json").read_text(encoding="utf-8"))
    assert payload["n_runs"] == 3 and payload["totals"] == {"LOOP": 1, "PASS": 1, "STOP_EARLY": 1}
    assert payload["precedence"] == labels.PRECEDENCE
    md = (out_dir / "FAILURE_LABELS.md").read_text(encoding="utf-8")
    assert "PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE" in md
    assert "| T31C | K4_shipped_kraw4 | llm | 1 |" in md
    # a second run never overwrites the table
    assert labels.main(["--root", str(root), "--out", str(out_dir), "--stamp", "TEST2"]) == 0
    assert (out_dir / "FAILURE_LABELS_TEST2.md").exists() and md == (out_dir / "FAILURE_LABELS.md").read_text(encoding="utf-8")
