from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from compactor.policies import make_policy
from harness.env import load_config
from harness.slots import SlotStore
from harness.tokens import estimate_messages


def _cfg():
    return load_config()


def test_c1_drops_old_steps():
    p = make_policy("C1", _cfg(), None)
    slots = SlotStore()
    slots.seed("g", "a", "r")
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    for i in range(12):
        st.steps.append(
            Step("think", "read_file", {"path": f"f{i}"}, f"OUT{i} req-aaaaaaa{i:02d}", 0, f"c{i}")
        )
    msgs = p.build_messages(st)
    blob = "\n".join(str(m.get("content")) for m in msgs)
    assert "req-aaaaaaa00" not in blob
    assert "req-aaaaaaa11" in blob


def test_c4_keeps_slot_ids():
    p = make_policy("C4", _cfg(), None)
    slots = SlotStore()
    slots.seed("find error", "report.json", "keep ids")
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    gold = "2026-08-14 ERROR request_id=req-7f3a91c2e18b endpoint=/api/v2/checkout status=500"
    st.steps.append(Step("x", "grep", {"pattern": "ERROR"}, gold, 0, "c0"))
    slots.update_from_tool("grep", {"pattern": "ERROR"}, gold, 0)
    for i in range(10):
        st.steps.append(Step("x", "read_file", {"path": f"n{i}"}, "pad " * 200, 0, f"c{i+1}"))
        p.after_step(st, False)
    msgs = p.build_messages(st)
    blob = "\n".join(str(m.get("content")) for m in msgs)
    assert "req-7f3a91c2e18b" in blob
    assert estimate_messages(msgs) < 20000


def test_c4_keeps_packet_seals():
    p = make_policy("C4", _cfg(), None)
    slots = SlotStore()
    slots.seed("follow packets", "ticket.json", "keep seals")
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    dump = (
        "packets/p01.md lines 1-200 of 220\n"
        "2|harbor=Northpoint\n"
        "3|next_packet=p02.md\n"
        + ("pad " * 80 + "\n")
        + "140|The Northpoint clerk applied {{7K2Q}} to the crate\n"
    )
    st.steps.append(Step("x", "read_file", {"path": "packets/p01.md"}, dump, 0, "c0"))
    slots.update_from_tool("read_file", {"path": "packets/p01.md"}, dump, 0)
    assert "7K2Q" in slots.critical_ids
    for i in range(12):
        fat = ("NOISE " * 400) + f" decoy={{{{{i:04d}}}}}"
        st.steps.append(Step("x", "read_file", {"path": f"n{i}"}, fat, 0, f"c{i+1}"))
        p.after_step(st, False)
    msgs = p.build_messages(st)
    blob = "\n".join(str(m.get("content")) for m in msgs)
    assert "7K2Q" in blob
    assert "p01.md:7K2Q" in blob
    assert estimate_messages(msgs) < 8000


def test_sketch_invertibility():
    from compactor.extractive import invertibility_ok, sketch

    s = sketch("packets/p01.md", 0, 9000, ["p01.md:7K2Q"])
    assert "7K2Q" in s
    assert invertibility_ok(s + "\nPROTECTED 7K2Q", ["p01.md:7K2Q"])


def test_extractive_keep_preserves_seal():
    from compactor.extractive import extractive_keep

    fat = "harbor=Northpoint\n" + ("zzzz filler\n" * 80) + "The Northpoint clerk pressed {{7K2Q}} into wax\n"
    kept = extractive_keep(fat, 0, 1600)
    assert "7K2Q" in kept
    assert "harbor=Northpoint" in kept
    assert len(kept) < len(fat)


def test_slots_harvest_notes_file():
    slots = SlotStore()
    slots.update_from_tool(
        "write_file",
        {"path": "notes/seals.txt", "content": "p01=7K2Q\np02=9R4M\n"},
        "wrote notes/seals.txt (20 chars)",
        0,
    )
    assert slots.facts == ["p01.md:7K2Q", "p02.md:9R4M"]


def test_slots_ignore_placeholder_xxxx():
    slots = SlotStore()
    slots.update_from_tool(
        "read_file",
        {"path": "brief/start.md"},
        "Keep notes as p01=XXXX lines.\n",
        0,
    )
    assert slots.facts == []


def test_unique_cover_indices():
    from compactor.extractive import unique_cover_indices

    assert unique_cover_indices([{"p01.md:7K2Q"}, {"p01.md:7K2Q"}]) == [1]
    assert unique_cover_indices([{"a:1"}, {"a:1", "b:2"}]) == [1]
    assert set(unique_cover_indices([{"a:1"}, {"b:2"}])) == {0, 1}


def test_dump_supports_fact_ignores_rumour():
    from compactor.extractive import dump_supports_fact

    rumour = (
        "QUESTION_ID=Q1\n"
        "Other-question rumour Q2=1969 is not valid here.\n"
        "ANSWER=Mary Shelley\n"
    )
    assert dump_supports_fact(rumour, "Q1:Mary Shelley", "evidence/e01.md")
    assert not dump_supports_fact(rumour, "Q2:1969", "evidence/e01.md")


def test_dump_supports_fact_wiki_after_notes():
    from compactor.extractive import dump_supports_fact

    wiki = "QUESTION_ID=Q1\nquery=when did skiing halfpipe\nThe event debuted in 1998.\n"
    assert dump_supports_fact(wiki, "Q1:1998", "corpus/q01.md")
    assert not dump_supports_fact(wiki, "Q2:1998", "corpus/q01.md")


def test_slots_harvest_next_packet():
    slots = SlotStore()
    slots.update_from_tool(
        "read_file",
        {"path": "packets/p01.md"},
        "harbor=Northpoint\nnext_packet=p02.md\nThe Northpoint clerk applied {{7K2Q}}\n",
        0,
    )
    assert "p01.md.next:p02.md" in slots.facts
    assert "p01.md:7K2Q" in slots.facts


def test_slots_harvest_answer_from_path():
    slots = SlotStore()
    slots.update_from_tool(
        "grep",
        {"path": "evidence/e04.md", "pattern": "ANSWER="},
        "100|ANSWER=Alexander Fleming\n",
        0,
    )
    assert slots.facts == ["Q4:Alexander Fleming"]


def test_slots_harvest_clue_pointer():
    slots = SlotStore()
    slots.update_from_tool(
        "read_file",
        {"path": "clues/c01.md"},
        "CLUE_FOR=Q1\nNEXT=evidence/e01.md\n" + ("pad " * 40),
        0,
    )
    assert "Q1.next:evidence/e01.md" in slots.facts


def test_c4_retroactive_cover_wiki_not_rumour():
    p = make_policy("C4", _cfg(), None)
    slots = SlotStore()
    slots.seed("qa", "answers.json", "keep answers")
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    wiki = (
        "QUESTION_ID=Q1\nquery=when\n"
        + ("context_pad " * 400)
        + "\nThe first Olympic halfpipe skiing was in 1998.\n"
    )
    rumour = (
        "QUESTION_ID=Q1\n"
        + ("notes " * 400)
        + "\nOther-question rumour Q2=1969 is not valid here.\nANSWER=Mary Shelley\n"
    )
    a = Step("x", "read_file", {"path": "corpus/q01.md"}, wiki, 0, "c0")
    b = Step("x", "read_file", {"path": "evidence/e01.md"}, rumour, 0, "c1")
    st.steps.extend([a, b])
    # harvest Q1 from notes (as a live agent would), not from ANSWER= in e01
    slots.update_from_tool(
        "write_file",
        {"path": "notes/answers.txt", "content": "Q1=1998\n"},
        "wrote notes/answers.txt",
        0,
    )
    note = Step("x", "write_file", {"path": "notes/answers.txt"}, "wrote", 0, "c2")
    note.covered = True
    note.fact_keys = list(slots.just_added)
    st.steps.append(note)
    for i in range(4):
        st.steps.append(Step("x", "read_file", {"path": f"n{i}"}, "NOISE " * 300, 0, f"c{i+3}"))
        p.after_step(st, True)

    assert a.covered
    assert "Q1:1998" in a.fact_keys
    assert "<sketch" in (a.tool_output or "") or "<redundant cover of" in (a.tool_output or "")
    # e01 supports Q1:Mary Shelley, not the notes harvest Q1:1998
    assert "Q2:1969" not in b.fact_keys
    assert "Q1:1998" not in b.fact_keys


def test_is_accept_write():
    from harness.agent import is_accept_write

    assert is_accept_write("write_file", {"path": "ticket.json"})
    assert is_accept_write("write_file", {"path": "answers.json"})
    assert is_accept_write("write_file", {"path": "notes/../answers.json"})
    assert not is_accept_write("write_file", {"path": "notes/answers.txt"})
    assert not is_accept_write("read_file", {"path": "ticket.json"})


def test_c4_redundant_cover_hitting_set():
    p = make_policy("C4", _cfg(), None)
    slots = SlotStore()
    slots.seed("follow packets", "ticket.json", "keep seals")
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    fat = "harbor=Northpoint\n" + ("pad " * 200) + "\nThe clerk applied {{7K2Q}}\n"
    a = Step("x", "read_file", {"path": "packets/p01.md"}, fat, 0, "c0")
    a.covered = True
    a.fact_keys = ["p01.md:7K2Q"]
    b = Step("x", "read_file", {"path": "notes/seals.txt"}, fat + " copy", 0, "c1")
    b.covered = True
    b.fact_keys = ["p01.md:7K2Q"]
    uncovered = Step("x", "read_file", {"path": "decoy/flood.txt"}, ("NOISE " * 400), 0, "c2")
    uncovered.covered = False
    st.steps.extend([a, b, uncovered])
    for i in range(4):
        st.steps.append(Step("x", "read_file", {"path": f"n{i}"}, "NOISE " * 300, 0, f"c{i+3}"))
        p.after_step(st, False)

    sketches = [s for s in (a, b) if "<sketch" in (s.tool_output or "")]
    stubs = [s for s in (a, b) if "<redundant cover of" in (s.tool_output or "")]
    assert len(sketches) == 1
    assert len(stubs) == 1
    assert "7K2Q" in sketches[0].tool_output
    assert "7K2Q" in stubs[0].tool_output
    assert "<sketch" not in (uncovered.tool_output or "")
    assert "<redundant cover of" not in (uncovered.tool_output or "")


def test_slots_render_keeps_all_packet_seals():
    slots = SlotStore()
    for i in range(1, 16):
        slots._add_fact(f"p{i:02d}.md", f"{i:04d}")
        slots._add_fact(f"p{i:02d}.md.next", f"p{i+1:02d}.md")
    blob = slots.render()
    assert "p01.md:0001" in blob
    assert "p15.md:0015" in blob
    assert "FACTS_CONCAT (15 seals):" in blob


def test_planted_markers_off_skips_answer_regex():
    slots = SlotStore()
    slots.update_from_tool(
        "read_file",
        {"path": "corpus/q01.md"},
        "QUESTION_ID=Q1\nANSWER=Mary Shelley\n",
        0,
        planted_markers=False,
    )
    assert slots.facts == []


def test_parse_facts_json_and_c4n_mock():
    from compactor.harvest import parse_facts_json
    from compactor.policies import Step

    assert parse_facts_json('{"facts":[{"key":"p01.md","value":"7K2Q"}]}') == [("p01.md", "7K2Q")]
    assert parse_facts_json("not json") == []

    class _Fake:
        def extract(self, name, path, blob):
            return ([("p01.md", "7K2Q")] if "7K2Q" in blob else []), 11, 3

    p = make_policy("C4N", _cfg(), None, harvester=_Fake())
    assert p.harvest_mode == "neural"
    slots = SlotStore()
    slots.seed("t", "ticket.json", "r")
    st = p.init_state("sys", "task", slots)
    dump = "harbor=Northpoint\n" + ("pad " * 80) + "\nclerk {{7K2Q}}\n"
    st.steps.append(Step("x", "read_file", {"path": "packets/p01.md"}, dump, 0, "c0"))
    slots.update_from_tool("read_file", {"path": "packets/p01.md"}, dump, 0, planted_markers=False)
    p.after_step(st, False)
    assert "p01.md:7K2Q" in slots.facts
    assert st.compressor_prompt_tokens == 11


def test_c6_drops_early_dump_bodies_mentions_disk():
    p = make_policy("C6", _cfg(), None)
    slots = SlotStore()
    slots.seed("g", "a", "r")
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    early = "EARLY_DUMP_BODY_NEEDLE_UNIQUE_7K2Q " + ("PAD " * 400)
    st.steps.append(Step("x", "read_file", {"path": "packets/p01.md"}, early, 0, "c0"))
    p.after_step(st, False)
    for i in range(12):
        fat = f"LATE_DUMP_{i:02d} " + ("NOISE " * 400)
        st.steps.append(Step("x", "read_file", {"path": f"n{i}.txt"}, fat, 0, f"c{i+1}"))
        p.after_step(st, False)
    msgs = p.build_messages(st)
    blob = "\n".join(str(m.get("content")) for m in msgs)
    assert "EARLY_DUMP_BODY_NEEDLE_UNIQUE_7K2Q" not in blob
    low = blob.lower()
    assert "disk" in low
    assert "re-read" in low or "reread" in low
    assert "read_file" in blob or "grep" in low
    assert st.steps[0].compacted
    assert "packets/p01.md" in st.steps[0].tool_output
    assert "disk" in st.steps[0].tool_output.lower()
    assert "EARLY_DUMP_BODY_NEEDLE_UNIQUE_7K2Q" not in st.steps[0].tool_output


def test_c4_does_not_sketch_edit_targets_but_can_sketch_regions():
    """Fat pipeline/config.py stays raw; covered pipeline/regions/north.py may sketch."""
    p = make_policy("C4", _cfg(), None)
    slots = SlotStore()
    slots.seed(
        "Fix four bugs in the warehouse pipeline so pytest is green and summary.json is written.",
        "python -m pytest -q exits 0; emit path summary.json",
        "do not hide edit targets",
    )
    st = p.init_state("sys", "task", slots)
    from compactor.policies import Step

    fat_cfg = "EDIT_TARGET_KEEP_RAW\n" + ("PAD " * 400) + "\nLIMIT_LINE_NOT_A_FACT\n"
    fat_north = "REGION_TABLE_NOISE\n" + ("CELL " * 400) + "\n"
    cfg = Step("x", "read_file", {"path": "pipeline/config.py"}, fat_cfg, 0, "c0")
    cfg.covered = True
    north = Step("x", "read_file", {"path": "pipeline/regions/north.py"}, fat_north, 0, "c1")
    north.covered = True
    st.steps.extend([cfg, north])
    for i in range(6):
        st.steps.append(Step("x", "read_file", {"path": f"n{i}"}, "NOISE " * 300, 0, f"c{i+2}"))
        p.after_step(st, False)

    assert "<sketch" not in (cfg.tool_output or "")
    assert "<redundant cover of" not in (cfg.tool_output or "")
    assert "EDIT_TARGET_KEEP_RAW" in (cfg.tool_output or "")
    assert "<sketch" in (north.tool_output or "")
    assert "REGION_TABLE_NOISE" not in (north.tool_output or "")
