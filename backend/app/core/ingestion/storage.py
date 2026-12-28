"""Uploaded files on disk, and the job that turns them into searchable passages."""

from __future__ import annotations

import asyncio
import logging
import shutil
import uuid
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.core.ingestion.processor import ingest_document
from app.models.database import Document
from app.models.db import async_session
from app.models.schemas import DocumentMetadata

log = logging.getLogger(__name__)

# recognizing scans is heavy, so only a few documents are read at the same time
_slots = asyncio.Semaphore(2)
_running: set[asyncio.Task] = set()


def file_path(document: Document) -> Path:
    return Path(settings.upload_dir) / f"{document.id}{Path(document.filename).suffix.lower()}"


async def save_file(document: Document, source) -> None:
    """source: an open binary file."""
    if not document.id:
        document.id = str(uuid.uuid4())
    path = file_path(document)
    path.parent.mkdir(parents=True, exist_ok=True)

    def copy() -> None:
        with open(path, "wb") as target:
            shutil.copyfileobj(source, target)

    await asyncio.to_thread(copy)


def delete_file(document_id: str) -> None:
    for path in Path(settings.upload_dir).glob(f"{document_id}.*"):
        path.unlink(missing_ok=True)


async def process(document_id: str) -> str:
    """Read, embed and index one document. Returns its new status."""
    async with _slots:
        async with async_session() as db:
            doc = await db.get(Document, document_id)
            if not doc:
                return "deleted"
            path = file_path(doc)
            meta = DocumentMetadata(
                id=doc.id, filename=doc.filename, collection_id=doc.collection_id,
                content_type=doc.content_type, size_bytes=doc.size_bytes,
            )
        try:
            meta = await ingest_document(str(path), meta)
        except Exception:
            log.exception("Could not process document %s", document_id)
            meta.status = "failed"
        async with async_session() as db:
            doc = await db.get(Document, document_id)
            if doc:
                doc.status = meta.status
                doc.num_chunks = meta.num_chunks
                await db.commit()
        return meta.status


def start(document_id: str) -> None:
    task = asyncio.create_task(process(document_id))
    _running.add(task)  # the event loop keeps only a weak reference
    task.add_done_callback(_running.discard)


async def resume_interrupted() -> None:
    """Pick up documents that were still being read when the server stopped."""
    # shortcut: assumes one backend process, use a job queue before running several
    async with async_session() as db:
        waiting = select(Document.id).where(Document.status == "processing")
        for document_id in (await db.execute(waiting)).scalars():
            start(document_id)
