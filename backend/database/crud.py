"""CRUD helpers — synchronous SQLAlchemy Session (psycopg2 driver).

All functions are kept as `async def` so callers can still `await` them,
but internally they use the synchronous Session API (no await on db calls).
"""
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session
from backend.database.models import (
    Document,
    QueryLog,
    Evaluation,
    HumanReview,
    CostRecord,
)


# --- Documents ---

async def create_document(db: Session, doc_data: dict) -> Document:
    doc = Document(**doc_data)
    db.add(doc)
    db.flush()
    db.refresh(doc)
    return doc


async def get_document(db: Session, document_id: str) -> Optional[Document]:
    result = db.execute(select(Document).where(Document.id == document_id))
    return result.scalar_one_or_none()


async def list_documents(db: Session) -> list[Document]:
    result = db.execute(
        select(Document).order_by(desc(Document.created_at))
    )
    return list(result.scalars().all())


async def update_document_status(
    db: Session, document_id: str, status: str, chunk_count: int = 0
) -> None:
    doc = await get_document(db, document_id)
    if doc:
        doc.status = status
        if chunk_count:
            doc.chunk_count = chunk_count
        db.flush()


async def delete_document(db: Session, document_id: str) -> bool:
    doc = await get_document(db, document_id)
    if not doc:
        return False
    db.delete(doc)
    db.flush()
    return True


# --- Query Logs ---

async def create_query_log(db: Session, log_data: dict) -> QueryLog:
    log = QueryLog(**log_data)
    db.add(log)
    db.flush()
    db.refresh(log)
    return log


async def get_query_log(db: Session, log_id: str) -> Optional[QueryLog]:
    result = db.execute(select(QueryLog).where(QueryLog.id == log_id))
    return result.scalar_one_or_none()


async def list_pending_reviews(db: Session) -> list[QueryLog]:
    result = db.execute(
        select(QueryLog)
        .where(QueryLog.hitl_required == True)
        .outerjoin(HumanReview)
        .where(
            (HumanReview.id == None) | (HumanReview.status == "pending")
        )
        .order_by(desc(QueryLog.created_at))
    )
    return list(result.scalars().all())


# --- Evaluations ---

async def create_evaluation(db: Session, eval_data: dict) -> Evaluation:
    evaluation = Evaluation(**eval_data)
    db.add(evaluation)
    db.flush()
    db.refresh(evaluation)
    return evaluation


async def get_avg_ragas_scores(
    db: Session, days: int = 7
) -> dict[str, float]:
    since = datetime.utcnow() - timedelta(days=days)
    result = db.execute(
        select(
            func.avg(Evaluation.faithfulness).label("faithfulness"),
            func.avg(Evaluation.answer_relevancy).label("answer_relevancy"),
            func.avg(Evaluation.context_precision).label("context_precision"),
        ).where(Evaluation.created_at >= since)
    )
    row = result.one()
    return {
        "faithfulness": round(float(row.faithfulness or 0), 4),
        "answer_relevancy": round(float(row.answer_relevancy or 0), 4),
        "context_precision": round(float(row.context_precision or 0), 4),
    }


# --- Human Reviews ---

async def create_human_review(db: Session, review_data: dict) -> HumanReview:
    review = HumanReview(**review_data)
    db.add(review)
    db.flush()
    db.refresh(review)
    return review


async def get_human_review_by_query(
    db: Session, query_log_id: str
) -> Optional[HumanReview]:
    result = db.execute(
        select(HumanReview).where(HumanReview.query_log_id == query_log_id)
    )
    return result.scalar_one_or_none()


async def update_human_review(
    db: Session, review_id: str, update_data: dict
) -> Optional[HumanReview]:
    result = db.execute(
        select(HumanReview).where(HumanReview.id == review_id)
    )
    review = result.scalar_one_or_none()
    if review:
        for key, value in update_data.items():
            setattr(review, key, value)
        db.flush()
    return review


# --- Cost Records ---

async def upsert_cost_record(db: Session, date: datetime, cost: float, tokens: int) -> None:
    date_only = date.replace(hour=0, minute=0, second=0, microsecond=0)
    result = db.execute(
        select(CostRecord).where(CostRecord.date == date_only)
    )
    record = result.scalar_one_or_none()
    if record:
        record.actual_cost += cost
        record.query_count += 1
        record.tokens_used += tokens
    else:
        record = CostRecord(
            date=date_only,
            actual_cost=cost,
            query_count=1,
            tokens_used=tokens,
        )
        db.add(record)
    db.flush()


async def get_cost_records(
    db: Session, days: int = 30
) -> list[CostRecord]:
    since = datetime.utcnow() - timedelta(days=days)
    result = db.execute(
        select(CostRecord)
        .where(CostRecord.date >= since)
        .order_by(CostRecord.date)
    )
    return list(result.scalars().all())
