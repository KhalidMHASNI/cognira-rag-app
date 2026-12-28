"""LLM generation — streaming responses with inline citations."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from app.core import llm
from app.models.schemas import ChatMessage, RetrievedChunk, Source

SYSTEM_PROMPT = """You are Cognira (بصيرة), an intelligent assistant that answers questions based on the provided document context. Follow these rules:

1. Answer ONLY from the provided context. If the context doesn't contain the answer, say so clearly.
2. Cite your sources using [1], [2], etc. matching the source numbers provided.
3. Be precise and concise. Prefer direct quotes when accuracy matters.
4. If multiple sources agree, synthesize them and cite all relevant sources.
5. Never fabricate information not present in the context."""

NO_CONTEXT_RESPONSE = "I couldn't find relevant information in the uploaded documents to answer this question. Try uploading more documents or rephrasing your query."


def _build_context_prompt(query: str, chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return f"No relevant context was found.\n\nQuestion: {query}"

    context_parts = []
    for i, rc in enumerate(chunks, 1):
        meta = rc.chunk.metadata
        filename = meta.get("filename", "unknown")
        page = meta.get("page", "")
        page_str = f" (page {page})" if page else ""
        context_parts.append(f"[{i}] {filename}{page_str}:\n{rc.chunk.content}")

    context = "\n\n".join(context_parts)
    return f"Context:\n{context}\n\nQuestion: {query}"


def _build_messages(
    query: str,
    chunks: list[RetrievedChunk],
    history: list[ChatMessage] | None = None,
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]

    if history:
        for msg in history[-6:]:
            messages.append({"role": msg.role, "content": msg.content})

    user_prompt = _build_context_prompt(query, chunks)
    messages.append({"role": "user", "content": user_prompt})
    return messages


def build_sources(chunks: list[RetrievedChunk]) -> list[Source]:
    sources = []
    for rc in chunks:
        meta = rc.chunk.metadata
        sources.append(Source(
            document_id=rc.chunk.document_id,
            filename=meta.get("filename", "unknown"),
            chunk_id=rc.chunk.id,
            content=meta.get("quote", rc.chunk.content)[:600],
            score=rc.score,
            page=meta.get("page"),
        ))
    return sources


async def generate_stream(
    query: str,
    chunks: list[RetrievedChunk],
    history: list[ChatMessage] | None = None,
) -> AsyncGenerator[str, None]:
    if not chunks:
        yield NO_CONTEXT_RESPONSE
        return

    messages = _build_messages(query, chunks, history)

    async for token in llm.stream(messages):
        yield token
