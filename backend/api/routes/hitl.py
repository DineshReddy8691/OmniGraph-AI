from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.database.session import get_db
from backend.database.crud import (
    list_pending_reviews,
    get_human_review_by_query,
    create_human_review,
    update_human_review,
    get_query_log,
)
from backend.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/review", tags=["hitl"])


class ApproveRequest(BaseModel):
    reviewer_notes: str | None = None


class CorrectRequest(BaseModel):
    corrected_answer: str
    reviewer_notes: str | None = None


@router.get("/pending")
async def get_pending_reviews(db: Session = Depends(get_db)):
    pending_logs = await list_pending_reviews(db)
    results = []
    for log in pending_logs:
        review = await get_human_review_by_query(db, log.id)
        results.append(
            {
                "query_log_id": log.id,
                "review_id": review.id if review else None,
                "query": log.query,
                "original_answer": log.answer,
                "sources": log.sources,
                "citations": log.citations,
                "cost_estimate": log.cost_estimate,
                "verification_passed": log.verification_passed,
                "created_at": log.created_at.isoformat() if log.created_at else None,
                "status": review.status if review else "pending",
            }
        )
    return results


@router.post("/{query_log_id}/approve")
async def approve_review(
    query_log_id: str,
    request: ApproveRequest,
    db: Session = Depends(get_db),
):
    log = await get_query_log(db, query_log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Query log not found")

    review = await get_human_review_by_query(db, query_log_id)
    if review:
        await update_human_review(
            db,
            review.id,
            {
                "status": "approved",
                "reviewer_notes": request.reviewer_notes,
                "reviewed_at": datetime.utcnow(),
            },
        )
    else:
        await create_human_review(
            db,
            {
                "query_log_id": query_log_id,
                "status": "approved",
                "original_answer": log.answer,
                "reviewer_notes": request.reviewer_notes,
                "reviewed_at": datetime.utcnow(),
            },
        )

    return {"status": "approved", "query_log_id": query_log_id}


@router.post("/{query_log_id}/correct")
async def correct_review(
    query_log_id: str,
    request: CorrectRequest,
    db: Session = Depends(get_db),
):
    log = await get_query_log(db, query_log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Query log not found")

    if not request.corrected_answer.strip():
        raise HTTPException(status_code=400, detail="Corrected answer cannot be empty")

    review = await get_human_review_by_query(db, query_log_id)
    if review:
        await update_human_review(
            db,
            review.id,
            {
                "status": "corrected",
                "original_answer": log.answer,
                "corrected_answer": request.corrected_answer,
                "reviewer_notes": request.reviewer_notes,
                "reviewed_at": datetime.utcnow(),
            },
        )
    else:
        await create_human_review(
            db,
            {
                "query_log_id": query_log_id,
                "status": "corrected",
                "original_answer": log.answer,
                "corrected_answer": request.corrected_answer,
                "reviewer_notes": request.reviewer_notes,
                "reviewed_at": datetime.utcnow(),
            },
        )

    return {
        "status": "corrected",
        "query_log_id": query_log_id,
        "corrected_answer": request.corrected_answer,
    }
