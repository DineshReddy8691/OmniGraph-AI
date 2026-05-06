"""Async RAGAS evaluation runner. Scores are stored in PostgreSQL.

On Python 3.14 the combination of asyncio.run() / new_event_loop() in
worker threads and RAGAS's internal use of asyncio.timeout() causes
RuntimeError: "Timeout should be used inside a task".

Fix: await RAGAS coroutines directly on the main event loop (FastAPI
already runs inside a task), so asyncio.timeout() works correctly.
"""
import asyncio
from typing import Any
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def _score_metric(metric, sample) -> float:
    """Await a single RAGAS metric score. Returns 0.0 on any failure."""
    try:
        score = await metric.single_turn_ascore(sample)
        return float(score) if score is not None else 0.0
    except Exception as exc:
        logger.warning("RAGAS metric %s failed: %s", type(metric).__name__, exc)
        return 0.0


async def evaluate_async(
    question: str,
    answer: str,
    contexts: list[str],
) -> dict[str, float]:
    """Run RAGAS evaluation coroutines on the current event loop."""
    try:
        from ragas import SingleTurnSample
        from ragas.metrics import Faithfulness, AnswerRelevancy, LLMContextPrecisionWithoutReference
        from ragas.llms import LangchainLLMWrapper
        from langchain_groq import ChatGroq
        from backend.config import settings

        llm = ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key)
        wrapped_llm = LangchainLLMWrapper(llm)

        sample = SingleTurnSample(
            user_input=question,
            response=answer,
            retrieved_contexts=contexts if contexts else ["No context available"],
        )

        faithfulness_metric = Faithfulness(llm=wrapped_llm)
        relevancy_metric = AnswerRelevancy(llm=wrapped_llm)
        precision_metric = LLMContextPrecisionWithoutReference(llm=wrapped_llm)

        # Run all three concurrently — they're independent LLM calls
        faith, relevancy, precision = await asyncio.gather(
            _score_metric(faithfulness_metric, sample),
            _score_metric(relevancy_metric, sample),
            _score_metric(precision_metric, sample),
        )

        return {
            "faithfulness": faith,
            "answer_relevancy": relevancy,
            "context_precision": precision,
        }

    except Exception as exc:
        logger.warning("RAGAS evaluation failed: %s", exc)
        return {
            "faithfulness": 0.0,
            "answer_relevancy": 0.0,
            "context_precision": 0.0,
        }


async def evaluate_and_store(
    query_log_id: str,
    question: str,
    answer: str,
    contexts: list[str],
    db_session: Any,
) -> dict[str, float]:
    from backend.database.crud import create_evaluation

    scores = await evaluate_async(question, answer, contexts)
    logger.info(
        "RAGAS scores for log_id=%s: faith=%.3f relevancy=%.3f precision=%.3f",
        query_log_id,
        scores["faithfulness"],
        scores["answer_relevancy"],
        scores["context_precision"],
    )

    await create_evaluation(
        db_session,
        {
            "query_log_id": query_log_id,
            "faithfulness": scores["faithfulness"],
            "answer_relevancy": scores["answer_relevancy"],
            "context_precision": scores["context_precision"],
            "raw_scores": scores,
        },
    )
    return scores
