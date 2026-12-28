"""Agentic query routing — classifies queries to pick the optimal retrieval strategy."""

from __future__ import annotations

import logging

from app.config import settings
from app.models.schemas import QueryRoute

log = logging.getLogger(__name__)


async def route_query(query: str) -> QueryRoute:
    q = query.lower().strip()
    words = q.split()

    if len(words) <= 5:
        return QueryRoute.SIMPLE

    multi_hop_signals = [
        "and also", "in addition", "furthermore",
        "first", "then", "both", "as well as",
    ]
    if sum(1 for s in multi_hop_signals if s in q) >= 2 or q.count("?") >= 2:
        return QueryRoute.MULTI_HOP

    hyde_signals = ["how does", "explain", "what is the relationship", "compare", "why"]
    if any(q.startswith(s) for s in hyde_signals):
        return QueryRoute.HYDE

    complex_signals = [
        "step by step", "analyze", "evaluate", "what are the implications",
        "summarize all", "across all documents",
    ]
    if any(s in q for s in complex_signals):
        return QueryRoute.COMPLEX

    if len(words) > 15:
        return await _llm_route(query)

    return QueryRoute.SIMPLE


async def _llm_route(query: str) -> QueryRoute:
    prompt = (
        "Classify this search query into exactly one category.\n"
        "SIMPLE: factual lookup or specific question\n"
        "COMPLEX: needs multi-document synthesis or reasoning\n"
        "HYDE: abstract question unlikely to match document vocabulary directly\n"
        "MULTI_HOP: compound question that should be decomposed into sub-queries\n"
        f"\nQuery: {query}\n\nCategory (one word):"
    )
    try:
        if settings.llm_provider == "openai":
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            resp = await client.chat.completions.create(
                model=settings.llm_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=10,
            )
            result = (resp.choices[0].message.content or "").strip().upper()
        else:
            return QueryRoute.COMPLEX
        if result in {"SIMPLE", "COMPLEX", "HYDE", "MULTI_HOP"}:
            return QueryRoute(result.lower())
    except Exception:
        log.exception("LLM routing failed, using the complex route")
    return QueryRoute.COMPLEX
