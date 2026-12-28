"""Cross-encoder reranking — re-scores retrieved chunks for precision."""

from __future__ import annotations

import asyncio

from app.config import settings
from app.models.schemas import RetrievedChunk

_model = None


def _get_cross_encoder():
    global _model
    if _model is None:
        from sentence_transformers import CrossEncoder
        _model = CrossEncoder(settings.rerank_model, max_length=512)
    return _model


async def rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_n: int = 5,
) -> list[RetrievedChunk]:
    if not chunks:
        return []

    # in a thread: scoring takes seconds and would block every other request
    pairs = [(query, c.chunk.content) for c in chunks]
    scores = await asyncio.to_thread(lambda: _get_cross_encoder().predict(pairs))

    for chunk, score in zip(chunks, scores, strict=True):
        chunk.score = float(score)

    ranked = sorted(chunks, key=lambda c: c.score, reverse=True)
    return ranked[:top_n]
