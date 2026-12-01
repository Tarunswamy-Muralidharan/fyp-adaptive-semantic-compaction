"""Fetch Wikipedia extracts for every question in ACON's nq_multi_8 test split.

Our earlier official-NQ run had 5% passage coverage (analysis/NQ_VALIDITY.md), so it
measured parametric recall, not evidence preservation. This builds the corpus that
protocol assumes. Free (Wikipedia API), polite delay, resumable via the existing cache.
"""
import json, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval.acon_nq import CACHE, split_qs, wiki_extract  # noqa: E402

DATA = Path("C:/Users/tmswa/Projects/acon/experiments/smolagents/data/nq_multi_8/test.jsonl")


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10**9
    CACHE.mkdir(parents=True, exist_ok=True)
    qs = []
    for line in DATA.read_text(encoding="utf-8").splitlines():
        qs.extend(split_qs(json.loads(line).get("question", "")))
    seen, uniq = set(), []
    for q in qs:
        if q not in seen:
            seen.add(q); uniq.append(q)
    uniq = uniq[:limit]
    print(f"unique questions: {len(uniq)}", flush=True)
    ok = skip = fail = 0
    for i, q in enumerate(uniq, 1):
        slug = re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")[:79]
        dest = CACHE / f"{slug}.txt"
        if dest.exists() and "(no wiki hit)" not in dest.read_text(encoding="utf-8", errors="replace"):
            skip += 1; continue
        try:
            body = wiki_extract(q)
            dest.write_text(body, encoding="utf-8")
            ok += 1 if "(no wiki hit)" not in body else 0
            fail += 1 if "(no wiki hit)" in body else 0
        except Exception as e:
            fail += 1
            print(f"  [{i}] FAIL {type(e).__name__}", flush=True)
        if i % 25 == 0:
            print(f"  [{i}/{len(uniq)}] fetched={ok} cached={skip} nohit={fail}", flush=True)
        time.sleep(0.4)
    print(f"DONE fetched={ok} already_cached={skip} nohit={fail} cache_files={len(list(CACHE.glob('*.txt')))}")


if __name__ == "__main__":
    main()
