"""Lossless template compression of tool output. Zero model calls.

Idea borrowed from grammar-based compression (Sequitur / Re-Pair) and log parsing
(Drain): highly templated tool output is a small set of templates plus a parameter
table. Encoding is LOSSLESS -- we verify byte-identical round-trip, we do not assert it.

Nothing is discarded, so this is orthogonal to the coverage gate: it reduces the token
cost of text we are KEEPING.
"""
import json
import re
import sys
import time
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
FIELD = re.compile(r"(\{\{[A-Z0-9]{4}\}\}|z{3,}|\d+)")


def split(line):
    """-> (template with <> holes, [captured field strings])"""
    parts, params, out = FIELD.split(line), [], []
    for i, p in enumerate(parts):
        if i % 2 == 1:
            params.append(p)
            out.append("<>")
        else:
            out.append(p)
    return "".join(out), params


def encode(text):
    lines = text.split("\n")
    order, ids, rows = [], {}, []
    for ln in lines:
        t, params = split(ln)
        if t not in ids:
            ids[t] = len(order)
            order.append(t)
        rows.append((ids[t], params))
    body = "\n".join(f"{tid}|" + "|".join(p for p in params) for tid, params in rows)
    head = "\n".join(f"T{i}={t}" for i, t in enumerate(order))
    return f"#TEMPLATES({len(order)})\n{head}\n#ROWS({len(rows)})\n{body}", len(order)


def decode(blob):
    head, body = blob.split("#ROWS(", 1)
    tpl = {}
    for ln in head.split("\n"):
        m = re.match(r"T(\d+)=(.*)$", ln, re.S)
        if m:
            tpl[int(m.group(1))] = m.group(2)
    body = body.split(")\n", 1)[1] if ")\n" in body else ""
    out = []
    for ln in body.split("\n"):
        tid, _, rest = ln.partition("|")
        params = rest.split("|") if rest else []
        t = tpl[int(tid)]
        for p in params:
            t = t.replace("<>", p, 1)
        out.append(t)
    return "\n".join(out)


def main():
    targets = sorted((ROOT / "tasks/T20_packet_chain/workspace/packets").glob("*.md"))
    targets += sorted((ROOT / "tasks/T30_eight_obj_qa/workspace/corpus").glob("*.md"))
    targets += sorted((ROOT / "tasks/T31_twohop_qa/workspace/evidence").glob("*.md"))
    rows, bad = [], 0
    for p in targets:
        raw = p.read_text(encoding="utf-8")
        blob, ntpl = encode(raw)
        ok = decode(blob) == raw
        bad += (not ok)
        rows.append({
            "file": str(p.relative_to(ROOT)).replace("\\", "/"),
            "raw_chars": len(raw), "enc_chars": len(blob), "templates": ntpl,
            "lines": raw.count("\n") + 1,
            "ratio": round(len(blob) / len(raw), 4), "lossless": ok,
        })
    tot_raw = sum(r["raw_chars"] for r in rows)
    tot_enc = sum(r["enc_chars"] for r in rows)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = ROOT / "analysis" / f"template_codec_{stamp}.json"
    out.write_text(json.dumps({
        "note": "lossless template/grammar encoding of tool output; round-trip verified per file",
        "total_raw_chars": tot_raw, "total_encoded_chars": tot_enc,
        "overall_ratio": round(tot_enc / tot_raw, 4),
        "files_lossless": sum(r["lossless"] for r in rows), "files": len(rows),
        "rows": rows,
    }, indent=2), encoding="utf-8")

    print(f"{'file':52}{'lines':7}{'tpl':6}{'raw':9}{'enc':8}{'ratio':8}lossless")
    for r in rows[:14]:
        print(f"{r['file'][-50:]:52}{r['lines']:<7}{r['templates']:<6}"
              f"{r['raw_chars']:<9}{r['enc_chars']:<8}{r['ratio']:<8}{r['lossless']}")
    print(f"\nTOTAL raw={tot_raw} encoded={tot_enc} ratio={tot_enc/tot_raw:.4f} "
          f"({(1-tot_enc/tot_raw)*100:.1f}% smaller)")
    print(f"round-trip byte-identical: {sum(r['lossless'] for r in rows)}/{len(rows)} files"
          + ("  *** LOSSY SOMEWHERE ***" if bad else ""))
    print(f"wrote {out.name}")


if __name__ == "__main__":
    main()
