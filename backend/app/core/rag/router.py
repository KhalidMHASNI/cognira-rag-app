"""Agentic query routing — classifies queries to pick the optimal retrieval strategy."""

from __future__ import annotations

from app.models.schemas import QueryRoute


async def route_query(query: str, llm_fn=None) -> QueryRoute:
    """Classify query complexity to pick retrieval strategy.

    - SIMPLE: factual lookup, keyword-matchable → standard hybrid search
    - COMPLEX: multi-hop reasoning, needs synthesis → hybrid + reranking + more context
    - HYDE: vocabulary mismatch likely → generate hypothetical doc, embed that instead
    """
    q = query.lower().strip()

    # heuristic routing (fast, no LLM call needed)
    if len(q.split()) <= 5:
        return QueryRoute.SIMPLE

    hyde_signals = ["how does", "explain", "what is the relationship", "compare", "why"]
    if any(q.startswith(s) for s in hyde_signals):
        return QueryRoute.HYDE

    complex_signals = [
        "step by step", "analyze", "evaluate", "what are the implications",
        "summarize all", "across all documents",
    ]
    if any(s in q for s in complex_signals):
        return QueryRoute.COMPLEX

    # LLM-based routing for ambiguous queries
    if llm_fn:
        prompt = (
            "Classify this query into one category:\n"
            "- SIMPLE: factual lookup or specific question\n"
            "- COMPLEX: needs multi-document synthesis or reasoning\n"
            "- HYDE: abstract question unlikely to match document vocabulary\n"
            f"\nQuery: {query}\n\nCategory (one word):"
        )
        result = await llm_fn(prompt)
        result = result.strip().upper()
        if result in {"SIMPLE", "COMPLEX", "HYDE"}:
            return QueryRoute(result.lower())

    return QueryRoute.SIMPLE
