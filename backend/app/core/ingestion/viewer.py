"""Show the original page behind a citation, with the quoted passage highlighted."""

from __future__ import annotations

import re
from pathlib import Path


def page_count(path: Path) -> int:
    import pymupdf

    with pymupdf.open(path) as doc:
        return doc.page_count


def render_page(path: Path, number: int, quote: str = "") -> bytes:
    """PNG of one page, counted from 1. Blocking: call it in a thread."""
    import pymupdf

    with pymupdf.open(path) as doc:
        page = doc[number - 1]
        if doc.is_pdf:
            # sentence by sentence: a long passage rarely matches in one piece
            for sentence in re.split(r"(?<=[.!?؟:;])\s+", quote):
                if len(sentence) >= 12 and (found := page.search_for(sentence, quads=True)):
                    page.add_highlight_annot(found)
        return page.get_pixmap(dpi=150).tobytes("png")
