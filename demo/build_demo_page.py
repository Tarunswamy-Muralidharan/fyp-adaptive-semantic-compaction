"""Build demo/index.html: a self-contained replay of three recorded runs.

The data is inlined so the page opens by double-clicking, with no server and no internet. Nothing is
simulated; every block, count and answer comes from demo/demo_data.json, which is extracted from the
runs' own artifacts by demo/build_demo_data.py.

Run:  PYTHONIOENCODING=utf-8 python demo/build_demo_page.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "demo" / "demo_data.json").read_text(encoding="utf-8"))
OUT = ROOT / "demo" / "index.html"

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Context Compaction Replay</title>
<style>
  :root{
    --ink:#10253a; --muted:#5a6b7b; --line:#d8e3ec; --card:#f4f7fa; --bg:#ffffff;
    --accent:#1b6c8a; --warn:#c2572b; --good:#1e7a52; --page:#bcd6e6; --shade:#eef3f7;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
    font:15px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif}
  header{padding:18px 26px 12px;border-bottom:1px solid var(--line)}
  h1{margin:0 0 4px;font-size:21px}
  .sub{color:var(--muted);font-size:13px;max-width:1100px}
  .sub b{color:var(--ink)}
  .wrap{padding:16px 26px 40px}
  .controls{display:flex;align-items:center;gap:14px;margin:14px 0 18px;flex-wrap:wrap}
  button{font:inherit;padding:7px 15px;border:1px solid var(--line);background:#fff;
    border-radius:7px;cursor:pointer;color:var(--ink)}
  button:hover{border-color:var(--accent);color:var(--accent)}
  button.primary{background:var(--accent);color:#fff;border-color:var(--accent);min-width:104px}
  input[type=range]{flex:1;min-width:240px;accent-color:var(--accent)}
  .tick{color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
  .cols{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;align-items:start}
  .col{border:1px solid var(--line);border-radius:10px;overflow:hidden;background:#fff}
  .col h2{margin:0;padding:11px 14px 4px;font-size:15px}
  .col .blurb{padding:0 14px 10px;color:var(--muted);font-size:12px;min-height:46px}
  .col.ours h2{color:var(--good)} .col.theirs h2{color:var(--warn)} .col.full h2{color:var(--accent)}
  .meters{display:flex;gap:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);
    background:var(--card)}
  .m{flex:1;padding:8px 10px;border-right:1px solid var(--line)}
  .m:last-child{border-right:0}
  .m .k{font-size:10px;letter-spacing:.04em;color:var(--muted);text-transform:uppercase}
  .m .v{font-size:17px;font-weight:700;font-variant-numeric:tabular-nums}
  .doing{padding:8px 14px;font-size:12px;color:var(--muted);border-bottom:1px solid var(--line);
    min-height:34px;background:#fbfdfe}
  .doing b{color:var(--ink);font-weight:600}
  .stack{padding:10px 12px;min-height:430px}
  .blk{border-radius:5px;margin-bottom:4px;padding:5px 9px;font-size:11.5px;position:relative;
    border:1px solid transparent;overflow:hidden}
  .blk .lbl{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .blk .ch{position:absolute;right:8px;top:5px;font-size:10px;color:var(--muted);
    font-variant-numeric:tabular-nums}
  .blk.system{background:var(--shade);color:var(--muted)}
  .blk.task{background:#e7eef3}
  .blk.page{background:var(--page);border-color:#9dc3d8}
  .blk.notes{background:#dcf0e6;border-color:#8fc9ac}
  .blk.summary{background:#fbe6da;border-color:#e2a381}
  .blk.diary{background:#f2f5f8;color:var(--muted)}
  .blk.call{background:#fff;border-color:var(--line);color:var(--muted);font-size:11px}
  .blk.small{background:#f7fafc;color:var(--muted)}
  .facts{font-size:10.5px;color:#14683f;margin-top:3px;word-break:break-all;line-height:1.35}
  .res{margin-top:22px;border-top:1px solid var(--line);padding-top:18px}
  .res h3{margin:0 0 10px;font-size:16px}
  table{border-collapse:collapse;width:100%;font-size:12.5px}
  th,td{border:1px solid var(--line);padding:6px 9px;text-align:left}
  th{background:var(--accent);color:#fff;font-weight:600}
  td.correct{background:#dcf0e6;color:#14683f;font-weight:600}
  td.decoy{background:#fbe0d6;color:#9c3c15;font-weight:600}
  td.blank{background:#f2f5f8;color:var(--muted)}
  td.wrong{background:#fbe6da;color:#9c3c15}
  .legend{display:flex;gap:16px;flex-wrap:wrap;margin:10px 0 0;font-size:11.5px;color:var(--muted)}
  .sw{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;
    vertical-align:-1px;border:1px solid rgba(0,0,0,.12)}
  .foot{margin-top:24px;font-size:11.5px;color:var(--muted);border-top:1px solid var(--line);
    padding-top:12px;max-width:1100px}
  @media (max-width:1000px){.cols{grid-template-columns:1fr}}
</style>
</head>
<body>
<header>
  <h1>What compaction actually does, replayed from recorded runs</h1>
  <div class="sub">
    <b>Task:</b> __TASKTITLE__. __HOW__<br>
    <b>Model:</b> __MODEL__. Three policies, same task, same model, same seed. Every block, number and
    answer below is read from the runs' own saved files. Nothing here is simulated.
  </div>
</header>
<div class="wrap">
  <div class="controls">
    <button class="primary" id="play">Play</button>
    <button id="back">Step back</button>
    <button id="fwd">Step forward</button>
    <input type="range" id="slider" min="0" max="1000" value="0">
    <span class="tick" id="tick">start</span>
    <button id="end">Jump to end</button>
  </div>
  <div class="cols" id="cols"></div>

  <div class="res">
    <h3>Final answers written by each policy</h3>
    <div id="answers"></div>
    <div class="legend">
      <span><i class="sw" style="background:#dcf0e6"></i>correct</span>
      <span><i class="sw" style="background:#fbe0d6"></i>copied from a decoy line that reads
        &ldquo;is not valid here&rdquo;</span>
      <span><i class="sw" style="background:#f2f5f8"></i>left blank</span>
    </div>
  </div>

  <div class="foot">
    <b>How to read the middle column.</b> A blue block is a page of file text held in full. The green
    block is the notes list: values copied out character for character before their page was deleted.
    Watch the blue blocks disappear while the green block grows. <b>The right column</b> replaces
    everything but the last exchange with the orange block, a paragraph written by a model, and does
    that nine times in one run. <b>The left column</b> deletes nothing, which is why its blocks pile up.
    <br><br>
    Sources: __RUNS__.
  </div>
</div>
<script>
const DATA = __DATA__;
const cols = document.getElementById('cols');
const CLS = {C0:'full', C4:'ours', C8:'theirs'};

DATA.policies.forEach(p => {
  const d = document.createElement('div');
  d.className = 'col ' + (CLS[p.id] || '');
  d.innerHTML = `
    <h2>${p.name}</h2>
    <div class="blurb">${p.blurb}</div>
    <div class="meters">
      <div class="m"><div class="k">prompt now</div><div class="v" id="t_${p.id}">0</div></div>
      <div class="m"><div class="k">biggest so far</div><div class="v" id="p_${p.id}">0</div></div>
      <div class="m"><div class="k">pages held</div><div class="v" id="g_${p.id}">0</div></div>
      <div class="m"><div class="k">answers kept</div><div class="v" id="f_${p.id}">0</div></div>
    </div>
    <div class="doing" id="d_${p.id}">&nbsp;</div>
    <div class="stack" id="s_${p.id}"></div>`;
  cols.appendChild(d);
});

const MAXCH = Math.max(...DATA.policies.flatMap(p => p.steps.flatMap(
  s => s.blocks.map(b => b.chars))));

function height(chars){                      // big pages must look big; tiny ones stay readable
  const h = 15 + 78 * Math.sqrt(chars / MAXCH);
  return Math.min(96, h);
}

function render(t){                          // t in [0,1] across every column
  DATA.policies.forEach(p => {
    const n = p.steps.length;
    const i = Math.min(n - 1, Math.round(t * (n - 1)));
    const s = p.steps[i];
    document.getElementById('t_' + p.id).textContent = s.tokens.toLocaleString();
    document.getElementById('p_' + p.id).textContent = s.peak.toLocaleString();
    document.getElementById('g_' + p.id).textContent = s.pages;
    document.getElementById('f_' + p.id).textContent = s.facts.length;
    document.getElementById('d_' + p.id).innerHTML =
      `model call <b>${i + 1}</b> of ${n}` + (s.doing ? ` &nbsp;·&nbsp; about to run <b>${s.doing}</b>` : '');
    const stack = document.getElementById('s_' + p.id);
    stack.innerHTML = s.blocks.map(b => {
      const facts = (b.kind === 'notes' && b.facts && b.facts.length)
        ? `<div class="facts">${b.facts.join(' &nbsp; ')}</div>` : '';
      const h = b.kind === 'notes' && b.facts && b.facts.length ? 'auto' : height(b.chars) + 'px';
      return `<div class="blk ${b.kind}" style="min-height:${h}" title="${
        (b.preview||'').replace(/"/g,'&quot;').slice(0,300)}">
        <div class="lbl">${b.label}</div><div class="ch">${b.chars.toLocaleString()} ch</div>
        ${facts}</div>`;
    }).join('');
  });
  document.getElementById('tick').textContent =
    t >= 1 ? 'end of every run' : Math.round(t * 100) + '% through';
}

const answers = document.getElementById('answers');
const qs = (DATA.policies[0].final.answers || []).map(a => a.q);
let html = '<table><tr><th>Policy</th>' + qs.map(q => `<th>${q}</th>`).join('') +
  '<th>Finished</th><th>Evidence pages opened</th></tr>';
DATA.policies.forEach(p => {
  const f = p.final, by = {};
  (f.answers || []).forEach(a => by[a.q] = a);
  html += `<tr><td><b>${p.name}</b></td>` + qs.map(q => {
    const a = by[q] || {pred:'', state:'blank'};
    return `<td class="${a.state}">${a.pred || '&mdash;'}</td>`;
  }).join('') +
  `<td>${f.success ? 'yes' : 'no'}</td><td>${f.evidence_read} of 8</td></tr>`;
});
html += '</table>';
answers.innerHTML = html;

const slider = document.getElementById('slider');
let timer = null;
function set(v){ slider.value = v; render(v / 1000); }
slider.addEventListener('input', () => render(slider.value / 1000));
document.getElementById('back').onclick = () => set(Math.max(0, +slider.value - 40));
document.getElementById('fwd').onclick = () => set(Math.min(1000, +slider.value + 40));
document.getElementById('end').onclick = () => set(1000);
document.getElementById('play').onclick = function(){
  if (timer){ clearInterval(timer); timer = null; this.textContent = 'Play'; return; }
  if (+slider.value >= 1000) set(0);
  this.textContent = 'Pause';
  timer = setInterval(() => {
    const v = +slider.value + 8;
    if (v >= 1000){ set(1000); clearInterval(timer); timer = null;
      document.getElementById('play').textContent = 'Play'; return; }
    set(v);
  }, 90);
};
document.addEventListener('keydown', e => {
  if (e.key === 'ArrowRight') document.getElementById('fwd').click();
  if (e.key === 'ArrowLeft') document.getElementById('back').click();
  if (e.key === ' ') { e.preventDefault(); document.getElementById('play').click(); }
});
render(0);
</script>
</body>
</html>
"""

runs = ", ".join(p["run"] for p in DATA["policies"])
html = (HTML
        .replace("__TASKTITLE__", DATA["task"]["title"])
        .replace("__HOW__", DATA["task"]["how"])
        .replace("__MODEL__", DATA["task"]["model"])
        .replace("__RUNS__", runs)
        .replace("__DATA__", json.dumps(DATA, separators=(",", ":"))))
OUT.write_text(html, encoding="utf-8")
print(f"wrote {OUT}  ({OUT.stat().st_size / 1024:.0f} KB, self-contained)")
print("open it by double-clicking; no server and no internet needed")
