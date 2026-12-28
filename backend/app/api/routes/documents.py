"""Document upload and management endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.ingestion.processor import ingest_document
from app.core.vectorstore.qdrant import delete_document_vectors
from app.models.database import Document
from app.models.db import get_db
from app.models.schemas import DocumentMetadata

router = APIRouter(prefix="/documents", tags=["documents"])


async def _run_ingestion(doc_id: str, file_path: str, content_type: str, filename: str, collection_id: str) -> None:
    """Background task: ingest document and update DB status."""
    from app.models.db import async_session

    meta = DocumentMetadata(
        id=doc_id, filename=filename, collection_id=collection_id,
        content_type=content_type, size_bytes=0,
    )
    try:
        meta = await ingest_document(file_path, meta)
    except Exception:
        meta.status = "failed"  # otherwise the document would show as processing forever
        raise
    finally:
        async with async_session() as session:
            doc = await session.get(Document, doc_id)
            if doc:
                doc.status = meta.status
                doc.num_chunks = meta.num_chunks
                await session.commit()


@router.post("/upload", response_model=DocumentMetadata, status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
    collection_id: str = Form("default"),
) -> DocumentMetadata:
    if not file.filename:
        raise HTTPException(400, "No filename provided")

    content = await file.read()
    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.max_upload_size_mb}MB limit")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    doc_id = str(uuid.uuid4())
    ext = Path(file.filename).suffix
    file_path = upload_dir / f"{doc_id}{ext}"
    file_path.write_bytes(content)

    doc = Document(
        id=doc_id,
        filename=file.filename,
        collection_id=collection_id,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
    )
    db.add(doc)
    await db.commit()

    background_tasks.add_task(
        _run_ingestion, doc_id, str(file_path),
        doc.content_type, file.filename, collection_id,
    )

    return DocumentMetadata(
        id=doc.id, filename=doc.filename, collection_id=doc.collection_id,
        content_type=doc.content_type, size_bytes=doc.size_bytes,
        status="processing",
    )


@router.get("", response_model=list[DocumentMetadata])
async def list_documents(
    collection_id: str = "default",
    db: AsyncSession = Depends(get_db),
) -> list[DocumentMetadata]:
    result = await db.execute(
        select(Document).where(Document.collection_id == collection_id).order_by(Document.created_at.desc())
    )
    docs = result.scalars().all()
    return [
        DocumentMetadata(
            id=d.id, filename=d.filename, collection_id=d.collection_id,
            content_type=d.content_type, size_bytes=d.size_bytes,
            num_chunks=d.num_chunks, status=d.status, created_at=d.created_at,
        )
        for d in docs
    ]


@router.get("/{document_id}", response_model=DocumentMetadata)
async def get_document(document_id: str, db: AsyncSession = Depends(get_db)) -> DocumentMetadata:
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    return DocumentMetadata(
        id=doc.id, filename=doc.filename, collection_id=doc.collection_id,
        content_type=doc.content_type, size_bytes=doc.size_bytes,
        num_chunks=doc.num_chunks, status=doc.status, created_at=doc.created_at,
    )


@router.delete("/{document_id}")
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(404, "Document not found")

    await delete_document_vectors(doc.collection_id, document_id)

    await db.delete(doc)
    await db.commit()

    upload_dir = Path(settings.upload_dir)
    for f in upload_dir.glob(f"{document_id}.*"):
        f.unlink(missing_ok=True)
    return {"deleted": document_id}


@router.post("/batch", response_model=list[DocumentMetadata], status_code=202)
async def batch_upload(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    files: list[UploadFile] = File(...),
    collection_id: str = Form("default"),
) -> list[DocumentMetadata]:
    results = []
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    for file in files:
        if not file.filename:
            continue
        content = await file.read()
        if len(content) > settings.max_upload_size_mb * 1024 * 1024:
            continue

        doc_id = str(uuid.uuid4())
        ext = Path(file.filename).suffix
        file_path = upload_dir / f"{doc_id}{ext}"
        file_path.write_bytes(content)

        doc = Document(
            id=doc_id, filename=file.filename, collection_id=collection_id,
            content_type=file.content_type or "application/octet-stream",
            size_bytes=len(content),
        )
        db.add(doc)
        await db.flush()

        background_tasks.add_task(
            _run_ingestion, doc_id, str(file_path),
            doc.content_type, file.filename, collection_id,
        )
        results.append(DocumentMetadata(
            id=doc.id, filename=doc.filename, collection_id=doc.collection_id,
            content_type=doc.content_type, size_bytes=doc.size_bytes, status="processing",
        ))

    await db.commit()
    return results
