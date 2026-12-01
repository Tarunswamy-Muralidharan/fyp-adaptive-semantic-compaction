"""Protected-slot store. Slots are copy-through; never summarised."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PATH_RE = re.compile(r"(?:[A-Za-z]:)?[^\s\"']+\.(?:py|json|md|txt|log|yml|yaml|csv|ini)")
ID_RE = re.compile(r"\breq-[0-9a-f]{6,}\b", re.I)
ENDPOINT_RE = re.compile(r"endpoint=(\/\S+)|(\/api\/[\w./-]+)")
PROGRESS_RE = re.compile(r"PROGRESS:\s*(.+)", re.I)
READ_HEADER_RE = re.compile(r"^\S+ lines (\d+)-(\d+) of (\d+)")
CONST_RE = re.compile(r"^(?:\d+\|)?([A-Z_][A-Z0-9_]{2,})\s*=\s*(.{1,40})$", re.M)


def _ranges_cover(ranges: list, n: int) -> bool:
    """True if the union of 1-indexed inclusive line ranges covers 1..n."""
    need = 1
    for a, b in sorted(ranges):
        if a > need:
            return False
        need = max(need, b + 1)
        if need > n:
            return True
    return need > n
ERROR_LINE = re.compile(r"(?:\bERROR\b|\bFAILED\b|Traceback|AssertionError|status=5\d\d)")
HARBOR_RE = re.compile(r"\bharbor\s*[:=]\s*([A-Za-z]+)")
BRACE_SEAL_RE = re.compile(r"\{\{([A-Z0-9]{4})\}\}")
PACKET_NAME_RE = re.compile(r"\b(p\d{2}\.md)\b")


@dataclass
class SlotStore:
    goal: str = ""
    acceptance: str = ""
    rules: str = ""
    paths_ids: set[str] = field(default_factory=set)
    critical_ids: set[str] = field(default_factory=set)
    last_error: str = ""
    plan_status: str = ""
    progress_events: list[str] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    _have_error_line: bool = False
    _fact_keys: set[str] = field(default_factory=set)
    just_added: list[str] = field(default_factory=list)
    visited: list[str] = field(default_factory=list)
    track_visits: bool = False
    prose_harvest: bool = False
    code_harvest: bool = False
    code_harvest_defs: bool = True
    # Opt-in: refuse to certify (bind consts from) a read_file page that did not
    # reach EOF. Closes the 'premature free on partial read' hole seen on T22 with
    # DeepSeek's 15-line pages, at the price of demanding full reads.
    code_harvest_full_read: bool = False
    concat_render: bool = True  # False: omit FACTS_CONCAT from the render
    partial_read_refusals: int = 0
    _pending_pages: dict = field(default_factory=dict)
    pending_query: str = ""
    last_action: str = ""
    _pending_action: str = ""

    def seed(self, goal: str, acceptance: str, rules: str) -> None:
        self.goal = goal.strip()
        self.acceptance = acceptance.strip()
        self.rules = rules.strip()

    def update_from_tool(
        self,
        name: str,
        args: dict,
        output: str,
        exit_code: int = 0,
        *,
        planted_markers: bool = True,
    ) -> bool:
        """Return True if a progress-like event fired.

        planted_markers=False (C4N): skip regex over ANSWER=/{{SEAL}}/CLUE_FOR.
        Structural ERROR / path / PROGRESS harvest stays.
        """
        progressed = False
        text = output or ""
        self.just_added = []
        self._pending_action = ""
        if self.track_visits:
            self._note_visit(name, args, exit_code)
        if name in {"write_file", "edit_file"}:
            path = str(args.get("path") or "")
            if path:
                self.paths_ids.add(path.replace("\\", "/"))
                progressed = True
        error_lines = [ln for ln in text.splitlines() if ERROR_LINE.search(ln)]
        if error_lines:
            # Keep ERROR-level evidence; do not let later notes overwrite it.
            block = "\n".join(error_lines)[:1600]
            if (not self._have_error_line) or ("ERROR" in block):
                self.last_error = block
                self._have_error_line = True
            for line in error_lines:
                for match in ID_RE.findall(line):
                    self.critical_ids.add(match)
                    self.paths_ids.add(match)
                for match in ENDPOINT_RE.findall(line):
                    ep = (match[0] or match[1]).rstrip(".,;\"'")
                    if ep:
                        self.critical_ids.add(ep)
                        self.paths_ids.add(ep)
        for line in text.splitlines():
            m = PROGRESS_RE.search(line)
            if m:
                self.plan_status = m.group(1).strip()[:400]
                self.progress_events.append(self.plan_status)
                progressed = True
        if planted_markers:
            if self._harvest_packet_seals(name, args, text):
                progressed = True
            if self.code_harvest and name in {"read_file", "write_file", "edit_file"} and self._harvest_code_symbols(args, text):
                progressed = True
            if self.prose_harvest and self._harvest_prose_answer(args, text):
                progressed = True
            if self._harvest_qa_answers(name, args, text):
                progressed = True
            if self._harvest_clue_pointers(name, args, text):
                progressed = True
            if self._harvest_next_packet(name, args, text):
                progressed = True
        if exit_code != 0 and "passed" in text.lower() and "failed" in text.lower():
            progressed = True
        if self.track_visits and self._pending_action:
            gained = ', '.join(self.just_added[:4]) if self.just_added else 'no new fact'
            self.last_action = f"{self._pending_action} -> {gained}"
        return progressed

    def _add_fact(self, key: str, value: str, *, overwrite: bool = False) -> bool:
        if not key or not value:
            return False
        if value in {"XXXX", "NNNN", "SEAL", "TODO", "Frankenstein", "Guernica"}:
            return False
        if key in self._fact_keys:
            if not overwrite:
                return False
            self.facts = [f for f in self.facts if not f.startswith(f"{key}:")]
            self._fact_keys.discard(key)
        self._fact_keys.add(key)
        fact = f"{key}:{value}"
        self.facts.append(fact)
        self.just_added.append(fact)
        self.critical_ids.add(value)
        self.paths_ids.add(key)
        return True

    def _harvest_packet_seals(self, name: str, args: dict, text: str) -> bool:
        """Copy harbor-matched {{SEAL}} tokens, plus pNN=SEAL notes the agent wrote."""
        gained = False
        blob = text or ""
        if name == "write_file":
            blob = str(args.get("content") or "") + "\n" + blob
        for m in re.finditer(r"\b(p\d{2})(?:\.md)?\s*[=:]\s*([A-Z0-9]{4})\b", blob):
            gained = self._add_fact(m.group(1) + ".md", m.group(2)) or gained
        header = HARBOR_RE.search(text or "")
        if not header:
            return gained
        harbor = header.group(1)
        path = str(args.get("path") or "")
        packet = ""
        pm = PACKET_NAME_RE.search(path) or PACKET_NAME_RE.search(text[:400])
        if pm:
            packet = pm.group(1)
        seal = ""
        for line in (text or "").splitlines():
            if harbor not in line:
                continue
            if HARBOR_RE.search(line) and BRACE_SEAL_RE.search(line) is None:
                continue
            sm = BRACE_SEAL_RE.search(line)
            if sm:
                seal = sm.group(1)
                break
        if not seal:
            return gained
        key = packet or harbor
        return self._add_fact(key, seal) or gained

    def _harvest_code_symbols(self, args: dict, text: str) -> bool:
        """Direction C: harvest facts from tool-protocol structure, not planted markers.

        On T21 (coding, no planted markers) regex-C4 binds zero facts yet still wins
        (peak 7347 vs C0 19226) purely via ERROR_LINE + edit-path pinning. Symbols that
        exist in ANY coding trace -- def/class names, CONSTANT=, test_ functions -- let
        the coverage gate certify and free source dumps it currently must keep raw.
        """
        path = str(args.get("path") or "")
        if not path.endswith(".py") or not text:
            return False
        fname = path.replace(chr(92), "/").split("/")[-1]
        if self.code_harvest_full_read:
            hdr = READ_HEADER_RE.match(text)
            if hdr and (int(hdr.group(1)) > 1 or int(hdr.group(2)) < int(hdr.group(3))):
                # Partial page: the authoritative symbol may lie outside it. Park what
                # this page shows; certify (bind) only once the union of pages read
                # for this path covers 1..N. Until then the dump stays uncovered and
                # the gate cannot free it -- no premature free on a partial read.
                a, b, n = (int(hdr.group(i)) for i in (1, 2, 3))
                pend = self._pending_pages.setdefault(path, {"ranges": [], "facts": []})
                pend["ranges"].append((a, b))
                for m in CONST_RE.finditer(text):
                    pend["facts"].append(("const:" + fname + ":" + m.group(1), m.group(2).strip()))
                if not _ranges_cover(pend["ranges"], n):
                    self.partial_read_refusals += 1
                    return False
                self._pending_pages.pop(path, None)
                gained = False
                for key, val in pend["facts"]:
                    if self._add_fact(key, val):
                        gained = True
                return gained
        gained = False
        n = 0
        # Over-harvesting is not free: every bound fact must survive the capped slot
        # render for the invertibility check to permit a free. Binding ~36 helper defs
        # per file overflowed the render and blocked the gate (T22, -10% instead of -80%).
        defs = re.finditer(r"^(?:\d+\|)?\s*(?:def|class)\s+([A-Za-z_]\w*)", text, re.M) if self.code_harvest_defs else []
        for m in defs:
            name = m.group(1)
            key = ("test:" if name.startswith("test_") else "sym:") + fname + ":" + name
            if self._add_fact(key, name):
                gained = True
            n += 1
            if n >= 16:
                break
        for m in CONST_RE.finditer(text):
            if self._add_fact("const:" + fname + ":" + m.group(1), m.group(2).strip()):
                gained = True
        return gained

    def _harvest_prose_answer(self, args: dict, text: str) -> bool:
        """Bind the sentence best matching the query. Training-free, no model call.

        C4's recogniser is a regex over markers we planted (ANSWER=, {{SEAL}}). Wiki
        prose has none (eval/acon_nq.py:185), so on official nq_multi_8 nothing is ever
        harvested: the gate cannot free safely, and aggressive freeing dropped EM to
        0.167 vs C0 0.667. This is the missing recogniser for unstructured text --
        extractive sentence selection by lexical overlap, the oldest trick in IR.
        """
        query = str(args.get("query") or args.get("q") or self.pending_query or "")
        if not query or not text:
            return False
        stop = {"the","a","an","of","in","on","is","was","are","were","to","and","for",
                "what","who","which","when","where","did","does","do","by","that","this",
                "it","as","at","from","with","how","many","name","year"}
        qt = {w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in stop and len(w) > 2}
        if not qt:
            return False
        best, best_score = "", 0.0
        for sent in re.split(r"(?<=[.!?])\s+|\n", text):
            s = sent.strip()
            if not (20 <= len(s) <= 400):
                continue
            if s.startswith(("QUERY=", "TITLE=")):
                continue  # the QUERY header echoes the question and would always win
            st = set(re.findall(r"[a-z0-9]+", s.lower()))
            hit = len(qt & st)
            if not hit:
                continue
            score = hit / (len(st) ** 0.5)
            if score > best_score:
                best, best_score = s, score
        if not best:
            return False
        key = "ans:" + re.sub(r"[^a-z0-9]+", "_", query.lower())[:40]
        return self._add_fact(key, best[:300])

    def _harvest_qa_answers(self, name: str, args: dict, text: str) -> bool:
        gained = False
        blob = text or ""
        if name == "write_file":
            blob = str(args.get("content") or "") + "\n" + blob
        qid = ""
        qm = re.search(r"\bQUESTION_ID\s*[=:]\s*(Q\d+)\b", blob, re.I)
        if qm:
            qid = qm.group(1).upper()
        if not qid:
            path = str(args.get("path") or "").replace("\\", "/")
            pm = re.search(r"(?:^|/)[qce](\d{2})\.md$", path)
            if pm:
                qid = f"Q{int(pm.group(1))}"
        am = re.search(r"(?:^|\|)ANSWER=([^\n|]+)", blob, re.M)
        if qid and am:
            ans = am.group(1).strip().split(" notes")[0].strip()
            if ans and ans.lower() not in {"unknown", "todo", "xxxx"}:
                gained = self._add_fact(qid, ans, overwrite=True) or gained
        if name == "write_file":
            for m in re.finditer(r"\b(Q\d+)=([A-Za-z0-9 .'-]{1,40})\b", blob):
                key = m.group(1).upper()
                val = m.group(2).strip()
                if val and val.lower() not in {"unknown", "todo", "xxxx", "ok", "frankenstein", "guernica"}:
                    gained = self._add_fact(key, val) or gained
        return gained

    def _harvest_clue_pointers(self, name: str, args: dict, text: str) -> bool:
        """Copy CLUE_FOR + NEXT so bulky pointer dumps can be sketched."""
        blob = text or ""
        cm = re.search(r"CLUE_FOR\s*[=:]\s*(Q\d+)", blob, re.I)
        nm = re.search(r"\bNEXT\s*[=:]\s*(\S+)", blob)
        if not (cm and nm):
            return False
        qid = cm.group(1).upper()
        nxt = nm.group(1).strip().rstrip(".,;\"'")
        if not nxt or nxt.lower() in {"todo", "xxxx", "unknown"}:
            return False
        return self._add_fact(f"{qid}.next", nxt)

    def _harvest_next_packet(self, name: str, args: dict, text: str) -> bool:
        blob = text or ""
        path = str(args.get("path") or "")
        pm = PACKET_NAME_RE.search(path) or PACKET_NAME_RE.search(blob[:400])
        nm = re.search(r"\bnext_packet\s*[=:]\s*(p\d{2}\.md)", blob, re.I)
        if not (pm and nm):
            return False
        return self._add_fact(pm.group(1) + ".next", nm.group(1))

    def packet_concat(self) -> str:
        by: dict[str, str] = {}
        for fact in self.facts:
            if ":" not in fact:
                continue
            key, val = fact.split(":", 1)
            by[key] = val
        parts = [by[f"p{i:02d}.md"] for i in range(1, 49) if f"p{i:02d}.md" in by]
        return "".join(parts)

    def _note_visit(self, name: str, args: dict, exit_code: int) -> None:
        """Procedural memory: what has already been done.

        Protected slots carry declarative FACTS. They do not carry the agent's own
        progress, so with no raw recency window the agent re-reads what it already
        read (measured: 225 read_file calls for 8 questions, k_raw=0, T30 live,
        knob_sweep_20260831T090626Z.json). This is the cheap substitute for that
        window: a signature per completed observation, not its content.
        """
        if name in {"finish"}:
            return
        path = str(args.get("path") or args.get("pattern") or args.get("cmd") or "")
        path = path.replace("\\", "/").strip()
        if not path:
            return
        off = args.get("offset")
        sig = f"{name}:{path.split('/')[-1]}" + (f"@{off}" if off else "")
        if exit_code:
            sig += "!"
        if sig not in self.visited:
            self.visited.append(sig)
        self._pending_action = sig

    def render(self) -> str:
        crit = ", ".join(sorted(self.critical_ids)[:48])
        extra = ", ".join(sorted(self.paths_ids - self.critical_ids)[:8])
        seal_facts = [f for f in self.facts if re.match(r"p\d{2}\.md:[A-Z0-9]{4}$", f)]
        other = [f for f in self.facts if f not in seal_facts]
        # Render cap. [:24] produced the N=15 packet cliff (A5) and, on T22, dropped 8 of
        # 33 harvested constants so the finalizer wrote zeros at -83.5% peak. A held but
        # unrendered fact is a CHANNEL-bound failure; the cap is an implementation limit,
        # not a policy. 64 short facts is a few hundred tokens.
        facts = " | ".join(seal_facts + other[:64])
        progress = " | ".join(self.progress_events[-16:])
        done = ", ".join(self.visited[-64:])
        done_line = f"ALREADY_DONE (do not repeat): {done}\n" if done else ""
        act_line = f"LAST_ACTION: {self.last_action}\n" if self.last_action else ""
        concat = self.packet_concat()
        concat_line = f"FACTS_CONCAT ({len(concat)//4} seals): {concat}\n" if (concat and self.concat_render) else ""
        return (
            "PROTECTED_SLOTS (verbatim — do not ignore):\n"
            f"GOAL: {self.goal}\n"
            f"ACCEPTANCE: {self.acceptance}\n"
            f"RULES: {self.rules}\n"
            f"CRITICAL_IDS: {crit}\n"
            f"FACTS: {facts}\n"
            f"{concat_line}"
            f"PATHS: {extra}\n"
            f"LAST_ERROR: {self.last_error[-800:]}\n"
            f"PLAN_STATUS: {self.plan_status}\n"
            f"PROGRESS_LOG: {progress}\n"
            f"{done_line}"
            f"{act_line}"
        )

    def as_dict(self) -> dict:
        return {
            "goal": self.goal,
            "acceptance": self.acceptance,
            "rules": self.rules,
            "paths_ids": sorted(self.paths_ids),
            "critical_ids": sorted(self.critical_ids),
            "last_error": self.last_error,
            "plan_status": self.plan_status,
            "progress_events": list(self.progress_events),
            "facts": list(self.facts),
            "visited": list(self.visited),
        }
