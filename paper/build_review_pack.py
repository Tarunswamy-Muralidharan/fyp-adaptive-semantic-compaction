"""Export only the presentation, paper, review guide and public demonstration examples."""

import argparse
import json
import shutil
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
NAVY, BLUE, TEAL, TEXT = "#152842", "#1656C0", "#006957", "#344861"


def guide(path: Path):
    report = json.loads((ROOT / "analysis/website_matched_summary_20261219.json").read_text(encoding="utf-8"))
    lookup = report["runs"]["guards"]["lookups"]
    before = lookup["Website"]["tokens"]
    after = lookup["Website+Jev"]["tokens"]
    pct = round(100 * (1 - after / before))
    pdf = Canvas(str(path), pagesize=A4)
    width, height = A4
    pdf.setTitle("ASCC | Live review guide")

    def write(y, text, size=11, color=TEXT, bold=False, x=38):
        font = "Helvetica-Bold" if bold else "Helvetica"
        if stringWidth(text, font, size) > width - x - 34:
            raise ValueError(text)
        pdf.setFont(font, size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, height - y, text)

    def section(y, number, title):
        pdf.setStrokeColor(HexColor("#D2DFED"))
        pdf.line(38, height-y+23, width-38, height-y+23)
        write(y, number, 13, BLUE, True)
        write(y, title, 14, NAVY, True, 72)

    write(42, "TEAM 11    /    ADAPTIVE SEMANTIC CONTEXT COMPACTION", 10, TEAL, True)
    write(82, "Live review guide", 29, NAVY, True)
    write(111, "Open http://localhost:8800", 12, BLUE, True)
    pdf.linkURL("http://localhost:8800", (38, height-115, 197, height-96), relative=0)
    write(133, "If the site is offline, open the project folder in a terminal and run python demo/server.py.")
    write(150, "Choose a ZIP from the uploads folder. Keep the server open during the demonstration.")
    section(195, "01", "Ask about the review packet")
    write(217, "Upload review-documents.zip and check that seven files were read.")
    write(243, "Where is the Orchid workshop and how many seats are available?", 12, NAVY, True)
    write(261, "Expect Maple Hall and 48 seats. Expand Source evidence and show the PDF excerpt.")
    write(287, "What time should attendees show up for it?", 12, NAVY, True)
    write(305, "Expect 10:40 AM. The second question uses the earlier conversation.")
    write(331, "How many lanyards does Orbit Team have, and how many workshop seats?", 12, NAVY, True)
    write(349, "Expect 19 lanyards and 48 seats. Look for both a spreadsheet and a PDF citation.")
    section(395, "02", "Show the Jev shortcut")
    write(417, "Upload library-loans.zip and enable Jev for the first question.")
    write(443, "What is the maximum number of open loans specified in the rules module?", 12, NAVY, True)
    write(461, "Expect 3. Point out the source line and zero agent calls. Jev makes its own request.")
    write(483, f"Four direct lookups used {before:,} tokens in regular chat and {after:,} with Jev, a {pct}% reduction.",
          11, TEAL, True)
    write(501, "Across all nine questions, draft review increased total usage. Both modes passed eight.")
    section(547, "03", "Change one input and check the calculation")
    write(569, "Upload campus-cafe.zip with Jev unchecked. Ask the following two questions in order.")
    write(595, "What does python main.py --member charge for the default delivery order?", 12, NAVY, True)
    write(613, "Ask for the subtotal, discount, fee and total. Check 600 - 60 + 45 = 585.")
    write(639, "What changes if I pick up the same order?", 12, NAVY, True)
    write(657, "Expect 540. Pickup removes the delivery fee while the member discount stays the same.")
    section(703, "04", "Explain the limits")
    write(727, "The site reads files without running them. Small files may fit in a single prompt.")
    write(745, "For a compaction example, open the benchmark demo and identify the scripted run.")
    write(763, "If a fact is missing or a reply is withheld, show the message and check the relevant file.")
    write(801, "Use files you can share with the model providers. Check source lines before relying on an answer.",
          10, TEAL, True)
    pdf.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    out = parser.parse_args().destination
    out.mkdir(exist_ok=False)
    guide(out / "01 Live review guide.pdf")
    for source, dest in (
        ("paper/Review_Team11_ASCC_Updated.pptx", "02 Team 11 presentation.pptx"),
        ("paper/journal/main.pdf", "03 Journal paper.pdf"),
        ("paper/architecture/ASCC_Architecture.pdf", "04 Architecture.pdf"),
    ):
        shutil.copyfile(ROOT / source, out / dest)
    for directory, suffix in (("uploads", ".zip"), ("questions", ".md")):
        (out / directory).mkdir()
        for project in ("campus-cafe", "campus-shuttle", "library-loans", "review-documents"):
            relative = Path(directory) / (project + suffix)
            shutil.copyfile(ROOT / "examples" / relative, out / relative)
    shutil.copyfile(ROOT / "examples/questions/live-review.md", out / "questions/live-review.md")


if __name__ == "__main__":
    main()
