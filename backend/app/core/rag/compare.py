"""Compare documents: the model fills a table, and only checked citations are kept."""

from __future__ import annotations

import json
import logging
import re

from app.config import settings
from app.core import llm
from app.core.rag.retriever import retrieve
from app.models.schemas import DocumentRef, RetrievedChunk

log = logging.getLogger(__name__)

DEFAULT_FOCUS = "main terms, obligations, conditions, amounts, dates and deadlines"
VERDICTS = {
    "same": "Same",
    "different": "Different",
    "conflict": "Conflict",
    "missing": "Not in all",
}


async def find_passages(
    collection_id: str, documents: list[DocumentRef], focus: str
) -> dict[str, list[RetrievedChunk]]:
    return {
        doc.id: await retrieve(focus or DEFAULT_FOCUS, collection_id, document_ids=[doc.id])
        for doc in documents
    }


async def compare(
    documents: list[DocumentRef], passages: dict[str, list[RetrievedChunk]], focus: str
) -> str:
    """Markdown table with one column for each document."""
    owner: dict[int, str] = {}  # citation number -> document id
    context = []
    for doc in documents:
        context.append(f"## {doc.filename}")
        for rc in passages[doc.id]:
            owner[len(owner) + 1] = doc.id
            context.append(f"[{len(owner)}] {rc.chunk.content}")

    prompt = (
        "Compare these documents using only the numbered passages below.\n"
        f"Focus on: {focus or DEFAULT_FOCUS}\n\n" + "\n\n".join(context) + "\n\n"
        "Reply with JSON only, in this form:\n"
        '{"rows": [{"topic": "short name", "cells": ["what document 1 says [1]", '
        '"what document 2 says [4]"], "verdict": "same"}], "summary": "two sentences"}\n'
        f"Give every row exactly {len(documents)} cells, in this order: "
        + ", ".join(d.filename for d in documents)
        + ".\nEnd each cell with the number of its passage in brackets. Use an empty string when "
        "a document says nothing about the topic.\n"
        "The verdict is one of: same, different, conflict, missing. Use conflict only when the "
        "documents cannot both be true.\n"
        "Write the topics, cells and summary in the language of the documents. Give 3 to 10 rows."
    )
    for _ in range(2):
        reply = await llm.complete(prompt, max_tokens=settings.compare_max_tokens)
        if table := _to_table(reply, documents, owner):
            return table
        log.warning("The model did not return a usable comparison")
    return (
        "The AI model did not return a usable comparison. "
        "Try again with a narrower focus, or use a larger model."
    )


def _to_table(reply: str, documents: list[DocumentRef], owner: dict[int, str]) -> str:
    try:
        data = json.loads(reply[reply.index("{") : reply.rindex("}") + 1])
        rows = data["rows"]
        lines = []
        for row in rows:
            if len(row["cells"]) != len(documents):
                continue
            cells = [
                _checked(str(cell or ""), doc.id, owner)
                for cell, doc in zip(row["cells"], documents, strict=True)
            ]
            verdict = VERDICTS.get(str(row.get("verdict", "")).lower(), "Different")
            if any(not cell for cell in cells):
                verdict = VERDICTS["missing"]
            lines.append([_plain(str(row["topic"])), *(c or "Not mentioned" for c in cells), verdict])
        summary = _plain(re.sub(r"\[\d+\]", "", str(data.get("summary") or "")))
    except (ValueError, KeyError, TypeError, AttributeError):
        return ""
    if not lines:
        return ""
    header = ["Topic", *(_plain(d.filename) for d in documents), "Result"]
    table = [header, ["---"] * len(header), *lines]
    return "\n".join([summary, "", *("| " + " | ".join(line) + " |" for line in table)]).strip()


def _plain(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _checked(cell: str, document_id: str, owner: dict[int, str]) -> str:
    """Remove citations that point to another document's passage."""
    return _plain(
        re.sub(r"\[(\d+)\]", lambda m: m[0] if owner.get(int(m[1])) == document_id else "", cell)
    )
