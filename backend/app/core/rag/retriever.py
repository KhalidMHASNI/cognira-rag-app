"""Retrieval orchestrator — hybrid search + HyDE + corrective RAG + multi-hop + MMR."""

from __future__ import annotations

import logging

import numpy as np

from app.config import settings
from app.core import llm
from app.core.rag.embeddings import get_embedding_provider
from app.core.rag.reranker import rerank
from app.core.vectorstore.qdrant import collection_exists, get_point_by_id, hybrid_search
from app.models.schemas import QueryRoute, RetrievedChunk

log = logging.getLogger(__name__)


async def retrieve(
    query: str,
    collection_id: str,
    route: QueryRoute = QueryRoute.SIMPLE,
    document_ids: list[str] | None = None,
) -> list[RetrievedChunk]:
    if not await collection_exists(collection_id):
        return []

    provider = get_embedding_provider()

    if route == QueryRoute.HYDE:
        chunks = await _retrieve_with_hyde(query, collection_id, provider, document_ids)
    elif route == QueryRoute.MULTI_HOP:
        chunks = await _retrieve_multi_hop(query, collection_id, provider, document_ids)
    else:
        query_embedding = await provider.embed_query(query)
        chunks = await hybrid_search(
            query=query, query_embedding=query_embedding,
            collection_id=collection_id, top_k=settings.retrieval_top_k,
            document_ids=document_ids,
        )

    if not chunks:
        return []

    top_n = settings.rerank_top_n
    if route in (QueryRoute.COMPLEX, QueryRoute.MULTI_HOP):
        top_n = min(top_n * 2, settings.retrieval_top_k)

    reranked = await rerank(query, chunks, top_n=top_n)

    if reranked and reranked[0].score < settings.similarity_threshold:
        corrected = await _corrective_retrieve(query, collection_id, provider, document_ids)
        if corrected and corrected[0].score > reranked[0].score:
            reranked = corrected

    reranked = await _resolve_parents(reranked, collection_id)
    reranked = await _mmr_filter(reranked, provider)

    return reranked


async def _retrieve_with_hyde(
    query: str, collection_id: str, provider, document_ids: list[str] | None
) -> list[RetrievedChunk]:
    hypothetical = await _generate_hypothetical(query)
    hypo_embedding = await provider.embed_query(hypothetical)
    return await hybrid_search(
        query=query, query_embedding=hypo_embedding,
        collection_id=collection_id, top_k=settings.retrieval_top_k,
        document_ids=document_ids,
    )


async def _retrieve_multi_hop(
    query: str, collection_id: str, provider, document_ids: list[str] | None
) -> list[RetrievedChunk]:
    sub_queries = await _decompose_query(query)
    all_chunks: dict[str, RetrievedChunk] = {}
    for sq in sub_queries:
        emb = await provider.embed_query(sq)
        results = await hybrid_search(
            query=sq, query_embedding=emb,
            collection_id=collection_id, top_k=settings.retrieval_top_k // 2,
            document_ids=document_ids,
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
        text = await llm.complete(prompt)
        subs = [line.strip().lstrip("0123456789.-) ") for line in text.splitlines() if line.strip()]
        if subs:
            return subs[:3]
    except Exception:
        log.exception("LLM query decomposition failed, splitting on punctuation")
    parts = query.replace("?", "?\n").split("\n")
    return [p.strip() for p in parts if len(p.strip()) > 10][:3] or [query]


async def _resolve_parents(chunks: list[RetrievedChunk], collection_id: str) -> list[RetrievedChunk]:
    """Give the model the wider passage, and keep the matching part as the quote to show."""
    resolved = []
    seen: set[str] = set()
    for rc in chunks:
        parent_id = rc.chunk.parent_id
        if parent_id:
            if parent_id in seen:
                continue
            seen.add(parent_id)
            parent_content = await get_point_by_id(collection_id, parent_id)
            if parent_content:
                rc.chunk.metadata["quote"] = rc.chunk.content
                rc.chunk.content = parent_content
                rc.retrieval_method = "parent_child"
        resolved.append(rc)
    return resolved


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
    try:
        return await llm.complete(prompt) or query
    except Exception:
        log.exception("Writing a hypothetical answer failed, searching with the question")
        return query


async def _corrective_retrieve(
    query: str, collection_id: str, provider, document_ids: list[str] | None
) -> list[RetrievedChunk]:
    rewritten = await _rewrite_query(query)
    embedding = await provider.embed_query(rewritten)
    chunks = await hybrid_search(
        query=rewritten, query_embedding=embedding,
        collection_id=collection_id, top_k=settings.retrieval_top_k,
        document_ids=document_ids,
    )
    return await rerank(query, chunks, top_n=settings.rerank_top_n)


async def _rewrite_query(query: str) -> str:
    prompt = (
        "Rewrite this search query to be more specific and likely to match "
        "relevant document passages. Output only the rewritten query.\n\n"
        f"Original: {query}\n\nRewritten:"
    )
    try:
        return await llm.complete(prompt, max_tokens=100) or query
    except Exception:
        log.exception("Rewriting the query failed, searching with the original")
        return query
