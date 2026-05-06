import asyncio
import time
import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.agents.graph import run_pipeline
from backend.database.session import get_db
from backend.database.crud import create_query_log, upsert_cost_record, create_human_review
from backend.ml.cost_model import predict_cost
from backend.evaluation.ragas_evaluator import evaluate_and_store
from backend.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/query", tags=["query"])


class QueryRequest(BaseModel):
    query: str
    document_ids: list[str] | None = None
    stream: bool = False


class QueryResponse(BaseModel):
    query_id: str
    answer: str
    citations: list[str]
    sources: list[dict]
    cost_estimate: float
    tokens_used: int
    verification_status: bool
    verification_reason: str
    hitl_required: bool
    response_time_ms: int
    ragas_scores: dict | None = None


@router.post("", response_model=QueryResponse)
async def query_endpoint(
    request: QueryRequest,
    db: Session = Depends(get_db),
):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    query_id = str(uuid.uuid4())
    start_time = time.time()

    # Pre-predict cost
    predicted_cost = predict_cost(
        query=request.query,
        num_docs_retrieved=0,
        model_name="llama3-70b-8192",
        has_web_search=False,
    )

    logger.info("Processing query id=%s: %r", query_id, request.query[:60])

    try:
        result = await run_pipeline(
            query=request.query,
            document_ids=request.document_ids,
        )
    except Exception as exc:
        logger.error("Pipeline failed for query %s: %s", query_id, exc)
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(exc)}")

    elapsed_ms = int((time.time() - start_time) * 1000)

    log_data = {
        "id": query_id,
        "query": request.query,
        "answer": result.get("agent_response", ""),
        "citations": result.get("citations", []),
        "sources": result.get("sources", []),
        "cost_estimate": predicted_cost,
        "actual_cost": result.get("cost_estimate", 0.0),
        "tokens_used": result.get("tokens_used", 0),
        "verification_passed": result.get("verification_passed", False),
        "hitl_required": result.get("hitl_required", False),
        "needs_web_search": result.get("needs_web_search", False),
        "iteration_count": result.get("iteration_count", 0),
        "response_time_ms": elapsed_ms,
        "model_name": "llama-3.3-70b-versatile",
    }

    log = await create_query_log(db, log_data)
    await upsert_cost_record(
        db,
        datetime.utcnow(),
        result.get("cost_estimate", 0.0),
        result.get("tokens_used", 0),
    )

    if result.get("hitl_required"):
        await create_human_review(
            db,
            {
                "query_log_id": query_id,
                "status": "pending",
                "original_answer": result.get("agent_response", ""),
            },
        )

    # Commit all query log writes now (before RAGAS evaluation which uses same session)
    db.commit()

    # Async RAGAS evaluation (fire and forget with proper session)
    contexts = [s.get("text", "") for s in result.get("sources", [])[:5]]
    ragas_scores: dict | None = None
    try:
        ragas_scores = await evaluate_and_store(
            query_log_id=query_id,
            question=request.query,
            answer=result.get("agent_response", ""),
            contexts=contexts,
            db_session=db,
        )
    except Exception as exc:
        logger.warning("RAGAS evaluation skipped: %s", exc)

    return QueryResponse(
        query_id=query_id,
        answer=result.get("agent_response", ""),
        citations=result.get("citations", []),
        sources=result.get("sources", []),
        cost_estimate=predicted_cost,
        tokens_used=result.get("tokens_used", 0),
        verification_status=result.get("verification_passed", False),
        verification_reason=result.get("verification_reason", ""),
        hitl_required=result.get("hitl_required", False),
        response_time_ms=elapsed_ms,
        ragas_scores=ragas_scores,
    )


@router.get("/stream")
async def stream_query(
    query: str,
    document_ids: str | None = None,
):
    """SSE endpoint for streaming responses."""
    doc_ids = document_ids.split(",") if document_ids else None

    async def generate():
        yield "data: {\"type\": \"start\"}\n\n"
        try:
            result = await run_pipeline(query=query, document_ids=doc_ids)
            answer = result.get("agent_response", "")
            # Stream word by word
            for word in answer.split():
                import json

                yield f"data: {json.dumps({'type': 'token', 'content': word + ' '})}\n\n"
                await asyncio.sleep(0.02)

            import json

            yield f"data: {json.dumps({'type': 'done', 'result': {'answer': answer, 'sources': result.get('sources', [])}})}\n\n"
        except Exception as exc:
            import json

            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
