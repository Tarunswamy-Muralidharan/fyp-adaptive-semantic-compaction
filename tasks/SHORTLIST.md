# Task shortlist (Phase 0)

**Primary substrate:** student-authored, laptop + files/shell, automatic `verify.py`.  
**Not this phase:** AppWorld, full SWE-bench, GAIA, BrowseComp.

Selection rules (from `PROTOCOL.md`): multi-step tools, automatic verifier, long by construction, public/synthetic, cheap to run.

**Progress signal** = how C4 can detect a subtask-done event. If “budget only”, that task still counts.

Implement **none** of these in Phase 0 except optionally T01 if we need to sanity-check log fields in Phase 1.

| ID | Name | Tools | Verifier idea | Why history is long | Progress signal | Risk |
| --- | --- | --- | --- | --- | --- | --- |
| T01 | **Import scatter** | read, edit, grep, bash | `pytest` on a 6-file mini package after a renamed symbol | Agent must open many files; grep dumps are bulky | Test file flips fail→pass | Too easy if the rename is obvious |
| T02 | **Log needle** | read, bash (`rg`) | `report.json` contains the correct `request_id` + failing endpoint | Seed a 2–5 MB synthetic log with repeated noise | `PROGRESS: candidate_ids done` + file exists | Model may `cat` the whole log (good — bulky) |
| T03 | **YAML schema migrate** | read, edit | 8 YAML files parse under a new schema + `validate.py` | Eight similar files; wrong-file edits create error spam | Count of valid files increases | Agent rewrites all files every step |
| T04 | **Dupes report** | bash, write | Report lists the exact 3 duplicate groups we planted | `find` + checksums produce long listings | Report file created | Might finish in <10 steps — pad the tree |
| T05 | **CSV join + constraints** | read, python, write | Output CSV row count + 3 invariant checks | Two wide CSVs; `head`/`describe` dumps | Intermediate `clean.csv` exists | Pandas one-liner too short — forbid extra packages if needed |
| T06 | **Constant blast radius** | grep, edit, test | All 12 call sites use new constant; tests pass | Many hits in grep output, including decoys | Decoy file left unchanged + tests pass | Agent sed-replaces decoys |
| T07 | **Broken suite after rename** | bash, edit | 3 failing tests go green; no others added | Verbose pytest output (AgentDiet-style PASSED spam) | Fail count decreases | Need a real tiny project |
| T08 | **Build log triage** | bash, write | `fix.md` names the first error file:line we planted in a 10k-line log | Huge compiler-like log, mostly warnings | Extracted `first_error.txt` | Too much like T02 — keep different format |
| T09 | **Requirements unpin** | read, edit, bash | Import check script exits 0 after pin + one API rename | Pip/list noise + traceback walls | `PROGRESS: pinned` marker + file | Network: use a **local vendor dir**, no pip install from net |
| T10 | **README drift** | read, edit | README flags match actual CLI `--help` parsed by verifier | Agent dumps help + source; several flags | Section checklist file | May be short — add 4 binaries |
| T11 | **Fake-secret scan** | grep, write | `findings.md` lists 4 planted tokens **redacted**; raw secrets must not appear | Many decoy strings in fixtures | Findings count == 4 | Safety: only synthetic secrets |
| T12 | **Multi-hop data wrangle** | bash, python | `out.json` matches golden schema + 2 checksums | Parse messy logs → JSON → validate; intermediate dumps | Each stage writes a stamped file | Scope creep — cap at 3 stages |
| T20 | **Packet chain** | read, grep, write | `ticket.json` is the 48-char seal concatenation | 12 bulky packets + decoy flood; authentic seal is deep and harbor-matched | `ticket.json` or PROGRESS seal line | Live model may grep `{{` — decoy/ is the trap |
| T21 | **Pipeline blast** | read, edit, pytest | pytest green; BATCH_LIMIT=32, VAT 20%, summary.json, sku slice | Four bugs + bulky region tables | Fail count drops | Isolation weaker than T20 because files persist |

## Must-pass properties before a task enters Phase 3

A 1-seed C0 dry run (Phase 1–2) must show **either**:

- ≥ 15 tool steps, **or**
- peak input tokens clearly above C1 (last-8) on the same task

If C0 ≈ C1 in tokens, **drop or lengthen** the task. ReSum dropped short QA for this reason.

## Suggested first smoke (Phase 1)

T02, T07, T01 — one bulky-read, one test-fix, one multi-file edit.

## Fallback public slice (only if the custom 12 are too short)

Decide **after** the 3-task smoke, not now:

- 8–12 Terminal-Bench or SWE-bench-lite instances with Docker, where a cheap model is not at 0%
- Still not full leaderboard chasing

## Authorship / ethics

- All fixtures synthetic or public
- No production user data
- T11 secrets are obviously fake (`sk_test_...` style) and the verifier fails if they are copied verbatim into the report
