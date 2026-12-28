"""One door to the language model: Ollama, any OpenAI style server, OpenAI or Anthropic."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator, AsyncIterable

from app.config import settings


async def stream(messages: list[dict], max_tokens: int = 4096) -> AsyncGenerator[str, None]:
    """Yield the reply as it is written, without the notes of a reasoning model."""
    provider = {"openai": _openai, "anthropic": _anthropic, "ollama": _ollama}.get(
        settings.llm_provider
    )
    if not provider:
        raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
    async for text in _without_thinking(provider(messages, max_tokens)):
        yield text


async def complete(prompt: str, max_tokens: int = 200) -> str:
    parts = [t async for t in stream([{"role": "user", "content": prompt}], max_tokens)]
    return "".join(parts).strip()


async def _without_thinking(tokens: AsyncIterable[str]) -> AsyncGenerator[str, None]:
    """Drop a leading <think>...</think> block, which some servers leave in the text."""
    opening, closing = "<think>", "</think>"
    held = ""
    passing = False
    async for token in tokens:
        if passing:
            yield token
            continue
        held += token
        start = held.lstrip()
        if start.startswith(opening):
            if closing in start:
                passing = True
                held = start.split(closing, 1)[1].lstrip()
        elif not opening.startswith(start):
            passing = True
        if passing and held:
            yield held
            held = ""
    if not passing and held and not held.lstrip().startswith(opening):
        yield held


async def _openai(messages: list[dict], max_tokens: int) -> AsyncGenerator[str, None]:
    from openai import AsyncOpenAI

    async with AsyncOpenAI(
        api_key=settings.openai_api_key or "not-needed",
        base_url=settings.openai_base_url or None,
    ) as client:
        reply = await client.chat.completions.create(
            model=settings.llm_model, messages=messages, max_tokens=max_tokens, stream=True
        )
        async for chunk in reply:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


async def _anthropic(messages: list[dict], max_tokens: int) -> AsyncGenerator[str, None]:
    from anthropic import AsyncAnthropic

    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    async with (
        AsyncAnthropic(api_key=settings.anthropic_api_key) as client,
        client.messages.stream(
            model=settings.llm_model,
            max_tokens=max_tokens,
            messages=[m for m in messages if m["role"] != "system"],
            **({"system": system} if system else {}),
        ) as reply,
    ):
        async for text in reply.text_stream:
            yield text


async def _ollama(messages: list[dict], max_tokens: int) -> AsyncGenerator[str, None]:
    import httpx

    body = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": True,
        "options": {"num_ctx": settings.ollama_context, "num_predict": max_tokens},
    }
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    async with (
        httpx.AsyncClient(timeout=300.0) as client,
        client.stream("POST", url, json=body) as reply,
    ):
        reply.raise_for_status()
        async for line in reply.aiter_lines():
            if not line:
                continue
            data = json.loads(line)
            if data.get("error"):
                raise RuntimeError(data["error"])
            if text := data.get("message", {}).get("content"):
                yield text
