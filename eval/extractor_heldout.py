"""Held-out test of the page-bounded statement parser (registered in analysis/PREREG_FREECHECKS_20261021.md).

The parser (eval/extractor_probe.py, page_stmt) was written on 2026-09-24 after seeing the T24
corpus, so its 23 of 23 there is not a held-out result. This runs it, unchanged and through the same
measuring code (extractor_probe.measure), on a corpus it was never developed on: every top-level .py
file of the standard library of the Python running this script. Nobody on this project wrote any of
it, and none of it is modified.

Two steps, in this order:
  --freeze  writes analysis/heldout_corpus_manifest_20261021.json: the interpreter version, every
            file's name, size and SHA-256, and the SHA-256 of the measuring code. It refuses to
            overwrite an existing manifest. Run once, before the registration is written.
  (no flag) checks the corpus and the measuring code against the manifest, refuses to run if either
            differs, and writes analysis/extractor_heldout_<UTC stamp>.json.

Run:  PYTHONIOENCODING=utf-8 python eval/extractor_heldout.py [--freeze]
"""

from __future__ import annotations

import ast
import hashlib
import inspect
import json
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import eval.extractor_probe as probe  # noqa: E402
from harness.slots import CONST_RE  # noqa: E402

LIB = Path(ast.__file__).parent
MANIFEST = ROOT / "analysis" / "heldout_corpus_manifest_20261021.json"


def corpus() -> list[Path]:
    """The registered rule: every top-level .py file of the standard library, sorted by name."""
    return sorted(p for p in LIB.glob("*.py") if p.is_file())


def code_hash() -> str:
    """SHA-256 of everything that decides a row: the parser, the ground truth, the regex baseline,
    the comparison and the counting."""
    parts = [probe.HEAD.pattern, CONST_RE.pattern] + [
        inspect.getsource(fn) for fn in (probe.norm, probe.is_const, probe.file_ast, probe.regex,
                                         probe.page_stmt, probe.measure, probe.summarise)]
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def file_rows(files: list[Path]) -> list[dict]:
    return [{"name": f.name, "bytes": f.stat().st_size,
             "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in files]


def manifest_hash(rows: list[dict]) -> str:
    return hashlib.sha256("\n".join(f"{r['name']} {r['sha256']}" for r in rows).encode()).hexdigest()


def freeze() -> None:
    if MANIFEST.exists():
        raise SystemExit(f"refusing to overwrite {MANIFEST.relative_to(ROOT).as_posix()}")
    rows = file_rows(corpus())
    MANIFEST.write_text(json.dumps({
        "written": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "python": sys.version.split()[0], "lib": str(LIB),
        "rule": "every top-level .py file of the running interpreter's standard library, sorted by name",
        "code_sha256": code_hash(), "manifest_sha256": manifest_hash(rows),
        "files": rows}, indent=1) + "\n", encoding="utf-8")
    print(f"froze {len(rows)} files, manifest {manifest_hash(rows)[:16]}, code {code_hash()[:16]}")


def top_level_assignments(text: str) -> dict[str, int]:
    """How many top-level statements assign each name: the registered secondary breakdown of
    wrong values (a reassigned name versus anything else)."""
    n: dict[str, int] = {}
    for node in ast.parse(text).body:
        targets = node.targets if isinstance(node, ast.Assign) else (
            [node.target] if isinstance(node, ast.AnnAssign) else [])
        for t in targets:
            if isinstance(t, ast.Name):
                n[t.id] = n.get(t.id, 0) + 1
    return n


def main() -> None:
    if "--freeze" in sys.argv:
        freeze()
        return
    frozen = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = corpus()
    rows_now = file_rows(files)
    if rows_now != frozen["files"] or manifest_hash(rows_now) != frozen["manifest_sha256"]:
        raise SystemExit("the corpus differs from the frozen manifest: refusing to run")
    if code_hash() != frozen["code_sha256"]:
        raise SystemExit("the measuring code differs from the frozen hash: refusing to run")

    warnings.simplefilter("ignore")  # SyntaxWarnings from old escape sequences change no parse
    unparsable, usable = [], []
    for f in files:
        try:
            ast.parse(f.read_text(encoding="utf-8", errors="replace"))
            usable.append(f)
        except SyntaxError:
            unparsable.append(f.name)
    rows, pages_total, pages_alone = probe.measure(usable)
    summary = probe.summarise(rows, pages_total, pages_alone)
    assign = {f.name: top_level_assignments(f.read_text(encoding="utf-8", errors="replace")) for f in usable}
    for r in rows:
        r["top_level_assignments"] = assign[r["file"]].get(r["name"], 0)
    wrong = [r for r in rows if r["page_stmt"] == "wrong"]
    whole = summary["page_stmt_whole"] / summary["constants"] if summary["constants"] else 0.0
    verdict = ("killed: a wrong value" if wrong else
               "killed: under 80% whole" if whole < 0.80 else
               "prediction met" if whole >= 0.90 else "not met, not killed")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "analysis" / f"extractor_heldout_{stamp}.json"
    out.write_text(json.dumps({
        "written": stamp, "registration": "analysis/PREREG_FREECHECKS_20261021.md (H1)",
        "manifest": MANIFEST.relative_to(ROOT).as_posix(), "python": frozen["python"],
        "files": len(files), "files_unparsable": unparsable, "files_with_constants":
            len({r["file"] for r in rows}),
        "summary": summary, "page_stmt_whole_share": whole,
        "wrong_reassigned": sum(1 for r in wrong if r["top_level_assignments"] > 1),
        "wrong_other": sum(1 for r in wrong if r["top_level_assignments"] <= 1),
        "verdict_H1": verdict, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    s = summary
    print(f"files {len(files)} ({len(unparsable)} unparsable), constants {s['constants']} ({s['multiline']} span lines)")
    print(f"regex      whole / partial / missed     {s['regex_whole']} / {s['regex_partial']} / {s['regex_missed']}")
    print(f"page_stmt  whole / cut / missed / wrong {s['page_stmt_whole']} / {s['page_stmt_cut_by_page_edge']}"
          f" / {s['page_stmt_missed']} / {s['page_stmt_wrong']}  ({whole:.1%} whole)")
    print(f"H1: {verdict}")
    print("wrote", out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
