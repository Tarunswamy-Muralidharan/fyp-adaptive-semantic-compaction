"""Can an LLM read template-encoded tool output as well as raw text?

The template codec (eval/template_codec.py) is verified byte-identical losslessly on
disk. That is worthless if the MODEL cannot decode it in-context. This probe measures
exactly that, on the T30 corpus, matched question-for-question.

Free-tier OpenRouter: ~50 requests/day. Keep N small.
"""
import json, os, re, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval.template_codec import encode  # noqa: E402

KEY = open(os.path.expandvars(r'%TEMP%\ork\key.txt'), encoding='utf-8').read().strip()
MODEL = os.environ.get('ASCC_OR_MODEL', 'nvidia/nemotron-3.5-lightning:free')
GOLD = {"q01":"Mary Shelley","q02":"1969","q03":"Canberra","q04":"Alexander Fleming",
        "q05":"gold","q06":"Amazon","q07":"Picasso","q08":"1989"}

CODEC_HELP = (
 "The document below is LOSSLESSLY compressed. Format: a #TEMPLATES section lists "
 "numbered templates where '<>' marks a hole; then #ROWS lists one line per original "
 "line as 'templateId|field1|field2|...', filling the holes left to right. "
 "Reconstruct mentally, then answer.")

def ask(content, question):
    body = {"model": MODEL, "temperature": 0, "max_tokens": 400,
            "reasoning": {"exclude": True},
            "messages": [
              {"role":"system","content":"Answer with ONLY the answer value on the last line, prefixed 'FINAL: '."},
              {"role":"user","content": f"{content}\n\nQUESTION: {question}\nGive the ANSWER value recorded in the document."}]}
    req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',
        data=json.dumps(body).encode(),
        headers={'Authorization':'Bearer '+KEY,'Content-Type':'application/json',
                 'HTTP-Referer':'https://github.com/tmswa/fyp-ascc','X-Title':'fyp-ascc'}, method='POST')
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode())
    txt = (d['choices'][0]['message'].get('content') or '')
    usage = d.get('usage', {})
    m = re.search(r'FINAL:\s*(.+)', txt)
    return (m.group(1).strip() if m else txt.strip()[-80:]), usage.get('prompt_tokens', 0)

def norm(s):
    return re.sub(r'[^a-z0-9 ]', '', (s or '').lower()).strip()

def main():
    files = sorted((ROOT / 'tasks/T30_eight_obj_qa/workspace/corpus').glob('q0*.md'))
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    rows = []
    for p in files[:n]:
        qid = p.stem
        raw = p.read_text(encoding='utf-8')
        blob, _ = encode(raw)
        q = "What value is recorded on the ANSWER line of this document?"
        for arm, content in (("raw", raw), ("encoded", CODEC_HELP + "\n\n" + blob)):
            try:
                pred, ptok = ask(content, q)
                ok = norm(GOLD[qid]) in norm(pred)
            except Exception as e:
                pred, ptok, ok = f"ERROR {type(e).__name__}", 0, False
            rows.append({"file": qid, "arm": arm, "gold": GOLD[qid], "pred": pred[:60],
                         "correct": bool(ok), "prompt_tokens": ptok})
            print(f"  {qid} {arm:8} ptok={ptok:<7} ok={str(ok):5} pred={pred[:44]!r}")
            time.sleep(2)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = ROOT / 'analysis' / f'decode_probe_{stamp}.json'
    out.write_text(json.dumps({"model": MODEL, "rows": rows}, indent=2), encoding='utf-8')
    for arm in ("raw", "encoded"):
        a = [r for r in rows if r["arm"] == arm]
        acc = sum(r["correct"] for r in a)
        tok = sum(r["prompt_tokens"] for r in a) / max(1, len(a))
        print(f"\n{arm:8} correct {acc}/{len(a)}   mean prompt tokens {tok:,.0f}")
    print(f"wrote {out.name}")

if __name__ == '__main__':
    main()
