"""Extract readable evidence from uploaded documents without running their contents."""

from __future__ import annotations

import io
import threading
import zipfile
from dataclasses import dataclass
from pathlib import Path

MIB = 1024 * 1024
PDF_LOCK = threading.Lock()
MAX_TEXT = MIB
MAX_DOCUMENT = 8 * MIB
MAX_PAGES = 250
MAX_PIXELS = 16_000_000
OFFICE = {".docx": "Word", ".pptx": "PowerPoint", ".xlsx": "Excel"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
DOCUMENTS = {".pdf", *OFFICE, *IMAGES}
INVALID_TEXT = dict.fromkeys(n for n in range(32) if n not in (9, 10, 13))


class ExtractionError(Exception):
    """An upload cannot be read as the selected format."""


@dataclass
class Document:
    kind: str
    text: str
    notes: list[str]


@dataclass
class ExtractionBudget:
    documents: int = 24
    scans: int = 8


class Text:
    def __init__(self):
        self.lines: list[str] = []
        self.size = 0
        self.full = False

    def add(self, location: str, text: str) -> None:
        for line in text.translate(INVALID_TEXT).splitlines():
            if self.full:
                break
            if not line.strip():
                continue
            value = f"[{location}] {line.strip()}"
            size = len(value.encode("utf-8")) + 1
            if self.size + size > MAX_TEXT:
                self.full = True
                break
            self.lines.append(value)
            self.size += size

    def document(self, kind: str, notes: list[str]) -> Document:
        if not self.lines:
            raise ExtractionError("No readable text was found." + (" " + " ".join(notes) if notes else ""))
        if self.full:
            notes.append("Extraction stopped at 1 MiB of text.")
        return Document(kind, "\n".join(self.lines) + "\n", notes)


def upload_limit(path: Path) -> int:
    return MAX_DOCUMENT if path.suffix.casefold() in DOCUMENTS else MAX_TEXT


def check_office(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
        if (len(items) > 2048 or sum(item.file_size for item in items) > 48 * MIB
                or any(item.file_size > 12 * MIB for item in items)):
            raise ExtractionError("The Office document expands beyond the upload limits.")
        normalized = [item.filename.casefold() for item in items]
        if len(normalized) != len(set(normalized)):
            raise ExtractionError("The Office document contains duplicate package entries.")
        if any(item.flag_bits & 1 for item in items):
            raise ExtractionError("Remove the document password before uploading.")
        xml_types = (".xml", ".rels")
        for item in items:
            if item.filename.casefold().endswith(xml_types):
                with archive.open(item) as stream:
                    content = stream.read().replace(b"\0", b"").upper()
                if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
                    raise ExtractionError("The Office document contains unsupported XML declarations.")


_OCR_LOCK = threading.Lock()
_ocr_engine = None


def recognize(image, budget: ExtractionBudget) -> str:
    global _ocr_engine
    if budget.scans <= 0:
        raise ExtractionError("The upload reached its eight-page image recognition limit.")
    budget.scans -= 1
    try:
        from rapidocr import RapidOCR
        import onnxruntime  # noqa: F401
    except ImportError as exc:
        raise ExtractionError("Image recognition is unavailable on this server.") from exc
    try:
        image.thumbnail((1800, 1800))
        with _OCR_LOCK:
            if _ocr_engine is None:
                _ocr_engine = RapidOCR(params={
                    "Global.log_level": "warning",
                    "EngineConfig.onnxruntime.intra_op_num_threads": 2,
                    "EngineConfig.onnxruntime.inter_op_num_threads": 1,
                })
            result = _ocr_engine(image.convert("RGB"), use_cls=False)
        return "\n".join(line for line, score in zip(result.txts or (), result.scores or ()) if score >= .65)
    except Exception as exc:
        raise ExtractionError("Image recognition could not read this scan.") from exc


def pdf(data: bytes, out: Text, budget: ExtractionBudget) -> Document:
    import pymupdf
    from PIL import Image

    notes = []
    scanned = 0
    missed = 0
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ExtractionError("Remove the PDF password before uploading.")
        for index in range(min(len(doc), MAX_PAGES)):
            if out.full:
                break
            page = doc[index]
            content = page.get_text(sort=True)
            location = f"Page {index + 1}"
            if not content.strip() and budget.scans > 0 and max(page.rect.width, page.rect.height) > 0:
                try:
                    scale = min(2.5, 1800 / max(page.rect.width, page.rect.height))
                    pixels = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
                    image = Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)
                    content = recognize(image, budget)
                    if content.strip():
                        location += ", OCR"
                        scanned += 1
                except ExtractionError:
                    content = ""
            if not content.strip():
                missed += 1
            out.add(location, content)
        if len(doc) > MAX_PAGES:
            notes.append(f"Read at most the first {MAX_PAGES} pages.")
    if scanned:
        notes.append(f"Text recognized from {scanned} scanned page(s). Check unclear text against the original.")
    if missed:
        notes.append(f"No readable text on {missed} page(s).")
    return out.document("PDF", notes)


def word(data: bytes, out: Text) -> Document:
    from docx import Document as open_document
    from docx.table import Table

    doc = open_document(io.BytesIO(data))
    for index, block in enumerate(doc.iter_inner_content(), 1):
        if out.full:
            break
        if isinstance(block, Table):
            for row_number, row in enumerate(block.rows, 1):
                out.add(f"Block {index}, table row {row_number}", " | ".join(cell.text for cell in row.cells))
                if out.full:
                    break
        else:
            out.add(f"Block {index}", block.text)
    return out.document("Word", [])


def slides(data: bytes, out: Text) -> Document:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    def read_shapes(shapes, location: str) -> None:
        for shape in shapes:
            if out.full:
                break
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                read_shapes(shape.shapes, location)
            elif shape.has_text_frame:
                out.add(location, shape.text)
            elif shape.has_table:
                for row_number, row in enumerate(shape.table.rows, 1):
                    out.add(f"{location}, table row {row_number}", " | ".join(cell.text for cell in row.cells))

    doc = Presentation(io.BytesIO(data))
    for index, slide in enumerate(doc.slides, 1):
        if out.full or index > MAX_PAGES:
            break
        read_shapes(slide.shapes, f"Slide {index}")
        if slide.has_notes_slide:
            frame = slide.notes_slide.notes_text_frame
            if frame:
                out.add(f"Slide {index}, notes", frame.text)
    notes = [f"Read at most the first {MAX_PAGES} slides."] if len(doc.slides) > MAX_PAGES else []
    return out.document("PowerPoint", notes)


def workbook(data: bytes, out: Text) -> Document:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    notes = []
    doc = load_workbook(io.BytesIO(data), read_only=True, keep_links=False, data_only=False)
    cached = None
    try:
        cached = load_workbook(io.BytesIO(data), read_only=True, keep_links=False, data_only=True)
        for sheet in doc.worksheets:
            if out.full:
                break
            sheet.reset_dimensions()
            display = cached[sheet.title]
            display.reset_dimensions()
            rows = sheet.iter_rows(max_col=256, max_row=20_000)
            values = display.iter_rows(max_col=256, max_row=20_000, values_only=True)
            for number, (row, saved) in enumerate(zip(rows, values), 1):
                cells = []
                for column, (cell, value) in enumerate(zip(row, saved), 1):
                    if cell.value is None:
                        continue
                    text = str(cell.value).replace("\r", " ").replace("\n", " ")
                    if cell.data_type == "f" and value is not None:
                        text += f" (saved value: {value})"
                    cells.append(f"{get_column_letter(column)}={text}")
                if cells:
                    out.add(f"Sheet {sheet.title}, row {number}", " | ".join(cells))
                if out.full:
                    break
        notes.append("Read up to 20,000 rows and 256 columns per sheet. Formulas are shown as stored, with saved values when available.")
    finally:
        doc.close()
        if cached is not None:
            cached.close()
    return out.document("Excel", notes)


def image(data: bytes, out: Text, budget: ExtractionBudget) -> Document:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as img:
        if img.width * img.height > MAX_PIXELS:
            raise ExtractionError("Resize the image to 16 megapixels or less.")
        out.add("Image, OCR", recognize(img, budget))
    return out.document("Image", ["Text recognized from the image. Check unclear text against the original."])


def extract(path: Path, data: bytes, budget: ExtractionBudget) -> Document:
    suffix = path.suffix.casefold()
    if budget.documents <= 0:
        raise ExtractionError("The upload reached its 24-document extraction limit.")
    budget.documents -= 1
    out = Text()
    try:
        if suffix == ".pdf":
            with PDF_LOCK:
                return pdf(data, out, budget)
        if suffix in IMAGES:
            return image(data, out, budget)
        check_office(data)
        return {".docx": word, ".pptx": slides, ".xlsx": workbook}[suffix](data, out)
    except ExtractionError:
        raise
    except ImportError as exc:
        raise ExtractionError("The reader for this file type is unavailable on the server.") from exc
    except Exception as exc:
        raise ExtractionError("Could not read the document. It may be damaged, encrypted, or mislabeled.") from exc
