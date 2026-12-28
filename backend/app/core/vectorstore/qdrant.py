"""Qdrant vector store: hybrid dense + sparse search."""

from __future__ import annotations

import asyncio
import logging
import re
import zlib

from qdrant_client import AsyncQdrantClient, models

from app.config import settings
from app.models.schemas import Chunk, RetrievedChunk

log = logging.getLogger(__name__)

_client: AsyncQdrantClient | None = None
_creating = asyncio.Lock()  # two first documents may arrive together


async def get_client() -> AsyncQdrantClient:
    global _client
    if _client is None:
        _client = AsyncQdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key or None,
        )
    return _client


async def _ensure_collection(collection_id: str, size: int) -> None:
    """Created with the first document, when the size of the model's vectors is known."""
    client = await get_client()
    if await client.collection_exists(collection_id):
        info = await client.get_collection(collection_id)
        existing = info.config.params.vectors["dense"].size
        if existing == size:
            return
        if info.points_count:
            raise ValueError(
                f"The index holds vectors of size {existing}, the embedding model makes {size}. "
                "After a change of the embedding model, run: python -m app.cli reindex"
            )
        await client.delete_collection(collection_id)
    await client.create_collection(
        collection_name=collection_id,
        vectors_config={
            "dense": models.VectorParams(
                size=size, distance=models.Distance.COSINE
            )
        },
        sparse_vectors_config={
            "sparse": models.SparseVectorParams(
                modifier=models.Modifier.IDF,
            )
        },
    )


async def upsert_chunks(chunks: list[Chunk], embeddings: list[list[float]]) -> None:
    if not chunks:
        return
    client = await get_client()
    collection_id = chunks[0].collection_id
    async with _creating:
        await _ensure_collection(collection_id, len(embeddings[0]))

    # build sparse vectors from token overlap (BM25-style via Qdrant's built-in IDF)
    points = []
    for chunk, dense_emb in zip(chunks, embeddings, strict=True):
        # simple term-frequency sparse vector
        sparse_indices, sparse_values = _build_sparse_vector(chunk.content)
        points.append(
            models.PointStruct(
                id=chunk.id,
                vector={
                    "dense": dense_emb,
                    "sparse": models.SparseVector(indices=sparse_indices, values=sparse_values),
                },
                payload={
                    "document_id": chunk.document_id,
                    "collection_id": chunk.collection_id,
                    "content": chunk.content,
                    "chunk_index": chunk.chunk_index,
                    "start_char": chunk.start_char,
                    "end_char": chunk.end_char,
                    "parent_id": chunk.parent_id,
                    **chunk.metadata,
                },
            )
        )

    # batch upsert in groups of 100
    for i in range(0, len(points), 100):
        await client.upsert(collection_name=collection_id, points=points[i : i + 100])


def _build_sparse_vector(text: str) -> tuple[list[int], list[float]]:
    """Build a simple sparse vector from term frequencies."""
    tokens = re.findall(r"\w+", text.lower())
    freq: dict[int, float] = {}
    for token in tokens:
        # not hash(): it is salted per process, so stored vectors would stop matching queries
        h = zlib.crc32(token.encode()) % 50000
        freq[h] = freq.get(h, 0) + 1.0
    indices = sorted(freq.keys())
    values = [freq[i] for i in indices]
    return indices, values


async def hybrid_search(
    query: str,
    query_embedding: list[float],
    collection_id: str,
    top_k: int = 20,
    document_ids: list[str] | None = None,
) -> list[RetrievedChunk]:
    """Hybrid search: dense + sparse with Reciprocal Rank Fusion."""
    client = await get_client()

    sparse_indices, sparse_values = _build_sparse_vector(query)

    # search the small chunks only, their larger parents are added after ranking
    only = models.Filter(
        must_not=[models.IsNullCondition(is_null=models.PayloadField(key="parent_id"))],
        must=[
            models.FieldCondition(key="document_id", match=models.MatchAny(any=document_ids))
        ] if document_ids else None,
    )

    # prefetch both dense and sparse results
    results = await client.query_points(
        collection_name=collection_id,
        prefetch=[
            models.Prefetch(
                query=query_embedding,
                using="dense",
                filter=only,
                limit=top_k,
            ),
            models.Prefetch(
                query=models.SparseVector(indices=sparse_indices, values=sparse_values),
                using="sparse",
                filter=only,
                limit=top_k,
            ),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=top_k,
    )

    retrieved: list[RetrievedChunk] = []
    for point in results.points:
        payload = point.payload or {}
        chunk = Chunk(
            id=point.id,
            document_id=payload.get("document_id", ""),
            collection_id=payload.get("collection_id", collection_id),
            content=payload.get("content", ""),
            chunk_index=payload.get("chunk_index", 0),
            start_char=payload.get("start_char", 0),
            end_char=payload.get("end_char", 0),
            parent_id=payload.get("parent_id"),
            metadata={k: v for k, v in payload.items() if k not in {
                "document_id", "collection_id", "content",
                "chunk_index", "start_char", "end_char", "parent_id",
            }},
        )
        retrieved.append(
            RetrievedChunk(chunk=chunk, score=point.score or 0.0, retrieval_method="hybrid")
        )

    return retrieved


async def delete_document_vectors(collection_id: str, document_id: str) -> None:
    client = await get_client()
    if not await client.collection_exists(collection_id):
        return
    match = models.FieldCondition(key="document_id", match=models.MatchValue(value=document_id))
    await client.delete(
        collection_name=collection_id,
        points_selector=models.FilterSelector(filter=models.Filter(must=[match])),
    )


async def delete_collection_vectors(collection_id: str) -> None:
    client = await get_client()
    if await client.collection_exists(collection_id):
        await client.delete_collection(collection_id)


async def collection_exists(collection_id: str) -> bool:
    return await (await get_client()).collection_exists(collection_id)


async def get_point_by_id(collection_id: str, point_id: str) -> str | None:
    client = await get_client()
    try:
        points = await client.retrieve(collection_name=collection_id, ids=[point_id])
        if points:
            return (points[0].payload or {}).get("content")
    except Exception:
        log.exception("Could not load parent chunk %s", point_id)
    return None
