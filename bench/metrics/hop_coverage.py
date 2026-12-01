"""Hop coverage: files_read / files_required for a recorded run.

A "hop" is a required page (a corpus/evidence/ref/packet file) that the procedure must read.
Coverage is computed from the run's own workspace/.trace.jsonl (read_file rows with parsed
args) against a per-task manifest of required reads. The trace does not record the tool
output, so the EOF check re-executes Toolbelt.read_file against the preserved workspace,
exactly as eval/paging_replay.py does for page sizes.

Manifests (kept outside tasks/):
  T30 family (T30, T30B, T30C): corpus/q01..q08.md
  T31 family (T31, T31B, T31C): evidence/e01..e08.md   (clues are not hops: the gold is in evidence)
  T22: refs/r01..r08.py
  T20: packets/p01..p12.md
  T21: none required (marker-free coding task)

Usage:
  python -m bench.metrics.hop_coverage "trajectories/T31C_*" [more globs/dirs] [--manifest bench/hops/T31C.json] [--out path]
  -> prints a table and writes analysis/hop_coverage_<stamp>.json

A pass with coverage < 1.0 is not a counted pass (claim sheet 2026-09-15 15:10Z; Track A' K6).
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MANIFESTS: dict[str, list[str]] = {
    "T30": [f"corpus/q{i:02d}.md" for i in range(1, 9)],
    "T31": [f"evidence/e{i:02d}.md" for i in range(1, 9)],
    "T22": [f"refs/r{i:02d}.py" for i in range(1, 9)],
    "T20": [f"packets/p{i:02d}.md" for i in range(1, 13)],
    "T21": [],
}
# variants share the base task's manifest (same corpus layout, different values/prose)
_FAMILY = {"T30B": "T30", "T30C": "T30", "T31B": "T31", "T31C": "T31"}


def norm_path(p: str) -> str:
    p = str(p or "").replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def manifest_for(task_id: str, override: dict[str, list[str]] | None = None) -> list[str] | None:
    """Required reads for a task id; None when the task is unknown (not the same as [])."""
    tid = (task_id or "").strip()
    table = dict(MANIFESTS)
    # per-task manifest files (bench/hops/<TID>.json) let a new task register without editing this table
    hops_dir = ROOT / "bench" / "hops"
    for cand in ({tid, _FAMILY.get(tid, ""), (re.match(r"^(T\d+)[A-Z]$", tid) or [None, ""])[1]} - {""}):
        fp = hops_dir / f"{cand}.json"
        if fp.is_file():
            try:
                table.update(load_manifest_file(fp))
            except ValueError:
                pass
    if override:
        table.update(override)
    if tid in table:
        return list(table[tid])
    base = _FAMILY.get(tid)
    if base and base in table:
        return list(table[base])
    m = re.match(r"^(T\d+)[A-Z]$", tid)
    if m and m.group(1) in table:
        return list(table[m.group(1)])
    return None


def load_manifest_file(path: Path) -> dict[str, list[str]]:
    """A JSON manifest: {"T31C": [...]} or {"task": "T31C", "required": [...]} or a bare list (applies to every run)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return {"*": [norm_path(x) for x in data]}
    if isinstance(data, dict) and "required" in data:
        return {str(data.get("task") or "*"): [norm_path(x) for x in data["required"]]}
    if isinstance(data, dict):
        return {k: [norm_path(x) for x in v] for k, v in data.items() if isinstance(v, list)}
    raise ValueError(f"unrecognised manifest shape in {path}")


def task_id_of(run_dir: Path, result: dict | None = None) -> str:
    if result and result.get("task_id"):
        return str(result["task_id"])
    return run_dir.name.split("_", 1)[0]


def read_trace(run_dir: Path) -> list[dict]:
    tr = run_dir / "workspace" / ".trace.jsonl"
    if not tr.is_file():
        return []
    rows = []
    for line in tr.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def read_requests(rows: list[dict]) -> list[dict]:
    """Every successful read_file with a path: {path, offset, limit, step, args_known}.

    Rows written before 2026-09 carry only {tool, hint, exit}; `hint` is the path (agent.py
    arg_hint, first 80 chars), so those reads count for coverage with the default page
    (offset 1, limit 200) and are flagged args_known=False for the EOF check.
    """
    out = []
    for i, r in enumerate(rows):
        if r.get("tool") != "read_file":
            continue
        if int(r.get("exit", 0) or 0) != 0:
            continue
        args = r.get("args")
        if isinstance(args, dict) and args.get("path"):
            out.append({
                "path": norm_path(args["path"]),
                "offset": max(1, int(args.get("offset") or 1)),
                "limit": int(args.get("limit") or 200),
                "step": i,
                "args_known": True,
            })
        elif r.get("hint"):
            out.append({"path": norm_path(r["hint"]), "offset": 1, "limit": 200, "step": i, "args_known": False})
    return out


_HDR = re.compile(r"lines (\d+)-(\d+) of (\d+)")


def eof_coverage(workspace: Path, reads: list[dict], required: list[str]) -> dict[str, bool]:
    """Re-execute each recorded read of a required file and check the union of line ranges reaches EOF.

    A read whose output was clipped by MAX_READ_CHARS (24k chars by default; T30* corpus files
    are ~28k) covers only the lines actually delivered before the `...[truncated` marker, minus
    the possibly partial last one. Missing workspace or file -> False.
    """
    out: dict[str, bool] = {}
    if not workspace.is_dir():
        return {p: False for p in required}
    try:
        from harness.tools import Toolbelt  # noqa: WPS433 - optional, only for re-execution
    except Exception:  # noqa: BLE001
        return {p: False for p in required}
    tb = Toolbelt(workspace)
    by_path: dict[str, list[dict]] = {}
    for rd in reads:
        by_path.setdefault(rd["path"], []).append(rd)
    for p in required:
        covered: list[tuple[int, int]] = []
        n_lines = None
        for rd in by_path.get(p, []):
            try:
                txt = tb.read_file(p, rd["offset"], rd["limit"])
            except Exception:  # noqa: BLE001
                continue
            head, _, body = txt.partition("\n")
            m = _HDR.search(head)
            if not m:
                continue
            a, b, n = int(m.group(1)), int(m.group(2)), int(m.group(3))
            n_lines = n
            if "...[truncated" in txt:
                body = body.split("\n...[truncated", 1)[0]
                delivered = len(re.findall(r"^\d+\|", body, re.M))
                b = a + delivered - 2  # last delivered line may be partial
            if b >= a:
                covered.append((a, b))
        if n_lines is None:
            out[p] = False
            continue
        if n_lines == 0:
            out[p] = True
            continue
        covered.sort()
        pos = 1
        for a, b in covered:
            if a > pos:
                break
            pos = max(pos, b + 1)
        out[p] = pos > n_lines
    return out


def coverage_for_run(run_dir: Path, override: dict[str, list[str]] | None = None, eof: bool = True) -> dict[str, Any]:
    run_dir = Path(run_dir)
    result: dict = {}
    rp = run_dir / "result.json"
    if rp.is_file():
        try:
            result = json.loads(rp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            result = {}
    tid = task_id_of(run_dir, result)
    required = None
    if override and "*" in override:
        required = list(override["*"])
    if required is None:
        required = manifest_for(tid, override)
    rows = read_trace(run_dir)
    reads = read_requests(rows)
    read_paths = [r["path"] for r in reads]
    distinct = sorted(set(read_paths))
    row: dict[str, Any] = {
        "run_dir": run_dir.name,
        "task_id": tid,
        "condition": result.get("condition"),
        "seed": result.get("seed"),
        "success": result.get("success"),
        "peak_tokens": result.get("peak_tokens"),
        "total_tokens": result.get("total_tokens"),
        "has_trace": bool(rows),
        "n_steps": len(rows),
        "n_reads": len(reads),
        "n_distinct_pages": len(distinct),
        "n_rereads": len(read_paths) - len(distinct),
        "n_reads_without_args": sum(1 for r in reads if not r["args_known"]),
    }
    if required is None:
        row.update({"status": "no_manifest", "files_required": None, "files_read": None,
                    "coverage": None, "missing": [], "complete": None, "files_read_to_eof": None})
        return row
    hit = [p for p in required if p in set(read_paths)]
    missing = [p for p in required if p not in set(read_paths)]
    n_req = len(required)
    row.update({
        "status": "ok" if rows or n_req == 0 else "no_trace",
        "files_required": n_req,
        "files_read": len(hit),
        "coverage": (len(hit) / n_req) if n_req else 1.0,
        "missing": missing,
        "complete": len(hit) == n_req,
    })
    if eof and n_req:
        ec = eof_coverage(run_dir / "workspace", reads, required)
        row["files_read_to_eof"] = sum(1 for p in required if ec.get(p))
        row["not_to_eof"] = [p for p in required if p in set(read_paths) and not ec.get(p)]
    else:
        row["files_read_to_eof"] = None
        row["not_to_eof"] = []
    row["counted_pass"] = bool(row["success"]) and row["complete"]
    return row


def expand(patterns: list[str]) -> list[Path]:
    out: list[Path] = []
    for pat in patterns:
        p = Path(pat)
        if p.is_dir() and not any(ch in pat for ch in "*?["):
            out.append(p)
            continue
        for g in sorted(glob.glob(pat)):
            gp = Path(g)
            if gp.is_dir():
                out.append(gp)
    seen: set[str] = set()
    uniq = []
    for p in out:
        k = str(p.resolve())
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def format_table(rows: list[dict]) -> str:
    hdr = f"{'run_dir':<48} {'task':<6} {'arm':<10} {'pass':<5} {'hops':>7} {'eof':>4} {'reads':>5} {'re':>3}  missing"
    lines = [hdr, "-" * len(hdr)]
    for r in rows:
        if r.get("files_required") is None:
            hops = "n/a"
        elif r.get("status") == "no_trace":
            hops = f"-/{r['files_required']}"
        else:
            hops = f"{r['files_read']}/{r['files_required']}"
        eof = "-" if r.get("files_read_to_eof") is None else str(r["files_read_to_eof"])
        passed = {True: "PASS", False: "fail", None: "?"}[r.get("success") if r.get("success") in (True, False) else None]
        miss = ",".join(r.get("missing") or [])[:60]
        lines.append(f"{r['run_dir'][:48]:<48} {str(r['task_id'])[:6]:<6} {str(r.get('condition') or '?')[:10]:<10} "
                     f"{passed:<5} {hops:>7} {eof:>4} {r['n_reads']:>5} {r['n_rereads']:>3}  {miss}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", help="run_dir paths or globs (quote globs on PowerShell)")
    ap.add_argument("--manifest", type=Path, default=None, help="JSON manifest overriding/adding required reads")
    ap.add_argument("--out", type=Path, default=None, help="output JSON (default analysis/hop_coverage_<stamp>.json)")
    ap.add_argument("--no-eof", action="store_true", help="skip the read_file re-execution EOF check")
    args = ap.parse_args(argv)
    override = load_manifest_file(args.manifest) if args.manifest else None
    dirs = expand(args.runs)
    rows = [coverage_for_run(d, override, eof=not args.no_eof) for d in dirs]
    print(format_table(rows))
    n_scored = [r for r in rows if r.get("files_required")]
    n_complete = sum(1 for r in n_scored if r.get("complete"))
    n_pass = sum(1 for r in n_scored if r.get("success"))
    n_counted = sum(1 for r in n_scored if r.get("counted_pass"))
    print(f"\n{len(rows)} runs, {len(n_scored)} with a manifest: complete hops {n_complete}, "
          f"verify passes {n_pass}, counted passes (pass AND all hops) {n_counted}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outp = args.out or (ROOT / "analysis" / f"hop_coverage_{stamp}.json")
    outp.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "stamp": stamp,
        "manifests": MANIFESTS,
        "manifest_override": override,
        "family_map": _FAMILY,
        "eof_check": not args.no_eof,
        "rows": rows,
    }
    outp.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print("wrote", outp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
