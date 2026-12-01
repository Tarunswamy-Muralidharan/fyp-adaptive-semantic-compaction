"""Build every table and every in-text number of the journal manuscript from artifacts on disk.

The rule this file exists to enforce: no number in the paper is typed by hand. Each one is read here
from a run's own result.json, a hop-coverage artifact, or an analysis/*.json file, written out as a
LaTeX fragment, and recorded in PROVENANCE.md with the path it came from. The prose in main.tex uses
the macros in tables/numbers.tex, never literal figures.

Which runs make up the head-to-head is NOT decided here. It is read from demo/compare.py (RUNS and
RETRIES), so the paper and the comparison page can never disagree about the registered set. A run
whose result.json reason is an infrastructure error (llm_error:*) did not finish; it is replaced
only by its single ledgered re-run, as compare.RETRIES records.

Run:  PYTHONIOENCODING=utf-8 python paper/journal/build_tables.py
Out:  paper/journal/tables/*.tex, paper/journal/PROVENANCE.md
"""

from __future__ import annotations

import ast
import glob
import importlib.util
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "tables"
sys.path.insert(0, str(ROOT / "demo"))
import compare  # noqa: E402  (the registered run list lives there)

TRAJ = ROOT / "trajectories"
ANALYSIS = ROOT / "analysis"

TASK_NAME = {"T30C": "8-question lookup", "T31C": "8-question two-hop"}
POLICY_NAME = {"C3": "Threshold summariser", "C8": "ACON compressor (ported)",
               "C4": "Certificate (ours)"}
# LaTeX command names may not contain digits
TASK_TAG = {"T30C": "Lookup", "T31C": "Hop"}
POL_TAG = {"C3": "Summ", "C8": "Acon", "C4": "Ours"}

PROV: list[tuple[str, str, str]] = []      # (name, value, source)
MACROS: list[tuple[str, str]] = []


def fmt(n) -> str:
    return f"{int(round(n)):,}"


def macro(name: str, value, source: str) -> str:
    v = str(value)
    MACROS.append((name, v))
    PROV.append(("\\" + name, v, source))
    return v


def rel(p: Path | str) -> str:
    return Path(p).resolve().relative_to(ROOT).as_posix()


# --------------------------------------------------------------------------- inputs
def hop_index() -> dict[str, dict]:
    """run_dir -> hop-coverage row, latest artifact wins."""
    idx: dict[str, dict] = {}
    for f in sorted(glob.glob(str(ANALYSIS / "hop_coverage_*.json"))):
        j = json.loads(Path(f).read_text(encoding="utf-8"))
        for r in j.get("rows", []):
            name = Path(str(r.get("run_dir") or "")).name
            if name:
                idx[name] = r | {"_src": rel(f)}
    return idx


def result(name: str) -> dict:
    return json.loads((TRAJ / name / "result.json").read_text(encoding="utf-8"))


def episodes() -> list[dict]:
    hops = hop_index()
    out = []
    for (task, pol, seed), registered in sorted(compare.RUNS.items()):
        g = compare.load((task, pol, seed))
        if g is None or g["dnf"]:
            continue
        name = g["dir"]
        r = result(name)
        h = hops.get(name, {})
        rows = compare.answer_rows(g["verify"])
        out.append({
            "task": task, "pol": pol, "seed": seed, "dir": name, "registered": registered,
            "retried": name != registered, "ok": bool(r.get("success")),
            "counted": bool(h.get("counted_pass")) if h else None,
            "peak": r.get("peak_tokens") or 0, "total": r.get("total_tokens") or 0,
            "comp": (r.get("compressor_prompt_tokens") or 0) + (r.get("compressor_completion_tokens") or 0),
            "steps": r.get("steps"),
            "read": h.get("files_read"), "req": h.get("files_required"),
            "rereads": h.get("n_rereads"), "hop_src": h.get("_src", "MISSING"),
            "right": sum(1 for x in rows if x[3]),
            "wrong": sum(1 for x in rows if not x[3] and x[1]),
            "blank": sum(1 for x in rows if not x[1]),
        })
    return out


# --------------------------------------------------------------------------- tables
# Task group headings used by every grouped table, so the tables read the same way.
GROUP = {"T30C": "T30C, eight-question lookup", "T31C": "T31C, eight-question two-hop",
         "T22": "T22, eight reference modules (code)", "T32C": "T32C, twelve-hop clue chain",
         "T23": "T23, sixteen modules with paged constants"}
POL_ORDER = {"C3": 0, "C8": 1, "C4": 2, "C7": 3}


def tex_table(path: str, caption: str, label: str, cols: str, head: list[str], body: list,
              note: str = "", colsep: str = "") -> None:
    """Every table spans exactly the text width (tabularx), so no table can run into the margin
    and the note underneath is always the same width as the table. `cols` must contain one L
    (a wrapping, left-aligned column). A string in `body` is a task group heading. `colsep`
    narrows the gaps between columns, for a table with so many columns that names would wrap."""
    assert "L" in cols, path
    n = len(head)
    lines = ["\\begin{table}[htbp]", "\\centering", "\\footnotesize"]
    if colsep:
        lines.append(f"\\setlength{{\\tabcolsep}}{{{colsep}}}")
    lines += [f"\\caption{{{caption}}}", f"\\label{{{label}}}",
              f"\\begin{{tabularx}}{{\\linewidth}}{{{cols}}}", "\\toprule",
              " & ".join(head) + " \\\\", "\\midrule"]
    first = True
    for r in body:
        if isinstance(r, str):
            if not first:
                lines.append("\\addlinespace[3pt]")
            lines.append(f"\\multicolumn{{{n}}}{{l}}{{\\textit{{{r}}}}} \\\\")
        else:
            lines.append(" & ".join(r) + " \\\\")
        first = False
    lines += ["\\bottomrule", "\\end{tabularx}"]
    if note:
        lines += ["\\par\\smallskip", f"\\parbox{{\\linewidth}}{{\\footnotesize {note}}}"]
    lines += ["\\end{table}", ""]
    (OUT / path).write_text("\n".join(lines), encoding="utf-8")


def headtohead(eps: list[dict]) -> dict:
    body, summary = [], {}
    for task in ("T30C", "T31C"):
        body.append(GROUP[task])
        for pol in ("C3", "C8", "C4"):
            cell = [e for e in eps if e["task"] == task and e["pol"] == pol]
            n = len(cell)
            passes = sum(1 for e in cell if e["counted"])
            pk = st.median(e["peak"] for e in cell)
            tt = st.median(e["total"] for e in cell)
            cp = st.median(e["comp"] for e in cell)
            reads = sorted({(e["read"], e["req"]) for e in cell})
            ev = (f"{reads[0][0]}/{reads[0][1]} every run" if len(reads) == 1
                  else ", ".join(f"{a}/{b}" for a, b in sorted((e["read"], e["req"]) for e in cell)))
            tag = TASK_TAG[task] + POL_TAG[pol]
            src = "; ".join(e["dir"] for e in cell)
            macro(f"Pass{tag}", f"{passes}/{n}", "hop-coverage counted_pass over " + src)
            macro(f"PeakMed{tag}", fmt(pk), "median peak_tokens over " + src)
            macro(f"TotalMed{tag}", fmt(tt), "median total_tokens over " + src)
            macro(f"CompMed{tag}", fmt(cp), "median compressor tokens over " + src)
            summary[(task, pol)] = {"pk": pk, "tt": tt, "cp": cp, "passes": passes, "n": n}
            name = POLICY_NAME[pol] + (" \\textsuperscript{$\\dagger$}" if any(e["retried"] for e in cell) else "")
            body.append([name, f"{passes}/{n}", fmt(pk), fmt(tt), fmt(cp), ev])
    tex_table("tab_headtohead.tex",
              "Head-to-head on the two hop-enforced question tasks: one agent model (Codestral), "
              "three seeds per cell, every compressor's own tokens billed to its policy. Peak and "
              "total are medians over the three episodes of a cell, passed or not.",
              "tab:headtohead", "Lcrrrr",
              ["Policy", "Passes", "Peak", "Total", "Compressor", "Evidence read"],
              body,
              note="A pass is counted only when the verifier passes \\emph{and} every required "
                   "evidence file was read to its end. $^\\dagger$ Seed 2 of this cell ended in an API "
                   "connection error before producing an answer; it is replaced by its single "
                   "ledgered re-run (\\S\\ref{sec:validity}).")
    # the ratios the abstract uses
    for task in ("T30C", "T31C"):
        o, s = summary[(task, "C4")], summary[(task, "C3")]
        macro(f"PeakRatio{TASK_TAG[task]}", f"{o['pk'] / s['pk']:.2f}", "PeakMed ours / PeakMed summariser")
        macro(f"TotalRatio{TASK_TAG[task]}", f"{o['tt'] / s['tt']:.2f}", "TotalMed ours / TotalMed summariser")
    for pol in ("C3", "C8", "C4"):
        tot = sum(summary[(t, pol)]["passes"] for t in ("T30C", "T31C"))
        n = sum(summary[(t, pol)]["n"] for t in ("T30C", "T31C"))
        macro(f"PassAll{POL_TAG[pol]}", f"{tot}/{n}", "sum of counted passes over both tasks")
    return summary


def episode_table(eps: list[dict]) -> None:
    body, last = [], None
    for e in sorted(eps, key=lambda x: (x["task"], POL_ORDER[x["pol"]], x["seed"])):
        if e["task"] != last:
            body.append(GROUP[e["task"]])
            last = e["task"]
        body.append([POLICY_NAME[e["pol"]], str(e["seed"]) + ("$^\\dagger$" if e["retried"] else ""),
                     "pass" if e["counted"] else "fail", f"{e['read']}/{e['req']}", str(e["rereads"]),
                     fmt(e["peak"]), fmt(e["total"]), fmt(e["comp"]), str(e["steps"])])
        PROV.append((f"episode {e['task']}/{e['pol']}/s{e['seed']}", "row",
                     f"trajectories/{e['dir']}/result.json; {e['hop_src']}"))
    tex_table("tab_episodes.tex", "Every episode of the head-to-head.", "tab:episodes",
              "Lccccrrrr",
              ["Policy", "Seed", "Counted", "Evidence", "Re-reads", "Peak", "Total",
               "Compressor", "Steps"], body,
              note="$^\\dagger$ Ledgered re-run of an episode that ended in an API connection error. "
                   "Re-reads are reads of a page already read earlier in the same episode.",
              colsep="3.5pt")
    rr = {}
    for pol in ("C3", "C8", "C4"):
        vals = [e["rereads"] for e in eps if e["pol"] == pol]
        rr[pol] = (min(vals), max(vals))
        macro(f"RereadMin{POL_TAG[pol]}", rr[pol][0], "min n_rereads, hop coverage")
        macro(f"RereadMax{POL_TAG[pol]}", rr[pol][1], "max n_rereads, hop coverage")
    for pol in ("C3", "C8", "C4"):
        steps = [e["steps"] for e in eps if e["pol"] == pol]
        tots = [e["total"] for e in eps if e["pol"] == pol]
        macro(f"StepsMin{POL_TAG[pol]}", min(steps), f"min steps, {pol} episodes, both tasks")
        macro(f"StepsMax{POL_TAG[pol]}", max(steps), f"max steps, {pol} episodes, both tasks")
        macro(f"TotalMin{POL_TAG[pol]}", fmt(min(tots)), f"min total, {pol} episodes, both tasks")
        macro(f"TotalMax{POL_TAG[pol]}", fmt(max(tots)), f"max total, {pol} episodes, both tasks")
    tots = [e["total"] for e in eps if e["pol"] == "C4" and e["task"] == "T30C"]
    macro("TotalMinOursLookup", fmt(min(tots)), "min total, ours on T30C")
    macro("TotalMaxOursLookup", fmt(max(tots)), "max total, ours on T30C")


def failures(eps: list[dict]) -> None:
    failed = [e for e in eps if not e["counted"]]
    body, last = [], None
    for e in sorted(failed, key=lambda x: (x["task"], POL_ORDER[x["pol"]], x["seed"])):
        if e["task"] != last:
            body.append(GROUP[e["task"]])
            last = e["task"]
        body.append([POLICY_NAME[e["pol"]], str(e["seed"]), str(e["right"]), str(e["wrong"]),
                     str(e["blank"]), f"{e['read']}/{e['req']}"])
    tex_table("tab_failures.tex",
              "How each failed episode failed. A wrong answer here is always a decoy code copied "
              "from a line that states it is not valid.",
              "tab:failures", "Lcrrrc",
              ["Policy", "Seed", "Right", "Wrong", "Blank", "Evidence read"], body,
              note="Counted from each run's own verifier output.")
    acon = [e for e in failed if e["pol"] == "C8"]
    ours = [e for e in failed if e["pol"] == "C4"]
    macro("AconFailRuns", len(acon), "failed C8 episodes")
    macro("AconFailWrongRuns", sum(1 for e in acon if e["wrong"]), "failed C8 episodes with >=1 wrong answer")
    macro("AconWrongTotal", sum(e["wrong"] for e in acon), "sum of wrong answers, failed C8 episodes")
    macro("AconWrongHop", sum(e["wrong"] for e in acon if e["task"] == "T31C"), "wrong answers, failed C8 on T31C")
    macro("AconBlankTotal", sum(e["blank"] for e in acon), "sum of blank answers, failed C8 episodes")
    macro("OursFailRuns", len(ours), "failed C4 episodes")
    macro("OursWrongTotal", sum(e["wrong"] for e in ours), "sum of wrong answers, failed C4 episodes")
    macro("OursBlankTotal", sum(e["blank"] for e in ours), "sum of blank answers, failed C4 episodes")
    for e in eps:
        for p in failed:
            pass
    hop_acon = sorted({(e["read"], e["req"]) for e in eps if e["pol"] == "C8" and e["task"] == "T31C"})
    macro("AconHopEvidence", ", ".join(f"{a} of {b}" for a, b in hop_acon), "C8 T31C files_read/required")


def registered_round() -> None:
    """The full seed-0 round of 2026-09-21: five tasks, the summariser and our arm on each.

    This table exists so the paper cannot report only the two tasks that went well. The three-seed
    replication and the ACON port were run afterwards on exactly the two tasks where both arms
    completed here; the paper must say so, and this table is the evidence for what was left out.
    """
    hops = hop_index()
    ledgers = [ANALYSIS / "batch_ledger_20260921T064719Z.json", ANALYSIS / "batch_ledger_20260921T074408Z.json"]
    names = []
    for f in ledgers:
        for job in json.loads(f.read_text(encoding="utf-8")).get("jobs", []):
            names.append(((job.get("run_dir") or "").replace("\\", "/").split("/")[-1], rel(f)))
    order = {"T30C": 0, "T31C": 1, "T22": 2, "T32C": 3, "T23": 4}
    names.sort(key=lambda x: (order.get(x[0].split("_")[0], 9), POL_ORDER.get(x[0].split("_")[1], 9)))
    task_label = {"T30C": "8-question lookup", "T31C": "8-question two-hop", "T22": "8 reference modules (code)",
                  "T32C": "12-hop clue chain", "T23": "16 modules, paged constants"}
    arm_label = {"C3": "Threshold summariser", "C4": "Certificate (ours)", "C7": "Certificate + chooser (ours)"}
    reason_label = {"verified": "passed", "verified_on_write": "passed", "verify_failed": "checker failed",
                    "watchdog_tokens": "token budget"}
    body, last = [], None
    for name, src in names:
        r = result(name)
        task, arm = name.split("_")[0], name.split("_")[1]
        h = hops.get(name, {})
        if task != last:
            body.append(GROUP[task])
            last = task
        body.append([arm_label.get(arm, arm),
                     "pass" if r.get("success") else "fail",
                     "yes" if h.get("counted_pass") else "no",
                     f"{h.get('files_read')}/{h.get('files_required')}",
                     fmt(r.get("peak_tokens") or 0), fmt(r.get("total_tokens") or 0),
                     reason_label.get(str(r.get("reason")), str(r.get("reason")).replace("_", " "))])
        PROV.append((f"round {name}", "row", f"trajectories/{name}/result.json; {h.get('_src', 'no hop row')}; {src}"))
        if arm in ("C4", "C7") and task in ("T23", "T32C"):
            macro({"T23": "RoundPagedOursRead", "T32C": "RoundChainOursRead"}[task],
                  f"{h.get('files_read')} of {h.get('files_required')}",
                  f"{h.get('_src', 'no hop row')} files_read/files_required for {name}")
    tex_table("tab_round.tex",
              "The full registered round of 2026-09-21 at seed 0: every task, both arms, including the "
              "three tasks that were not carried forward.",
              "tab:round", "Lcccrrl",
              ["Policy", "Verifier", "Counted", "Evidence", "Peak", "Total", "Outcome"], body,
              note="Counted means the verifier passed and every required file was read to its end. "
                   "The token budget is the 300{,}000-token watchdog applied to every compacted arm. On "
                   "the code task the summariser passed the verifier after a single \\texttt{grep}, "
                   "reading none of the eight reference files, so it is not a counted pass.")


def t24_oracle() -> None:
    ks = ANALYSIS / "knob_sweep_20260922T121140Z.json"
    mo = ANALYSIS / "matrix_oracle_20260922T121133Z.json"
    rows = []
    for f, key in ((mo, "condition"), (ks, "arm")):
        j = json.loads(f.read_text(encoding="utf-8"))
        recs = j if isinstance(j, list) else next(j[k] for k in ("results", "rows", "cells", "runs") if isinstance(j.get(k), list))
        for r in recs:
            if (r.get("task") or r.get("task_id")) == "T24":
                rows.append((r.get(key) or r.get("arm") or r.get("condition"), bool(r.get("success")),
                             r.get("peak_tokens"), r.get("total_tokens"), rel(f)))
    label = {"C0": "Keep everything", "C1": "Last 8 steps (matrix C1)",
             "C1_k8_obs": "Last 8 observations, no compressor", "A0_baseline": "Shipped default, no constant recogniser",
             "K4_shipped_kraw4": "Shipped default, raw window 4", "C7_full": "Adaptive chooser (C7)",
             "C3_consts_fullread": "Certificate + full-read gate", "C4_consts_visited": "Certificate (ours, as run)"}
    seen, body = set(), []
    for arm, ok, pk, tt, src in rows:
        if arm in seen:
            continue
        seen.add(arm)
        body.append([label.get(arm, arm), "pass" if ok else "fail", fmt(pk), fmt(tt)])
        PROV.append((f"T24 oracle {arm}", f"{ok} {pk} {tt}", src))
        tag = {"C0": "Full", "C1_k8_obs": "LastK", "C4_consts_visited": "Ours"}.get(arm)
        if tag:
            macro(f"TPeak{tag}", fmt(pk), src + f" ({arm})")
            macro(f"TTotal{tag}", fmt(tt), src + f" ({arm})")
    tex_table("tab_t24_oracle.tex",
              "Real third-party code (T24), scripted reader. These are task-validity results: the "
              "reader is a fixed script with no model, so they show what each rule keeps, not how an "
              "agent behaves.",
              "tab:t24", "Lcrr", ["Rule", "Verifier", "Peak", "Total"], body,
              note="Four files copied unmodified from Microsoft's released ACON repository, 3,663 "
                   "lines. A first sweep the same morning failed every arm, including keep-everything, "
                   "because of a defect in the scripted finaliser; it was fixed and the sweep re-run "
                   "(\\S\\ref{sec:validity}).")


def t24_live() -> None:
    names = {"C0": "T24_C0_llm_s0_20260922T121227Z", "C4": "T24_C4_llm_s0_20260922T121227Z",
             "C8": "T24_C8_llm_s0_20260922T121257Z"}
    body = []
    for pol, name in names.items():
        r = result(name)
        v = [l for l in str(r.get("verify_stdout") or "").splitlines() if l.startswith("FAIL")]
        reason = {"verify_failed": "checker failed", "max_steps": "step limit (80)",
                  "verified_on_write": "checker passed"}.get(str(r.get("reason")),
                                                             str(r.get("reason")).replace("_", " "))
        body.append([{"C0": "Keep everything", "C4": "Certificate (ours)", "C8": "ACON compressor (ported)"}[pol],
                     "pass" if r.get("success") else "fail", reason, str(r.get("steps")),
                     fmt(r.get("peak_tokens") or 0), fmt(r.get("total_tokens") or 0)])
        PROV.append((f"T24 live {pol}", "row", f"trajectories/{name}/result.json"))
    tex_table("tab_t24_live.tex",
              "Real third-party code with the live agent, one episode per policy. No policy finished, "
              "including keep-everything.", "tab:t24live", "Lcrrrr",
              ["Policy", "Verifier", "Stopped by", "Steps", "Peak", "Total"], body)


def recogniser() -> None:
    f = sorted(ANALYSIS.glob("extractor_probe_*.json"))[-1]
    s = json.loads(f.read_text(encoding="utf-8"))["summary"]
    src = rel(f)
    for k in ("constants", "multiline", "regex_whole", "regex_partial", "regex_missed",
              "page_stmt_whole", "page_stmt_wrong", "pages", "pages_that_parse_on_their_own"):
        macro("Rec" + "".join(w.capitalize() for w in k.split("_")), s[k], src + " summary." + k)
    # The held-out run of the same parser and measuring code (analysis/PREREG_FREECHECKS_20261021.md, C).
    hf = sorted(ANALYSIS.glob("extractor_heldout_*.json"))[-1]
    h = json.loads(hf.read_text(encoding="utf-8"))
    hs, hsrc = h["summary"], rel(hf)
    assert h["verdict_H1"] == "prediction met", "main.tex states that H1 was met"
    assert not h["files_unparsable"], "main.tex states that no file was excluded"
    macro("HeldPython", h["python"], hsrc + " python")
    macro("HeldFiles", h["files"], hsrc + " files")
    macro("HeldFilesWithConst", h["files_with_constants"], hsrc + " files_with_constants")
    for k in ("constants", "multiline", "regex_whole", "regex_partial", "regex_missed", "page_stmt_whole",
              "page_stmt_wrong", "page_stmt_cut_by_page_edge", "page_stmt_missed"):
        macro("Held" + "".join(w.capitalize() for w in k.split("_")), fmt(hs[k]), hsrc + " summary." + k)
    # main.tex says every constant the parser missed is a later name of a chained assignment (A = B = v)
    lib = Path(json.loads((ROOT / h["manifest"]).read_text(encoding="utf-8"))["lib"])
    chained = 0
    for r in (r for r in h["rows"] if r["page_stmt"] == "missed"):
        tree = ast.parse((lib / r["file"]).read_text(encoding="utf-8", errors="replace"))
        chained += any(isinstance(n, ast.Assign) and r["name"] in
                       [t.id for t in n.targets[1:] if isinstance(t, ast.Name)] for n in tree.body)
    assert chained == hs["page_stmt_missed"], "a parser miss is not a later name of a chained assignment"
    assert sum(r["multiline"] and r["page_stmt"] == "whole" for r in h["rows"]) == hs["multiline"], \
        "main.tex states every multi-line value was captured whole"
    macro("HeldStmtWholePct", f"{100 * hs['page_stmt_whole'] / hs['constants']:.1f}\\%", hsrc + " whole / constants")
    macro("HeldRegexWholePct", f"{100 * hs['regex_whole'] / hs['constants']:.1f}\\%", hsrc + " regex whole / constants")
    body = []
    for label, x in ((f"T24: the four ACON files, {s['constants']} constants", s),
                     (f"Python {h['python']} standard library, held out: {h['files']} files, "
                      f"{fmt(hs['constants'])} constants", hs)):
        body += [label,
                 ["Line pattern (\\texttt{CONST\\_RE}, as shipped)", fmt(x["regex_whole"]),
                  fmt(x["regex_partial"]), fmt(x["regex_missed"])],
                 ["Statement parser over single pages", fmt(x["page_stmt_whole"]),
                  fmt(x["page_stmt_cut_by_page_edge"] + x["page_stmt_wrong"]), fmt(x["page_stmt_missed"])]]
    tex_table("tab_recogniser.tex",
              "What the constant recogniser captures on real code, against Python's parser.",
              "tab:recogniser", "Lrrr", ["Extractor", "Whole value", "Partial or wrong", "Missed"], body,
              note="Module-level upper-case constants; the whole-file parse is the ground truth. On T24 every "
                   "partial capture by the line pattern is an opening bracket. The line "
                   "pattern was frozen before either corpus existed. The statement parser was written after "
                   "seeing T24, so its T24 row is an existence proof; its held-out row comes from a run "
                   "registered in advance, with the corpus and the measuring code frozen by hash.")


def hazard() -> None:
    f = ANALYSIS / "hazard_20260920T052000Z.json"
    k1 = json.loads(f.read_text(encoding="utf-8"))["decisions"]["K1"]
    null = k1["permutation_null_pooled_loto"]
    auroc = null + k1["excess_of_preloop_loto_auroc_over_permutation_null"]
    macro("HazAuroc", f"{auroc:.4f}", rel(f) + " decisions.K1 (null + excess)")
    macro("HazNull", f"{null:.4f}", rel(f) + " decisions.K1.permutation_null_pooled_loto")
    macro("HazWithin", f"{k1['diagnostic_auroc_within_task_pooled_loto']:.4f}",
          rel(f) + " decisions.K1.diagnostic_auroc_within_task_pooled_loto")


def c4n() -> None:
    runs = sorted(d for d in TRAJ.glob("*C4N*") if (d / "result.json").exists())
    passed = sum(1 for d in runs if json.loads((d / "result.json").read_text(encoding="utf-8")).get("success"))
    macro("CfourNRuns", len(runs), "trajectories/*C4N*/result.json")
    macro("CfourNPassed", passed, "trajectories/*C4N*/result.json")


def guarantee_audit(eps: list[dict]) -> None:
    """The measured half of the guarantee section (main.tex, sec:guarantee), on our head-to-head
    episodes: how many facts the notes held (the render shows the first 64, harness/slots.py), whether
    any value the notes could have held was not the true one, whether any write carried an answer line
    (the only way a held fact is replaced), which tools the agent used, and which sweep made every
    sketch. Truth is read from each task's own corpus generator."""
    sys.path.insert(0, str(ROOT))
    from harness.slots import SlotStore
    from harness.tokens import estimate_tokens
    from harness.tools import Toolbelt

    def generator(task_dir: str):
        spec = importlib.util.spec_from_file_location(task_dir, ROOT / "tasks" / task_dir / "make_corpus.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    t30 = generator("T30C_eight_obj_qa_code").ITEMS
    t31 = generator("T31C_twohop_qa_code").ITEMS
    truth = {"T30C": {q: a for q, _, _, a in t30},
             "T31C": {q: a for q, _, a in t31}
             | {f"{q}.next": f"evidence/e{i:02d}.md" for i, (q, _, _) in enumerate(t31, 1)}}

    def is_wrong(task: str, fact: str) -> bool:
        key, val = fact.split(":", 1)
        return truth[task].get(key) != val

    ours = [e for e in eps if e["pol"] == "C4"]
    held_max, wrong, answer_writes, sweep_only, no_search = {}, 0, 0, 0, 0
    for e in ours:
        r = result(e["dir"])
        held = list(r["slots"]["facts"])
        held_max[e["task"]] = max(held_max.get(e["task"], 0), len(held))
        wrong += sum(is_wrong(e["task"], f) for f in held)
        tools = set()
        for line in (TRAJ / e["dir"] / "workspace" / ".trace.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            tools.add(row["tool"])
            if row["tool"] != "write_file":
                continue
            args = row.get("args") or {}
            content = str(args.get("content") or "")
            # every fact this write could have added, harvested exactly as the run did
            s = SlotStore()
            s.update_from_tool("write_file", args, f"wrote {args.get('path')} ({len(content)} chars)", 0)
            wrong += sum(is_wrong(e["task"], f) for f in s.facts)
            answer_writes += bool(re.search(r"(?:^|\|)ANSWER=", content, re.M))
        no_search += not (tools & {"grep", "shell"})
        sweeps = {ev.get("reason") for ev in r.get("compact_events", []) if ev.get("aggression") == "sketch"}
        sweep_only += sweeps == {"second_pass"}
    # main.tex argues from these values (sec:guarantee, sec:exit). Fail the build rather than let a
    # changed run set print a sentence that is no longer true.
    assert max(held_max.values()) <= 16, "a page could be credited with >16 facts: the check could bind"
    assert wrong == 0 and answer_writes == 0, "a wrong or replaced note: rewrite sec:guarantee"
    assert sweep_only == len(ours), "some sketch was not made by the 5,000-token sweep: rewrite sec:exit"
    assert no_search == len(ours), "the agent searched or used the shell: Prop. prov no longer covers it"
    src = "trajectories/<C4 head-to-head runs>/result.json slots.facts, compact_events; workspace/.trace.jsonl"
    macro("EpisodesOurs", len(ours), "C4 head-to-head episodes (demo/compare.py RUNS, RETRIES)")
    macro("NotesMaxLookupOurs", held_max["T30C"], src + " (max facts held, T30C)")
    macro("NotesMaxHopOurs", held_max["T31C"], src + " (max facts held, T31C)")
    macro("NotesWrongOurs", wrong, src + " vs tasks/*/make_corpus.py ITEMS (held or write-harvested)")
    macro("AnswerLineWritesOurs", answer_writes, src + " (writes containing a line-initial ANSWER=)")
    macro("NoSearchOurs", no_search, src + " (episodes with no grep or shell call)")
    macro("SweepOnlyOurs", sweep_only, src + " (episodes whose every sketch event is second_pass)")
    toks = []
    for task_dir, pats in (("T30C_eight_obj_qa_code", ["corpus/q%02d.md"]),
                           ("T31C_twohop_qa_code", ["clues/c%02d.md", "evidence/e%02d.md"])):
        belt = Toolbelt(ROOT / "tasks" / task_dir / "workspace")
        toks += [estimate_tokens(belt.dispatch("read_file", {"path": p % i})[0]) for p in pats for i in range(1, 9)]
    # sec:exit: one page alone passes B_strong = 5000 (configs/model_codestral.yaml)
    assert min(toks) > 5000, "a page no longer passes the 5,000-token sweep on its own: rewrite sec:exit"
    macro("PageTokMin", fmt(min(toks)), "tasks/T30C,T31C workspace pages via harness.tools read_file "
          "(default arguments) and harness.tokens.estimate_tokens, minimum over the 24 pages")


def free_checks() -> None:
    """Checks A and B of analysis/PREREG_FREECHECKS_20261021.md: the corrected certificate on scripted
    runs and on an exact replay of our six recorded episodes, and the decoys an unattributed read
    path would have let into the notes. Asserts what main.tex states in words."""
    pairs = {"A0_baseline": "N1_notes_check", "C4_consts_visited": "N2_consts_vis_notes"}
    guard = {"T20": 13668, "T21": 7347, "T22": 29019, "T30": 10292, "T31": 10125}  # registered A0 peaks
    n = same = 0
    tasks, srcs = set(), []
    for name in ("knob_sweep_20261021T093611Z.json", "knob_sweep_20261021T093648Z.json"):
        rows = json.loads((ANALYSIS / name).read_text(encoding="utf-8"))["rows"]
        srcs.append("analysis/" + name)
        by = {(r["task"], r["arm"]): r for r in rows}
        for (task, arm), r in by.items():
            if arm == "A0_baseline" and task in guard:
                assert r["peak_tokens"] == guard[task], f"A0 guard broken on {task}"
            if arm == "C4_consts_visited" and task == "T24":
                assert (r["peak_tokens"], r["total_tokens"]) == (20891, 306245), "T24 guard broken"
            if arm not in pairs:
                continue
            run_names = [row["run_dir"].replace("\\", "/").rsplit("/", 1)[-1]
                         for row in (r, by[(task, pairs[arm])])]
            a, b = map(result, run_names)
            n += 1
            tasks.add(task)
            same += all(a[k] == b[k] for k in ("success", "peak_tokens", "total_tokens", "steps",
                                                "compact_events")) and a["slots"]["facts"] == b["slots"]["facts"]
    assert same == n, "main.tex states the corrected check changed nothing on the scripted runs"
    macro("CheckPairs", n, " + ".join(srcs) + " (flag off/on pairs; run_dir/result.json)")
    macro("CheckPairsIdentical", same, " + ".join(srcs) + " (pairs identical in success, peak, total, "
          "steps, compact_events, notes)")
    macro("CheckTasks", len(tasks), " + ".join(srcs) + " (distinct tasks)")

    f = sorted(ANALYSIS.glob("replay_recorded_*.json"))[-1]
    eps = json.loads(f.read_text(encoding="utf-8"))["episodes"]
    src = rel(f)
    exact = sum(e["fidelity"]["exact"] for e in eps)
    corrected = sum(e["notes_check"]["identical"] for e in eps)
    assert exact == len(eps) and corrected == len(eps), "main.tex states every episode replays exactly"
    macro("ReplayEpisodes", len(eps), src + " episodes")
    macro("ReplayPrompts", sum(e["fidelity"]["prompts"] for e in eps), src + " fidelity.prompts, summed")
    macro("ReplayExact", exact, src + " fidelity.exact")
    macro("ReplayCorrectedIdentical", corrected, src + " notes_check.identical")
    u = {t: [e["unattributed"] for e in eps if e["task"] == t] for t in ("T30C", "T31C")}
    failed = [e for e in eps if e["unattributed"]["blank_questions"]]
    assert len(failed) == 1, "main.tex speaks of one failed episode"
    fu = failed[0]["unattributed"]
    assert fu["blank_questions_with_a_decoy_note_at_end"] == fu["blank_questions"], \
        "main.tex states every blank question would have held a decoy"
    macro("UnattribLookupMax", max(x["decoy_keys_max"] for x in u["T30C"]), src + " unattributed.decoy_keys_max, T30C")
    macro("UnattribHopMax", max(x["decoy_keys_max"] for x in u["T31C"]), src + " unattributed.decoy_keys_max, T31C")
    macro("UnattribHopEpisodes", sum(x["decoy_keys_max"] > 0 for x in u["T31C"]),
          src + " T31C episodes with a decoy note at some step")
    macro("UnattribFailBlank", len(fu["blank_questions"]), src + " failed episode, blank_questions")
    macro("UnattribFailBlankDecoyed", len(fu["blank_questions_with_a_decoy_note_at_end"]),
          src + " failed episode, blank_questions_with_a_decoy_note_at_end")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    eps = episodes()
    headtohead(eps)
    episode_table(eps)
    failures(eps)
    guarantee_audit(eps)
    free_checks()
    registered_round()
    t24_oracle()
    t24_live()
    recogniser()
    hazard()
    c4n()
    (OUT / "numbers.tex").write_text(
        "% Generated by build_tables.py. Do not edit by hand.\n"
        + "\n".join(f"\\newcommand{{\\{n}}}{{{v}}}" for n, v in MACROS) + "\n", encoding="utf-8")
    lines = ["# Provenance of every number in the manuscript", "",
             "Generated by `paper/journal/build_tables.py`. Do not edit by hand.", "",
             "| name | value | source |", "|---|---|---|"]
    lines += [f"| `{n}` | {v} | {s} |" for n, v, s in PROV]
    (OUT.parent / "PROVENANCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(MACROS)} macros, {len(PROV)} provenance rows, tables in {rel(OUT)}")
    for n, v in MACROS:
        print(f"  \\{n:<26} {v}")


if __name__ == "__main__":
    main()
