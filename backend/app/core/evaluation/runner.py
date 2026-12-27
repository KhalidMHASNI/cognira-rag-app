"""Evaluation runner — runs a test set through the RAG pipeline and reports scores."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.evaluation.metrics import (
    EvalReport,
    EvalResult,
    evaluate_answer_relevancy,
    evaluate_context_precision,
    evaluate_faithfulness,
)
from app.core.rag.pipeline import query
from app.models.schemas import ChatRequest


async def run_evaluation(test_set_path: str, collection_id: str = "default") -> EvalReport:
    path = Path(test_set_path)
    if not path.exists():
        raise FileNotFoundError(f"Test set not found: {test_set_path}")

    test_cases = json.loads(path.read_text())
    report = EvalReport()

    for case in test_cases:
        q = case["query"]
        ground_truth = case.get("expected_answer", "")

        request = ChatRequest(query=q, collection_id=collection_id)
        response = await query(request)

        contexts = [s.content for s in response.sources]

        faithfulness = await evaluate_faithfulness(response.answer, contexts)
        relevancy = await evaluate_answer_relevancy(q, response.answer)
        precision = await evaluate_context_precision(q, contexts)

        result = EvalResult(
            query=q,
            answer=response.answer,
            contexts=contexts,
            ground_truth=ground_truth,
            faithfulness=faithfulness,
            answer_relevancy=relevancy,
            context_precision=precision,
        )
        report.results.append(result)

    return report
