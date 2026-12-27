"""Multi-format document parser — PDF, DOCX, TXT, Markdown, HTML, CSV."""

from __future__ import annotations

from pathlib import Path


async def parse_document(file_path: str, content_type: str) -> tuple[str, dict]:
    """Parse a document and return (text, metadata)."""
    path = Path(file_path)
    metadata: dict = {"filename": path.name}

    if content_type == "application/pdf" or path.suffix == ".pdf":
        return _parse_pdf(path, metadata)
    elif content_type in {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    } or path.suffix in {".docx", ".doc"}:
        return _parse_docx(path, metadata)
    elif path.suffix == ".csv":
        return _parse_csv(path, metadata)
    else:
        return _parse_text(path, metadata)


def _parse_pdf(path: Path, metadata: dict) -> tuple[str, dict]:
    import fitz

    doc = fitz.open(str(path))
    metadata["page_count"] = len(doc)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text()
        if text.strip():
            pages.append(f"[Page {i + 1}]\n{text}")
    doc.close()
    return "\n\n".join(pages), metadata


def _parse_docx(path: Path, metadata: dict) -> tuple[str, dict]:
    from docx import Document

    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    metadata["paragraph_count"] = len(paragraphs)
    return "\n\n".join(paragraphs), metadata


def _parse_csv(path: Path, metadata: dict) -> tuple[str, dict]:
    import csv

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)
    metadata["row_count"] = len(rows) - 1
    # convert rows to readable text
    if not rows:
        return "", metadata
    headers = rows[0]
    lines = []
    for row in rows[1:]:
        pairs = [f"{h}: {v}" for h, v in zip(headers, row) if v.strip()]
        lines.append("; ".join(pairs))
    return "\n".join(lines), metadata


def _parse_text(path: Path, metadata: dict) -> tuple[str, dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    metadata["char_count"] = len(text)
    return text, metadata
