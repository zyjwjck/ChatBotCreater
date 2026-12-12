"""Extension-based document text extraction."""
from __future__ import annotations

import csv
import io
from pathlib import Path

SUPPORTED_FORMATS = {
    ".txt", ".md", ".pdf", ".docx", ".html", ".htm", ".csv", ".xlsx", ".pptx",
}


def extract_text(file_path: str, ext: str) -> str:
    ext = ext.lower()
    extractor = _EXTRACTORS.get(ext)
    if not extractor:
        raise ValueError(f"Unsupported format: {ext}")
    return extractor(file_path)


def _text(file_path: str) -> str:
    return Path(file_path).read_text(encoding="utf-8", errors="ignore")


def _pdf(file_path: str) -> str:
    from pypdf import PdfReader
    return "\n".join(page.extract_text() or "" for page in PdfReader(file_path).pages)


def _docx(file_path: str) -> str:
    from docx import Document
    doc = Document(file_path)
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            lines.append("\t".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def _html(file_path: str) -> str:
    from bs4 import BeautifulSoup
    return BeautifulSoup(_text(file_path), "html.parser").get_text()


def _csv(file_path: str) -> str:
    raw = Path(file_path).read_bytes()
    text = None
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = raw.decode("utf-8", errors="ignore")
    rows = csv.reader(io.StringIO(text))
    return "\n".join("\t".join(row) for row in rows if any(cell.strip() for cell in row))


def _xlsx(file_path: str) -> str:
    from openpyxl import load_workbook
    wb = load_workbook(file_path, read_only=True, data_only=True)
    lines: list[str] = []
    for ws in wb.worksheets:
        lines.append(f"[Sheet: {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            values = [str(v) for v in row if v is not None]
            if values:
                lines.append("\t".join(values))
    wb.close()
    return "\n".join(lines)


def _pptx(file_path: str) -> str:
    from pptx import Presentation
    prs = Presentation(file_path)
    lines: list[str] = []
    for index, slide in enumerate(prs.slides, 1):
        lines.append(f"[Slide {index}]")
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                lines.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    lines.append("\t".join(cell.text for cell in row.cells))
    return "\n".join(lines)


_EXTRACTORS = {
    ".txt": _text,
    ".md": _text,
    ".pdf": _pdf,
    ".docx": _docx,
    ".html": _html,
    ".htm": _html,
    ".csv": _csv,
    ".xlsx": _xlsx,
    ".pptx": _pptx,
}
