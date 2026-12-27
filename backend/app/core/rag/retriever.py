"""Retrieval orchestrator — hybrid search + HyDE + corrective RAG."""

from __future__ import annotations

from app.config import settings
from app.core.rag.embeddings import get_embedding_provider
from app.core.rag.reranker import rerank
from app.core.vectorstore.qdrant import hybrid_search
from app.models.schemas import QueryRoute, RetrievedChunk


async def retrieve(
    query: str,
    collection_id: str,
    route: QueryRoute = QueryRoute.SIMPLE,
) -> list[RetrievedChunk]:
    provider = get_embedding_provider()

    if route == QueryRoute.HYDE:
        chunks = await _retrieve_with_hyde(query, collection_id, provider)
    else:
        query_embedding = await provider.embed_query(query)
        chunks = await hybrid_search(
            query=query,
            query_embedding=query_embedding,
            collection_id=collection_id,
            top_k=settings.retrieval_top_k,
        )

    top_n = settings.rerank_top_n
    if route == QueryRoute.COMPLEX:
        top_n = min(top_n * 2, settings.retrieval_top_k)

    reranked = await rerank(query, chunks, top_n=top_n)

    # corrective RAG: if best score is too low, try query rewriting
    if reranked and reranked[0].score < settings.similarity_threshold:
        reranked = await _corrective_retrieve(query, collection_id, provider)

    return reranked


async def _retrieve_with_hyde(
    query: str,
    collection_id: str,
    provider,
) -> list[RetrievedChunk]:
    """HyDE: generate a hypothetical answer, embed it, search with that embedding."""
    from app.core.rag.generator import generate

    # generate a hypothetical document that would answer the query
    hyde_prompt_chunks: list[RetrievedChunk] = []
    # we pass empty chunks so the generator writes a hypothetical answer
    from app.models.schemas import Chunk
    fake_chunk = RetrievedChunk(
        chunk=Chunk(
            id="hyde",
            document_id="hyde",
            collection_id=collection_id,
            content=f"Write a detailed paragraph answering: {query}",
        ),
        score=1.0,
        retrieval_method="hyde",
    )
    hypothetical = await generate(
        f"Write a detailed paragraph that answers this question: {query}",
        [fake_chunk],
    )

    hypo_embedding = await provider.embed_query(hypothetical)
    return await hybrid_search(
        query=query,
        query_embedding=hypo_embedding,
        collection_id=collection_id,
        top_k=settings.retrieval_top_k,
    )


async def _corrective_retrieve(
    query: str,
    collection_id: str,
    provider,
) -> list[RetrievedChunk]:
    """Corrective RAG: rewrite the query and try again."""
    rewritten = f"Find information about: {query}. Key terms: {' '.join(query.split()[:5])}"
    embedding = await provider.embed_query(rewritten)
    chunks = await hybrid_search(
        query=rewritten,
        query_embedding=embedding,
        collection_id=collection_id,
        top_k=settings.retrieval_top_k,
    )
    return await rerank(query, chunks, top_n=settings.rerank_top_n)
