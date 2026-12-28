"""Retrieval orchestrator — hybrid search + HyDE + corrective RAG + multi-hop + MMR."""

from __future__ import annotations

import logging

import numpy as np

from app.config import settings
from app.core.rag.embeddings import get_embedding_provider
from app.core.rag.reranker import rerank
from app.core.vectorstore.qdrant import collection_exists, get_point_by_id, hybrid_search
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
    elif route == QueryRoute.MULTI_HOP:
        chunks = await _retrieve_multi_hop(query, collection_id, provider)
    else:
        query_embedding = await provider.embed_query(query)
        chunks = await hybrid_search(
            query=query, query_embedding=query_embedding,
            collection_id=collection_id, top_k=settings.retrieval_top_k,
        )

    if not chunks:
        return []

    top_n = settings.rerank_top_n
    if route in (QueryRoute.COMPLEX, QueryRoute.MULTI_HOP):
        top_n = min(top_n * 2, settings.retrieval_top_k)

    reranked = await rerank(query, chunks, top_n=top_n)

    if reranked and reranked[0].score < settings.similarity_threshold:
        corrected = await _corrective_retrieve(query, collection_id, provider)
        if corrected and corrected[0].score > reranked[0].score:
            reranked = corrected

    reranked = await _resolve_parents(reranked, collection_id)
    reranked = await _mmr_filter(reranked, provider)

    return reranked


async def _retrieve_with_hyde(query: str, collection_id: str, provider) -> list[RetrievedChunk]:
    hypothetical = await _generate_hypothetical(query)
    hypo_embedding = await provider.embed_query(hypothetical)
    return await hybrid_search(
        query=query, query_embedding=hypo_embedding,
        collection_id=collection_id, top_k=settings.retrieval_top_k,
    )


async def _retrieve_multi_hop(query: str, collection_id: str, provider) -> list[RetrievedChunk]:
    sub_queries = await _decompose_query(query)
    all_chunks: dict[str, RetrievedChunk] = {}
    for sq in sub_queries:
        emb = await provider.embed_query(sq)
        results = await hybrid_search(
            query=sq, query_embedding=emb,
            collection_id=collection_id, top_k=settings.retrieval_top_k // 2,
        )
        for rc in results:
            if rc.chunk.id not in all_chunks or rc.score > all_chunks[rc.chunk.id].score:
                all_chunks[rc.chunk.id] = rc
    return list(all_chunks.values())


async def _decompose_query(query: str) -> list[str]:
    prompt = (
        "Break this complex question into 2-3 simpler sub-questions that together "
        "cover the full question. Output one sub-question per line, nothing else.\n\n"
        f"Question: {query}\n\nSub-questions:"
    )
    try:
        if settings.llm_provider == "openai":
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            resp = await client.chat.completions.create(
                model=settings.llm_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
            )
            text = resp.choices[0].message.content or query
            subs = [line.strip().lstrip("0123456789.-) ") for line in text.strip().splitlines() if line.strip()]
            return subs[:3] if subs else [query]
    except Exception:
        log.exception("LLM query decomposition failed, splitting on punctuation")
    parts = query.replace("?", "?\n").split("\n")
    return [p.strip() for p in parts if len(p.strip()) > 10][:3] or [query]


async def _resolve_parents(chunks: list[RetrievedChunk], collection_id: str) -> list[RetrievedChunk]:
    for rc in chunks:
        if rc.chunk.parent_id:
            parent_content = await get_point_by_id(collection_id, rc.chunk.parent_id)
            if parent_content:
                rc.chunk.content = parent_content
                rc.retrieval_method = "parent_child"
    return chunks


async def _mmr_filter(chunks: list[RetrievedChunk], provider) -> list[RetrievedChunk]:
    if len(chunks) <= 2:
        return chunks

    lam = settings.mmr_lambda
    embeddings = await provider.embed([c.chunk.content for c in chunks])
    emb_array = np.array(embeddings)

    selected = [0]
    remaining = list(range(1, len(chunks)))

    while remaining and len(selected) < len(chunks):
        best_idx = -1
        best_score = -float("inf")
        for i in remaining:
            relevance = chunks[i].score
            max_sim = max(
                float(np.dot(emb_array[i], emb_array[j]) / (
                    np.linalg.norm(emb_array[i]) * np.linalg.norm(emb_array[j]) + 1e-9
                ))
                for j in selected
            )
            mmr = lam * relevance - (1 - lam) * max_sim
            if mmr > best_score:
                best_score = mmr
                best_idx = i
        selected.append(best_idx)
        remaining.remove(best_idx)

    return [chunks[i] for i in selected]


async def _generate_hypothetical(query: str) -> str:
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
    rewritten = await _rewrite_query(query)
    log.info("Corrective RAG: '%s' → '%s'", query, rewritten)
    embedding = await provider.embed_query(rewritten)
    chunks = await hybrid_search(
        query=rewritten, query_embedding=embedding,
        collection_id=collection_id, top_k=settings.retrieval_top_k,
    )
    return await rerank(query, chunks, top_n=settings.rerank_top_n)


async def _rewrite_query(query: str) -> str:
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
    return f"{query} definition explanation details"
