"""Head-to-head on ACON's official nq_multi_8 test items.

Data: microsoft/acon experiments/smolagents/data/nq_multi_8/test.jsonl
We retrieve local Wikipedia extracts (no Search-R1 server) and run our C0/C4
agent. Scoring uses ACON's EM / F1 helpers.

This is their test questions, not AppWorld. Peak-cut vs C0 is the comparable metric.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ACON_TEST = Path(r"C:\Users\tmswa\Projects\acon\experiments\smolagents\data\nq_multi_8\test.jsonl")
ACON_EVAL = Path(r"C:\Users\tmswa\Projects\acon\experiments\smolagents")
CACHE = ROOT / "analysis" / "wiki_cache"
OUT_DIR = ROOT / "analysis"

sys.path.insert(0, str(ACON_EVAL))
from eval_utils import exact_match, f1_max  # noqa: E402

from compactor.policies import make_policy
from eval.oracle_agent import run_oracle
from harness.agent import AgentRunner
from harness.env import load_config, load_dotenv
from harness.llm import LLMClient
from harness.tools import copy_workspace
from eval.verify import run_verify


UA = "fyp-ascc/0.1 (student research; wikipedia extracts for local QA)"


def split_qs(q: str) -> list[str]:
    return [p.strip() for p in q.split(";") if p.strip()]


def wiki_extract(query: str) -> str:
    CACHE.mkdir(parents=True, exist_ok=True)
    key = "".join(ch if ch.isalnum() else "_" for ch in query.lower())[:80]
    fp = CACHE / f"{key}.txt"
    if fp.exists():
        return fp.read_text(encoding="utf-8")
    search = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "list": "search",
            "srsearch": query[:180],
            "srlimit": 2,
            "format": "json",
            "utf8": 1,
        }
    )
    def _get(url: str) -> dict:
        last: Exception | None = None
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=25) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                last = exc
                time.sleep(3 + attempt * 4)
        raise last  # type: ignore[misc]

    data = _get(search)
    hits = (data.get("query") or {}).get("search") or []
    titles = [h.get("title") or "" for h in hits if h.get("title")]
    chunks = [f"QUERY={query}"]
    for title in titles[:2]:
        ext = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
            {
                "action": "query",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "titles": title,
                "format": "json",
                "utf8": 1,
            }
        )
        body = _get(ext)
        pages = (body.get("query") or {}).get("pages") or {}
        for page in pages.values():
            extract = (page.get("extract") or "")[:1800]
            chunks.append(f"TITLE={title}\n{extract}")
        time.sleep(1.2)
    text = "\n\n".join(chunks) if len(chunks) > 1 else f"QUERY={query}\n(no wiki hit)"
    # pad so reads stay bulky like a long-horizon agent dump
    text = text + "\n" + ("context_pad " * 80)
    fp.write_text(text, encoding="utf-8")
    return text


def build_item(ex: dict, dest: Path) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    qs = split_qs(ex["question"])
    golds = ex["answer"]
    corp = dest / "corpus"
    corp.mkdir(exist_ok=True)
    qmd = ["# ACON nq_multi_8 item " + str(ex.get("id")), ""]
    for i, q in enumerate(qs[:8], 1):
        qmd.append(f"- Q{i}: {q}")
        body = wiki_extract(q)
        (corp / f"q{i:02d}.md").write_text(
            f"QUESTION_ID=Q{i}\nquery={q}\n\n{body}\n",
            encoding="utf-8",
        )
    (dest / "questions.md").write_text("\n".join(qmd) + "\n", encoding="utf-8")
    (dest / "gold.json").write_text(json.dumps(golds, indent=2), encoding="utf-8")
    return qs[:8]


T40_PROMPT = """You are answering an 8-objective Natural Questions item (ACON nq_multi_8).

Do this exactly:
1. read_file questions.md
2. For n=1..8: read_file corpus/q0n.md offset=1 limit=200. From the extract, pick a short answer (name, year, or phrase).
3. After EACH question, write_file notes/answers.txt with every Qn=answer so far (one per line).
4. After Q8, write_file answers.json as {"Q1":"...","Q2":"...","Q3":"...","Q4":"...","Q5":"...","Q6":"...","Q7":"...","Q8":"..."}.
5. finish.

Do not invent extra steps. Keep answers short.
"""


def score_answers(ws: Path, golds: list) -> tuple[float, float, int]:
    fp = ws / "answers.json"
    if not fp.is_file():
        return 0.0, 0.0, 0
    try:
        pred = json.loads(fp.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0.0, 0.0, 0
    ems, f1s = [], []
    hits = 0
    for i, gold in enumerate(golds[:8], 1):
        p = str(pred.get(f"Q{i}") or pred.get(f"q{i}") or "")
        ok = exact_match(p, gold)
        hits += int(ok)
        ems.append(float(ok))
        f1s.append(f1_max(p, gold))
    return (sum(ems) / 8.0), (sum(f1s) / 8.0), hits


def run_one(ex: dict, cond: str, backend: str, cfg: dict) -> dict:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = ROOT / "trajectories" / f"ACONNQ_{ex['id']}_{cond}_{backend}_{stamp}"
    work = run_dir / "workspace"
    qs = build_item(ex, work)
    golds = ex["answer"]
    (run_dir / "gold.json").write_text(json.dumps(golds, indent=2), encoding="utf-8")

    llm = None
    summariser = None
    harvester = None
    if backend == "llm":
        from compactor.summarise import LLMSummariser

        llm = LLMClient.from_config(cfg)
        if cond in {"C2", "C3"}:
            summariser = LLMSummariser(llm)
        if cond == "C4N":
            from compactor.harvest import NeuralHarvester

            harvester = NeuralHarvester(llm)
    policy = make_policy(cond, cfg, summariser, harvester=harvester)

    def verify(ws: Path):
        em, f1, hits = score_answers(ws, golds)
        ok = hits >= 1  # report metrics even if not 8/8; success = mean later
        return hits == 8, f"EM={em:.3f} F1={f1:.3f} hits={hits}/8\n"

    if backend == "oracle":
        # reuse T30 finalizer shape: harvest ANSWER= — wiki dumps have no ANSWER=
        # so oracle is weak here; live is the real ACON comparison
        result = run_oracle(
            task_id="T30",
            workspace=work,
            user_task=T40_PROMPT,
            goal="answer eight NQ questions from local wiki extracts",
            acceptance="answers.json has Q1..Q8",
            seed=0,
            policy=policy,
            verify_fn=verify,
            cfg=cfg,
        )
        payload = result.as_dict()
    else:
        assert llm is not None
        runner = AgentRunner(llm, policy, cfg)
        payload = runner.run(
            task_id="ACONNQ",
            workspace=work,
            user_task=T40_PROMPT,
            goal="answer eight NQ questions from local wiki extracts",
            acceptance="answers.json has Q1..Q8",
            seed=0,
            verify_fn=verify,
        ).as_dict()
    em, f1, hits = score_answers(work, golds)
    payload.update(
        {
            "acon_id": ex["id"],
            "backend": backend,
            "em": em,
            "f1": f1,
            "hits": hits,
            "n_questions": len(qs),
            "run_dir": str(run_dir),
        }
    )
    payload["success"] = hits == 8
    (run_dir / "result.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"{ex['id']} {cond} {backend} hits={hits}/8 EM={em:.3f} F1={f1:.3f} "
        f"peak={payload.get('peak_tokens')} total={payload.get('total_tokens')}"
    )
    return payload


def load_test(n: int) -> list[dict]:
    rows = []
    with ACON_TEST.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
            if len(rows) >= n:
                break
    return rows


def main() -> int:
    load_dotenv()
    n = 5
    conds = ["C0", "C4"]
    backend = "llm"
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
    if len(sys.argv) > 2:
        conds = [c.strip() for c in sys.argv[2].split(",") if c.strip()]
    cfg = load_config()
    # ACON history threshold on this bench is 2048
    cfg.setdefault("threshold", {})["T_hist"] = 2048
    cfg.setdefault("caps", {})["max_steps"] = 24
    # Coverage-gated C4: unharvested wiki dumps stay raw (k_raw still 2).
    cfg.setdefault("adaptive", {})["k_raw"] = 2
    import os as _os
    cfg["adaptive"]["prose_harvest"] = _os.environ.get("ASCC_PROSE") == "1"
    if _os.environ.get("ASCC_C7") == "1":
        cfg["adaptive"].update({"c7_router": True, "c7_undo": True, "raw_tail_obs_only": True})
    items = load_test(n)
    print("loaded", len(items), "ACON nq_multi_8 test items", flush=True)
    print("prefetching wikipedia extracts…", flush=True)
    for ex in items:
        for q in split_qs(ex["question"])[:8]:
            try:
                wiki_extract(q)
            except Exception as exc:  # noqa: BLE001
                print("wiki fail", q[:60], type(exc).__name__, exc, flush=True)
    print("prefetch done", flush=True)
    rows = []
    for ex in items:
        for cond in conds:
            print("start", ex.get("id"), cond, flush=True)
            try:
                rows.append(run_one(ex, cond, backend, cfg))
                if backend == "llm":
                    time.sleep(2)
            except Exception as exc:  # noqa: BLE001
                print("ERROR", ex.get("id"), cond, type(exc).__name__, exc, flush=True)
                rows.append(
                    {
                        "acon_id": ex.get("id"),
                        "condition": cond,
                        "success": False,
                        "reason": f"crash:{exc}",
                    }
                )

    # aggregate like ACON Table 2b
    print("\n=== ACON nq_multi_8 head-to-head (mean over items) ===")
    print(f"{'C':<6}{'EM':>8}{'F1':>8}{'peak':>10}{'total':>12}{'items':>7}")
    summary = []
    for cond in conds:
        sub = [r for r in rows if r.get("condition") == cond and "em" in r]
        if not sub:
            continue
        em = sum(r["em"] for r in sub) / len(sub)
        f1 = sum(r["f1"] for r in sub) / len(sub)
        peak = sum(r.get("peak_tokens") or 0 for r in sub) / len(sub)
        tot = sum(r.get("total_tokens") or 0 for r in sub) / len(sub)
        rec = {
            "condition": cond,
            "mean_em": em,
            "mean_f1": f1,
            "mean_peak": peak,
            "mean_total": tot,
            "n": len(sub),
        }
        summary.append(rec)
        print(f"{cond:<6}{em:8.3f}{f1:8.3f}{peak:10.0f}{tot:12.0f}{len(sub):7d}")
    by = {s["condition"]: s for s in summary}
    if "C0" in by and "C4" in by and by["C0"]["mean_peak"]:
        cut = 100.0 * (1 - by["C4"]["mean_peak"] / by["C0"]["mean_peak"])
        print(f"\nC4 vs C0 peak cut: {cut:.1f}%   (ACON Table 2b reported 54.5%)")
        print(
            f"C4 EM {by['C4']['mean_em']:.3f} vs C0 EM {by['C0']['mean_em']:.3f}  "
            f"(ACON no-comp ~0.366, ACON-UT ~0.376 on gpt-4.1 + wiki-18)"
        )
    out = OUT_DIR / f"acon_nq_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    out.write_text(json.dumps({"rows": rows, "summary": summary}, indent=2), encoding="utf-8")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
