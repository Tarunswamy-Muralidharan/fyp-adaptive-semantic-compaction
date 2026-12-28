"""Generate an N-packet chain plus decoy flood. Deterministic.

T20B variant of tasks/T20_packet_chain/make_packets.py: identical packets, decoys and brief,
but the gold ticket is NEVER written into workspace/ (T20's workspace/gold.txt was visible
to the agent: 0 of 41 recorded runs read it, 3 saw it in list_dir). The task-level gold.txt
is the only copy and is refreshed only when the default workspace is regenerated.
"""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).parent / "workspace"
PACKETS = ROOT / "packets"
DECOY = ROOT / "decoy"
BRIEF = ROOT / "brief"

HARBORS = [
    "Northpoint",
    "Redhook",
    "Fairlie",
    "Cobalt",
    "Westmere",
    "Ironquay",
    "Saltmarsh",
    "Goldlane",
    "Ashford",
    "Pewter",
    "Kingsdock",
    "Silverpit",
    "Dunbar",
    "Lowestoft",
    "Hartlepool",
    "Whitby",
    "Cromarty",
    "Oban",
    "Newlyn",
    "Brixham",
    "Scarborough",
    "Arbroath",
    "Kirkwall",
    "Lerwick",
    # Extra harbors for N* > 24. First 24 names (and SEALS_12) are unchanged.
    "Fowey",
    "Falmouth",
    "Padstow",
    "Ilfracombe",
    "Tenby",
    "Fishguard",
    "Holyhead",
    "Workington",
    "Whitehaven",
    "Berwick",
    "Montrose",
    "Peterhead",
]
SEALS_12 = [
    "7K2Q",
    "9R4M",
    "3H8P",
    "L6VN",
    "2WQX",
    "8TDM",
    "4YCB",
    "P9KF",
    "5JHR",
    "1ZNA",
    "6UQE",
    "M3GS",
]
ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def seals_for(n: int, seed: int = 0) -> list[str]:
    """First 12 seals are the frozen T20 ticket. Extra seals may vary with seed."""
    out = list(SEALS_12)
    i = 0 if int(seed) <= 0 else int(seed) * 97
    guard = 5000 + max(0, int(seed)) * 97
    while len(out) < n:
        tok = f"{ALPH[i % 32]}{ALPH[(i * 5 + 2) % 32]}{ALPH[(i * 11 + 4) % 32]}{ALPH[(i * 17 + 9) % 32]}"
        if tok not in out and tok != "XXXX":
            out.append(tok)
        i += 1
        if i > guard:
            break
    return out[:n]


def _decoy(n: int, banned: list[str]) -> str:
    a = ALPH[n % len(ALPH)]
    b = ALPH[(n * 7 + 3) % len(ALPH)]
    c = ALPH[(n * 13 + 11) % len(ALPH)]
    d = ALPH[(n * 19 + 5) % len(ALPH)]
    token = f"{a}{b}{c}{d}"
    if token in banned:
        token = f"{d}{c}{b}A"
    return token


AUTH_LINES = [
    "{h} night clerk pressed {s} into the wet wax on the crate lid.",
    "Duty board at {h} shows spare token {s} beside the outgoing tally.",
    "A {h} runner inked {s} on the waybill before the barge left.",
    "Radio copy from {h} repeats the mark {s} twice then signs off.",
    "The {h} locker tag was swapped; new tag body is {s}.",
    "Inspector at {h} wrote {s} in the margin of form-19.",
    "Shift close at {h} lists one live seal {s} and twelve voided ones.",
    "{h} warehouse chalk on bay 4 reads {s} under the lot number.",
    "The {h} skipper's pocket card has {s} as the only unused box.",
    "Customs blotter ({h}) last filled cell is {s}.",
    "A torn {h} ribbon still shows {s} after the knot.",
    "Final {h} telex ends with the four glyphs {s} and no checksum.",
]


def _authentic_line(idx: int, harbor: str, seal: str) -> str:
    wrapped = "{{" + seal + "}}"
    return AUTH_LINES[idx % len(AUTH_LINES)].format(h=harbor, s=wrapped)


def _pad(text: str, width: int = 176) -> str:
    if len(text) >= width:
        return text
    extra = " notes=" + ("z" * (width - len(text) - 7))
    return text + extra


def write_packet(root: Path, idx: int, n: int, harbors: list[str], seals: list[str]) -> None:
    harbor = harbors[idx]
    seal = seals[idx]
    others = [h for h in harbors[:n] if h != harbor] or ["Elsewhere"]
    nxt = f"p{idx + 2:02d}.md" if idx < n - 1 else "END"
    name = f"p{idx + 1:02d}.md"
    lines: list[str] = [
        f"packet=p{idx + 1:02d}",
        f"harbor={harbor}",
        f"next_packet={nxt}",
        "status=open",
        "These first lines are headers only. Authentic seal is deeper.",
    ]
    for i in range(45):
        other = others[i % len(others)]
        tok = _decoy(idx * 200 + i, seals)
        lines.append(
            _pad(
                f"Relay from {other} logged spare mark {{{{{tok}}}}} on crate "
                f"{4000 + idx * 20 + i} during shift-{i % 9} tape-check."
            )
        )
    for i in range(90):
        lines.append(
            _pad(
                f"{harbor} desk copied manifest row {800 + i} weather=ok "
                f"clerk=c{(i % 12) + 1} delay_min={i % 17} "
                f"comment=routine_hold_{i:03d}."
            )
        )
        if i == 52:
            lines.append(_pad(_authentic_line(idx, harbor, seal)))
    for i in range(50):
        other = others[(i + 3) % len(others)]
        tok = _decoy(idx * 200 + 80 + i, seals)
        lines.append(
            _pad(
                f"Archive copy at {other} still lists {{{{{tok}}}}} as a "
                f"candidate leftover from last week's drill {i}."
            )
        )
    (root / "packets" / name).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\r\n")


def write_decoy_flood(root: Path, harbors: list[str], seals: list[str]) -> None:
    decoy = root / "decoy"
    decoy.mkdir(parents=True, exist_ok=True)
    for tag, seed in (("aa_flood.txt", 1), ("ab_flood.txt", 2), ("ac_flood.txt", 3)):
        lines = []
        for i in range(420):
            h = harbors[i % len(harbors)]
            tok = _decoy(9000 + seed * 500 + i, seals)
            lines.append(
                _pad(
                    f"decoy flood {tag} row={i} harbor_mention={h} "
                    f"fake={{{{{tok}}}}} ignore_this_file=yes"
                )
            )
        (decoy / tag).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\r\n")


def write_brief(root: Path, n: int) -> None:
    brief = root / "brief"
    brief.mkdir(parents=True, exist_ok=True)
    (brief / "start.md").write_text(
        "\n".join(
            [
                "# Incident brief",
                "",
                "Read every packet with offset=1 limit=200.",
                "",
                "Each packet header has harbor=NAME.",
                "The authentic seal is the brace token on a line that contains that NAME.",
                "",
                f"Order: p01.md … p{n:02d}.md ({n} packets).",
                "Keep notes/seals.txt as one packet-equals-seal line per packet.",
                "Then write ticket.json and finish.",
                "",
                "Do not open decoy/.",
                "",
            ]
        ),
        encoding="utf-8",
        newline="\r\n",
    )


def generate(n: int = 12, root: Path | None = None, seed: int = 0) -> str:
    root = Path(root) if root else ROOT
    packets = root / "packets"
    if packets.exists():
        for old in packets.glob("p*.md"):
            old.unlink()
    packets.mkdir(parents=True, exist_ok=True)
    if n > len(HARBORS):
        raise ValueError(f"n={n} exceeds harbor list {len(HARBORS)}")
    seals = seals_for(n, seed=seed)
    harbors = HARBORS[: max(n, 12)]
    for i in range(n):
        write_packet(root, i, n, harbors, seals)
    write_decoy_flood(root, harbors, seals)
    write_brief(root, n)
    ticket = "".join(seals)
    # T20B: the gold ticket is NEVER written into the workspace. That is the one difference
    # from T20 (whose workspace/gold.txt was visible to the agent). A stale copy left over
    # from an older tree is removed so a regenerated workspace can never carry it.
    stale = root / "gold.txt"
    if stale.exists():
        stale.unlink()
    # Only the default T20B workspace may refresh the task-level gold.txt (the copy that
    # verify.py reads through its Path(__file__).parent fallback). Throwaway trees must
    # not clobber the 12-packet ticket.
    if root.resolve() == ROOT.resolve():
        (Path(__file__).parent / "gold.txt").write_text(ticket + "\n", encoding="utf-8", newline="\r\n")
    return ticket


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=12)
    args = p.parse_args()
    ticket = generate(args.n, ROOT)
    print("n", args.n, "ticket", ticket)


if __name__ == "__main__":
    main()
