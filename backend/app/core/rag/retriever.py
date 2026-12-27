"""Retrieval orchestrator — hybrid search + HyDE + corrective RAG."""

from __future__ import annotations

import logging

from app.config import settings
from app.core.rag.embeddings import get_embedding_provider
from app.core.rag.reranker import rerank
from app.core.vectorstore.qdrant import collection_exists, hybrid_search
from app.models.schemas import QueryRoute, RetrievedChunk

log = logging.getLogger(__name__)


async def retrieve(
    query: str,
    collection_id: str,
    route: QueryRoute = QueryRoute.SIMPLE,
) -> list[RetrievedChunk]:
    if not await collection_exists(collection_id):
        return []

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

    if not chunks:
        return []

    top_n = settings.rerank_top_n
    if route == QueryRoute.COMPLEX:
        top_n = min(top_n * 2, settings.retrieval_top_k)

    reranked = await rerank(query, chunks, top_n=top_n)

    if reranked and reranked[0].score < settings.similarity_threshold:
        corrected = await _corrective_retrieve(query, collection_id, provider)
        if corrected and corrected[0].score > reranked[0].score:
            reranked = corrected

    return reranked


async def _retrieve_with_hyde(query: str, collection_id: str, provider) -> list[RetrievedChunk]:
    """HyDE: generate a hypothetical answer, embed it, search with that."""
    hypothetical = await _generate_hypothetical(query)
    hypo_embedding = await provider.embed_query(hypothetical)
    return await hybrid_search(
        query=query,
        query_embedding=hypo_embedding,
        collection_id=collection_id,
        top_k=settings.retrieval_top_k,
    )


async def _generate_hypothetical(query: str) -> str:
    """Lightweight LLM call to generate a hypothetical document for HyDE."""
    prompt = (
        "Write a short, detailed paragraph that directly answers this question. "
        "Write as if you are quoting from a reference document.\n\n"
        f"Question: {query}\n\nAnswer:"
    )
    if settings.llm_provider == "openai":
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
        )
        return resp.choices[0].message.content or query
    elif settings.llm_provider == "anthropic":
        from anthropic import AsyncAnthropic
        client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        resp = await client.messages.create(
            model=settings.llm_model, max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.content[0].text if resp.content else query
    elif settings.llm_provider == "ollama":
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{settings.ollama_base_url}/api/chat",
                json={"model": settings.llm_model, "messages": [{"role": "user", "content": prompt}], "stream": False},
                timeout=30.0,
            )
            return resp.json().get("message", {}).get("content", query)
    return query


async def _corrective_retrieve(query: str, collection_id: str, provider) -> list[RetrievedChunk]:
    """Corrective RAG: use LLM to rewrite the query, then re-retrieve."""
    rewritten = await _rewrite_query(query)
    log.info("Corrective RAG: '%s' → '%s'", query, rewritten)
    embedding = await provider.embed_query(rewritten)
    chunks = await hybrid_search(
        query=rewritten,
        query_embedding=embedding,
        collection_id=collection_id,
        top_k=settings.retrieval_top_k,
    )
    return await rerank(query, chunks, top_n=settings.rerank_top_n)


async def _rewrite_query(query: str) -> str:
    """Use LLM to rewrite a query for better retrieval."""
    prompt = (
        "Rewrite this search query to be more specific and likely to match "
        "relevant document passages. Output only the rewritten query.\n\n"
        f"Original: {query}\n\nRewritten:"
    )
    if settings.llm_provider == "openai":
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
        )
        return resp.choices[0].message.content or query
    # fallback: simple keyword expansion
    return f"{query} definition explanation details"
