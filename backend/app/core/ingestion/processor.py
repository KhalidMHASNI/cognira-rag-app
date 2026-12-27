"""Ingestion pipeline — parse, chunk, embed, store with parent-child strategy."""

from __future__ import annotations

import uuid

from app.config import settings
from app.core.ingestion.parser import parse_document
from app.core.rag.chunking import semantic_chunk
from app.core.rag.embeddings import get_embedding_provider
from app.core.vectorstore.qdrant import upsert_chunks
from app.models.schemas import Chunk, DocumentMetadata


def _build_parent_chunks(text: str, child_chunks: list[Chunk], max_size: int) -> list[Chunk]:
    if not child_chunks:
        return []

    parents: list[Chunk] = []
    buffer: list[Chunk] = []
    buffer_len = 0

    for child in child_chunks:
        if buffer_len + len(child.content) > max_size and buffer:
            parent_id = str(uuid.uuid4())
            parent = Chunk(
                id=parent_id,
                document_id=buffer[0].document_id,
                collection_id=buffer[0].collection_id,
                content=" ".join(c.content for c in buffer),
                metadata=buffer[0].metadata.copy(),
                chunk_index=len(parents),
                start_char=buffer[0].start_char,
                end_char=buffer[-1].end_char,
            )
            parents.append(parent)
            for c in buffer:
                c.parent_id = parent_id
            buffer = [child]
            buffer_len = len(child.content)
        else:
            buffer.append(child)
            buffer_len += len(child.content)

    if buffer:
        parent_id = str(uuid.uuid4())
        parent = Chunk(
            id=parent_id,
            document_id=buffer[0].document_id,
            collection_id=buffer[0].collection_id,
            content=" ".join(c.content for c in buffer),
            metadata=buffer[0].metadata.copy(),
            chunk_index=len(parents),
            start_char=buffer[0].start_char,
            end_char=buffer[-1].end_char,
        )
        parents.append(parent)
        for c in buffer:
            c.parent_id = parent_id

    return parents


async def ingest_document(
    file_path: str,
    document: DocumentMetadata,
) -> DocumentMetadata:
    provider = get_embedding_provider()

    text, file_metadata = await parse_document(file_path, document.content_type)
    if not text.strip():
        document.status = "empty"
        return document

    text_chunks = await semantic_chunk(text=text, embed_fn=provider.embed)

    child_chunks = [
        Chunk(
            document_id=document.id,
            collection_id=document.collection_id,
            content=tc.content,
            metadata={**file_metadata, "filename": document.filename},
            chunk_index=tc.index,
            start_char=tc.start_char,
            end_char=tc.end_char,
        )
        for tc in text_chunks
    ]

    parent_chunks = _build_parent_chunks(text, child_chunks, settings.parent_chunk_size)

    all_chunks = child_chunks + parent_chunks
    embeddings = await provider.embed([c.content for c in all_chunks])
    await upsert_chunks(all_chunks, embeddings)

    document.num_chunks = len(child_chunks)
    document.status = "ready"
    return document
