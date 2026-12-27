"""Document upload and management endpoints."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import settings
from app.core.ingestion.processor import ingest_document
from app.models.schemas import DocumentMetadata

router = APIRouter(prefix="/documents", tags=["documents"])

# in-memory store for now — will be replaced with PostgreSQL
_documents: dict[str, DocumentMetadata] = {}


@router.post("/upload", response_model=DocumentMetadata)
async def upload_document(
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

    document = DocumentMetadata(
        id=doc_id,
        filename=file.filename,
        collection_id=collection_id,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
    )

    _documents[doc_id] = document

    # ingest in background — for now synchronous
    document = await ingest_document(str(file_path), document)
    _documents[doc_id] = document

    return document


@router.get("/", response_model=list[DocumentMetadata])
async def list_documents(collection_id: str = "default") -> list[DocumentMetadata]:
    return [d for d in _documents.values() if d.collection_id == collection_id]


@router.get("/{document_id}", response_model=DocumentMetadata)
async def get_document(document_id: str) -> DocumentMetadata:
    doc = _documents.get(document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


@router.delete("/{document_id}")
async def delete_document(document_id: str) -> dict:
    doc = _documents.pop(document_id, None)
    if not doc:
        raise HTTPException(404, "Document not found")
    # clean up file
    upload_dir = Path(settings.upload_dir)
    for f in upload_dir.glob(f"{document_id}.*"):
        f.unlink(missing_ok=True)
    return {"deleted": document_id}
