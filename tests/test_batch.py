"""eval/batch.py + eval/pong_probe.py with a fake subprocess and a fake client.

No network, no real subprocess: every cell is a FakeProc that drops a
result.json into <tmp>/trajectories/ the way eval.matrix.run_one does.
"""

from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eval import batch  # noqa: E402
from eval import pong_probe  # noqa: E402

PRICES = {
    "codestral-latest": {"input": 0.30, "output": 0.90},
    "openai/gpt-4.1-mini": {"input": 0.40, "output": 1.60},
}
MISTRAL = "https://api.mistral.ai/v1"
OR = "https://openrouter.ai/api/v1"


def _arm_cond(arm: str) -> str:
    return "C7" if arm.startswith("C7") else "C4"


def _cells():
    return [
        {"task": "T31C", "condition": "C0", "backend": "llm", "model_id": "codestral-latest",
         "base_url": MISTRAL, "seeds": [0, 1], "env": {"ASCC_WATCHDOG_TOKENS": "123"},
         "est_prompt_tokens": 100_000, "est_completion_tokens": 1_000},
        {"task": "T31C", "arm": "C7_full", "backend": "llm", "model_id": "openai/gpt-4.1-mini",
         "base_url": OR, "config_path": "configs/model_x.yaml",
         "est_prompt_tokens": 50_000, "est_completion_tokens": 500},
        {"task": "T21", "arm": "A0_baseline", "backend": "oracle", "model_id": "codestral-latest",
         "base_url": MISTRAL},
    ]


class FakeProc:
    """Writes a result.json like eval.matrix.run_one, finishes after `polls` polls."""

    live = 0
    max_live = 0
    seq = 0

    def __init__(self, cmd, cwd, env, stdout=None, stderr=None, *, polls=1, result=None, write=True):
        self.cmd, self.cwd, self.env = cmd, cwd, env
        self.pid = 1000 + FakeProc.seq
        FakeProc.seq += 1
        self._polls = polls
        self.returncode = None
        FakeProc.live += 1
        FakeProc.max_live = max(FakeProc.max_live, FakeProc.live)
        if write:
            task, cond, backend, seed, model = _parse(cmd, env)
            d = Path(cwd) / "trajectories" / f"{task}_{cond}_{backend}_s{seed}_{FakeProc.seq:04d}"
            d.mkdir(parents=True)
            payload = {
                "task_id": task, "condition": cond, "seed": seed, "success": True, "reason": "verified",
                "agent_prompt_tokens": 10_000, "agent_completion_tokens": 100,
                "compressor_prompt_tokens": 2_000, "compressor_completion_tokens": 50,
                "total_tokens": 12_150, "peak_tokens": 4_000, "model": model, "backend": backend,
            }
            payload.update(result or {})
            (d / "result.json").write_text(json.dumps(payload), encoding="utf-8")

    def poll(self):
        if self._polls > 0:
            self._polls -= 1
            return None
        if self.returncode is None:
            self.returncode = 0
            FakeProc.live -= 1
        return self.returncode

    def terminate(self):
        self.returncode = -1


def _parse(cmd, env):
    model = env.get("ASCC_MODEL", "")
    if "eval.matrix" in cmd:
        i = cmd.index("--tasks"); task = cmd[i + 1]
        i = cmd.index("--conditions"); cond = cmd[i + 1]
        i = cmd.index("--backend"); backend = cmd[i + 1]
        i = cmd.index("--seed"); seed = int(cmd[i + 1])
        return task, cond, backend, seed, model
    if "eval.knob_sweep" in cmd:
        i = cmd.index("eval.knob_sweep")
        task, backend, arm = cmd[i + 1], cmd[i + 2], cmd[i + 3]
        return task, _arm_cond(arm), backend, 0, model
    if "--run-arm" in cmd:
        i = cmd.index("--run-arm")
        task, arm, backend, seed = cmd[i + 1], cmd[i + 2], cmd[i + 3], int(cmd[i + 4])
        return task, _arm_cond(arm), backend, seed, model
    raise AssertionError(f"unexpected cmd {cmd}")


def _reachable(model_id, base_url):
    return {"model_id": model_id, "base_url": base_url, "reachable": True,
            "usage": {"prompt_tokens": 9, "completion_tokens": 1}, "usage_fields": ["completion_tokens", "prompt_tokens"],
            "error": None}


def _unreachable_openrouter(model_id, base_url):
    r = _reachable(model_id, base_url)
    if "openrouter" in base_url:
        r.update({"reachable": False, "usage": None, "usage_fields": [], "error": "AuthenticationError: 401"})
    return r


@pytest.fixture(autouse=True)
def _reset_fake():
    FakeProc.live = FakeProc.max_live = FakeProc.seq = 0
    yield


def _runner(tmp_path, jobs, **kw):
    kw.setdefault("cap_usd", 100.0)
    kw.setdefault("prices", PRICES)
    kw.setdefault("popen", FakeProc)
    kw.setdefault("ping", _reachable)
    kw.setdefault("poll_s", 0)
    kw.setdefault("base_env", {"OPENROUTER_API_KEY": "sk-or-very-secret-value-1234", "PATH": "x"})
    kw.setdefault("ledger_path", tmp_path / "analysis" / f"batch_ledger_{time.time_ns()}.json")
    kw.setdefault("out", io.StringIO())
    return batch.BatchRunner(jobs, root=tmp_path, **kw)


# --------------------------------------------------------------------------- plan


def test_expand_jobs_one_job_per_seed_and_runner_choice():
    jobs = batch.expand_jobs(_cells(), arm_condition=_arm_cond)
    assert [j.seed for j in jobs] == [0, 1, 0, 0]
    assert [j.runner for j in jobs] == ["matrix", "matrix", "knob_sweep", "knob_sweep"]
    assert jobs[2].condition == "C7" and jobs[2].run_prefix() == "T31C_C7_llm_s0_"
    seeded_arm = batch.expand_jobs([{**_cells()[1], "seeds": [3]}], arm_condition=_arm_cond)[0]
    assert seeded_arm.runner == "batch_arm"
    assert batch.build_command(seeded_arm, "py")[1:] == ["-m", "eval.batch", "--run-arm", "T31C", "C7_full", "llm", "3"]
    assert batch.build_command(jobs[0], "py")[1:] == [
        "-m", "eval.matrix", "--tasks", "T31C", "--conditions", "C0", "--backend", "llm", "--seed", "0"]


def test_expand_jobs_rejects_bad_cells():
    with pytest.raises(ValueError):
        batch.expand_jobs([{"task": "T1", "model_id": "m", "base_url": "u"}], arm_condition=_arm_cond)
    with pytest.raises(ValueError):
        batch.expand_jobs([{"task": "T1", "arm": "a", "condition": "C0", "model_id": "m", "base_url": "u"}],
                          arm_condition=_arm_cond)
    with pytest.raises(ValueError, match="duplicate"):
        c = {"task": "T1", "condition": "C0", "model_id": "m", "base_url": "u"}
        batch.expand_jobs([c, dict(c)], arm_condition=_arm_cond)


def test_cost_from_price_table_and_estimates():
    assert batch.cost_from_tokens(PRICES, "codestral-latest", 1_000_000, 1_000_000) == pytest.approx(1.20)
    assert batch.cost_from_tokens(PRICES, "nope", 1, 1) is None
    jobs = batch.expand_jobs(_cells(), arm_condition=_arm_cond)
    assert batch.estimate_job_usd(jobs[0], PRICES) == pytest.approx(100_000 / 1e6 * 0.30 + 1_000 / 1e6 * 0.90)
    assert batch.estimate_job_usd(jobs[3], PRICES) == 0.0  # oracle is free


def test_env_watchdog_passthrough_and_redaction():
    jobs = batch.expand_jobs(_cells(), arm_condition=_arm_cond)
    base = {"ASCC_WATCHDOG_TOKENS": "1", "ASCC_MODEL": "old", "MISTRAL_API_KEY": "abcdefgh12345678"}
    env0 = batch.build_env(jobs[0], base, watchdog_tokens="50", watchdog_sec="7")
    assert env0["ASCC_WATCHDOG_TOKENS"] == "123"  # cell env beats the flag
    assert env0["ASCC_WATCHDOG_SEC"] == "7"
    assert env0["ASCC_MODEL"] == "codestral-latest" and env0["ASCC_BASE_URL"] == MISTRAL
    env2 = batch.build_env(jobs[2], base, watchdog_tokens="50")
    assert env2["ASCC_WATCHDOG_TOKENS"] == "50" and env2["ASCC_CONFIG"] == "configs/model_x.yaml"
    env3 = batch.build_env(jobs[3], base)
    assert env3["ASCC_WATCHDOG_TOKENS"] == "1"  # parent env inherited
    red = batch.redact_env({**env0, "ASCC_API_KEY": "x", "ASCC_HF_TOKEN": "y"})
    assert "MISTRAL_API_KEY" not in red and "PATH" not in red and red["ASCC_WATCHDOG_TOKENS"] == "123"
    assert "ASCC_API_KEY" not in red and "ASCC_HF_TOKEN" not in red


# --------------------------------------------------------------------------- run


def test_run_writes_ledger_with_tokens_and_cost(tmp_path):
    jobs = batch.expand_jobs(_cells(), arm_condition=_arm_cond)
    r = _runner(tmp_path, jobs, max_parallel=2)
    assert r.run() == batch.EXIT_OK
    led = json.loads(r.ledger.path.read_text(encoding="utf-8"))
    assert led["status"] == "finished" and led["totals"]["done"] == 4
    e0 = led["jobs"][0]
    assert e0["status"] == "done" and e0["start"] and e0["end"] and e0["result_json"].endswith("result.json")
    assert e0["tokens"] == {"prompt": 12_000, "completion": 150, "total": 12_150, "peak": 4_000, "cached": 0}
    assert e0["cost_usd"] == pytest.approx(12_000 / 1e6 * 0.30 + 150 / 1e6 * 0.90)
    assert e0["cost_source"] == "price_table" and e0["success"] is True
    assert Path(e0["run_dir"]).name.startswith("T31C_C0_llm_s0_")
    oracle = led["jobs"][3]
    assert oracle["cost_usd"] == 0.0 and oracle["cost_source"] == "oracle"
    assert led["totals"]["cost_usd"] == pytest.approx(sum(e["cost_usd"] for e in led["jobs"]) + sum(p["cost_usd"] for p in led["pings"]))
    assert len(led["pings"]) == 2 and all(p["reachable"] for p in led["pings"])
    assert Path(e0["log_path"]).exists()
    text = r.ledger.path.read_text(encoding="utf-8")
    assert "sk-or-very-secret-value-1234" not in text
    assert FakeProc.max_live <= 2


def test_result_cost_usd_total_wins_over_price_table(tmp_path):
    jobs = batch.expand_jobs(_cells()[:1], arm_condition=_arm_cond)
    popen = lambda *a, **k: FakeProc(*a, **k, result={"cost_usd_total": 0.777})  # noqa: E731
    r = _runner(tmp_path, jobs, popen=popen)
    assert r.run() == batch.EXIT_OK
    e = r.ledger.data["jobs"][0]
    assert e["cost_usd"] == 0.777 and e["cost_source"] == "result.cost_usd_total"


def test_parallel_limit_respected(tmp_path):
    cells = [{"task": f"T{i}", "condition": "C0", "backend": "oracle", "model_id": "m", "base_url": "u"} for i in range(6)]
    jobs = batch.expand_jobs(cells, arm_condition=_arm_cond)
    popen = lambda *a, **k: FakeProc(*a, **k, polls=3)  # noqa: E731
    r = _runner(tmp_path, jobs, popen=popen, max_parallel=3)
    assert r.run() == batch.EXIT_OK
    assert FakeProc.max_live == 3


def test_cap_refuses_new_cells_and_exits_nonzero(tmp_path):
    # 3 llm jobs: est $0.0309, $0.0309, $0.0208; actual ~$0.0037 each. After the first
    # finishes the projection for the second is 0.0037 + 0.0309 = 0.0346 > 0.033.
    jobs = batch.expand_jobs(_cells()[:2], arm_condition=_arm_cond)
    out = io.StringIO()
    r = _runner(tmp_path, jobs, cap_usd=0.033, max_parallel=1, out=out)
    assert r.run() == batch.EXIT_CAP
    led = r.ledger.data
    assert led["status"] == "cap_hit"
    statuses = [e["status"] for e in led["jobs"]]
    assert statuses.count("done") == 1 and statuses.count("skipped") == 2
    assert all(e["reason"] == "cap_usd" for e in led["jobs"] if e["status"] == "skipped")
    assert led["totals"]["cost_usd"] <= 0.033
    assert "CAP:" in out.getvalue()


def test_cap_counts_running_estimates(tmp_path):
    cells = [{"task": f"T{i}", "condition": "C0", "backend": "llm", "model_id": "codestral-latest", "base_url": MISTRAL,
              "est_prompt_tokens": 100_000, "est_completion_tokens": 0} for i in range(3)]  # $0.03 each
    jobs = batch.expand_jobs(cells, arm_condition=_arm_cond)
    popen = lambda *a, **k: FakeProc(*a, **k, polls=2)  # noqa: E731
    r = _runner(tmp_path, jobs, popen=popen, cap_usd=0.05, max_parallel=4)
    assert r.run() == batch.EXIT_CAP
    assert FakeProc.max_live == 1  # second cell would project 0.06 > 0.05 while the first is still running


def test_unpriced_llm_model_is_refused_before_any_spend(tmp_path):
    cells = [{"task": "T1", "condition": "C0", "backend": "llm", "model_id": "mystery/model", "base_url": OR}]
    jobs = batch.expand_jobs(cells, arm_condition=_arm_cond)
    r = _runner(tmp_path, jobs)
    assert r.run() == batch.EXIT_PLAN
    assert FakeProc.seq == 0 and r.ledger.data["jobs"][0]["status"] == "skipped"


def test_ping_unreachable_family_is_skipped(tmp_path):
    jobs = batch.expand_jobs(_cells(), arm_condition=_arm_cond)
    r = _runner(tmp_path, jobs, ping=_unreachable_openrouter)
    assert r.run() == batch.EXIT_FAILED
    by = {e["key"]: e for e in r.ledger.data["jobs"]}
    gpt = [e for e in by.values() if e["model_id"] == "openai/gpt-4.1-mini"][0]
    assert gpt["status"] == "skipped" and gpt["reason"] == "ping_unreachable"
    assert sum(1 for e in by.values() if e["status"] == "done") == 3
    pings = r.ledger.data["pings"]
    assert [p["reachable"] for p in pings] == [True, False]


def test_skip_ping_bypasses_probe(tmp_path):
    jobs = batch.expand_jobs(_cells()[:1], arm_condition=_arm_cond)
    calls = []
    r = _runner(tmp_path, jobs, ping=lambda m, b: calls.append(m) or _reachable(m, b), skip_ping=True)
    assert r.run() == batch.EXIT_OK and calls == [] and r.ledger.data["pings"] == []


def test_missing_result_json_marks_failed(tmp_path):
    jobs = batch.expand_jobs(_cells()[:1], arm_condition=_arm_cond)
    popen = lambda *a, **k: FakeProc(*a, **k, write=False)  # noqa: E731
    r = _runner(tmp_path, jobs, popen=popen)
    assert r.run() == batch.EXIT_FAILED
    assert all(e["status"] == "failed" and "no result.json" in e["reason"] for e in r.ledger.data["jobs"])


def test_resume_skips_finished_and_carries_dollars(tmp_path):
    jobs = batch.expand_jobs(_cells(), arm_condition=_arm_cond)
    first = _runner(tmp_path, jobs, cap_usd=0.033, max_parallel=1)
    assert first.run() == batch.EXIT_CAP
    done_keys = {e["key"] for e in first.ledger.data["jobs"] if e["status"] == "done"}
    assert len(done_keys) == 1
    spent_first = first.ledger.spent_usd()

    launched = []
    popen = lambda *a, **k: launched.append(a[0]) or FakeProc(*a, **k)  # noqa: E731
    second = _runner(tmp_path, jobs, popen=popen, cap_usd=100.0, resume_from=first.ledger.path)
    assert second.ledger.path != first.ledger.path
    assert second.run() == batch.EXIT_OK
    led = second.ledger.data
    assert led["resume_from"] == str(first.ledger.path)
    carried = [e for e in led["jobs"] if e.get("resumed_from")]
    assert {e["key"] for e in carried} == done_keys
    assert len(launched) == len(jobs) - 1
    assert led["totals"]["done"] == len(jobs)
    assert led["totals"]["cost_usd"] >= spent_first


# --------------------------------------------------------------------------- cli


def test_dry_run_prints_plan_and_runs_nothing(tmp_path, capsys, monkeypatch):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"cells": _cells()}), encoding="utf-8")
    pt = tmp_path / "price_table.json"
    pt.write_text(json.dumps({"prices": PRICES}), encoding="utf-8")
    monkeypatch.setattr(batch, "_arm_condition_from_knob_sweep", _arm_cond)
    monkeypatch.setattr(batch.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    rc = batch.main(["--plan", str(plan), "--dry-run", "--price-table", str(pt), "--cap-usd", "10"])
    out = capsys.readouterr().out
    assert rc == batch.EXIT_OK
    assert "estimated total: $" in out and "4 job(s), 2 llm family(ies)" in out
    rc = batch.main(["--plan", str(plan), "--dry-run", "--price-table", str(pt), "--cap-usd", "0.01"])
    assert rc == batch.EXIT_CAP and "WOULD EXCEED CAP" in capsys.readouterr().out
    assert not list((tmp_path / "analysis").glob("batch_ledger_*")) if (tmp_path / "analysis").exists() else True


def test_real_knob_sweep_arm_resolves_condition():
    jobs = batch.expand_jobs([{"task": "T31C", "arm": "C7_full", "backend": "oracle", "model_id": "m", "base_url": "u"}])
    assert jobs[0].condition == "C7"
    with pytest.raises(ValueError):
        batch.expand_jobs([{"task": "T31C", "arm": "NOPE", "backend": "oracle", "model_id": "m", "base_url": "u"}])


# --------------------------------------------------------------------------- pong probe


class _FakeUsage:
    def model_dump(self):
        return {"prompt_tokens": 9, "completion_tokens": 1, "total_tokens": 10,
                "prompt_tokens_details": {"cached_tokens": 0}, "cost": 0.00001}


class _FakeResp:
    usage = _FakeUsage()

    class _Choice:
        finish_reason = "length"

        class message:
            content = "PONG"

    choices = [_Choice()]


class _FakeClient:
    def __init__(self, model_id, base_url, max_tokens, *, fail=None):
        self.model = model_id
        self.extra_body = {"reasoning": {"exclude": True}} if "openrouter" in base_url else None
        self.calls = []
        self._fail = fail
        outer = self

        class _Completions:
            def create(self, **kw):
                outer.calls.append(kw)
                if outer._fail:
                    raise outer._fail
                return _FakeResp()

        class _Chat:
            completions = _Completions()

        class _Inner:
            chat = _Chat()

        self.client = _Inner()


def test_pong_probe_reports_usage_fields():
    made = {}

    def factory(m, b, t):
        made["c"] = _FakeClient(m, b, t)
        return made["c"]

    row = pong_probe.ping("openai/gpt-4.1-mini", OR, client_factory=factory)
    assert row["reachable"] is True and row["content"] == "PONG" and row["finish_reason"] == "length"
    assert row["usage_fields"] == ["completion_tokens", "cost", "prompt_tokens", "prompt_tokens_details.cached_tokens", "total_tokens"]
    kw = made["c"].calls[0]
    assert kw["max_tokens"] == 1 and kw["temperature"] == 0.0 and kw["extra_body"] == {"reasoning": {"exclude": True}}
    assert kw["messages"][0]["content"] == pong_probe.PING_PROMPT


def test_pong_probe_unreachable_is_redacted(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-super-secret-9999")
    err = RuntimeError("401 bad key sk-or-super-secret-9999 rejected")
    row = pong_probe.ping("x", OR, client_factory=lambda m, b, t: _FakeClient(m, b, t, fail=err))
    assert row["reachable"] is False and row["usage"] is None
    assert "sk-or-super-secret-9999" not in row["error"] and "***" in row["error"]


def test_pong_probe_make_client_uses_llm_key_routing(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key-0000")
    c = pong_probe.make_client("codestral-latest", MISTRAL, 1)
    assert c.model == "codestral-latest" and c.max_tokens == 1 and c.temperature == 0.0
    assert not c.extra_body  # mistral: no reasoning/thinking extra body
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-or-key-0000")
    c2 = pong_probe.make_client("openai/gpt-4.1-mini", OR, 1)
    assert c2.extra_body.get("reasoning") == {"exclude": True}


def test_families_from_plan(tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(_cells()), encoding="utf-8")
    assert pong_probe.families_from_plan(plan) == [("codestral-latest", MISTRAL), ("openai/gpt-4.1-mini", OR)]
