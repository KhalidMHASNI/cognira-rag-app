"""Document upload, viewing and management endpoints."""

from __future__ import annotations

import asyncio
import logging
import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.auth import can_manage, current_user, open_collection, open_document
from app.core.ingestion import storage, viewer
from app.core.ingestion.parser import (
    PAGED,
    SUPPORTED_EXTENSIONS,
    page_count,
    parse_document,
)
from app.core.vectorstore.qdrant import delete_document_vectors
from app.models.database import Collection, Document, User
from app.models.db import get_db
from app.models.schemas import DocumentMetadata

router = APIRouter(prefix="/documents", tags=["documents"])
log = logging.getLogger(__name__)


def _out(d: Document) -> DocumentMetadata:
    return DocumentMetadata(
        id=d.id, filename=d.filename, collection_id=d.collection_id,
        content_type=d.content_type, size_bytes=d.size_bytes,
        num_chunks=d.num_chunks, status=d.status, created_at=d.created_at,
    )


def _refusal(file: UploadFile) -> tuple[int, str] | None:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        return 415, "This file type is not supported"
    if len(file.filename) > 512:
        return 400, "The file name is too long"
    if (file.size or 0) > settings.max_upload_size_mb * 1024 * 1024:
        return 413, f"The file is larger than {settings.max_upload_size_mb} MB"
    return None


async def _store(
    db: AsyncSession, user: User, file: UploadFile, collection_id: str
) -> DocumentMetadata:
    doc = Document(
        filename=file.filename,
        collection_id=collection_id,
        uploaded_by=user.id,
        content_type=mimetypes.guess_type(file.filename)[0] or "application/octet-stream",
        size_bytes=file.size or 0,
        status="processing",
    )
    await storage.save_file(doc, file.file)
    db.add(doc)
    await db.commit()
    storage.start(doc.id)
    return _out(doc)


@router.post("/upload", response_model=DocumentMetadata, status_code=202)
async def upload_document(
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    collection_id: str = Form("default"),
) -> DocumentMetadata:
    await open_collection(db, user, collection_id)
    if refusal := _refusal(file):
        raise HTTPException(*refusal)
    return await _store(db, user, file, collection_id)


@router.post("/batch", response_model=list[DocumentMetadata], status_code=202)
async def batch_upload(
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
    files: list[UploadFile] = File(...),
    collection_id: str = Form("default"),
) -> list[DocumentMetadata]:
    """Files that are too large or of an unknown type are left out of the result."""
    await open_collection(db, user, collection_id)
    return [await _store(db, user, f, collection_id) for f in files if not _refusal(f)]


@router.get("", response_model=list[DocumentMetadata])
async def list_documents(
    collection_id: str = "default",
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DocumentMetadata]:
    await open_collection(db, user, collection_id)
    result = await db.execute(
        select(Document)
        .where(Document.collection_id == collection_id)
        .order_by(Document.created_at.desc())
    )
    return [_out(d) for d in result.scalars()]


@router.get("/{document_id}", response_model=DocumentMetadata)
async def get_document(
    document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> DocumentMetadata:
    return _out(await open_document(db, user, document_id))


async def _open_file(db: AsyncSession, user: User, document_id: str) -> tuple[Document, Path]:
    doc = await open_document(db, user, document_id)
    path = storage.file_path(doc)
    if not path.exists():
        raise HTTPException(404, "The original file is missing")
    return doc, path


@router.get("/{document_id}/view")
async def view_document(
    document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    """How to show the document: as page images, or as text when it has no pages."""
    doc, path = await _open_file(db, user, document_id)
    try:
        if path.suffix in PAGED:
            pages = await asyncio.to_thread(page_count, path)
            return {"filename": doc.filename, "pages": pages}
        text, _ = await asyncio.to_thread(parse_document, path)
    except Exception as e:
        log.exception("Could not open document %s", document_id)
        raise HTTPException(422, "This file is damaged or protected and cannot be shown") from e
    return {"filename": doc.filename, "text": text}


@router.get("/{document_id}/pages/{number}")
async def view_page(
    document_id: str,
    number: int,
    quote: str = "",
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    _, path = await _open_file(db, user, document_id)
    if path.suffix not in PAGED or not 1 <= number <= await asyncio.to_thread(
        page_count, path
    ):
        raise HTTPException(404, "Page not found")
    image = await asyncio.to_thread(viewer.render_page, path, number, quote[:2000])
    return Response(image, media_type="image/png", headers={"Cache-Control": "private, max-age=600"})


@router.get("/{document_id}/file")
async def download_document(
    document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> FileResponse:
    doc, path = await _open_file(db, user, document_id)
    # always a download: an uploaded HTML file must not run inside the app
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=doc.filename,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post("/{document_id}/retry", response_model=DocumentMetadata, status_code=202)
async def retry_document(
    document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> DocumentMetadata:
    doc, _ = await _open_file(db, user, document_id)
    if doc.status != "processing":
        doc.status = "processing"
        await db.commit()
        storage.start(doc.id)
    return _out(doc)


@router.delete("/{document_id}")
async def delete_document(
    document_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    doc = await open_document(db, user, document_id)
    collection = await db.get(Collection, doc.collection_id)
    if doc.uploaded_by != user.id and not can_manage(user, collection):
        raise HTTPException(403, "Only the person who added this document can delete it")

    await delete_document_vectors(doc.collection_id, document_id)
    await db.delete(doc)
    await db.commit()
    storage.delete_file(document_id)
    return {"deleted": document_id}
