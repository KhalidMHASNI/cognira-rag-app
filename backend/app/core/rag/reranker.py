"""Cross-encoder reranking — re-scores retrieved chunks for precision."""

from __future__ import annotations

from app.models.schemas import RetrievedChunk

_model = None


def _get_cross_encoder():
    global _model
    if _model is None:
        from sentence_transformers import CrossEncoder
        _model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-12-v2", max_length=512)
    return _model


async def rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_n: int = 5,
) -> list[RetrievedChunk]:
    if not chunks:
        return []

    model = _get_cross_encoder()
    pairs = [(query, c.chunk.content) for c in chunks]
    scores = model.predict(pairs)

    for chunk, score in zip(chunks, scores):
        chunk.score = float(score)

    ranked = sorted(chunks, key=lambda c: c.score, reverse=True)
    return ranked[:top_n]
