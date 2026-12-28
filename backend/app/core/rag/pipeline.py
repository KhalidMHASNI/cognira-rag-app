"""RAG pipeline orchestrator: ties together routing, retrieval, and generation."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from app.core.rag.compare import compare, find_passages
from app.core.rag.generator import build_sources, generate_stream
from app.core.rag.retriever import retrieve
from app.core.rag.router import route_query
from app.models.schemas import ChatRequest, ChatResponse, DocumentRef, Source


async def query_stream(
    request: ChatRequest, documents: list[DocumentRef] | None = None
) -> AsyncGenerator[dict, None]:
    """documents: the ones picked by the user, already checked. Empty means the collection."""
    if request.mode == "compare" and documents:
        passages = await find_passages(request.collection_id, documents, request.focus)
        chunks = [rc for doc in documents for rc in passages[doc.id]]
        yield _sources_event(chunks)
        yield {"type": "route", "data": "compare"}
        yield {"type": "token", "data": await compare(documents, passages, request.focus)}
        return

    route = await route_query(request.query)
    chunks = await retrieve(
        query=request.query,
        collection_id=request.collection_id,
        route=route,
        document_ids=[doc.id for doc in documents or []],
    )
    yield _sources_event(chunks)
    yield {"type": "route", "data": route.value}

    async for token in generate_stream(request.query, chunks, history=request.history):
        yield {"type": "token", "data": token}


def _sources_event(chunks) -> dict:
    return {"type": "sources", "data": [s.model_dump() for s in build_sources(chunks)]}


async def query(request: ChatRequest, documents: list[DocumentRef] | None = None) -> ChatResponse:
    response = ChatResponse(
        answer="", sources=[], conversation_id=request.conversation_id or str(uuid.uuid4())
    )
    async for event in query_stream(request, documents):
        if event["type"] == "sources":
            response.sources = [Source(**s) for s in event["data"]]
        elif event["type"] == "route":
            response.retrieval_strategy = event["data"]
        else:
            response.answer += event["data"]
    return response
