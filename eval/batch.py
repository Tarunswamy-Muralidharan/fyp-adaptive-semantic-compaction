"""Resumable parallel batch runner with a dollar ledger and a hard stop.

Plan file (JSON): a list of cells, or {"cells": [...]}. Each cell:

    {
      "task": "T31C",
      "arm": "C7_full"            # knob_sweep arm  (or "condition": "C0" for eval.matrix)
      "backend": "llm",           # llm | oracle (oracle cells cost $0 and are not pinged)
      "model_id": "codestral-latest",
      "base_url": "https://api.mistral.ai/v1",
      "config_path": "configs/model_codestral.yaml",   # optional, passed as ASCC_CONFIG
      "seeds": [0, 1, 2],         # optional, default [0]; one job per seed
      "env": {"ASCC_PROMPT": "v2", "ASCC_TOOL_SHIM": "1", "ASCC_WATCHDOG_TOKENS": "300000"},
      "est_prompt_tokens": 300000, "est_completion_tokens": 6000   # optional cost estimate
    }

Every (cell, seed) job runs as its own subprocess with the cell's env:
    condition cells -> python -m eval.matrix --tasks T --conditions C --backend B --seed S
    arm cells, seed 0 -> python -m eval.knob_sweep T B ARM
    arm cells, seed>0 -> python -m eval.batch --run-arm T ARM B S   (knob_sweep has no seed flag)

The ledger analysis/batch_ledger_<stamp>.json records per job: start/end, command,
run_dir, result.json path, tokens, cost_usd (result.json cost_usd_total when
present, else tokens x analysis/price_table.json) and a running total.

Hard stop: --cap-usd. Before launching a job the projected total
(spent + estimates of running jobs + this job's estimate) must stay under the
cap; otherwise the runner refuses to start more cells, waits for running ones,
and exits 3. --resume <ledger> carries finished jobs (and their dollars) into a
NEW ledger and runs only the rest. --dry-run prints the plan and estimate.
Each llm family is pinged (eval/pong_probe.py, 1 token) before spending unless
--skip-ping.

Nothing here touches configs/default.yaml or any existing code path.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PRICE_TABLE = ROOT / "analysis" / "price_table.json"
EXIT_OK = 0
EXIT_FAILED = 1
EXIT_PLAN = 2
EXIT_CAP = 3
DEFAULT_EST_PROMPT = 300_000
DEFAULT_EST_COMPLETION = 6_000


def utc_stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --------------------------------------------------------------------------- prices


def load_price_table(path: Path = PRICE_TABLE) -> dict[str, dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("prices", data)


def price_for(prices: dict[str, dict[str, Any]], model_id: str) -> dict[str, Any] | None:
    if model_id in prices:
        return prices[model_id]
    low = {k.lower(): v for k, v in prices.items()}
    return low.get(model_id.lower())


def cost_from_tokens(
    prices: dict[str, dict[str, Any]], model_id: str, prompt_tokens: int, completion_tokens: int
) -> float | None:
    p = price_for(prices, model_id)
    if p is None:
        return None
    return round(
        prompt_tokens / 1e6 * float(p["input"]) + completion_tokens / 1e6 * float(p["output"]), 6
    )


# --------------------------------------------------------------------------- plan


@dataclass
class Job:
    cell_id: str
    task: str
    backend: str
    model_id: str
    base_url: str
    seed: int
    arm: str | None = None
    condition: str | None = None
    config_path: str | None = None
    env: dict[str, str] = field(default_factory=dict)
    est_prompt_tokens: int = DEFAULT_EST_PROMPT
    est_completion_tokens: int = DEFAULT_EST_COMPLETION
    runner: str = "matrix"

    @property
    def key(self) -> str:
        return f"{self.task}|{self.arm or self.condition}|{self.backend}|{self.model_id}|{self.base_url}|s{self.seed}"

    @property
    def family(self) -> tuple[str, str]:
        return (self.model_id, self.base_url)

    @property
    def label(self) -> str:
        return f"{self.cell_id}/s{self.seed}"

    def run_prefix(self) -> str:
        return f"{self.task}_{self.condition}_{self.backend}_s{self.seed}_"


def load_plan(path: Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cells = data.get("cells") if isinstance(data, dict) else data
    if not isinstance(cells, list) or not cells:
        raise ValueError(f"plan {path}: expected a non-empty list of cells")
    return cells


def _arm_condition_from_knob_sweep(arm: str) -> str:
    from eval.knob_sweep import ARMS  # lazy: pulls in the harness

    if arm not in ARMS:
        raise ValueError(f"unknown knob_sweep arm {arm!r}")
    return str(ARMS[arm].get("policy", "C4"))


def expand_jobs(
    cells: list[dict[str, Any]],
    *,
    arm_condition: Callable[[str], str] = _arm_condition_from_knob_sweep,
    default_est: tuple[int, int] = (DEFAULT_EST_PROMPT, DEFAULT_EST_COMPLETION),
) -> list[Job]:
    jobs: list[Job] = []
    for i, c in enumerate(cells):
        for req in ("task", "model_id", "base_url"):
            if not c.get(req):
                raise ValueError(f"cell {i}: missing {req!r}")
        arm = c.get("arm")
        cond = c.get("condition")
        if bool(arm) == bool(cond):
            raise ValueError(f"cell {i}: give exactly one of 'arm' or 'condition'")
        backend = str(c.get("backend", "llm"))
        if backend not in {"llm", "oracle"}:
            raise ValueError(f"cell {i}: backend must be llm or oracle, got {backend!r}")
        seeds = c.get("seeds", [0])
        if isinstance(seeds, int):
            seeds = [seeds]
        if not seeds:
            raise ValueError(f"cell {i}: seeds is empty")
        env = {str(k): str(v) for k, v in (c.get("env") or {}).items()}
        if arm:
            cond = arm_condition(str(arm))
        cell_id = str(c.get("id") or f"{c['task']}_{arm or cond}_{backend}_{c['model_id']}").replace("/", "-")
        for s in seeds:
            s = int(s)
            if arm:
                runner = "knob_sweep" if s == 0 else "batch_arm"
            else:
                runner = "matrix"
            jobs.append(
                Job(
                    cell_id=cell_id,
                    task=str(c["task"]),
                    backend=backend,
                    model_id=str(c["model_id"]),
                    base_url=str(c["base_url"]),
                    seed=s,
                    arm=str(arm) if arm else None,
                    condition=str(cond),
                    config_path=str(c["config_path"]) if c.get("config_path") else None,
                    env=env,
                    est_prompt_tokens=int(c.get("est_prompt_tokens", default_est[0])),
                    est_completion_tokens=int(c.get("est_completion_tokens", default_est[1])),
                    runner=runner,
                )
            )
    keys = [j.key for j in jobs]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise ValueError(f"duplicate jobs in plan: {dupes}")
    return jobs


def estimate_job_usd(job: Job, prices: dict[str, dict[str, Any]]) -> float | None:
    if job.backend == "oracle":
        return 0.0
    return cost_from_tokens(prices, job.model_id, job.est_prompt_tokens, job.est_completion_tokens)


def build_command(job: Job, python: str = sys.executable) -> list[str]:
    if job.runner == "matrix":
        return [
            python, "-m", "eval.matrix",
            "--tasks", job.task, "--conditions", str(job.condition),
            "--backend", job.backend, "--seed", str(job.seed),
        ]
    if job.runner == "knob_sweep":
        return [python, "-m", "eval.knob_sweep", job.task, job.backend, str(job.arm)]
    if job.runner == "batch_arm":
        return [python, "-m", "eval.batch", "--run-arm", job.task, str(job.arm), job.backend, str(job.seed)]
    raise ValueError(f"unknown runner {job.runner!r}")


def build_env(
    job: Job,
    base_env: dict[str, str] | None = None,
    *,
    watchdog_tokens: str | None = None,
    watchdog_sec: str | None = None,
) -> dict[str, str]:
    """Cell env = parent env + family routing + cell.env; watchdog passthrough.

    Precedence for ASCC_WATCHDOG_TOKENS / ASCC_WATCHDOG_SEC: cell.env, then the
    --watchdog-* flags, then the parent environment.
    """
    env = dict(os.environ if base_env is None else base_env)
    env["ASCC_MODEL"] = job.model_id
    env["ASCC_BASE_URL"] = job.base_url
    if job.config_path:
        env["ASCC_CONFIG"] = job.config_path
    if watchdog_tokens is not None:
        env["ASCC_WATCHDOG_TOKENS"] = str(watchdog_tokens)
    if watchdog_sec is not None:
        env["ASCC_WATCHDOG_SEC"] = str(watchdog_sec)
    env.update(job.env)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["ASCC_BATCH_CELL"] = job.label
    return env


def looks_secret(name: str) -> bool:
    """*_KEY / *_SECRET / *_PASSWORD / *_TOKEN, but not counters like ASCC_WATCHDOG_TOKENS."""
    u = name.upper()
    if any(m in u for m in ("KEY", "SECRET", "PASSWORD")):
        return True
    return "TOKEN" in u and not u.endswith("TOKENS")


def redact_env(env: dict[str, str]) -> dict[str, str]:
    """ASCC_* settings only, minus anything that looks like a secret."""
    return {k: v for k, v in env.items() if k.startswith("ASCC_") and not looks_secret(k)}


# --------------------------------------------------------------------------- results


def tokens_from_result(r: dict[str, Any]) -> dict[str, int]:
    prompt = int(r.get("agent_prompt_tokens", 0) or 0) + int(r.get("compressor_prompt_tokens", 0) or 0)
    completion = int(r.get("agent_completion_tokens", 0) or 0) + int(
        r.get("compressor_completion_tokens", 0) or 0
    )
    total = int(r.get("total_tokens", prompt + completion) or 0)
    return {
        "prompt": prompt,
        "completion": completion,
        "total": total,
        "peak": int(r.get("peak_tokens", 0) or 0),
        "cached": int(r.get("cached_tokens", 0) or 0),
    }


def job_cost(job: Job, r: dict[str, Any], prices: dict[str, dict[str, Any]]) -> tuple[float | None, str]:
    if r.get("cost_usd_total") is not None:
        return float(r["cost_usd_total"]), "result.cost_usd_total"
    if job.backend == "oracle":
        return 0.0, "oracle"
    t = tokens_from_result(r)
    c = cost_from_tokens(prices, job.model_id, t["prompt"], t["completion"])
    return c, ("price_table" if c is not None else "unpriced")


def find_run_dir(
    traj_dir: Path, job: Job, started_at: float, claimed: set[str], slop_s: float = 5.0
) -> Path | None:
    """Newest trajectories/<task>_<cond>_<backend>_s<seed>_* created by this job."""
    cands = []
    for d in traj_dir.glob(job.run_prefix() + "*"):
        rj = d / "result.json"
        if not rj.exists() or str(d) in claimed:
            continue
        try:
            mtime = rj.stat().st_mtime
        except OSError:
            continue
        if mtime + slop_s < started_at:
            continue
        model = ""
        try:
            model = str(json.loads(rj.read_text(encoding="utf-8")).get("model", "") or "")
        except Exception:  # noqa: BLE001
            pass
        model_ok = job.backend != "llm" or not model or model == job.model_id
        cands.append((model_ok, mtime, d))
    if not cands:
        return None
    cands.sort(key=lambda x: (x[0], x[1]))
    best = cands[-1]
    return best[2] if best[0] else None


# --------------------------------------------------------------------------- ledger


class Ledger:
    def __init__(self, path: Path, meta: dict[str, Any]):
        self.path = Path(path)
        self.data: dict[str, Any] = {
            "stamp": meta.get("stamp") or utc_stamp(),
            "created": now_iso(),
            **meta,
            "pings": [],
            "jobs": [],
            "totals": {},
            "status": "running",
        }

    @staticmethod
    def load(path: Path) -> dict[str, Any]:
        return json.loads(Path(path).read_text(encoding="utf-8"))

    def entry(self, key: str) -> dict[str, Any]:
        for e in self.data["jobs"]:
            if e["key"] == key:
                return e
        raise KeyError(key)

    def add(self, entry: dict[str, Any]) -> None:
        self.data["jobs"].append(entry)

    def spent_usd(self) -> float:
        s = sum(float(e.get("cost_usd") or 0.0) for e in self.data["jobs"] if e["status"] in {"done", "failed"})
        s += sum(float(p.get("cost_usd") or 0.0) for p in self.data["pings"])
        return round(s, 6)

    def running_est_usd(self) -> float:
        return round(sum(float(e.get("est_usd") or 0.0) for e in self.data["jobs"] if e["status"] == "running"), 6)

    def totals(self) -> dict[str, Any]:
        jobs = self.data["jobs"]
        by = {}
        for st in ("pending", "running", "done", "failed", "skipped"):
            by[st] = sum(1 for e in jobs if e["status"] == st)
        return {
            "cost_usd": self.spent_usd(),
            "tokens_total": sum(int((e.get("tokens") or {}).get("total", 0)) for e in jobs),
            "prompt_tokens": sum(int((e.get("tokens") or {}).get("prompt", 0)) for e in jobs),
            "completion_tokens": sum(int((e.get("tokens") or {}).get("completion", 0)) for e in jobs),
            "unpriced_jobs": sum(1 for e in jobs if e["status"] == "done" and e.get("cost_source") == "unpriced"),
            **by,
        }

    def save(self) -> None:
        self.data["totals"] = self.totals()
        self.data["updated"] = now_iso()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)


def _entry_for(job: Job, est_usd: float | None) -> dict[str, Any]:
    d = asdict(job)
    d["env"] = redact_env(job.env)
    d.update(
        {
            "key": job.key,
            "status": "pending",
            "est_usd": est_usd,
            "start": None,
            "end": None,
            "wall_s": None,
            "cmd": None,
            "returncode": None,
            "run_dir": None,
            "result_json": None,
            "log_path": None,
            "tokens": None,
            "cost_usd": None,
            "cost_source": None,
            "success": None,
            "reason": None,
        }
    )
    return d


# --------------------------------------------------------------------------- runner


class BatchRunner:
    def __init__(
        self,
        jobs: list[Job],
        *,
        cap_usd: float,
        ledger_path: Path,
        prices: dict[str, dict[str, Any]],
        root: Path = ROOT,
        max_parallel: int = 4,
        popen: Callable[..., Any] = subprocess.Popen,
        ping: Callable[[str, str], dict[str, Any]] | None = None,
        skip_ping: bool = False,
        watchdog_tokens: str | None = None,
        watchdog_sec: str | None = None,
        base_env: dict[str, str] | None = None,
        poll_s: float = 2.0,
        resume_from: Path | None = None,
        log_dir: Path | None = None,
        meta: dict[str, Any] | None = None,
        out: Any = None,
    ):
        self.jobs = jobs
        self.cap_usd = float(cap_usd)
        self.prices = prices
        self.root = Path(root)
        self.traj_dir = self.root / "trajectories"
        self.max_parallel = max(1, int(max_parallel))
        self.popen = popen
        self.ping = ping
        self.skip_ping = skip_ping
        self.watchdog_tokens = watchdog_tokens
        self.watchdog_sec = watchdog_sec
        self.base_env = base_env
        self.poll_s = poll_s
        self.out = out or sys.stdout
        stamp = utc_stamp()
        self.log_dir = Path(log_dir) if log_dir else self.root / "analysis" / f"batch_logs_{stamp}"
        self.ledger = Ledger(
            ledger_path,
            {
                "stamp": stamp,
                "cap_usd": self.cap_usd,
                "max_parallel": self.max_parallel,
                "resume_from": str(resume_from) if resume_from else None,
                **(meta or {}),
            },
        )
        self.cap_hit = False
        self.claimed: set[str] = set()
        self.procs: dict[str, tuple[Any, Job, float, Any]] = {}
        for j in jobs:
            self.ledger.add(_entry_for(j, estimate_job_usd(j, self.prices)))
        if resume_from:
            self._apply_resume(Path(resume_from))

    # -- helpers
    def say(self, msg: str) -> None:
        print(msg, file=self.out, flush=True)

    def _apply_resume(self, path: Path) -> None:
        old = Ledger.load(path)
        old_done = {e["key"]: e for e in old.get("jobs", []) if e.get("status") == "done"}
        n = 0
        for e in self.ledger.data["jobs"]:
            prev = old_done.get(e["key"])
            if prev is None:
                continue
            e.update({k: prev.get(k) for k in prev if k not in {"est_usd", "env"}})
            e["status"] = "done"
            e["resumed_from"] = str(path)
            n += 1
        for p in old.get("pings", []):
            p = dict(p)
            p["resumed_from"] = str(path)
            self.ledger.data["pings"].append(p)
        self.say(f"resume: {n} finished job(s) carried over from {path.name}; spent so far ${self.ledger.spent_usd():.4f}")

    def _pending(self) -> list[dict[str, Any]]:
        return [e for e in self.ledger.data["jobs"] if e["status"] == "pending"]

    def _job(self, key: str) -> Job:
        for j in self.jobs:
            if j.key == key:
                return j
        raise KeyError(key)

    def _skip_all_pending(self, reason: str) -> None:
        for e in self._pending():
            e["status"] = "skipped"
            e["reason"] = reason

    def _projected(self, extra: float | None) -> float:
        return self.ledger.spent_usd() + self.ledger.running_est_usd() + float(extra or 0.0)

    # -- ping
    def _ping_families(self) -> set[tuple[str, str]]:
        bad: set[tuple[str, str]] = set()
        fams: list[tuple[str, str]] = []
        for e in self._pending():
            if e["backend"] != "llm":
                continue
            fam = (e["model_id"], e["base_url"])
            if fam not in fams:
                fams.append(fam)
        if self.skip_ping or not fams:
            return bad
        if self.ping is None:
            from eval.pong_probe import ping as _ping

            self.ping = lambda m, b: _ping(m, b, max_tokens=1)
        for model_id, base_url in fams:
            row = dict(self.ping(model_id, base_url))
            usage = row.get("usage") or {}
            cost = None
            if isinstance(usage, dict) and usage.get("cost") is not None:
                try:
                    cost = float(usage["cost"])
                except (TypeError, ValueError):
                    cost = None
            if cost is None and row.get("reachable"):
                cost = cost_from_tokens(
                    self.prices,
                    model_id,
                    int((usage or {}).get("prompt_tokens", 0) or 0),
                    int((usage or {}).get("completion_tokens", 0) or 0),
                ) or 0.0
            row["cost_usd"] = cost or 0.0
            self.ledger.data["pings"].append(row)
            flag = "reachable" if row.get("reachable") else "UNREACHABLE"
            self.say(f"ping {flag:11} {model_id} @ {base_url} fields={row.get('usage_fields')} err={row.get('error')}")
            if not row.get("reachable"):
                bad.add((model_id, base_url))
        for e in self._pending():
            if e["backend"] == "llm" and (e["model_id"], e["base_url"]) in bad:
                e["status"] = "skipped"
                e["reason"] = "ping_unreachable"
        self.ledger.save()
        return bad

    # -- launch / reap
    def _launch(self, e: dict[str, Any]) -> None:
        job = self._job(e["key"])
        cmd = build_command(job)
        env = build_env(job, self.base_env, watchdog_tokens=self.watchdog_tokens, watchdog_sec=self.watchdog_sec)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.log_dir / f"{job.cell_id}_s{job.seed}.log"
        log_fh = open(log_path, "a", encoding="utf-8")
        started = time.time()
        proc = self.popen(cmd, cwd=str(self.root), env=env, stdout=log_fh, stderr=subprocess.STDOUT)
        e.update(
            {
                "status": "running",
                "start": now_iso(),
                "cmd": cmd,
                "log_path": str(log_path),
                "env": redact_env(env),
                "pid": getattr(proc, "pid", None),
            }
        )
        self.procs[e["key"]] = (proc, job, started, log_fh)
        self.say(f"start {job.label:40} est=${e.get('est_usd') if e.get('est_usd') is not None else '?'} pid={e['pid']}")

    def _reap(self) -> bool:
        """Collect finished processes; returns True when at least one finished."""
        finished = False
        for key in list(self.procs):
            proc, job, started, log_fh = self.procs[key]
            rc = proc.poll()
            if rc is None:
                continue
            finished = True
            try:
                log_fh.close()
            except Exception:  # noqa: BLE001
                pass
            del self.procs[key]
            e = self.ledger.entry(key)
            e["end"] = now_iso()
            e["wall_s"] = round(time.time() - started, 1)
            e["returncode"] = rc
            run_dir = find_run_dir(self.traj_dir, job, started, self.claimed)
            if run_dir is None:
                e["status"] = "failed"
                e["reason"] = f"no result.json (rc={rc})"
                self.say(f"FAIL  {job.label:40} rc={rc} no result.json; see {e['log_path']}")
                continue
            self.claimed.add(str(run_dir))
            rj = run_dir / "result.json"
            r = json.loads(rj.read_text(encoding="utf-8"))
            cost, source = job_cost(job, r, self.prices)
            e.update(
                {
                    "status": "done",
                    "run_dir": str(run_dir),
                    "result_json": str(rj),
                    "tokens": tokens_from_result(r),
                    "cost_usd": cost,
                    "cost_source": source,
                    "success": r.get("success"),
                    "reason": r.get("reason"),
                }
            )
            self.say(
                f"done  {job.label:40} ok={r.get('success')} total={e['tokens']['total']} "
                f"cost=${cost if cost is not None else '?'} ({source}) running_total=${self.ledger.spent_usd():.4f}"
            )
        return finished

    # -- main loop
    def run(self) -> int:
        self.ledger.save()
        unpriced = [
            e["key"] for e in self._pending() if e["backend"] == "llm" and e.get("est_usd") is None
        ]
        if unpriced:
            self._skip_all_pending("unpriced_model")
            self.ledger.data["status"] = "refused_unpriced"
            self.ledger.save()
            self.say(f"REFUSED: no price_table entry for {sorted({k.split('|')[3] for k in unpriced})}")
            return EXIT_PLAN
        self._ping_families()
        try:
            while True:
                self._reap()
                while len(self.procs) < self.max_parallel and not self.cap_hit:
                    pending = self._pending()
                    if not pending:
                        break
                    e = pending[0]
                    proj = self._projected(e.get("est_usd"))
                    if proj > self.cap_usd:
                        self.cap_hit = True
                        self.say(
                            f"CAP: projected ${proj:.4f} > cap ${self.cap_usd:.2f} "
                            f"(spent ${self.ledger.spent_usd():.4f}, running est ${self.ledger.running_est_usd():.4f}, "
                            f"next {e['key']} est ${e.get('est_usd')}); no new cells"
                        )
                        self._skip_all_pending("cap_usd")
                        break
                    self._launch(e)
                self.ledger.save()
                if not self.procs and (self.cap_hit or not self._pending()):
                    break
                if self.ledger.spent_usd() > self.cap_usd and not self.cap_hit:
                    self.cap_hit = True
                    self.say(f"CAP: spent ${self.ledger.spent_usd():.4f} > cap ${self.cap_usd:.2f}; no new cells")
                    self._skip_all_pending("cap_usd")
                time.sleep(self.poll_s)
        except KeyboardInterrupt:
            self.say("interrupted: terminating running cells")
            for proc, *_ in self.procs.values():
                try:
                    proc.terminate()
                except Exception:  # noqa: BLE001
                    pass
            for e in self.ledger.data["jobs"]:
                if e["status"] == "running":
                    e["status"] = "failed"
                    e["reason"] = "interrupted"
            self._skip_all_pending("interrupted")
            self.ledger.data["status"] = "interrupted"
            self.ledger.save()
            return EXIT_FAILED
        t = self.ledger.totals()
        if self.cap_hit:
            self.ledger.data["status"] = "cap_hit"
            code = EXIT_CAP
        elif t["failed"] or t["skipped"]:
            self.ledger.data["status"] = "finished_with_failures"
            code = EXIT_FAILED
        else:
            self.ledger.data["status"] = "finished"
            code = EXIT_OK
        self.ledger.save()
        self.say(
            f"batch {self.ledger.data['status']}: done={t['done']} failed={t['failed']} skipped={t['skipped']} "
            f"tokens={t['tokens_total']} cost=${t['cost_usd']:.4f} cap=${self.cap_usd:.2f} ledger={self.ledger.path}"
        )
        return code


# --------------------------------------------------------------------------- dry run


def dry_run_report(jobs: list[Job], prices: dict[str, dict[str, Any]], cap_usd: float | None, out: Any = None) -> float | None:
    out = out or sys.stdout
    total: float | None = 0.0
    print(f"{'cell':44} {'seed':>4} {'runner':10} {'est_prompt':>10} {'est_compl':>9} {'est_usd':>9}", file=out)
    for j in jobs:
        est = estimate_job_usd(j, prices)
        if est is None:
            total = None
        elif total is not None:
            total += est
        print(
            f"{j.cell_id:44} {j.seed:>4} {j.runner:10} {j.est_prompt_tokens:>10} {j.est_completion_tokens:>9} "
            f"{(f'{est:.4f}' if est is not None else 'UNPRICED'):>9}",
            file=out,
        )
    fams = sorted({j.family for j in jobs if j.backend == "llm"})
    print(f"\n{len(jobs)} job(s), {len(fams)} llm family(ies): {fams}", file=out)
    if total is None:
        print("estimated total: UNPRICED model present; add it to analysis/price_table.json", file=out)
    else:
        print(f"estimated total: ${total:.4f}" + (f" (cap ${cap_usd:.2f})" if cap_usd is not None else ""), file=out)
        if cap_usd is not None and total > cap_usd:
            print("WOULD EXCEED CAP", file=out)
    return total


# --------------------------------------------------------------------------- child mode


def run_arm_child(task: str, arm: str, backend: str, seed: int) -> int:
    """Seeded knob_sweep arm: same override recipe as eval/knob_sweep.py::main."""
    import copy

    from eval.knob_sweep import ARMS
    from eval.matrix import run_one
    from harness.env import load_config, load_dotenv

    load_dotenv()
    over = ARMS[arm]
    cfg = copy.deepcopy(load_config())
    win = {k[4:]: v for k, v in over.items() if k.startswith("win_")}
    policy_name = over.get("policy", "C4")
    cfg.setdefault("adaptive", {}).update({k: v for k, v in over.items() if not k.startswith("win_") and k != "policy"})
    if win:
        cfg.setdefault("window", {}).update(win)
    r = run_one(task, policy_name, int(seed), backend, cfg)
    print(f"  -> {task} {arm} seed={seed} ok={r['success']} peak={r['peak_tokens']} total={r['total_tokens']} {r['reason']}")
    return 0


# --------------------------------------------------------------------------- cli


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="resumable parallel batch runner with a dollar ledger")
    p.add_argument("--plan", help="plan JSON (list of cells or {'cells': [...]})")
    p.add_argument("--parallel", type=int, default=4, help="max concurrent cells (default 4)")
    p.add_argument("--cap-usd", type=float, help="hard stop: refuse to start cells past this projected spend")
    p.add_argument("--resume", help="previous ledger; finished jobs are carried over and skipped")
    p.add_argument("--dry-run", action="store_true", help="print the plan and estimate, run nothing")
    p.add_argument("--skip-ping", action="store_true", help="do not ping families before spending")
    p.add_argument("--watchdog-tokens", help="ASCC_WATCHDOG_TOKENS for every cell (cell env wins)")
    p.add_argument("--watchdog-sec", help="ASCC_WATCHDOG_SEC for every cell (cell env wins)")
    p.add_argument("--price-table", default=str(PRICE_TABLE))
    p.add_argument("--poll", type=float, default=2.0, help="seconds between polls")
    p.add_argument("--ledger", help="ledger path (default analysis/batch_ledger_<stamp>.json)")
    p.add_argument("--run-arm", nargs=4, metavar=("TASK", "ARM", "BACKEND", "SEED"), help=argparse.SUPPRESS)
    args = p.parse_args(argv)

    if args.run_arm:
        t, a, b, s = args.run_arm
        return run_arm_child(t, a, b, int(s))
    if not args.plan:
        p.error("--plan is required")

    prices = load_price_table(Path(args.price_table))
    try:
        jobs = expand_jobs(load_plan(Path(args.plan)))
    except (ValueError, KeyError) as exc:
        print(f"plan error: {exc}")
        return EXIT_PLAN

    if args.dry_run:
        total = dry_run_report(jobs, prices, args.cap_usd)
        if total is None:
            return EXIT_PLAN
        if args.cap_usd is not None and total > args.cap_usd:
            return EXIT_CAP
        return EXIT_OK

    if args.cap_usd is None:
        p.error("--cap-usd is required for a live run (use --dry-run to only estimate)")

    from harness.env import load_dotenv

    load_dotenv()
    stamp = utc_stamp()
    ledger_path = Path(args.ledger) if args.ledger else ROOT / "analysis" / f"batch_ledger_{stamp}.json"
    runner = BatchRunner(
        jobs,
        cap_usd=args.cap_usd,
        ledger_path=ledger_path,
        prices=prices,
        max_parallel=args.parallel,
        skip_ping=args.skip_ping,
        watchdog_tokens=args.watchdog_tokens,
        watchdog_sec=args.watchdog_sec,
        poll_s=args.poll,
        resume_from=Path(args.resume) if args.resume else None,
        meta={"plan_path": str(args.plan), "price_table": str(args.price_table), "argv": list(argv or sys.argv[1:])},
    )
    return runner.run()


if __name__ == "__main__":
    raise SystemExit(main())
