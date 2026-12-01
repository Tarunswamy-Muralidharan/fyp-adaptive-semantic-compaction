"""Offline audit: what did each policy bind into its protected-slot root set?

No model calls. Pure re-analysis of artifacts already in analysis/ and of the
frozen task corpora. Answers one question:

    When the fact recogniser is a small LLM (C4N) rather than a schema-aware
    regex (C4), how much of the root set is captured by adversarial decoy
    content that was already sitting inside the tool output?

T20 corpus structure (tasks/T20_packet_chain/make_packets.py, frozen):
    each packet carries exactly ONE authentic seal, wrapped {{SEAL}}, buried at
    line ~150, and 95 decoy marks wrapped identically {{TOKEN}}. Authentic and
    decoy are syntactically IDENTICAL; only the surrounding sentence differs.
    Decoy:signal ratio per packet = 95:1.
"""
import json
import re
import sys
import glob
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T20 = ROOT / "tasks" / "T20_packet_chain" / "workspace"
TOKEN_RE = re.compile(r"^[A-Z0-9]{4}$")
WRAPPED_RE = re.compile(r"\{\{([A-Z0-9]{4})\}\}")

sys.path.insert(0, str(ROOT / "tasks" / "T20_packet_chain"))
from make_packets import SEALS_12  # noqa: E402

QA_GOLD = {
    "Q1": "Mary Shelley", "Q2": "1969", "Q3": "Canberra", "Q4": "Alexander Fleming",
    "Q5": "gold", "Q6": "Amazon", "Q7": "Picasso", "Q8": "1989",
}


def corpus_tokens():
    """Every {{TOKEN}} actually present in the frozen T20 corpus."""
    auth, decoy = set(SEALS_12), set()
    for p in sorted((T20 / "packets").glob("*.md")) + sorted((T20 / "decoy").glob("*")):
        for tok in WRAPPED_RE.findall(p.read_text(encoding="utf-8", errors="replace")):
            (auth if tok in auth else decoy).add(tok)
    return auth, decoy - auth


def split_fact(f):
    if not isinstance(f, str) or ":" not in f:
        return None, str(f)
    k, v = f.split(":", 1)
    return k.strip(), v.strip()


def classify_t20(facts, auth, decoy):
    out = {"authentic_seal": [], "decoy_token": [], "unknown_token": [], "structural": []}
    for f in facts:
        k, v = split_fact(f)
        if TOKEN_RE.match(v):
            if v in auth:
                out["authentic_seal"].append(f)
            elif v in decoy:
                out["decoy_token"].append(f)
            else:
                out["unknown_token"].append(f)
        else:
            out["structural"].append(f)
    return out


def classify_qa(facts):
    out = {"bound_question": [], "correct_answer": [], "cross_bound_answer": [],
           "wrong_answer": [], "structural": []}
    gold_vals = {v.lower(): q for q, v in QA_GOLD.items()}
    for f in facts:
        k, v = split_fact(f)
        kl = (k or "").lower()
        if v.rstrip().endswith("?") or "which" in v.lower()[:8] or v.lower().startswith("who "):
            out["bound_question"].append(f)
            continue
        if "answer" in kl:
            qid = None
            m = re.search(r"q0?(\d)", kl)
            if m:
                qid = "Q" + m.group(1)
            hit = gold_vals.get(v.lower())
            if hit and qid and hit == qid:
                out["correct_answer"].append(f)
            elif hit:
                out["cross_bound_answer"].append(f"{f}  [is gold for {hit}]")
            else:
                out["wrong_answer"].append(f)
            continue
        out["structural"].append(f)
    return out


def load_rows():
    rows = []
    for p in sorted(glob.glob(str(ROOT / "analysis" / "matrix_*.json"))):
        if "latest" in Path(p).name:
            continue
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        for r in (d if isinstance(d, list) else [d]):
            if isinstance(r, dict) and r.get("condition") in ("C4", "C4N"):
                r["_artifact"] = Path(p).name
                rows.append(r)
    return rows


def main():
    auth, decoy = corpus_tokens()
    print(f"T20 corpus: {len(auth)} authentic seals, {len(decoy)} distinct decoy tokens")
    results = []
    for r in load_rows():
        task, cond = r.get("task_id"), r.get("condition")
        facts = (r.get("slots") or {}).get("facts") or []
        if task == "T20":
            c = classify_t20(facts, auth, decoy)
            n_auth, n_dec = len(c["authentic_seal"]), len(c["decoy_token"])
            denom = n_auth + n_dec + len(c["unknown_token"])
            rec = {
                "artifact": r["_artifact"], "task": task, "condition": cond,
                "success": r.get("success"), "n_facts": len(facts),
                "authentic_seals_bound": n_auth,
                "decoy_tokens_bound": n_dec,
                "unknown_tokens_bound": len(c["unknown_token"]),
                "structural": len(c["structural"]),
                "poison_rate": round(n_dec / denom, 3) if denom else None,
                "chain_coverage": round(len({f.split(':', 1)[1] for f in c['authentic_seal']}) / 12, 3),
                "example_decoys": c["decoy_token"][:5],
            }
        elif task in ("T30", "T31"):
            c = classify_qa(facts)
            rec = {
                "artifact": r["_artifact"], "task": task, "condition": cond,
                "success": r.get("success"), "n_facts": len(facts),
                "bound_question_as_fact": len(c["bound_question"]),
                "correct_answer": len(c["correct_answer"]),
                "cross_bound_answer": len(c["cross_bound_answer"]),
                "wrong_answer": len(c["wrong_answer"]),
                "structural": len(c["structural"]),
                "examples": (c["cross_bound_answer"] + c["wrong_answer"] + c["bound_question"])[:4],
            }
        else:
            continue
        results.append(rec)

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = ROOT / "analysis" / f"poison_audit_{stamp}.json"
    out.write_text(json.dumps(
        {"corpus": {"authentic": sorted(auth), "n_decoy_tokens": len(decoy),
                    "decoy_to_signal_ratio_per_packet": "95:1"},
         "rows": results}, indent=2), encoding="utf-8")

    print(f"\n{'task':6}{'cond':6}{'ok':6}{'facts':7}{'auth':6}{'decoy':7}{'poison':8}{'cover':7} artifact")
    for r in results:
        if r["task"] == "T20":
            print(f"{r['task']:6}{r['condition']:6}{str(r['success']):6}{r['n_facts']:<7}"
                  f"{r['authentic_seals_bound']:<6}{r['decoy_tokens_bound']:<7}"
                  f"{str(r['poison_rate']):<8}{str(r['chain_coverage']):<7} {r['artifact']}")
    print()
    for r in results:
        if r["task"] in ("T30", "T31"):
            print(f"{r['task']:6}{r['condition']:6}{str(r['success']):6}facts={r['n_facts']:<4}"
                  f"question_as_fact={r['bound_question_as_fact']:<3}correct={r['correct_answer']:<3}"
                  f"cross={r['cross_bound_answer']:<3}wrong={r['wrong_answer']:<3} {r['artifact']}")
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
