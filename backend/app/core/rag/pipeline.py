"""RAG pipeline orchestrator — ties together routing, retrieval, and generation."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from app.core.rag.generator import generate_stream, _build_sources
from app.core.rag.retriever import retrieve
from app.core.rag.router import route_query
from app.models.schemas import ChatRequest, ChatResponse, RetrievedChunk, Source


async def query_stream(
    request: ChatRequest,
) -> AsyncGenerator[dict, None]:
    """Full RAG pipeline with streaming output.

    Yields dicts: {"type": "sources", "data": [...]} then {"type": "token", "data": "..."}
    """
    route = await route_query(request.query)

    chunks = await retrieve(
        query=request.query,
        collection_id=request.collection_id,
        route=route,
    )

    sources = _build_sources(chunks)
    yield {"type": "sources", "data": [s.model_dump() for s in sources]}
    yield {"type": "route", "data": route.value}

    async for token in generate_stream(request.query, chunks):
        yield {"type": "token", "data": token}


async def query(request: ChatRequest) -> ChatResponse:
    """Full RAG pipeline, non-streaming."""
    route = await route_query(request.query)

    chunks = await retrieve(
        query=request.query,
        collection_id=request.collection_id,
        route=route,
    )

    sources = _build_sources(chunks)

    tokens: list[str] = []
    async for token in generate_stream(request.query, chunks):
        tokens.append(token)

    return ChatResponse(
        answer="".join(tokens),
        sources=sources,
        conversation_id=request.conversation_id or str(uuid.uuid4()),
        retrieval_strategy=route.value,
    )
