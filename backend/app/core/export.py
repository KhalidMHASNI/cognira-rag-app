"""Write a conversation to a Word file."""

from __future__ import annotations

import io
import re

from docx import Document

from app.models.schemas import Source


def to_docx(title: str, messages: list[tuple[str, str, list[Source]]]) -> bytes:
    """messages: role, Markdown content and sources, in order."""
    doc = Document()
    doc.core_properties.title = title[:255]
    for role, content, sources in messages:
        if role == "user":
            doc.add_heading(content, level=1)
            continue
        _add_markdown(doc, content)
        if sources:
            doc.add_heading("Sources", level=2)
        for i, source in enumerate(sources, 1):
            page = f", page {source.page}" if source.page else ""
            paragraph = doc.add_paragraph()
            paragraph.add_run(f"[{i}] {source.filename}{page}: ").bold = True
            paragraph.add_run(source.content)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _add_markdown(doc, text: str) -> None:
    # shortcut: headings, lists, tables and bold only, use a Markdown parser if answers need more
    table: list[list[str]] = []
    for line in [*text.splitlines(), ""]:
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", stripped)[1:-1]]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                table.append(cells)
            continue
        if table:
            _add_table(doc, table)
            table = []
        if not stripped:
            continue
        if heading := re.match(r"(#+)\s+(.*)", stripped):
            doc.add_heading(heading[2], level=min(len(heading[1]) + 1, 9))
        elif bullet := re.match(r"[-*+]\s+(.*)", stripped):
            _add_runs(doc.add_paragraph(style="List Bullet"), bullet[1])
        elif number := re.match(r"\d+[.)]\s+(.*)", stripped):
            _add_runs(doc.add_paragraph(style="List Number"), number[1])
        else:
            _add_runs(doc.add_paragraph(), stripped)


def _add_table(doc, rows: list[list[str]]) -> None:
    table = doc.add_table(rows=0, cols=max(len(row) for row in rows), style="Table Grid")
    for row in rows:
        for cell, text in zip(table.add_row().cells, row, strict=False):
            _add_runs(cell.paragraphs[0], text)


def _add_runs(paragraph, text: str) -> None:
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            paragraph.add_run(part).bold = i % 2 == 1
