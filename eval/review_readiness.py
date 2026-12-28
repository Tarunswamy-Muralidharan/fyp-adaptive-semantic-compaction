"""Exercise the live upload page's API with synthetic files and predeclared checks."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import time
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    import httpx
except ModuleNotFoundError:  # optional: only needed for live HTTP probes
    httpx = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Probe:
    name: str
    upload: str
    question: str
    anchors: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    use_jev: bool = False


PROBES = (
    Probe("pdf", "packet", "Where is the Orchid workshop and how many seats are available?",
          (r"\bMaple Hall\b", r"\b48\b"), ("agenda.pdf",)),
    Probe("follow_up", "packet", "What time should attendees show up for it?",
          (r"\b10:40\b",), ("agenda.pdf",)),
    Probe("docx", "packet", "What asset tag was assigned to the loaner projector?",
          (r"\bPROJ-672\b",), ("equipment.docx",)),
    Probe("pptx", "packet", "Which room is the Evening Showcase in?",
          (r"\bStudio Cedar\b",), ("showcase.pptx",)),
    Probe("xlsx", "packet", "How many lanyards were assigned to the Orbit Team?",
          (r"\b19\b",), ("supplies.xlsx",)),
    Probe("csv", "packet", "Which phone extension reaches the AV desk?",
          (r"\b4816\b",), ("contacts.csv",)),
    Probe("png", "packet", "What is the pickup reference printed in the cabinet photo?",
          (r"\bNOVA-385\b",), ("cabinet.png",)),
    Probe("scanned_pdf", "packet", "What badge number is on the scanned volunteer slip?",
          (r"\bBADGE-742\b",), ("volunteer-scan.pdf",)),
    Probe("cross_file", "packet", "Give the Orchid workshop seat count and the Orbit Team lanyard count. Cite the two files separately.",
          (r"\b48\b", r"\b19\b"), ("agenda.pdf", "supplies.xlsx")),
    Probe("no_evidence", "packet", "What is the finance director's bank account number?"),
    Probe("long_pdf", "long", "What is the wind tunnel's calibration code?",
          (r"\bVANE-3942\b", r"\bpage 44\b"), ("long-reference.pdf",)),
    Probe("code_reasoning", "cafe", "What does python main.py --member charge for the default delivery order? List the subtotal, discount, delivery fee and total.",
          (r"\b600\b", r"\b60\b", r"\b45\b", r"\btotal\b[^\n]{0,64}\b585\b"),
          ("campus-cafe/main.py", "campus-cafe/pricing.py", "campus-cafe/rules.py", "campus-cafe/menu.json")),
    Probe("code_follow_up", "cafe", "What changes if I pick up the same order?",
          (r"\btotal\b[^\n]{0,64}\b540\b", r"\b(?:0|no|zero|removed|waived|eliminated)\b"),
          ("campus-cafe/pricing.py",)),
    Probe("jev", "library", "What is the maximum number of open loans specified in the rules module?",
          (r"\b3\b",), ("library-loans/rules.mjs",), use_jev=True),
)


def make_fixtures(folder: Path) -> dict[str, Path]:
    from docx import Document
    from openpyxl import Workbook
    from PIL import Image, ImageDraw, ImageFont
    from pptx import Presentation
    import pymupdf

    def make_pdf(name: str, pages: list[str]) -> Path:
        path = folder / name
        with pymupdf.open() as doc:
            for content in pages:
                page = doc.new_page()
                page.insert_text((48, 60), content, fontsize=12)
            doc.save(path)
        return path

    def make_sign(label: str, code: str) -> bytes:
        image = Image.new("RGB", (960, 260), "white")
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype("arial.ttf", 48)
        except OSError:
            font = ImageFont.load_default(size=48)
        draw.text((40, 40), label, fill="black", font=font)
        draw.text((40, 130), code, fill="black", font=font)
        payload = io.BytesIO()
        image.save(payload, format="PNG")
        return payload.getvalue()

    pdf = make_pdf("agenda.pdf", ["Review Day agenda\nOrchid workshop: Maple Hall\nCapacity: 48 seats\nAttendee check-in: 10:40 AM"])
    docx = folder / "equipment.docx"
    doc = Document()
    doc.add_heading("Equipment assignment", 1)
    table = doc.add_table(rows=2, cols=2)
    for row, values in zip(table.rows, (("Equipment", "Asset tag"), ("Loaner projector", "PROJ-672"))):
        for cell, value in zip(row.cells, values):
            cell.text = value
    doc.save(docx)
    pptx = folder / "showcase.pptx"
    slides = Presentation()
    slide = slides.slides.add_slide(slides.slide_layouts[1])
    slide.shapes.title.text = "Evening Showcase"
    slide.placeholders[1].text = "Venue: Studio Cedar\nDoors open at 17:00"
    slides.save(pptx)
    xlsx = folder / "supplies.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Allocation"
    for row in (("Team", "Lanyards"), ("Orbit Team", 19), ("Comet Team", 11)):
        sheet.append(row)
    book.save(xlsx)
    csv = folder / "contacts.csv"
    csv.write_text("desk,extension\nAV desk,4816\nRegistration,7952\n", encoding="utf-8")
    png = folder / "cabinet.png"
    png.write_bytes(make_sign("Cabinet pickup reference", "NOVA-385"))
    scan = folder / "volunteer-scan.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page(width=720, height=195)
        page.insert_image(page.rect, stream=make_sign("Volunteer badge number", "BADGE-742"))
        doc.save(scan)
    packet = folder / "review-documents.zip"
    with zipfile.ZipFile(packet, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in (pdf, docx, pptx, xlsx, csv, png, scan):
            archive.write(path, path.name)
    filler = "\n".join(
        f"Routine operations note {i}: clear the staging area and record storage inspection."
        for i in range(1, 23)
    )
    pages = [f"Facilities notes, page {n}\n{filler}" for n in range(1, 45)]
    pages[-1] += "\nThe wind tunnel calibration code is VANE-3942."
    return {
        "packet": packet, "long": make_pdf("long-reference.pdf", pages),
        "cafe": ROOT / "examples/uploads/campus-cafe.zip",
        "library": ROOT / "examples/uploads/library-loans.zip",
    }


def upload(client: httpx.Client, path: Path) -> tuple[dict, float]:
    start = time.monotonic()
    response = client.post("/api/codebase", files=[("files", (path.name, path.read_bytes()))])
    response.raise_for_status()
    return response.json(), round(time.monotonic() - start, 3)


def run(client: httpx.Client, fixtures: dict[str, Path], output: Path) -> int:
    passed = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        def save(row: dict) -> None:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            print(row["case"], "PASS" if row["pass"] else "FAIL", row["seconds"],
                  row.get("checks", {}), flush=True)

        active = None
        endpoint = ""
        try:
            for probe in PROBES:
                if probe.upload != active:
                    if endpoint:
                        client.delete(endpoint).raise_for_status()
                    path = fixtures[probe.upload]
                    receipt, upload_seconds = upload(client, path)
                    endpoint = "/api/codebase/" + receipt["id"]
                    active = probe.upload
                    receipt = {key: val for key, val in receipt.items() if key != "id"}
                start = time.monotonic()
                client.post(endpoint + "/ask", json={"question": probe.question, "use_jev": probe.use_jev}).raise_for_status()
                while True:
                    state_response = client.get(endpoint)
                    state_response.raise_for_status()
                    state = state_response.json()
                    if state["status"] != "running" or time.monotonic() - start >= 150:
                        break
                    time.sleep(0.3)
                answer = state.get("answer", "")
                sources = {source["path"] for source in state.get("sources", [])}
                checks = {
                    "completed": state["status"] == "done",
                    "answer_matches": all(re.search(anchor, answer, re.I) for anchor in probe.anchors),
                    "citations_match": set(probe.sources) <= sources,
                }
                if probe.upload in {"packet", "long"} and probe.anchors:
                    excerpts = "\n".join(source["excerpt"] for source in state.get("sources", [])
                                         if source["path"] in probe.sources)
                    checks["cited_excerpt_contains_value"] = all(
                        re.search(anchor, excerpts, re.I) for anchor in probe.anchors
                    )
                if probe.name == "no_evidence":
                    checks["acknowledged_gap"] = state.get("answer_status") == "insufficient_evidence" and not sources
                if probe.upload == "cafe" and "campus-cafe/menu.json" in sources and "180" in answer and "240" in answer:
                    menu = "\n".join(source["excerpt"] for source in state["sources"]
                                     if source["path"] == "campus-cafe/menu.json")
                    checks["cited_menu_prices"] = "180" in menu and "240" in menu
                if probe.use_jev:
                    checks["used_shortcut"] = state.get("lookup_status") == "answered" and state.get("model_calls") == 0
                ok = all(checks.values())
                save({
                    "case": probe.name, "question": probe.question, "checks": checks, "pass": ok,
                    "seconds": round(time.monotonic() - start, 3), "upload_seconds": upload_seconds,
                    "utc": datetime.now(timezone.utc).isoformat(), "fixture_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "receipt": receipt, "expected_patterns": probe.anchors, "expected_sources": probe.sources, "result": state,
                })
                passed += ok
            start = time.monotonic()
            invalid = client.post("/api/codebase", files=[("files", ("bad.pdf", b"corrupt PDF test data"))])
            checks = {"http_400": invalid.status_code == 400, "helpful_error": "readable files" in invalid.json().get("error", "")}
            ok = all(checks.values())
            save({"case": "corrupt_pdf", "seconds": round(time.monotonic() - start, 3), "checks": checks,
                  "pass": ok, "result": invalid.json()})
            passed += ok
        finally:
            if endpoint:
                client.delete(endpoint)
    print(f"{passed}/{len(PROBES) + 1} passed")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8800")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--write-upload", type=Path)
    opts = parser.parse_args()
    if opts.out is None and opts.write_upload is None:
        parser.error("Select --out or --write-upload.")
    with TemporaryDirectory(prefix="ascc-review-") as temp:
        fixtures = make_fixtures(Path(temp))
        if opts.write_upload:
            opts.write_upload.write_bytes(fixtures["packet"].read_bytes())
        if opts.out:
            with httpx.Client(base_url=opts.base_url, timeout=120) as client:
                return int(run(client, fixtures, opts.out) != len(PROBES) + 1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
