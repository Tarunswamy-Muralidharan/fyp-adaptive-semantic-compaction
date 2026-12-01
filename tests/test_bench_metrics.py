"""Unit tests for bench/: hop-coverage manifests, the leak regex, and the parametric-floor scorer.

No network, no LLM: the scorer is exercised with a stub client. The two tests that touch
tasks/ read the recorded task folders only (T30/T31 must FAIL the audit, T30C/T31C must PASS).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import leak_audit as la  # noqa: E402
from bench.metrics import hop_coverage as hc  # noqa: E402
from bench.metrics import parametric_floor as pf  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- hop coverage: manifests
def test_manifest_families_and_unknown():
    assert hc.manifest_for("T30") == [f"corpus/q{i:02d}.md" for i in range(1, 9)]
    assert hc.manifest_for("T30C") == hc.manifest_for("T30") == hc.manifest_for("T30B")
    assert hc.manifest_for("T31C") == [f"evidence/e{i:02d}.md" for i in range(1, 9)]
    assert hc.manifest_for("T22") == [f"refs/r{i:02d}.py" for i in range(1, 9)]
    assert hc.manifest_for("T20") == [f"packets/p{i:02d}.md" for i in range(1, 13)]
    assert hc.manifest_for("T21") == []            # none required
    assert hc.manifest_for("T99") is None           # unknown, not the same as []
    assert hc.manifest_for("T98C", {"T98": ["a/x.md"]}) == ["a/x.md"]  # letter suffix -> base (T98 is unregistered; T32C is a real task since 2026-09-19)


def test_manifest_file_shapes(tmp_path: Path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"task": "T31C", "required": ["evidence\\e01.md", "./evidence/e02.md"]}), encoding="utf-8")
    assert hc.load_manifest_file(p) == {"T31C": ["evidence/e01.md", "evidence/e02.md"]}
    p.write_text(json.dumps(["x.md"]), encoding="utf-8")
    assert hc.load_manifest_file(p) == {"*": ["x.md"]}
    p.write_text(json.dumps({"T40": ["a.md"], "note": "ignored"}), encoding="utf-8")
    assert hc.load_manifest_file(p) == {"T40": ["a.md"]}


def _make_run(tmp_path: Path, task_id: str, reads: list[tuple[str, int, int]], files: dict[str, str],
              success: bool = True) -> Path:
    run = tmp_path / f"{task_id}_C4_llm_s0_20260918T000000Z"
    ws = run / "workspace"
    ws.mkdir(parents=True)
    for rel, body in files.items():
        fp = ws / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(body, encoding="utf-8")
    rows = [{"tool": "list_dir", "args": {"path": "."}, "exit": 0, "pt": 1, "est": 1}]
    for path, off, lim in reads:
        rows.append({"tool": "read_file", "args": {"path": path, "offset": off, "limit": lim}, "exit": 0, "pt": 1, "est": 1})
    rows.append({"tool": "read_file", "args": {"path": "evidence/e09.md"}, "exit": 1, "pt": 1, "est": 1})  # failed read: ignored
    (ws / ".trace.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (run / "result.json").write_text(json.dumps({"task_id": task_id, "condition": "C4", "seed": 0, "success": success,
                                                 "peak_tokens": 100, "total_tokens": 200}), encoding="utf-8")
    return run


def test_coverage_counts_reads_rereads_and_eof(tmp_path: Path):
    files = {f"evidence/e{i:02d}.md": "\n".join(f"line {j}" for j in range(1, 11)) for i in range(1, 9)}
    reads = [(f"evidence/e{i:02d}.md", 1, 200) for i in range(1, 7)]      # six files, whole file
    reads += [("evidence/e07.md", 1, 5), ("evidence/e07.md", 6, 5)]         # seventh in two halves -> EOF via union
    reads += [("evidence/e08.md", 1, 5)]                                     # eighth: first half only
    reads += [("evidence\\e01.md", 1, 200), ("clues/c01.md", 1, 200)]       # re-read (backslash path) + non-hop
    files["clues/c01.md"] = "clue"
    run = _make_run(tmp_path, "T31C", reads, files)
    row = hc.coverage_for_run(run)
    assert row["task_id"] == "T31C" and row["status"] == "ok"
    assert row["files_required"] == 8 and row["files_read"] == 8 and row["complete"] is True
    assert row["coverage"] == 1.0 and row["missing"] == []
    assert row["n_reads"] == 11 and row["n_distinct_pages"] == 9 and row["n_rereads"] == 2
    assert row["files_read_to_eof"] == 7 and row["not_to_eof"] == ["evidence/e08.md"]
    assert row["counted_pass"] is True


def test_coverage_incomplete_pass_is_not_counted(tmp_path: Path):
    files = {f"corpus/q{i:02d}.md": "a\nb\n" for i in range(1, 9)}
    run = _make_run(tmp_path, "T30B", [(f"corpus/q{i:02d}.md", 1, 200) for i in (1, 2, 3)], files, success=True)
    row = hc.coverage_for_run(run)
    assert row["files_read"] == 3 and row["coverage"] == 3 / 8 and row["complete"] is False
    assert row["missing"] == [f"corpus/q{i:02d}.md" for i in range(4, 9)]
    assert row["success"] is True and row["counted_pass"] is False


def test_coverage_truncated_read_counts_delivered_lines_only(tmp_path: Path, monkeypatch):
    import harness.tools as tools
    monkeypatch.setattr(tools, "MAX_READ_CHARS", 60)   # the clip happens on the re-executed read
    files = {"refs/r01.py": "\n".join("x" * 20 for _ in range(10))}
    run = _make_run(tmp_path, "T22", [("refs/r01.py", 1, 200)], files)
    row = hc.coverage_for_run(run)
    assert row["files_read"] == 1 and row["files_read_to_eof"] == 0 and row["not_to_eof"] == ["refs/r01.py"]


def test_coverage_old_trace_rows_use_hint(tmp_path: Path):
    """Pre-2026-09 rows are {tool, hint, exit}: hint is the path; they count with the default page."""
    run = tmp_path / "T20_C0_llm_s0_20260814T065531Z"
    ws = run / "workspace"
    (ws / "packets").mkdir(parents=True)
    for i in range(1, 13):
        (ws / "packets" / f"p{i:02d}.md").write_text("a\nb\n", encoding="utf-8")
    rows = [{"tool": "read_file", "hint": "brief/start.md", "exit": 0}]
    rows += [{"tool": "read_file", "hint": f"packets/p{i:02d}.md", "exit": 0} for i in range(1, 12)]
    rows += [{"tool": "read_file", "hint": "packets/p12.md", "exit": 1}]        # failed read does not count
    rows += [{"tool": "read_file", "hint": "", "exit": 0}]                       # no path at all: skipped
    (ws / ".trace.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    row = hc.coverage_for_run(run)
    assert row["task_id"] == "T20" and row["files_read"] == 11 and row["missing"] == ["packets/p12.md"]
    assert row["n_reads"] == 12 and row["n_reads_without_args"] == 12 and row["files_read_to_eof"] == 11


def test_coverage_no_manifest_and_no_trace(tmp_path: Path):
    run = tmp_path / "T99_C0_llm_s0_x"
    run.mkdir()
    row = hc.coverage_for_run(run)
    assert row["status"] == "no_manifest" and row["files_required"] is None and row["complete"] is None
    run2 = tmp_path / "T31C_C0_oracle_s0_x"
    (run2 / "workspace").mkdir(parents=True)
    row2 = hc.coverage_for_run(run2)
    assert row2["status"] == "no_trace" and row2["files_read"] == 0 and row2["complete"] is False
    assert "-/8" in hc.format_table([row2])


def test_hop_coverage_cli_writes_json(tmp_path: Path, capsys):
    files = {f"packets/p{i:02d}.md": "s\n" for i in range(1, 13)}
    run = _make_run(tmp_path, "T20", [(f"packets/p{i:02d}.md", 1, 200) for i in range(1, 13)], files)
    out = tmp_path / "hc.json"
    assert hc.main([str(tmp_path / "T20_*"), "--out", str(out), "--no-eof"]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["rows"][0]["run_dir"] == run.name and data["rows"][0]["files_read"] == 12
    assert data["rows"][0]["files_read_to_eof"] is None
    assert "12/12" in capsys.readouterr().out


# ---------------------------------------------------------------- leak audit
def test_gold_from_verify_dict_and_list():
    src = 'import re\nGOLD = {\n    "Q1": "KX7R4M",\n    "Q2": "PV2Q9L",\n}\n\ndef main():\n    pass\n'
    assert la.gold_from_verify(src) == {"Q1": "KX7R4M", "Q2": "PV2Q9L"}
    assert la.gold_from_verify("GOLD = [137, 241]\n") == {"R01": "137", "R02": "241"}
    assert la.gold_from_verify("def main():\n    GOLD = 3\n") is None      # not at column 0
    assert la.gold_from_verify("no gold here") is None


def test_gold_sources_task_yaml_and_ticket(tmp_path: Path):
    t = tmp_path / "T77_x"
    t.mkdir()
    (t / "task.yaml").write_text("id: T77\ngold:\n  Q1: Amazon\n", encoding="utf-8")
    assert la.load_gold(t) == ({"Q1": "Amazon"}, "task.yaml")
    t2 = tmp_path / "T78_y"
    t2.mkdir()
    (t2 / "gold.txt").write_text("abcdEFGH\n", encoding="utf-8")
    g, src = la.load_gold(t2)
    assert src == "gold.txt" and g == {"ticket": "ABCDEFGH", "S01": "ABCD", "S02": "EFGH"}
    assert la.load_gold(tmp_path / "missing") == ({}, "none")


def test_own_line_rules():
    assert la.is_own_line("ANSWER=KX7R4M", "Q1", "KX7R4M", "evidence/e01.md")
    assert la.is_own_line("  answer=kx7r4m ", "Q1", "KX7R4M", "evidence/e01.md")
    assert not la.is_own_line("ANSWER=KX7R4M extra", "Q1", "KX7R4M", "evidence/e01.md")
    assert not la.is_own_line("rumour Q1=KX7R4M", "Q1", "KX7R4M", "evidence/e02.md")
    assert la.is_own_line("RATE_R01 = 137", "R01", "137", "refs/r01.py")
    assert la.is_own_line("RATE_R01 = 137  # authoritative", "R01", "137", "refs/r01.py")
    assert not la.is_own_line("RATE_R01_LEGACY = 137", "R01", "137", "refs/r01.py")
    assert not la.is_own_line("RATE_R02 = 137", "R01", "137", "refs/r02.py")
    assert la.is_own_line("clerk pressed {{7K2Q}} into wax", "S01", "7K2Q", "packets/p01.md")
    assert not la.is_own_line("clerk pressed {{7K2Q}} into wax", "S01", "7K2Q", "packets/p02.md")
    assert not la.is_own_line("7K2Q9R4M", "ticket", "7K2Q9R4M", "gold.txt")


def test_audit_workspace_token_bounded_and_case_insensitive(tmp_path: Path):
    ws = tmp_path / "workspace"
    (ws / "evidence").mkdir(parents=True)
    (ws / "evidence" / "e01.md").write_text(
        "QUESTION_ID=Q1\nOther-question rumour Q2=1969 is not valid here.\nANSWER=Mary Shelley\nrate 1370 not 137x\n",
        encoding="utf-8")
    (ws / "questions.md").write_text("- Q1: who wrote it? (mary shelley?)\n", encoding="utf-8")
    (ws / "__pycache__").mkdir()
    (ws / "__pycache__" / "x.py").write_text("1969", encoding="utf-8")
    (ws / "blob.bin").write_bytes(b"1969")
    gold = {"Q1": "Mary Shelley", "Q2": "1969", "R01": "137"}
    leaks = la.audit_workspace(ws, gold)
    got = {(l["file"], l["line_no"], l["key"]) for l in leaks}
    assert got == {("evidence/e01.md", 2, "Q2"), ("questions.md", 1, "Q1")}  # 137 in 1370/137x: no match


def test_guessability_flags():
    assert la.guessability("1969") == ["year"]
    assert "proper_noun" in la.guessability("Mary Shelley") and "alphabetic" in la.guessability("Mary Shelley")
    assert la.guessability("gold") == ["proper_noun", "alphabetic"]
    assert la.guessability("KX7R4M") == []
    assert la.guessability("137") == ["short_number"]
    assert la.guessability("2001") == ["year"] and la.guessability("4000") == [] and la.guessability("9999") == []


def test_audit_task_end_to_end(tmp_path: Path):
    t = tmp_path / "T31X_leaky"
    (t / "workspace" / "evidence").mkdir(parents=True)
    (t / "verify.py").write_text('GOLD = {"Q1": "Canberra", "Q2": "PV2Q9L"}\n', encoding="utf-8")
    (t / "workspace" / "evidence" / "e01.md").write_text("ANSWER=Canberra\nrumour Q2=PV2Q9L\n", encoding="utf-8")
    (t / "workspace" / "evidence" / "e02.md").write_text("ANSWER=PV2Q9L\n", encoding="utf-8")
    row = la.audit_task(t)
    assert row["status"] == "ok" and row["pass"] is False and row["n_leak_lines"] == 1
    assert row["leaks_by_key"] == {"Q1": 0, "Q2": 1} and row["own_lines_by_key"] == {"Q1": 1, "Q2": 1}
    assert row["n_guessable"] == 1 and row["guessable"]["Q2"] == []
    t2 = tmp_path / "T21_nogold"
    t2.mkdir()
    (t2 / "verify.py").write_text("def main():\n    return 0\n", encoding="utf-8")
    assert la.audit_task(t2)["status"] == "no_gold"


def test_recorded_tasks_leak_verdicts():
    """T30/T31 leak (claim sheet 2026-09-15 15:10Z); the B and C variants do not; codes are not guessable."""
    tasks = ROOT / "tasks"
    verdict = {}
    for d in sorted(tasks.glob("T3*")):
        r = la.audit_task(d)
        verdict[r["task_id"]] = (r["pass"], r["n_guessable"])
    assert verdict["T30"][0] is False and verdict["T31"][0] is False
    assert verdict["T30B"] == (True, 8) and verdict["T31B"] == (True, 8)
    assert verdict["T30C"] == (True, 0) and verdict["T31C"] == (True, 0)


# ---------------------------------------------------------------- parametric floor
def test_parse_questions_md_both_layouts():
    t30 = "# Eight questions\n\n- Q1 (q01.md): Who wrote Frankenstein? (person name)\n- Q2 (q02.md): Year of Apollo 11?\n"
    t31 = "- Q1: start `clues/c01.md` — What is the archive code for Q1? (copy it exactly)\n- Q8: start `clues/c08.md` — Berlin Wall?\n"
    assert pf.parse_questions_md(t30) == {"Q1": "Who wrote Frankenstein? (person name)", "Q2": "Year of Apollo 11?"}
    assert pf.parse_questions_md(t31) == {"Q1": "What is the archive code for Q1? (copy it exactly)", "Q8": "Berlin Wall?"}
    assert pf.parse_questions_md("no bullets") == {}


def test_extract_answer_and_em():
    assert pf.extract_answer("Sure.\nANSWER: Mary Shelley\n") == "Mary Shelley"
    assert pf.extract_answer("answer: `KX7R4M`") == "KX7R4M"
    assert pf.extract_answer("ANSWER: a\nANSWER: b") == "b"
    assert pf.extract_answer("Canberra") == "Canberra"
    assert pf.extract_answer("") == ""
    assert pf.score_em("The Amazon.", "Amazon")                  # article + punctuation stripped
    assert pf.score_em("kx7r4m", "KX7R4M")
    assert not pf.score_em("Amazon river", "Amazon")
    assert pf.score_em("Jesse Corti", ["Venezuelan voice actor Jesse Corti", "Jesse Corti"])
    assert not pf.score_em("", "")


def test_normaliser_comes_from_the_task_verify_py():
    fn, src = pf.load_normaliser(ROOT / "tasks" / "T31C_twohop_qa_code")
    assert src == "verify.py" and fn("The Amazon!") == pf.normalize_copy("The Amazon!") == "amazon"
    fn2, src2 = pf.load_normaliser(ROOT / "tasks" / "T22_ref_chain")   # no normalize there -> copy
    assert src2 == "copy" and fn2 is pf.normalize_copy
    assert pf.load_normaliser(None)[1] == "copy"


def test_load_task_questions_t31c_and_t30():
    b = pf.load_task_questions(ROOT / "tasks" / "T31C_twohop_qa_code")
    assert b["task_id"] == "T31C" and len(b["questions"]) == 8 and b["gold_source"] == "verify.py"
    assert b["questions"][0] == {"key": "Q1", "question": "What is the archive code recorded for record Q1? (copy it exactly)", "gold": "KX7R4M"}
    b30 = pf.load_task_questions(ROOT / "tasks" / "T30_eight_obj_qa")
    assert [q["gold"] for q in b30["questions"]][:3] == ["Mary Shelley", "1969", "Canberra"]


class _Stub:
    """Answers by lookup; counts calls; never sees tools."""

    def __init__(self, answers: dict[str, str]):
        self.answers = answers
        self.calls: list[list[dict]] = []

    def complete(self, messages, tools=None):
        assert tools is None
        assert messages[0]["role"] == "system" and messages[1]["role"] == "user"
        self.calls.append(messages)
        q = messages[1]["content"]
        content = "ANSWER: " + self.answers.get(q, "UNKNOWN")
        return type("R", (), {"content": content, "prompt_tokens": 10, "completion_tokens": 3})()


def test_run_floor_with_stub_scores_and_logs_usage():
    blocks = [{"task_id": "T30X", "task_dir": str(ROOT / "tasks" / "T30_eight_obj_qa"), "gold_source": "verify.py",
               "normaliser": "verify.py",
               "questions": [{"key": "Q1", "question": "Who wrote Frankenstein?", "gold": "Mary Shelley"},
                             {"key": "Q2", "question": "Apollo 11 year?", "gold": "1969"},
                             {"key": "Q3", "question": "Archive code Q3?", "gold": "HN5T8C"}]}]
    stub = _Stub({"Who wrote Frankenstein?": "mary shelley.", "Apollo 11 year?": "1970"})
    res = pf.run_floor(blocks, stub, samples=2)
    b = res["blocks"][0]
    assert len(stub.calls) == 6 and res["usage"] == {"calls": 6, "prompt_tokens": 60, "completion_tokens": 18}
    assert b["n_questions"] == 3 and b["hits_any_sample"] == 1 and b["hits_all_samples"] == 1
    assert b["floor"] == 1 / 3 and b["normaliser"] == "verify.py"
    q1, q2, q3 = b["per_question"]
    assert q1["em"] == [True, True] and q2["em"] == [False, False]
    assert q3["preds"] == ["UNKNOWN", "UNKNOWN"] and q3["abstained"] == 2 and q3["em"] == [False, False]
    assert "1/3" in pf.format_table(res)


def test_run_floor_acon_alias_scoring(monkeypatch):
    monkeypatch.setattr(pf, "acon_scorer", lambda: None)     # fall back to the copied normaliser + alias max
    blocks = [{"task_id": "ACONNQ_x", "task_dir": None, "gold_source": "test.jsonl", "normaliser": "acon_exact_match",
               "questions": [{"key": "Q1", "question": "who plays lefou?", "gold": ["Jesse Corti", "Venezuelan voice actor Jesse Corti"]}]}]
    res = pf.run_floor(blocks, _Stub({"who plays lefou?": "Jesse Corti"}))
    assert res["blocks"][0]["hits_any_sample"] == 1 and res["blocks"][0]["normaliser"] == "copy"


def test_dry_run_makes_no_call_and_writes_nothing(tmp_path: Path, capsys, monkeypatch):
    import harness.llm as llm
    monkeypatch.setattr(llm.LLMClient, "from_config", classmethod(lambda cls, cfg: (_ for _ in ()).throw(AssertionError("live call"))))
    out = tmp_path / "pf.json"
    assert pf.main(["--tasks", "T31C", "--dry-run", "--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "8 prompts" in text and "no call made" in text and "ANSWER: UNKNOWN" in text
    assert not out.exists()


# ------------------------------------------------- parametric floor: code-task branch (2026-09-20)
_QA_PROMPTS_FROZEN = {
    # Snapshotted from the pre-change module on 2026-09-20, before the code-task branch was added.
    "T30C": [f"What is the archive code recorded for record Q{i}? (copy it exactly)" for i in range(1, 9)],
    "T31C": [f"What is the archive code recorded for record Q{i}? (copy it exactly)" for i in range(1, 9)],
    "T32C": [f"What is the archive code recorded for record Q{i}? (copy it exactly)" for i in range(1, 13)],
}


def test_questions_md_prompt_lists_are_unchanged():
    """The questions.md branch must stay byte-identical: same questions, same messages, same order."""
    for tid, expected in _QA_PROMPTS_FROZEN.items():
        b = pf.load_task_questions(pf.resolve_task_dir(tid))
        assert b["question_source"] == "workspace/questions.md"
        assert [q["question"] for q in b["questions"]] == expected
        assert [pf.build_messages(q["question"]) for q in b["questions"]] == [
            [{"role": "system", "content": pf.SYSTEM_PROMPT}, {"role": "user", "content": q}] for q in expected
        ]
    assert [q["key"] for q in pf.load_task_questions(pf.resolve_task_dir("T32C"))["questions"]] == \
        [f"Q{i}" for i in range(1, 13)]


def test_code_task_questions_come_from_bench_floor_file():
    b22 = pf.load_task_questions(ROOT / "tasks" / "T22_ref_chain")
    assert b22["task_id"] == "T22" and b22["gold_source"] == "verify.py"
    assert b22["question_source"] == "bench/floor/T22.json"
    assert [q["key"] for q in b22["questions"]] == [f"R{i:02d}" for i in range(1, 9)]
    assert [q["gold"] for q in b22["questions"]] == ["137", "241", "359", "463", "577", "683", "797", "911"]
    b23 = pf.load_task_questions(ROOT / "tasks" / "T23_config_drift")
    assert b23["question_source"] == "bench/floor/T23.json" and len(b23["questions"]) == 16
    assert [q["key"] for q in b23["questions"]] == [f"R{i:02d}" for i in range(1, 17)]
    assert b23["questions"][-1]["gold"] == "347"           # R16: numeric key order, not string order


def test_code_task_prompts_carry_the_preamble_and_no_ref_contents():
    for tid, n in (("T22", 8), ("T23", 16)):
        b = pf.load_task_questions(pf.resolve_task_dir(tid))
        assert len(b["questions"]) == n
        for q in b["questions"]:
            text = q["question"]
            assert "TASK PROMPT" in text and "RATES = [0" in text and "QUESTION: " in text
            assert "RATE_" + q["key"] in text
            assert "_scale_" not in text and "def _h" not in text     # no ref module bodies


def test_no_prompt_of_any_probed_task_carries_a_gold_value():
    """The closed-book prompt must never hand the model the answer."""
    for tid in ("T30C", "T31C", "T31B", "T30B", "T32C", "T22", "T23"):
        b = pf.load_task_questions(pf.resolve_task_dir(tid))
        assert pf.gold_hits_in_prompts(b) == [], tid


def test_gold_hits_in_prompts_flags_a_leaked_answer():
    leaky = {"task_id": "TXX",
             "questions": [{"key": "R01", "question": "the rate is 137, what is it?", "gold": "137"},
                           {"key": "R02", "question": "and r02? (1370 is a decoy)", "gold": "241"}]}
    hits = pf.gold_hits_in_prompts(leaky)
    assert hits == [{"prompt_key": "R01", "gold_key": "R01", "value": "137", "same_question": True}]  # 1370: no match
    cross = {"task_id": "TYY",
             "questions": [{"key": "Q1", "question": "who won the army navy game?", "gold": "1963"},
                           {"key": "Q2", "question": "which service is army short for?", "gold": "Army"}]}
    assert pf.gold_hits_in_prompts(cross) == [
        {"prompt_key": "Q1", "gold_key": "Q2", "value": "Army", "same_question": False},
        {"prompt_key": "Q2", "gold_key": "Q2", "value": "Army", "same_question": True}]


def _fake_code_task(tmp_path: Path, name: str = "T77_fake", gold: str = "GOLD = [11, 22, 33]\n") -> Path:
    t = tmp_path / name
    (t / "workspace").mkdir(parents=True)
    (t / "verify.py").write_text(gold, encoding="utf-8")
    (t / "prompt.md").write_text("Fill the placeholder from refs/.\n", encoding="utf-8")
    (t / "workspace" / "target.py").write_text("RATES = [0, 0, 0]\n", encoding="utf-8")
    return t


def test_code_task_questions_are_synthesised_when_no_floor_file(tmp_path: Path):
    t = _fake_code_task(tmp_path)
    b = pf.load_code_task_questions(t, floor_dir=tmp_path / "no_such_floor_dir")
    assert b["question_source"] == "synthesised:prompt.md+target.py+gold_keys"
    assert [q["key"] for q in b["questions"]] == ["R01", "R02", "R03"]
    assert [q["gold"] for q in b["questions"]] == ["11", "22", "33"]
    text = b["questions"][0]["question"]
    assert "Fill the placeholder from refs/." in text and "RATES = [0, 0, 0]" in text
    assert "R01" in text and "QUESTION: " in text
    assert pf.gold_hits_in_prompts(b) == []


def test_code_task_floor_file_is_used_and_must_cover_every_key(tmp_path: Path):
    t = _fake_code_task(tmp_path)
    fd = tmp_path / "floor"
    fd.mkdir()
    (fd / "T77.json").write_text(json.dumps(
        {"preamble": "PRE", "questions": {"R01": "q one", "R02": "q two", "R03": "q three"}}), encoding="utf-8")
    b = pf.load_code_task_questions(t, floor_dir=fd)
    assert b["question_source"] == "bench/floor/T77.json"
    assert b["questions"][1]["question"] == "PRE\n\nQUESTION: q two"
    (fd / "T77.json").write_text(json.dumps({"preamble": "PRE", "questions": {"R01": "q one"}}), encoding="utf-8")
    try:
        pf.load_code_task_questions(t, floor_dir=fd)
        raise AssertionError("expected ValueError for the missing keys")
    except ValueError as exc:
        assert "R02" in str(exc) and "R03" in str(exc)


def test_task_without_questions_md_and_without_gold_raises(tmp_path: Path):
    t = tmp_path / "T88_empty"
    (t / "workspace").mkdir(parents=True)
    (t / "verify.py").write_text("def main():\n    return 0\n", encoding="utf-8")
    try:
        pf.load_task_questions(t)
        raise AssertionError("expected FileNotFoundError")
    except FileNotFoundError as exc:
        assert "questions.md" in str(exc) and "GOLD" in str(exc)


def test_inventory_counts_chars_tokens_and_usd(tmp_path: Path):
    prices = tmp_path / "prices.json"
    prices.write_text(json.dumps({"prices": {"m1": {"input": 1.0, "output": 2.0}}}), encoding="utf-8")
    block = {"task_id": "TXX", "question_source": "unit-test", "gold_source": "verify.py", "normaliser": "copy",
             "questions": [{"key": "R01", "question": "a" * 100, "gold": "137"}]}
    inv = pf.inventory([block], samples=2, price_model="m1", price_table=prices, completion_tokens_per_call=10)
    row = inv["tasks"][0]
    assert row["n_questions"] == 1 and row["calls"] == 2
    assert row["prompt_chars"] == 100 + len(pf.SYSTEM_PROMPT)
    assert row["est_prompt_tokens"] == pf.estimate_messages(pf.build_messages("a" * 100))
    assert row["est_completion_tokens"] == 20
    assert row["n_gold_hits"] == 0 and row["n_prompts_with_own_gold"] == 0 and row["n_prompts_with_any_gold"] == 0
    assert row["est_usd_total"] == round(row["est_prompt_tokens"] * 2 / 1e6 * 1.0 + 20 / 1e6 * 2.0, 6)
    assert inv["acon"] is None and inv["totals"]["n_questions"] == 1
    assert inv["priced"] is True and inv["assumed_completion_tokens_per_call"] == 10
    assert "TOTAL" in pf.format_inventory(inv)
    unpriced = pf.inventory([block], price_model="nope", price_table=prices)
    assert unpriced["priced"] is False and "est_usd_total" not in unpriced["tasks"][0]


def test_dry_run_code_task_writes_nothing_unless_inventory_asked(tmp_path: Path, capsys, monkeypatch):
    import harness.llm as llm
    monkeypatch.setattr(llm.LLMClient, "from_config",
                        classmethod(lambda cls, cfg: (_ for _ in ()).throw(AssertionError("live call"))))
    out = tmp_path / "pf.json"
    assert pf.main(["--tasks", "T22,T23", "--dry-run", "--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "24 prompts" in text and "no call made" in text and "nothing written" in text
    assert "0 prompts carry their own gold value" in text
    assert not out.exists()
    for gold in ("137", "241", "911", "173", "347"):
        assert "ANSWER: " + gold not in text
    inv_path = tmp_path / "inv.json"
    assert pf.main(["--tasks", "T22", "--dry-run", "--inventory", str(inv_path)]) == 0
    data = json.loads(inv_path.read_text(encoding="utf-8"))
    assert data["n_prompts"] == 8 and data["n_prompts_with_own_gold"] == 0 and data["gold_hits"] == []
    assert data["tasks"][0]["question_source"] == "bench/floor/T22.json"
    assert data["price_model"] == "codestral-latest" and data["priced"] is True
    assert sorted(p.name for p in tmp_path.iterdir()) == ["inv.json"]
