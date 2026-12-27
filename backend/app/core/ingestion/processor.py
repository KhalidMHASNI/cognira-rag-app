"""Ingestion pipeline — parse, chunk, embed, store."""

from __future__ import annotations

from app.core.ingestion.parser import parse_document
from app.core.rag.chunking import semantic_chunk
from app.core.rag.embeddings import get_embedding_provider
from app.core.vectorstore.qdrant import upsert_chunks
from app.models.schemas import Chunk, DocumentMetadata


async def ingest_document(
    file_path: str,
    document: DocumentMetadata,
) -> DocumentMetadata:
    """Full ingestion pipeline: parse → chunk → embed → store in Qdrant."""
    provider = get_embedding_provider()

    # 1. parse
    text, file_metadata = await parse_document(file_path, document.content_type)
    if not text.strip():
        document.status = "empty"
        return document

    # 2. semantic chunking
    text_chunks = await semantic_chunk(
        text=text,
        embed_fn=provider.embed,
    )

    # 3. build chunk objects
    chunks = [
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

    # 4. embed all chunks
    embeddings = await provider.embed([c.content for c in chunks])

    # 5. store in vector db
    await upsert_chunks(chunks, embeddings)

    document.num_chunks = len(chunks)
    document.status = "ready"
    return document
