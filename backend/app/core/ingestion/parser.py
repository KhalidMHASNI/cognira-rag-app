"""Turn an uploaded file into text, and remember where each page starts."""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from app.config import settings

log = logging.getLogger(__name__)

IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
PAGED = {".pdf"} | IMAGES
SUPPORTED_EXTENSIONS = PAGED | {".docx", ".txt", ".md", ".csv", ".html"}

# a page with less text than this is treated as a scan
MIN_PAGE_TEXT = 20


def parse_document(file_path: str | Path) -> tuple[str, list[int]]:
    """Return the text and the offset of every page in it. Unpaged formats have no offsets.

    Blocking and possibly slow: call it in a thread.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix in PAGED:
        return _parse_pages(path)
    if suffix == ".docx":
        return _parse_docx(path), []
    if suffix == ".csv":
        return _parse_csv(path), []
    if suffix == ".html":
        return _parse_html(path), []
    return path.read_text(encoding="utf-8-sig", errors="replace"), []


def _parse_pages(path: Path) -> tuple[str, list[int]]:
    import pymupdf

    text = ""
    starts: list[int] = []
    with pymupdf.open(path) as doc:
        for page in doc:
            starts.append(len(text))
            content = page.get_text()
            if len(content.strip()) < MIN_PAGE_TEXT:
                content = _recognize(page) or content
            text += content.strip() + "\n\n"
    return text, starts


def _recognize(page) -> str:
    """Read a scanned page. Needs the Tesseract language files, see the Dockerfile."""
    try:
        recognized = page.get_textpage_ocr(language=settings.ocr_languages, dpi=300, full=True)
        return page.get_text(textpage=recognized)
    except RuntimeError:
        log.exception("Text recognition failed on page %s", page.number + 1)
        return ""


def _parse_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table

    blocks = []
    for block in Document(str(path)).iter_inner_content():
        if isinstance(block, Table):
            blocks += [" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows]
        elif block.text.strip():
            blocks.append(block.text)
    return "\n\n".join(blocks)


def _parse_csv(path: Path) -> str:
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        rows = list(csv.reader(f))
    if not rows:
        return ""
    headers = rows[0]
    return "\n".join(
        "; ".join(f"{h}: {v}" for h, v in zip(headers, row, strict=False) if v.strip())
        for row in rows[1:]
    )


def _parse_html(path: Path) -> str:
    import pymupdf

    with pymupdf.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)
