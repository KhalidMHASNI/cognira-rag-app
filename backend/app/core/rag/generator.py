"""LLM generation — streaming responses with inline citations."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from app.config import settings
from app.models.schemas import RetrievedChunk, Source

SYSTEM_PROMPT = """You are Cognira, an intelligent assistant that answers questions based on the provided document context. Follow these rules:

1. Answer ONLY from the provided context. If the context doesn't contain the answer, say so clearly.
2. Cite your sources using [1], [2], etc. matching the source numbers provided.
3. Be precise and concise. Prefer direct quotes when accuracy matters.
4. If multiple sources agree, synthesize them and cite all relevant sources.
5. Never fabricate information not present in the context."""


def _build_context_prompt(query: str, chunks: list[RetrievedChunk]) -> str:
    context_parts = []
    for i, rc in enumerate(chunks, 1):
        meta = rc.chunk.metadata
        filename = meta.get("filename", "unknown")
        page = meta.get("page", "")
        page_str = f" (page {page})" if page else ""
        context_parts.append(f"[{i}] {filename}{page_str}:\n{rc.chunk.content}")

    context = "\n\n".join(context_parts)
    return f"Context:\n{context}\n\nQuestion: {query}"


def _build_sources(chunks: list[RetrievedChunk]) -> list[Source]:
    sources = []
    for rc in chunks:
        meta = rc.chunk.metadata
        sources.append(Source(
            document_id=rc.chunk.document_id,
            filename=meta.get("filename", "unknown"),
            chunk_id=rc.chunk.id,
            content=rc.chunk.content[:200],
            score=rc.score,
            page=meta.get("page"),
        ))
    return sources


async def generate_stream(
    query: str,
    chunks: list[RetrievedChunk],
) -> AsyncGenerator[str, None]:
    """Stream LLM response token-by-token."""
    user_prompt = _build_context_prompt(query, chunks)

    if settings.llm_provider == "openai":
        async for token in _stream_openai(user_prompt):
            yield token
    elif settings.llm_provider == "anthropic":
        async for token in _stream_anthropic(user_prompt):
            yield token
    elif settings.llm_provider == "ollama":
        async for token in _stream_ollama(user_prompt):
            yield token


async def generate(query: str, chunks: list[RetrievedChunk]) -> str:
    """Non-streaming generation, returns full response."""
    tokens = []
    async for token in generate_stream(query, chunks):
        tokens.append(token)
    return "".join(tokens)


async def _stream_openai(user_prompt: str) -> AsyncGenerator[str, None]:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    stream = await client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        stream=True,
    )
    async for chunk in stream:
        delta = chunk.choices[0].delta
        if delta.content:
            yield delta.content


async def _stream_anthropic(user_prompt: str) -> AsyncGenerator[str, None]:
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    async with client.messages.stream(
        model=settings.llm_model,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    ) as stream:
        async for text in stream.text_stream:
            yield text


async def _stream_ollama(user_prompt: str) -> AsyncGenerator[str, None]:
    import httpx

    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            f"{settings.ollama_base_url}/api/chat",
            json={
                "model": settings.llm_model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": True,
            },
            timeout=120.0,
        ) as resp:
            import json
            async for line in resp.aiter_lines():
                if line:
                    data = json.loads(line)
                    content = data.get("message", {}).get("content", "")
                    if content:
                        yield content
