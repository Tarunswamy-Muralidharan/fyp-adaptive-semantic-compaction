"""Unit tests for bench/metrics/acon_grounding.py on a tiny synthetic ACONNQ workspace + trace.

No network, no LLM, no acon checkout needed: golds are passed in as an items dict; the ACON
normaliser copy is checked against ACON's eval_utils only when that checkout is importable.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.metrics import acon_grounding as ag  # noqa: E402

ITEM = "nq_multi8_test_9"
GOLDS = [["1981"], ["Tokyo"], ["Major General Clarence L. Tinker"], ["Cristela Alonzo"],
         ["Kris Kristofferson"], ["Atlanta", "Atlanta, Georgia"], ["Dome of the Rock"], ["1997"]]
QS = [f"question {i}?" for i in range(1, 9)]


def _corpus(i: int, body: str) -> str:
    return f"QUESTION_ID=Q{i}\nquery={QS[i - 1]}\n\nQUERY={QS[i - 1]}\n\nTITLE=T{i}\n{body}\n" + ("context_pad " * 5) + "\n"


def _make_run(tmp_path: Path, cond: str = "C4", stamp: str = "20260919T000000Z") -> Path:
    run = tmp_path / f"ACONNQ_{ITEM}_{cond}_llm_{stamp}"
    ws = run / "workspace"
    (ws / "corpus").mkdir(parents=True)
    (ws / "notes").mkdir()
    bodies = {
        1: "The series was last played in 1981, when the Dodgers beat the Yankees.",   # gold present, whole word
        2: "The next games are in Tokyo's new stadium.",                                  # gold only as substring (tokyos)
        3: "Named after Major General Clarence L. Tinker, who died in 1942.",             # gold present
        4: "Cristela Alonzo voices Cruz Ramirez.",                                        # gold present, page read hint-only
        5: "Kris Kristofferson wrote and first recorded it.",                             # gold present, page NEVER read
        6: "Set in Atlanta, Georgia. Filmed nearby.",                                     # gold present, page read twice
        7: "The Iron Dome is an air defense system.",                                     # gold absent from corpus
        8: "Russia joined the forum in 1997.",                                            # gold present, read with offset past it
    }
    for i, b in bodies.items():
        (ws / "corpus" / f"q{i:02d}.md").write_text(_corpus(i, b), encoding="utf-8")
    (ws / "questions.md").write_text(f"# ACON nq_multi_8 item {ITEM}\n\n" + "\n".join(f"- Q{i}: {q}" for i, q in enumerate(QS, 1)) + "\n",
                                     encoding="utf-8")
    (ws / "gold.json").write_text(json.dumps(GOLDS), encoding="utf-8")
    (ws / "notes" / "answers.txt").write_text("Q1=1981\n", encoding="utf-8")
    answers = {"Q1": "1981", "Q2": "Tokyo", "Q3": "Major General Clarence L. Tinker", "q4": "cristela alonzo",
               "Q5": "Kris Kristofferson", "Q6": "the Atlanta", "Q7": "Al-Aqsa Mosque", "Q8": "1997"}
    (ws / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
    rows = [
        {"tool": "read_file", "hint": "questions.md", "exit": 0, "args": {"path": "questions.md"}, "pt": 1, "est": 1},
        {"tool": "read_file", "hint": "corpus/q01.md", "exit": 0, "args": {"path": "corpus/q01.md", "offset": 1, "limit": 200}},
        {"tool": "write_file", "hint": "notes/answers.txt", "exit": 0, "args": {"path": "notes/answers.txt", "content": "Q1=1981"}},
        {"tool": "read_file", "hint": "corpus/q02.md", "exit": 0, "args": {"path": "corpus\\q02.md", "offset": 1, "limit": 200}},
        {"tool": "read_file", "hint": "corpus/q03.md", "exit": 0, "args": {"path": "corpus/q03.md", "offset": 1, "limit": 200}},
        {"tool": "read_file", "hint": "corpus/q04.md", "exit": 0},                                   # pre-2026-09 row: hint only
        {"tool": "read_file", "hint": "corpus/q06.md", "exit": 0, "args": {"path": "corpus/q06.md", "offset": 1, "limit": 200}},
        {"tool": "read_file", "hint": "corpus/q06.md", "exit": 0, "args": {"path": "corpus/q06.md", "offset": 1, "limit": 200}},  # reread
        {"tool": "read_file", "hint": "corpus/q07.md", "exit": 0, "args": {"path": "corpus/q07.md", "offset": 1, "limit": 200}},
        {"tool": "read_file", "hint": "corpus/q08.md", "exit": 0, "args": {"path": "corpus/q08.md", "offset": 8, "limit": 200}},  # past the gold
        {"tool": "read_file", "hint": "corpus/q09.md", "exit": 1, "args": {"path": "corpus/q09.md"}},                              # failed: ignored
        {"tool": "grep", "hint": "corpus", "exit": 0, "args": {"pattern": "forum", "path": "corpus", "max_matches": 80}},         # observes q08 gold line
        {"tool": "grep", "hint": "corpus/q05.md", "exit": 0},                                                                     # pattern unknown: unreplayed
        {"tool": "shell", "hint": "mkdir -p notes", "exit": 0},
        {"tool": "read_file", "hint": "notes/answers.txt", "exit": 0, "args": {"path": "notes/answers.txt"}},                    # own file: not evidence
        {"tool": "read_file", "hint": "gold.json", "exit": 0, "args": {"path": "gold.json"}},                                    # answer key: flagged
        {"tool": "nudge", "assistant": "..."},
        {"tool": "write_file", "hint": "answers.json", "exit": 0, "args": {"path": "answers.json", "content": "{}"}},
        {"tool": "finish", "hint": "", "exit": 0, "args": {"reason": "done"}},
    ]
    (ws / ".trace.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (run / "gold.json").write_text(json.dumps(GOLDS), encoding="utf-8")
    (run / "result.json").write_text(json.dumps({
        "task_id": "ACONNQ", "condition": cond, "seed": 0, "success": False, "reason": "verify_failed", "steps": 18,
        "peak_tokens": 4000, "total_tokens": 50000, "model": "stub-model", "acon_id": ITEM, "backend": "llm",
        "em": 0.75, "f1": 0.8, "hits": 6}), encoding="utf-8")
    return run


def test_normaliser_matches_acon_convention():
    assert ag._normalize_answer_copy("The Dome, of the Rock!") == "dome of rock"
    assert ag._exact_match_copy("the Atlanta", ["Atlanta", "Atlanta, Georgia"]) is True
    assert ag._exact_match_copy("Atlanta GA", ["Atlanta", "Atlanta, Georgia"]) is False
    assert ag._f1_max_copy("Atlanta Georgia", ["Atlanta", "Atlanta, Georgia"]) == 1.0
    if ag.SCORER_SOURCE == "acon_eval_utils":
        for s in ("The Dome, of the Rock!", "  Kris   Kristofferson ", "Tokyo's", "an A.B.C."):
            assert ag.normalize(s) == ag._normalize_answer_copy(s)
        assert ag.EXACT_MATCH("the Atlanta", ["Atlanta"]) == ag._exact_match_copy("the Atlanta", ["Atlanta"])


def test_contains_gold_whole_word_vs_loose():
    assert ag.contains_gold(ag.normalize("held in Tokyo in 2021"), ["Tokyo"])
    assert not ag.contains_gold(ag.normalize("Tokyo's stadium"), ["Tokyo"])
    assert ag.contains_gold(ag.normalize("Tokyo's stadium"), ["Tokyo"], loose=True)
    assert not ag.contains_gold(ag.normalize("born 19810"), ["1981"])
    assert ag.contains_gold(ag.normalize("born 19810"), ["1981"], loose=True)
    assert ag.contains_gold(ag.normalize("Atlanta, Georgia"), ["Atlanta", "Atlanta, Georgia"])
    assert not ag.contains_gold("", ["x"]) and not ag.contains_gold("x", [""])


def test_parse_run_name_and_tool_calls():
    m = ag.parse_run_name("ACONNQ_nq_multi8_test_1072_C7_llm_20260915T063405Z")
    assert m == {"acon_id": "nq_multi8_test_1072", "cond": "C7", "backend": "llm", "stamp": "20260915T063405Z"}
    assert ag.parse_run_name("T31C_C4_llm_s0_x") is None
    calls = ag.tool_calls([{"tool": "read_file", "hint": "corpus/q01.md", "exit": 0},
                           {"tool": "read_file", "args": {"path": "corpus\\q02.md", "offset": 3, "limit": 5}, "exit": 0},
                           {"tool": "grep", "hint": "corpus", "exit": 0}, {"tool": "nudge"}])
    assert calls[0]["path"] == "corpus/q01.md" and calls[0]["offset"] == 1 and calls[0]["limit"] == 200 and not calls[0]["args_known"]
    assert calls[1]["path"] == "corpus/q02.md" and calls[1]["offset"] == 3 and calls[1]["limit"] == 5 and calls[1]["args_known"]
    assert calls[2]["tool"] == "grep" and calls[2]["pattern"] is None and len(calls) == 3


def test_audit_run_fields(tmp_path: Path):
    run = _make_run(tmp_path)
    items = {ITEM: {"questions": QS, "golds": GOLDS}}
    row = ag.audit_run(run, items)
    assert row["status"] == "ok" and row["model"] == "stub-model" and row["condition"] == "C4" and row["acon_id"] == ITEM
    assert row["gold_source"] == "test.jsonl" and row["gold_mismatch"] is False and row["answers_status"] == "ok"
    q = {x["q"]: x for x in row["per_q"]}
    # correctness by ACON EM (Q4 read via the lower-case key, Q6 with an article, Q7 wrong)
    assert [q[f"Q{i}"]["correct"] for i in range(1, 9)] == [True, True, True, True, True, True, False, True]
    assert row["hits"] == 7 and row["item_em"] == 7 / 8 and row["em_matches_result"] is False   # result.json said 6
    # extractive ceiling
    assert q["Q1"]["gold_in_corpus"] and q["Q3"]["gold_in_corpus"] and q["Q5"]["gold_in_corpus"] and q["Q8"]["gold_in_corpus"]
    assert not q["Q2"]["gold_in_corpus"] and q["Q2"]["gold_in_corpus_loose"]      # "tokyos"
    assert not q["Q7"]["gold_in_corpus"] and not q["Q7"]["gold_in_corpus_loose"]
    assert row["n_gold_in_corpus"] == 6
    # observed text: Q5 never read (ungrounded), Q4 read by hint-only row (grounded), Q8 read past the gold line but grep saw it
    assert q["Q1"]["gold_in_obs"] and q["Q1"]["grounded_correct"]
    assert not q["Q5"]["gold_in_obs"] and q["Q5"]["ungrounded_correct"] and q["Q5"]["reads"] == 0
    assert q["Q4"]["gold_in_obs"] and q["Q4"]["gold_in_own_page_obs"] and q["Q4"]["reads"] == 1
    assert not q["Q8"]["gold_in_own_page_obs"] and q["Q8"]["gold_in_obs"] and q["Q8"]["grounded_correct"]
    assert not q["Q2"]["gold_in_obs"] and q["Q2"]["ungrounded_correct"]
    assert q["Q2"]["gold_in_obs_loose"] and not q["Q2"]["ungrounded_correct_loose"]      # "tokyos" counts loosely
    assert not q["Q5"]["gold_in_obs_loose"] and q["Q5"]["ungrounded_correct_loose"]       # never read: loose cannot help
    assert row["n_grounded_correct"] == 5 and row["n_ungrounded_correct"] == 2
    assert row["n_gold_in_obs_loose"] == row["n_gold_in_obs"] + 1 and row["n_ungrounded_correct_loose"] == 1
    # read accounting
    # 11 successful read_file rows (questions.md, 7 corpus pages incl. one reread, notes, gold.json); q09 failed
    assert row["n_reads"] == 11 and row["n_reads_without_args"] == 1 and row["evidence_reads"] == 8
    assert row["reads_per_q"] == 1.0 and row["rereads"] == 1 and q["Q6"]["reads"] == 2 and q["Q6"]["rereads"] == 1
    assert row["questions_read"] == 7 and row["n_distinct_pages"] == 10
    assert row["n_grep"] == 2 and row["replay"]["replayed_greps"] == 1 and row["replay"]["unreplayed_greps"] == 1
    assert row["n_shell"] == 1 and row["shell_commands"] == ["mkdir -p notes"]
    assert row["n_nonitem_reads"] == 2 and row["gold_file_read"] is True
    assert row["peak_tokens"] == 4000 and row["total_tokens"] == 50000 and row["steps"] == 18


def test_audit_run_falls_back_to_run_gold_and_questions_md(tmp_path: Path):
    run = _make_run(tmp_path, cond="C0")
    row = ag.audit_run(run, items={})
    assert row["gold_source"] == "run_gold.json" and row["hits"] == 7 and row["per_q"][0]["question"] == "question 1?"
    (run / "workspace" / "answers.json").write_text("not json", encoding="utf-8")
    row2 = ag.audit_run(run, items={})
    assert row2["answers_status"] == "invalid_json" and row2["hits"] == 0 and row2["n_ungrounded_correct"] == 0


def test_status_classes(tmp_path: Path):
    empty = tmp_path / "ACONNQ_nq_multi8_test_1_C0_llm_20260814T082500Z"
    (empty / "workspace" / "corpus").mkdir(parents=True)
    assert ag.audit_run(empty, {})["status"] == "empty"
    run = _make_run(tmp_path)
    (run / "result.json").unlink()
    assert ag.audit_run(run, {})["status"] == "no_result"
    run2 = _make_run(tmp_path, stamp="20260919T000001Z")
    (run2 / "workspace" / ".trace.jsonl").unlink()
    r2 = ag.audit_run(run2, {})
    assert r2["status"] == "no_trace" and r2["hits"] == 7 and r2["n_gold_in_obs"] == 0
    assert ag.aggregate([r2]) == []          # excluded from aggregates


def test_aggregate_and_cli(tmp_path: Path, capsys):
    items = {ITEM: {"questions": QS, "golds": GOLDS}}
    r1 = ag.audit_run(_make_run(tmp_path, "C4", "20260919T000000Z"), items)
    r2 = ag.audit_run(_make_run(tmp_path, "C4", "20260919T000001Z"), items)
    r3 = ag.audit_run(_make_run(tmp_path, "C0", "20260919T000002Z"), items)
    agg = ag.aggregate([r1, r2, r3])
    assert [(a["model"], a["condition"], a["n_runs"]) for a in agg] == [("stub-model", "C0", 1), ("stub-model", "C4", 2)]
    a = agg[1]
    assert a["n_questions"] == 16 and a["mean_item_em"] == 7 / 8 and a["extractive_ceiling"] == 6 / 8
    assert a["n_correct"] == 14 and a["n_ungrounded_correct"] == 4 and a["ungrounded_share_of_correct"] == 4 / 14
    assert a["n_ungrounded_correct_loose"] == 2 and a["mean_gold_in_obs_loose"] == a["mean_gold_in_obs"] + 1 / 8
    assert a["grounded_correct_rate"] == 5 / 8 and a["mean_evidence_reads"] == 8 and a["mean_rereads"] == 1
    assert a["n_item_passes"] == 0 and a["n_runs_gold_file_read"] == 2 and a["n_runs_em_mismatch"] == 2
    out = tmp_path / "g.json"
    md = tmp_path / "g.md"
    acon_test = tmp_path / "test.jsonl"
    acon_test.write_text(json.dumps({"id": ITEM, "question": "; ".join(QS), "answer": GOLDS}) + "\n", encoding="utf-8")
    assert ag.main([str(tmp_path / "ACONNQ_*"), "--out", str(out), "--md", str(md), "--acon-test", str(acon_test),
                    "--analysis-dir", str(tmp_path)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["n_runs"] == 3 and data["n_ok"] == 3 and data["acon_items_loaded"] == 1
    assert data["rows"][0]["gold_source"] == "test.jsonl"
    text = md.read_text(encoding="utf-8")
    assert "| stub-model | C4 | 2 |" in text and "Aggregate per (model, condition)" in text
    assert "stub-model" in capsys.readouterr().out
