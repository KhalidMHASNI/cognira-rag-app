"""RAGAS-inspired evaluation metrics for RAG pipeline quality."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.config import settings

log = logging.getLogger(__name__)


@dataclass
class EvalResult:
    query: str
    answer: str
    contexts: list[str]
    ground_truth: str = ""
    faithfulness: float = 0.0
    answer_relevancy: float = 0.0
    context_precision: float = 0.0
    context_recall: float = 0.0

    @property
    def overall(self) -> float:
        scores = [self.faithfulness, self.answer_relevancy, self.context_precision]
        if self.ground_truth:
            scores.append(self.context_recall)
        return sum(scores) / len(scores) if scores else 0.0


@dataclass
class EvalReport:
    results: list[EvalResult] = field(default_factory=list)

    @property
    def avg_faithfulness(self) -> float:
        return _avg([r.faithfulness for r in self.results])

    @property
    def avg_relevancy(self) -> float:
        return _avg([r.answer_relevancy for r in self.results])

    @property
    def avg_precision(self) -> float:
        return _avg([r.context_precision for r in self.results])

    @property
    def avg_overall(self) -> float:
        return _avg([r.overall for r in self.results])

    def to_dict(self) -> dict:
        return {
            "num_queries": len(self.results),
            "avg_faithfulness": round(self.avg_faithfulness, 3),
            "avg_answer_relevancy": round(self.avg_relevancy, 3),
            "avg_context_precision": round(self.avg_precision, 3),
            "avg_overall": round(self.avg_overall, 3),
            "results": [
                {
                    "query": r.query,
                    "faithfulness": round(r.faithfulness, 3),
                    "answer_relevancy": round(r.answer_relevancy, 3),
                    "context_precision": round(r.context_precision, 3),
                    "overall": round(r.overall, 3),
                }
                for r in self.results
            ],
        }


def _avg(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


async def evaluate_faithfulness(answer: str, contexts: list[str]) -> float:
    """Score 0-1: is the answer supported by the retrieved contexts?"""
    if not contexts or not answer:
        return 0.0

    context_text = "\n\n".join(contexts)
    prompt = (
        "Given the context and answer below, rate from 0.0 to 1.0 how much "
        "of the answer is supported by the context. Output only the number.\n\n"
        f"Context:\n{context_text[:3000]}\n\nAnswer:\n{answer[:1000]}\n\nScore:"
    )
    return await _llm_score(prompt)


async def evaluate_answer_relevancy(query: str, answer: str) -> float:
    """Score 0-1: does the answer address the question?"""
    if not answer:
        return 0.0
    prompt = (
        "Rate from 0.0 to 1.0 how well this answer addresses the question. "
        "Output only the number.\n\n"
        f"Question: {query}\n\nAnswer: {answer[:1000]}\n\nScore:"
    )
    return await _llm_score(prompt)


async def evaluate_context_precision(query: str, contexts: list[str]) -> float:
    """Score 0-1: are the retrieved contexts relevant to the query?"""
    if not contexts:
        return 0.0
    context_text = "\n---\n".join(c[:500] for c in contexts[:5])
    prompt = (
        "Given the question and retrieved passages, rate from 0.0 to 1.0 "
        "what fraction of the passages are relevant. Output only the number.\n\n"
        f"Question: {query}\n\nPassages:\n{context_text}\n\nScore:"
    )
    return await _llm_score(prompt)


async def _llm_score(prompt: str) -> float:
    try:
        if settings.llm_provider == "openai":
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            resp = await client.chat.completions.create(
                model=settings.llm_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=10,
            )
            text = (resp.choices[0].message.content or "0").strip()
            return max(0.0, min(1.0, float(text)))
    except Exception:
        log.exception("LLM scoring failed, using the neutral score 0.5")
    return 0.5
