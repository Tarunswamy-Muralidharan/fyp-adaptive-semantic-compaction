"""eval/hazard_probe.py under a STUB client (Track C', PREREG_C sections 2-3).

No network anywhere in this file: every live-mode test passes an in-process stub with
.complete(); the real LLMClient is never constructed and .env is never read. The dry-run
tests assert that no client object is touched at all.

Covers, per the Week-2 gate:
  - the 5-way label set of PREREG_C section 2 (ACT / READ-UNREAD / REREAD-IN-WINDOW /
    REREAD-OUT-OF-WINDOW / TEXT / OTHER);
  - the recency / earliest / random window modes;
  - --max-usd: the run stops before the cap and can overshoot it by at most one call;
  - the jsonl is resumable (rows already in the file are skipped, not re-sampled);
  - a transport error is written as a `transport` row and never as a label;
  - --dry-run makes no call;
  - the rebuild equivalence with eval/divergence_probe.py at k=4 on the recorded
    evidence/e08.md state of trajectories/T31_C7_llm_s0_20260915T064209Z;
  - the prompt/trace alignment guard (check_alignment) that the equivalence exposed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import eval.hazard_probe as hp  # noqa: E402
from harness.tools import Toolbelt  # noqa: E402

DIVERGENCE_RUN = ROOT / "trajectories" / "T31_C7_llm_s0_20260915T064209Z"
E1_RUN = ROOT / "trajectories" / "T31C_C4_llm_s0_20260915T145721Z"
PRICE = {"row": "stub", "input": 1000.0, "output": 1000.0}  # 1e-3 USD per token, exact in binary


# ----------------------------------------------------------------------------- stub client


class StubResult:
    def __init__(self, tool=None, args=None, content="", pt=100, ct=10):
        self.tool_calls = None
        if tool:
            self.tool_calls = [{"id": "c0", "type": "function", "function": {"name": tool, "arguments": json.dumps(args or {})}}]
        self.content = content
        self.prompt_tokens = pt
        self.completion_tokens = ct


class StubClient:
    """Replays a scripted list of results; records every call it was given."""

    model = "stub-model"
    temperature = 0.0

    def __init__(self, script, pt=100, ct=10):
        self.script = list(script)
        self.calls = []
        self.pt = pt
        self.ct = ct

    def complete(self, messages, tools=None):
        self.calls.append({"messages": messages, "tools": tools})
        item = self.script[min(len(self.calls) - 1, len(self.script) - 1)]
        if isinstance(item, Exception):
            raise item
        tool, args, content = item
        return StubResult(tool, args, content, pt=self.pt, ct=self.ct)


class ExplodingClient:
    """Any attribute access is a test failure: proves dry-run never touches the client."""

    model = "never-used"

    def __getattr__(self, name):  # pragma: no cover - only reached on a bug
        raise AssertionError(f"dry run touched the client ({name})")


def _mini_run(tmp_path: Path, n_reads: int = 5) -> Path:
    """A synthetic run dir with one tool row per model call, as the E1 trace has.

    Actions: read pages/p0..p{n-1}, write out.txt, re-read pages/p0. Prompt j holds the
    results of rows [0, j), so the episode ends on the last row and len(prompts) ==
    len(trace) exactly as in trajectories/T31C_C4_llm_s0_20260915T145721Z.
    """
    run = tmp_path / "RUN"
    ws = run / "workspace"
    (ws / "pages").mkdir(parents=True)
    for i in range(n_reads):
        (ws / "pages" / f"p{i}.md").write_text(f"page {i}\n" + f"body{i}\n" * 3, encoding="utf-8")
    tb = Toolbelt(ws)
    rows: list[tuple[str, dict, str]] = []
    for i in range(n_reads):
        path = f"pages/p{i}.md"
        rows.append(("read_file", {"path": path, "offset": 1, "limit": 200}, tb.read_file(path, 1, 200)))
    rows.append(("write_file", {"path": "out.txt", "content": "xyz"}, "wrote out.txt (3 chars)"))
    rows.append(("read_file", {"path": "pages/p0.md", "offset": 1, "limit": 200}, tb.read_file("pages/p0.md", 1, 200)))

    msgs = [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "TASK"},
        {"role": "user", "content": "PROTECTED_SLOTS: goal\nRUNNING_SUMMARY: tail\n"},
    ]
    trace, prompts = [], []
    for i, (tool, args, result) in enumerate(rows):
        prompts.append({"step": i + 1, "messages": list(msgs)})  # the prompt that produced row i
        trace.append({"tool": tool, "args": args, "exit": 0, "pt": 100 + i})
        cid = f"rec{i}"
        msgs = msgs + [
            {"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}]},
            {"role": "tool", "tool_call_id": cid, "content": result},
        ]
    (ws / ".trace.jsonl").write_text("".join(json.dumps(r) + "\n" for r in trace), encoding="utf-8")
    (ws / ".prompts.jsonl").write_text("".join(json.dumps(p) + "\n" for p in prompts), encoding="utf-8")
    (run / "result.json").write_text(json.dumps({"steps": len(trace), "agent_completion_tokens": 32 * len(trace)}), encoding="utf-8")
    return run


# ----------------------------------------------------------------------------- 1. the 5-way labels


def test_label5_covers_the_prereg_five_way_set():
    read_before = {"a.md", "b.md"}
    raw = {"b.md"}
    assert hp.label5("write_file", "out.txt", read_before, raw) == "ACT"
    assert hp.label5("edit_file", "out.txt", read_before, raw) == "ACT"
    assert hp.label5("finish", "", read_before, raw) == "ACT"
    assert hp.label5("read_file", "c.md", read_before, raw) == "READ-UNREAD"
    assert hp.label5("read_file", "b.md", read_before, raw) == "REREAD-IN-WINDOW"
    assert hp.label5("read_file", "a.md", read_before, raw) == "REREAD-OUT-OF-WINDOW"
    assert hp.label5("", "", read_before, raw) == "TEXT"
    assert hp.label5("list_dir", ".", read_before, raw) == "OTHER"
    assert hp.label5("grep", "", read_before, raw) == "OTHER"
    assert hp.label5("shell", "", read_before, raw) == "OTHER"
    assert set(hp.LABELS) == {"ACT", "READ-UNREAD", "REREAD-IN-WINDOW", "REREAD-OUT-OF-WINDOW", "TEXT", "OTHER"}
    assert hp.LOOP_LABEL == "REREAD-OUT-OF-WINDOW"


def test_label5_normalises_paths():
    assert hp.label5("read_file", "./a.md", {"a.md"}, {"a.md"}) == "REREAD-IN-WINDOW"
    assert hp.label5("read_file", "clues\\c01.md", {"clues/c01.md"}, set()) == "REREAD-OUT-OF-WINDOW"


def test_classify_on_stub_results_gives_one_label_each():
    read_before, raw = {"pages/p0.md", "pages/p1.md"}, {"pages/p1.md"}
    cases = [
        (StubResult("read_file", {"path": "pages/p0.md"}), "REREAD-OUT-OF-WINDOW"),
        (StubResult("read_file", {"path": "pages/p1.md"}), "REREAD-IN-WINDOW"),
        (StubResult("read_file", {"path": "pages/p9.md"}), "READ-UNREAD"),
        (StubResult("write_file", {"path": "out.txt"}), "ACT"),
        (StubResult("finish", {}), "ACT"),
        (StubResult("list_dir", {"path": "."}), "OTHER"),
        (StubResult(None, None, "here is my answer"), "TEXT"),
    ]
    for res, want in cases:
        got = hp.classify(res, read_before, raw, shim=True)
        assert got["label"] == want, (res.tool_calls, got)
        assert got["label"] in hp.LABELS


def test_text_shim_parses_a_textual_tool_call_and_is_labelled_not_text():
    """Codestral emits plain-text calls on some turns; the shim is what the live harness
    uses (ASCC_TOOL_SHIM=1), so the probe must label them, not count them as TEXT."""
    xml = StubResult(None, None, '<tool name="read_file">{"path": "pages/p0.md"}</tool>')
    for shim in (True, False):  # the XML form is parsed either way, as in harness.agent
        got = hp.classify(xml, {"pages/p0.md"}, set(), shim=shim)
        assert got["label"] == "REREAD-OUT-OF-WINDOW" and got["shim_parsed"] is True

    text = StubResult(None, None, 'I will look again: read_file{"path": "pages/p0.md", "offset": 1}')
    with_shim = hp.classify(text, {"pages/p0.md"}, set(), shim=True)
    without = hp.classify(text, {"pages/p0.md"}, set(), shim=False)
    assert with_shim["label"] == "REREAD-OUT-OF-WINDOW" and with_shim["shim_parsed"] is True
    assert without["label"] == "TEXT" and without["shim_parsed"] is False

    plain = StubResult(None, None, "The answer is Mary Shelley.")
    assert hp.classify(plain, {"pages/p0.md"}, set(), shim=True)["label"] == "TEXT"


# ----------------------------------------------------------------------------- 2. window modes


def test_window_modes_pick_the_documented_pages():
    assert hp.window_indices(6, 2, "recency", seed=0) == [4, 5]
    assert hp.window_indices(6, 2, "earliest", seed=0) == [0, 1]
    r = hp.window_indices(6, 2, "random", seed=7)
    assert len(r) == 2 and r == sorted(r) and set(r) <= set(range(6))
    assert hp.window_indices(6, "all", "recency", seed=0) == list(range(6))
    assert hp.window_indices(3, 9, "recency", seed=0) == list(range(3))  # k >= pages -> all
    assert hp.window_indices(0, 2, "recency", seed=0) == []
    with pytest.raises(ValueError):
        hp.window_indices(6, 2, "lru", seed=0)


def test_random_mode_is_seeded_by_the_state_index():
    a = hp.window_indices(8, 3, "random", seed=11)
    assert a == hp.window_indices(8, 3, "random", seed=11)
    assert any(hp.window_indices(8, 3, "random", seed=s) != a for s in range(20))


def test_modes_change_raw_pages_but_not_the_window_size(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    prompts, trace = hp.load_run(run)
    tb = Toolbelt(run / "workspace")
    cells = {m: hp.build_cell(prompts, trace, 5, 2, m, tb, "trailing", "recorded") for m in hp.MODES}
    assert cells["recency"]["raw_pages"] == ["pages/p3.md", "pages/p4.md"]
    assert cells["earliest"]["raw_pages"] == ["pages/p0.md", "pages/p1.md"]
    assert all(c["k_effective"] == 2 for c in cells.values())
    assert all(len(c["raw_pages"]) == 2 for c in cells.values())
    assert all(c["read_before"] == [f"pages/p{i}.md" for i in range(5)] for c in cells.values())
    # the raw pages really are the only tool results in the rebuilt prompt
    for c in cells.values():
        heads = [str(m["content"]).split(" lines")[0] for m in c["messages"] if m.get("role") == "tool"]
        assert heads == c["raw_pages"]


def test_trailing_write_is_kept_at_a_post_write_state(tmp_path):
    """PREREG_C's post-write states: the write_file step after the last read is copied
    verbatim so the model sees that it has already written, with the window still k."""
    run = _mini_run(tmp_path, n_reads=5)
    prompts, trace = hp.load_run(run)
    tb = Toolbelt(run / "workspace")
    assert trace[5]["tool"] == "write_file"
    keep = hp.build_cell(prompts, trace, 6, 2, "recency", tb, "trailing", "recorded")
    drop = hp.build_cell(prompts, trace, 6, 2, "recency", tb, "none", "recorded")
    assert keep["kept_actions"] == ["write_file"] and keep["notes"] == []
    assert drop["kept_actions"] == []
    assert len(keep["messages"]) == len(drop["messages"]) + 2
    assert str(keep["messages"][-1]["content"]).startswith("wrote out.txt")  # last, after the pages
    assert keep["raw_pages"] == drop["raw_pages"] == ["pages/p3.md", "pages/p4.md"]


# ----------------------------------------------------------------------------- 3. --max-usd stop rule


def _usd_per_call(pt: int, ct: int) -> float:
    return hp.usd_for(pt, ct, PRICE)


def test_max_usd_stops_and_overshoots_by_at_most_one_call(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    client = StubClient([("write_file", {"path": "out.txt"}, "")], pt=100, ct=10)
    per_call = _usd_per_call(100, 10)  # 0.11 USD
    cap = 5 * per_call + per_call / 2  # room for 5 calls, not 6
    summary = hp.run_probe(run, states=[5], ks=[1, 2], n=20, mode="recency", price=PRICE, max_usd=cap, out_path=out, client=client, log=lambda *a: None)
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
    labelled = [r for r in rows if "label" in r]
    assert summary["stopped"]["reason"] == "max_usd"
    assert len(client.calls) == len(labelled)
    # never more than one call beyond the cap
    assert summary["ledger"]["usd"] <= cap + per_call + 1e-12
    over = [r for r in labelled if r["usd_cum"] > cap + 1e-12]
    assert len(over) <= 1, over
    assert len(labelled) < 40  # it really stopped early


def test_max_usd_zero_makes_no_call_at_all(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    client = StubClient([("write_file", {"path": "out.txt"}, "")])
    summary = hp.run_probe(run, states=[5], ks=[2], n=5, price=PRICE, max_usd=0.0, out_path=out, client=client, log=lambda *a: None)
    assert client.calls == []
    assert summary["stopped"]["reason"] == "max_usd"
    assert summary["ledger"]["calls"] == 0


def test_underestimated_cost_still_overshoots_by_at_most_one_call(tmp_path):
    """The pre-call guard uses the chars/4 estimate; a real call that bills far more
    than the estimate must still be caught by the post-call check."""
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    client = StubClient([("write_file", {"path": "out.txt"}, "")], pt=100_000, ct=10)
    cap = 1.0
    summary = hp.run_probe(run, states=[5], ks=[1, 2], n=20, price=PRICE, max_usd=cap, out_path=out, client=client, log=lambda *a: None)
    labelled = [r for r in json.loads("[" + ",".join(out.read_text(encoding="utf-8").splitlines()) + "]") if "label" in r]
    assert len(labelled) == 1  # the first call blew the cap; nothing after it
    assert summary["stopped"]["reason"] == "max_usd"


# ----------------------------------------------------------------------------- 4. resume


def test_existing_rows_are_skipped_and_the_ledger_carries_over(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    first = StubClient([("write_file", {"path": "out.txt"}, "")])
    hp.run_probe(run, states=[5], ks=[2], n=3, price=PRICE, max_usd=99.0, out_path=out, client=first, log=lambda *a: None)
    assert len(first.calls) == 3
    usd_after_first = max(json.loads(l)["usd_cum"] for l in out.read_text(encoding="utf-8").splitlines() if l.strip())

    second = StubClient([("write_file", {"path": "out.txt"}, "")])
    summary = hp.run_probe(run, states=[5], ks=[2], n=5, price=PRICE, max_usd=99.0, out_path=out, client=second, log=lambda *a: None)
    assert len(second.calls) == 2, "the 3 recorded samples were re-sampled"
    assert summary["resumed_rows"] == 3
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 5
    assert sorted(r["sample"] for r in rows) == [0, 1, 2, 3, 4]
    assert summary["cells"][0]["n"] == 5
    assert min(r["usd_cum"] for r in rows if r["sample"] >= 3) > usd_after_first  # cost resumed, not reset


def test_resume_is_keyed_on_state_k_mode_and_sample(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    c1 = StubClient([("write_file", {"path": "out.txt"}, "")])
    hp.run_probe(run, states=[5], ks=[2], n=2, mode="recency", price=PRICE, max_usd=99.0, out_path=out, client=c1, log=lambda *a: None)
    c2 = StubClient([("write_file", {"path": "out.txt"}, "")])
    hp.run_probe(run, states=[5], ks=[2], n=2, mode="earliest", price=PRICE, max_usd=99.0, out_path=out, client=c2, log=lambda *a: None)
    assert len(c2.calls) == 2, "a different mode must not be treated as done"
    done, _, ledger = hp.load_done(out)
    assert done == {(5, "2", "recency", 0), (5, "2", "recency", 1), (5, "2", "earliest", 0), (5, "2", "earliest", 1)}
    assert ledger["calls"] == 4


# ----------------------------------------------------------------------------- 5. transport errors


def test_transport_error_is_recorded_as_transport_and_never_as_a_label(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    client = StubClient([("write_file", {"path": "out.txt"}, ""), ConnectionError("upstream reset")])
    summary = hp.run_probe(run, states=[5], ks=[2], n=4, price=PRICE, max_usd=99.0, out_path=out, client=client, log=lambda *a: None)
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
    labelled = [r for r in rows if "label" in r]
    transport = [r for r in rows if "transport" in r]
    assert len(labelled) == 1 and len(transport) == 1
    assert "label" not in transport[0] and "tool" not in transport[0]
    assert transport[0]["transport"].startswith("ConnectionError: upstream reset")
    assert transport[0]["state"] == 5 and transport[0]["k"] == "2" and transport[0]["sample"] == 1
    assert summary["stopped"]["reason"] == "transport"
    assert summary["ledger"]["calls"] == 1
    assert sum(summary["cells"][0]["counts"].values()) == 1
    assert len(summary["transport_rows"]) == 1


def test_a_transport_row_does_not_block_the_resume_of_that_sample(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    hp.run_probe(run, states=[5], ks=[2], n=2, price=PRICE, max_usd=99.0, out_path=out, client=StubClient([TimeoutError("t")]), log=lambda *a: None)
    again = StubClient([("write_file", {"path": "out.txt"}, "")])
    hp.run_probe(run, states=[5], ks=[2], n=2, price=PRICE, max_usd=99.0, out_path=out, client=again, log=lambda *a: None)
    assert len(again.calls) == 2, "a transport row must not count as a completed sample"


# ----------------------------------------------------------------------------- 6. dry run


def test_dry_run_makes_no_call_and_never_touches_the_client(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    meta = hp.run_probe(run, states=[3, 5], ks=[1, 2, "all"], n=10, price=PRICE, max_usd=0.0, client=ExplodingClient(), dry_run=True, log=lambda *a: None)
    assert meta["dry_run"] is True
    assert meta["dry_run_calls_total"] == 10 * 2 * 3
    assert meta["dry_run_usd_total"] > 0
    assert "cells" not in meta and "ledger" not in meta
    assert not (tmp_path / "rows.jsonl").exists()
    ks = {c["k"] for c in meta["dry_run_cells"]}
    assert ks == {"1", "2", "all"}
    by_k = {c["k"]: c["est_tokens"] for c in meta["dry_run_cells"] if c["state"] == 5}
    assert by_k["1"] < by_k["2"] < by_k["all"]


def test_dry_run_cost_scales_with_n_and_with_the_price(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    kw = dict(states=[5], ks=[2], mode="recency", dry_run=True, log=lambda *a: None)
    a = hp.run_probe(run, n=10, price=PRICE, max_usd=0.0, **kw)["dry_run_usd_total"]
    b = hp.run_probe(run, n=20, price=PRICE, max_usd=0.0, **kw)["dry_run_usd_total"]
    c = hp.run_probe(run, n=10, price={"row": "half", "input": 500.0, "output": 500.0}, max_usd=0.0, **kw)["dry_run_usd_total"]
    assert b == pytest.approx(2 * a)
    assert c == pytest.approx(a / 2)


def test_cli_dry_run_writes_an_artifact_and_no_key_is_read(tmp_path, monkeypatch, capsys):
    run = _mini_run(tmp_path, n_reads=5)
    price_file = tmp_path / "price.json"
    price_file.write_text(json.dumps({"unit": "usd_per_1M_tokens", "prices": {"stub": {"input": 1.0, "output": 2.0}}}), encoding="utf-8")
    monkeypatch.setattr(hp, "ROOT", tmp_path)
    (tmp_path / "analysis").mkdir()

    def boom(*a, **k):  # any attempt to build a real client fails the test
        raise AssertionError("dry run tried to construct an LLM client")

    monkeypatch.setitem(sys.modules, "harness.llm", SimpleNamespace(LLMClient=SimpleNamespace(from_config=boom)))
    rc = hp.main([str(run), "--dry-run", "--states", "5", "--k", "1,2", "--n", "4", "--price-table", str(price_file), "--price-row", "stub"])
    assert rc == 0
    written = list((tmp_path / "analysis").glob("hazard_probe_dryrun_*.json"))
    assert len(written) == 1
    meta = json.loads(written[0].read_text(encoding="utf-8"))
    assert meta["dry_run"] is True and meta["dry_run_calls_total"] == 8
    assert "TOTAL estimated USD" in capsys.readouterr().out


# ----------------------------------------------------------------------------- 7. equivalence with divergence_probe


def _divergence_state(run_dir: Path) -> int:
    prompts, _ = hp.load_run(run_dir)
    hits = [j for j, p in enumerate(prompts) if (p.get("messages") or []) and p["messages"][-1].get("role") == "tool" and str(p["messages"][-1].get("content", "")).startswith("evidence/e08.md lines")]
    assert hits, "no evidence/e08.md state in that run"
    return hits[-1]


@pytest.mark.skipif(not DIVERGENCE_RUN.exists(), reason="recorded run not present")
def test_rebuild_matches_divergence_probe_at_k4():
    """hazard_probe.rebuild == divergence_probe.rebuild, given the same read order.

    Importing eval.divergence_probe is safe: load_dotenv() runs only inside its main().
    """
    import eval.divergence_probe as dp

    j = _divergence_state(DIVERGENCE_RUN)
    prompts, trace = hp.load_run(DIVERGENCE_RUN)
    tb = Toolbelt(DIVERGENCE_RUN / "workspace")
    base = prompts[j]["messages"]
    assert dp.decision_prompt(DIVERGENCE_RUN)["messages"] == base

    seq = dp.read_order(DIVERGENCE_RUN)
    idx = hp.window_indices(len(seq), 4, "recency", seed=j)
    mine = hp.rebuild(base, seq, idx, tb)
    theirs = dp.rebuild(base, seq, 4, tb)
    assert json.dumps(mine, sort_keys=True) == json.dumps(theirs, sort_keys=True)
    assert len(mine) == 3 + 2 * 4
    assert [str(m["content"]).split(" lines")[0] for m in mine if m.get("role") == "tool"] == ["clues/c06.md", "clues/c07.md", "clues/c08.md", "evidence/e08.md"]


@pytest.mark.skipif(not DIVERGENCE_RUN.exists(), reason="recorded run not present")
def test_the_default_knobs_are_the_ones_that_reproduce_divergence_probe():
    """keep_actions in {none, trailing} and diary=recorded reproduce it; the other two
    settings are deliberate departures, so they must differ."""
    import eval.divergence_probe as dp

    j = _divergence_state(DIVERGENCE_RUN)
    prompts, trace = hp.load_run(DIVERGENCE_RUN)
    tb = Toolbelt(DIVERGENCE_RUN / "workspace")
    base = prompts[j]["messages"]
    seq = dp.read_order(DIVERGENCE_RUN)
    idx = hp.window_indices(len(seq), 4, "recency", seed=j)
    theirs = json.dumps(dp.rebuild(base, seq, 4, tb), sort_keys=True)
    rows = hp.read_rows_of(trace, j)

    for keep in ("none", "trailing"):
        acts, notes = hp.action_messages(prompts[j], trace, j, keep)
        assert acts == [] and notes == []
        assert json.dumps(hp.rebuild(base, seq, idx, tb, actions=acts, read_rows=rows or None), sort_keys=True) == theirs
    acts_all, _ = hp.action_messages(prompts[j], trace, j, "all")
    assert [trace[i].get("tool") for i, _, _ in acts_all] == ["list_dir"]
    assert json.dumps(hp.rebuild(base, seq, idx, tb, actions=acts_all), sort_keys=True) != theirs
    assert json.dumps(hp.rebuild(base, seq, idx, tb, diary="strip"), sort_keys=True) != theirs
    assert "RUNNING_SUMMARY" in base[2]["content"] and "RUNNING_SUMMARY" not in hp.strip_diary(base[2]["content"])


# ----------------------------------------------------------------------------- 8. alignment guard


@pytest.mark.skipif(not (E1_RUN.exists() and DIVERGENCE_RUN.exists()), reason="recorded runs not present")
def test_alignment_guard_separates_the_e1_trace_from_the_batched_c7_run():
    ok = hp.check_alignment(*hp.load_run(E1_RUN))
    assert ok["aligned"] is True and ok["mismatches"] == [] and ok["n_prompts"] == ok["n_trace_rows"] == 27

    bad = hp.check_alignment(*hp.load_run(DIVERGENCE_RUN))
    assert bad["aligned"] is False
    assert bad["n_prompts"] == 5 and bad["n_trace_rows"] == 12
    assert {m["state"] for m in bad["mismatches"]} == {3, 4}


@pytest.mark.skipif(not DIVERGENCE_RUN.exists(), reason="recorded run not present")
def test_cli_refuses_a_misaligned_run_unless_overridden(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hp, "ROOT", tmp_path)
    (tmp_path / "analysis").mkdir()
    args = [str(DIVERGENCE_RUN), "--dry-run", "--states", "4", "--k", "4", "--n", "1", "--price-table", ""]
    assert hp.main(args) == 2
    assert "MISALIGNED" in capsys.readouterr().out
    assert hp.main(args + ["--allow-misaligned"]) == 0


def test_alignment_guard_passes_on_a_one_call_per_row_run(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    rep = hp.check_alignment(*hp.load_run(run))
    assert rep["aligned"] is True and rep["one_row_per_prompt"] is True
    assert rep["n_prompts"] == rep["n_trace_rows"] == 7 and rep["checked"] == 6


def test_alignment_guard_catches_a_shifted_result(tmp_path):
    """Swap two recorded results: the prompt then shows a page the trace says was read
    at a different row, which is exactly the batched-turn failure."""
    run = _mini_run(tmp_path, n_reads=5)
    pf = run / "workspace" / ".prompts.jsonl"
    prompts = [json.loads(l) for l in pf.read_text(encoding="utf-8").splitlines() if l.strip()]
    prompts[3]["messages"][-1]["content"] = prompts[5]["messages"][-1]["content"]
    pf.write_text("".join(json.dumps(p) + "\n" for p in prompts), encoding="utf-8")
    rep = hp.check_alignment(*hp.load_run(run))
    assert rep["aligned"] is False
    assert [m["state"] for m in rep["mismatches"]] == [3]
    assert rep["mismatches"][0]["trace_path"] == "pages/p2.md"


# ----------------------------------------------------------------------------- 9. summary plumbing


def test_summary_counts_and_pooled_hazard_are_computed_from_the_rows(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    out = tmp_path / "rows.jsonl"
    script = [
        ("read_file", {"path": "pages/p0.md"}, ""),  # out of window at k=2
        ("read_file", {"path": "pages/p4.md"}, ""),  # in window
        ("write_file", {"path": "out.txt"}, ""),
        ("read_file", {"path": "pages/p0.md"}, ""),
    ]
    summary = hp.run_probe(run, states=[5], ks=[2], n=4, price=PRICE, max_usd=99.0, out_path=out, client=StubClient(script), log=lambda *a: None)
    cell = summary["cells"][0]
    assert cell["n"] == 4
    assert cell["counts"]["REREAD-OUT-OF-WINDOW"] == 2
    assert cell["counts"]["REREAD-IN-WINDOW"] == 1
    assert cell["counts"]["ACT"] == 1
    assert cell["h"] == pytest.approx(0.5)
    assert summary["pooled"]["2"] == {"loop": 2, "n": 4, "h": 0.5}
    assert summary["ledger"]["calls"] == 4 and summary["ledger"]["prompt_tokens"] == 400
    assert Path(summary["summary_path"]).exists()
    assert summary["model"] == "stub-model"


def test_run_probe_sets_the_requested_temperature_on_the_client(tmp_path):
    run = _mini_run(tmp_path, n_reads=5)
    client = StubClient([("write_file", {"path": "out.txt"}, "")])
    hp.run_probe(run, states=[5], ks=[2], n=1, temperature=0.7, price=PRICE, max_usd=99.0, out_path=tmp_path / "r.jsonl", client=client, log=lambda *a: None)
    assert client.temperature == 0.7


def test_parse_helpers_reject_bad_input(tmp_path):
    assert hp.parse_ks("1,2,4,all") == [1, 2, 4, "all"]
    assert hp.parse_ks(" 2 , ALL ") == [2, "all"]
    with pytest.raises(ValueError):
        hp.parse_ks("0")
    with pytest.raises(ValueError):
        hp.parse_ks(",")
    prompts = [{"messages": []} for _ in range(4)]
    assert hp.parse_states("1,3", prompts) == [1, 3]
    with pytest.raises(ValueError):
        hp.parse_states("9", prompts)
