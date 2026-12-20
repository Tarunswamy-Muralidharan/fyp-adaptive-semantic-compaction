"""Refresh the Team 11 review deck and export its architecture diagrams to PDF."""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

WIDTH, HEIGHT = 960, 540
ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, PAPER, WHITE = "132542", "425773", "F4F7FC", "FFFFFF"
LINE, BLUE, GREEN, AMBER = "D8E2EF", "245CCA", "08786F", "A75716"
TINT = {BLUE: "E9F0FD", GREEN: "E6F4F0", AMBER: "FFF1E4", INK: "EAF0F8"}


class Diagram:
    def __init__(self, slide, pdf):
        self.slide, self.pdf = slide, pdf
        self.sx = slide.part.package.presentation_part.presentation.slide_width.pt / WIDTH
        self.sy = slide.part.package.presentation_part.presentation.slide_height.pt / HEIGHT
        slide._element.set("showMasterSp", "0")
        for shape in list(slide.shapes):
            shape._element.getparent().remove(shape._element)
        self.box(0, 0, WIDTH, HEIGHT, PAPER)

    @staticmethod
    def color(value):
        return RGBColor.from_string(value)

    def box(self, x, y, w, h, color, border=None):
        item = self.slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Pt(x * self.sx), Pt(y * self.sy), Pt(w * self.sx), Pt(h * self.sy))
        for effect in item._element.xpath("./p:style/a:effectRef"):
            effect.set("idx", "0")
        item.fill.solid()
        item.fill.fore_color.rgb = self.color(color)
        if border:
            item.line.color.rgb = self.color(border)
            item.line.width = Pt(.7)
        else:
            item.line.fill.background()
        self.pdf.setFillColor(HexColor("#" + color))
        self.pdf.setStrokeColor(HexColor("#" + (border or color)))
        self.pdf.setLineWidth(.7)
        self.pdf.rect(x, HEIGHT - y - h, w, h, fill=1, stroke=bool(border))

    def text(self, x, y, w, h, text, size, color=INK, bold=False):
        item = self.slide.shapes.add_textbox(
            Pt(x * self.sx), Pt(y * self.sy), Pt(w * self.sx), Pt(h * self.sy))
        frame = item.text_frame
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.TOP
        frame.word_wrap = False
        font = "Helvetica-Bold" if bold else "Helvetica"
        lines = text.split("\n")
        if max(stringWidth(line, font, size) for line in lines) > w:
            raise ValueError(f"Text exceeds its diagram box width: {text}")
        if len(lines) * size * 1.2 > h + 2:
            raise ValueError(f"Text exceeds its diagram box height: {text}")
        for i, line in enumerate(lines):
            para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            para.text = line
            para.font.name = "Arial"
            para.font.size = Pt(size * self.sy)
            para.font.bold = bold
            para.font.color.rgb = self.color(color)
            para.line_spacing = Pt(size * 1.23 * self.sy)
            para.space_after = Pt(0)
            self.pdf.setFillColor(HexColor("#" + color))
            self.pdf.setFont(font, size)
            self.pdf.drawString(x, HEIGHT - y - size - i * size * 1.23, line)

    def arrow(self, points, color=BLUE, tip=True, dashed=False):
        self.pdf.setStrokeColor(HexColor("#" + color))
        self.pdf.setLineWidth(1.2)
        self.pdf.setDash(3, 2) if dashed else self.pdf.setDash()
        for i, ((x, y), (xx, yy)) in enumerate(zip(points, points[1:]), 1):
            connector = self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                Pt(x * self.sx), Pt(y * self.sy), Pt(xx * self.sx), Pt(yy * self.sy))
            connector.line.color.rgb = self.color(color)
            connector.line.width = Pt(1.15)
            line = connector._element.spPr.get_or_add_ln()
            if dashed:
                dash = OxmlElement("a:prstDash")
                dash.set("val", "dash")
                line.append(dash)
            self.pdf.line(x, HEIGHT - y, xx, HEIGHT - yy)
            if tip and i == len(points) - 1:
                head = OxmlElement("a:tailEnd")
                head.set("type", "triangle")
                line.append(head)
                dx, dy = xx - x, yy - y
                length = (dx * dx + dy * dy) ** .5
                ux, uy = dx / length, dy / length
                bx, by = xx - 6 * ux, yy - 6 * uy
                path = self.pdf.beginPath()
                path.moveTo(xx, HEIGHT - yy)
                path.lineTo(bx - 2.5 * uy, HEIGHT - (by + 2.5 * ux))
                path.lineTo(bx + 2.5 * uy, HEIGHT - (by - 2.5 * ux))
                path.close()
                self.pdf.setFillColor(HexColor("#" + color))
                self.pdf.drawPath(path, stroke=0, fill=1)
        self.pdf.setDash()

    def heading(self, title, subtitle):
        self.box(0, 0, WIDTH, 81, INK)
        self.text(24, 15, 910, 36, title, 26, WHITE, True)
        self.text(25, 53, 910, 19, subtitle, 12, "BECEE7")

    def card(self, x, y, w, h, title, detail, accent=BLUE):
        self.box(x, y, w, h, WHITE, LINE)
        self.box(x, y, w, 4, accent)
        self.text(x + 10, y + 12, w - 20, 19, title, 12, INK, True)
        self.text(x + 10, y + 33, w - 20, h - 35, detail, 10, MUTED)

    def note(self, x, y, w, h, line, color=BLUE):
        self.box(x, y, w, h, TINT[color])
        self.text(x + 10, y + 8, w - 20, h - 10, line, 10, color, True)


def figure_title(d, title, description):
    d.text(30, 18, 900, 44, title, 33, INK, True)
    d.text(31, 69, 899, 27, description, 18, MUTED)
    d.box(30, 107, 900, 1, LINE)


def component(d, x, y, w, h, label, detail, shade=WHITE):
    d.box(x, y, w, h, shade, LINE)
    d.text(x + 15, y + 12, w - 30, 27, label, 21, INK, True)
    d.text(x + 15, y + 43, w - 30, h - 49, detail, 17, MUTED)


def system(d):
    figure_title(d, "System overview", "Where files are read and where answers come from")
    d.box(30, 136, 602, 339, "F4F7FB", LINE)
    d.box(651, 136, 279, 339, "F7F8FA", LINE)
    d.text(51, 150, 550, 23, "REVIEW COMPUTER", 17, MUTED, True)
    d.text(669, 150, 247, 23, "EXTERNAL MODEL SERVICES", 16, MUTED, True)

    component(d, 52, 199, 196, 117, "Browser", "Upload files and ask\nquestions. Open the\nsource excerpts.")
    component(d, 367, 199, 227, 117, "ASCC application", "Reads the upload and\nchecks the answer\nagainst the source.", TINT[BLUE])
    component(d, 367, 364, 227, 88, "Session files", "Temporary source text\nand location labels.")
    component(d, 709, 199, 202, 88, "NVIDIA", "Drafts answers from\nsource excerpts.")
    component(d, 709, 348, 202, 88, "OpenRouter Jev", "Selects source lines\nor checks a draft.")

    d.arrow([(248, 240), (367, 240)], INK)
    d.arrow([(367, 283), (248, 283)], INK)
    d.text(255, 219, 109, 20, "Files and question", 12, MUTED)
    d.text(253, 292, 110, 20, "Answer and sources", 12, MUTED)
    d.arrow([(480, 316), (480, 364)], INK)
    d.text(491, 328, 124, 21, "Stores text", 14, MUTED)
    d.arrow([(594, 243), (709, 243)], INK)
    d.text(600, 220, 105, 21, "Draft request", 14, MUTED)
    d.arrow([(594, 292), (682, 292), (682, 390), (709, 390)], GREEN, dashed=True)
    d.text(604, 304, 75, 41, "Optional\nJev request", 13, GREEN)
    d.text(31, 493, 898, 27, "ASCC stands for Adaptive Semantic Context Compaction.", 17, MUTED)


def compaction(d):
    figure_title(d, "How ASCC keeps the prompt small", "The agent carries short source notes into its next step.")
    component(d, 30, 144, 261, 111, "Read a page", "A file tool returns a page\nof numbered source text.")
    component(d, 349, 144, 261, 111, "Copy exact facts", "Store recognised values\nand their source in notes.", TINT[BLUE])
    component(d, 668, 144, 261, 111, "Check the notes", "Are the copied facts\nstill in the notes?", TINT[BLUE])
    d.arrow([(291, 202), (349, 202)], INK)
    d.arrow([(610, 202), (668, 202)], INK)

    component(d, 349, 343, 261, 116, "Keep for now", "The normal history limit\nstill applies to this page.", TINT[AMBER])
    component(d, 668, 343, 261, 116, "Omit the full page", "Keep the copied facts\nin the next prompt.", TINT[GREEN])
    d.arrow([(798, 255), (798, 343)], GREEN)
    d.arrow([(798, 284), (480, 284), (480, 343)], AMBER)
    d.text(494, 301, 222, 22, "Other pages", 16, AMBER)
    d.text(810, 301, 113, 22, "Eligible", 16, GREEN)
    d.text(31, 358, 270, 67, "Example note\nMAX_OPEN_LOANS = 3", 18, INK, True)
    d.text(31, 483, 898, 33, "The notes stay visible to the model. The original file can be read again.", 17, MUTED)


def decisions(d):
    figure_title(d, "How the site chooses an answer", "Jev can answer a first question when the source states the requested value.")
    component(d, 30, 159, 231, 114, "Ask a question", "Use the regular chat or\nenable Jev for a first\nquestion.", WHITE)
    component(d, 366, 159, 232, 114, "Jev checks sources", "Select a source line for\neach requested value.", TINT[BLUE])
    component(d, 705, 159, 224, 114, "Quick answer", "Return the values with\nsource citations.", TINT[GREEN])
    component(d, 366, 364, 232, 119, "Read and draft", "Read the source and\nask NVIDIA to draft\nan answer.", WHITE)
    component(d, 705, 364, 224, 119, "Check the answer", "Check citations and\ncalculations. Jev review\nis optional.", WHITE)

    d.arrow([(261, 214), (366, 214)], BLUE)
    d.text(267, 190, 95, 22, "Jev enabled", 14, BLUE)
    d.arrow([(598, 214), (705, 214)], GREEN)
    d.text(604, 176, 100, 38, "All values\nsupported", 14, GREEN)
    d.arrow([(482, 273), (482, 364)], INK)
    d.text(493, 300, 198, 44, "More evidence needed", 15, MUTED)
    d.arrow([(145, 273), (145, 425), (366, 425)], INK)
    d.text(177, 397, 173, 23, "Regular chat", 15, MUTED)
    d.arrow([(598, 425), (705, 425)], INK)
    d.text(617, 399, 82, 22, "Draft", 15, MUTED)


def update_review_slides(presentation):
    title = presentation.slides[0].shapes.title.text_frame.paragraphs[0]
    title.runs[0].text = "Final Year Project Review"
    for run in title.runs[1:]:
        run.text = ""
    for slide in presentation.slides:
        for shape in list(slide.shapes):
            if shape.has_text_frame and shape.text.strip() == "21-08-2026":
                shape._element.getparent().remove(shape._element)
    for shape in presentation.slides[15].shapes:
        if shape.has_text_frame and shape.text.strip() == "Important Modules to be implemented":
            shape.text_frame.paragraphs[0].runs[0].text = "Implementation status"
        if shape.has_table:
            shape.table.cell(9, 1).text = "Uploads, cited answers, follow-ups, and Jev quick facts"

    preview = Canvas(io.BytesIO(), pagesize=(WIDTH, HEIGHT))
    d = Diagram(presentation.slides[16], preview)
    d.heading("Review setup", "Run the local website and verify provider access before the review")
    d.card(24, 116, 435, 122, "Software",
           "Python 3 with the project requirements\nPDF, Word, PowerPoint and Excel readers\nRapidOCR and ONNX Runtime for text in images")
    d.card(496, 116, 435, 122, "Live model providers",
           "NVIDIA API for file questions and tool calls\nOpenRouter API for optional Jev decisions\nCredentials are read from the server environment", GREEN)
    d.card(24, 275, 435, 122, "Review machine",
           "Windows 11 laptop with 16 GB of RAM\nThe local service extracts text on the CPU\nThe browser connects to localhost:8800", GREEN)
    d.card(496, 275, 435, 122, "Research reproduction",
           "Tectonic builds the paper from LaTeX\nArchived experiment records rebuild the tables offline\nMistral Codestral was used for the long-horizon study", AMBER)

    d = Diagram(presentation.slides[17], preview)
    d.heading("Live upload demonstration", "Ask about the file, then open the cited source excerpt")
    d.card(24, 113, 435, 125, "Upload and read",
           "Select a codebase ZIP, PDF, Office file or text image.\nOpen the file reading details to confirm what was read.\nUse the review packet to show multiple formats together.")
    d.card(496, 113, 435, 125, "Ask and follow up",
           "Where is the Orchid workshop?\nWhat time should attendees show up for it?\nCheck the original page and the exact excerpt.", GREEN)
    d.card(24, 275, 435, 125, "Ask across files",
           "Compare the workshop seat count with the lanyard count.\nThe reply should cite both the agenda and the workbook.\nAsk an unavailable question to show the evidence limit.", GREEN)
    d.card(496, 275, 435, 125, "Show the Jev shortcut",
           "Upload the library sample and enable Jev.\nAsk for the maximum number of open loans.\nThe quick answer is 3 with zero NVIDIA agent calls.", AMBER)

    d = Diagram(presentation.slides[20], preview)
    d.heading("What did Jev change?", "Six workflows on nine matched questions   /   NVIDIA Nemotron 3.5 Super VL   /   Final six-way run")
    archive = ROOT / "analysis/website_matched_summary_20261219.json"
    report = json.loads(archive.read_text(encoding="utf-8"))
    summary = report["runs"]["release"]
    d.box(24, 99, 912, 251, WHITE, LINE)
    for x, label in ((42, "Workflow"), (325, "Passed"), (439, "Behaviour"), (585, "Withheld"), (713, "Total tokens"), (855, "Calls")):
        d.text(x, 112, 135 if x < 850 else 70, 21, label, 14, INK, True)
    rows = (("C0", "Full history"), ("C1", "Last eight steps"), ("C4", "ASCC"),
            ("C8", "ACON history port"), ("Website", "Regular website"), ("Website+Jev", "Website with Jev review"))
    for i, (arm, label) in enumerate(rows):
        y = 148 + 33 * i
        scores = summary["overall"][arm]
        if arm.startswith("Website"):
            d.box(26, y - 5, 908, 32, TINT[GREEN] if arm.endswith("Jev") else TINT[BLUE])
        trace = summary["by_category"]["reasoning"][arm]
        for x, value in ((42, label), (325, f'{scores["pass"]}/9'), (439, f'{trace["pass"]}/3'),
                         (585, str(scores["withheld"])), (713, f'{scores["tokens"]:,}'), (855, str(scores["base_calls"]))):
            d.text(x, y, 275 if x == 42 else 80, 25, value, 15, INK, arm.startswith("Website"))
    lookup = report["runs"]["guards"]["lookups"]
    a, b = lookup["Website"], lookup["Website+Jev"]
    percent = round(100 * (1 - b["tokens"] / a["tokens"]))
    for x, title, lines, color in (
        (24, f"{percent}% fewer tokens on four lookups",
         f'Separate retest  /  {a["tokens"]:,} to {b["tokens"]:,} tokens\nBoth modes passed all four questions.\nJev made {b["base_calls"]} calls to the answering model.', GREEN),
        (496, "Review adds work on harder questions",
         "Both modes passed eight of nine in the table.\nRegular chat charged the wrong delivery fee.\nJev withheld the uncertain reply.", AMBER)):
        d.box(x, 368, 440, 122, WHITE, LINE)
        d.box(x, 368, 440, 4, color)
        d.text(x + 14, 380, 412, 23, title, 16, INK, True)
        d.text(x + 14, 410, 412, 67, lines, 14, MUTED)
    d.text(26, 503, 910, 22, "Behaviour covers three questions about code execution. Calls count base model requests. Total tokens include Jev.", 12, MUTED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--diagram-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose an output path different from the source deck.")
    presentation = Presentation(args.source)
    if "Proposed Architecture" not in presentation.slides[12].shapes.title.text:
        parser.error("Slide 13 must be the Team 11 Proposed Architecture slide.")
    args.diagram_dir.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(args.diagram_dir / "ASCC_Architecture.pdf"), pagesize=(WIDTH, HEIGHT))
    pdf.setTitle("ASCC Architecture")
    for index, draw in enumerate((system, compaction, decisions), 12):
        draw(Diagram(presentation.slides[index], pdf))
        pdf.showPage()
    pdf.save()
    update_review_slides(presentation)
    presentation.save(args.output)


if __name__ == "__main__":
    main()
