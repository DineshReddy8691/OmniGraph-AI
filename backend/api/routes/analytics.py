from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.database.session import get_db
from backend.database.crud import get_avg_ragas_scores, get_cost_records
from backend.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/costs")
async def get_costs(days: int = 30, db: Session = Depends(get_db)):
    records = await get_cost_records(db, days=days)
    return {
        "days": days,
        "records": [
            {
                "date": r.date.isoformat(),
                "predicted_cost": r.predicted_cost,
                "actual_cost": r.actual_cost,
                "query_count": r.query_count,
                "tokens_used": r.tokens_used,
            }
            for r in records
        ],
        "total_cost": round(sum(r.actual_cost for r in records), 6),
        "total_queries": sum(r.query_count for r in records),
        "total_tokens": sum(r.tokens_used for r in records),
    }


@router.get("/ragas")
async def get_ragas_scores(days: int = 7, db: Session = Depends(get_db)):
    scores = await get_avg_ragas_scores(db, days=days)
    return {"days": days, "avg_scores": scores}


@router.get("/summary")
async def get_summary(db: Session = Depends(get_db)):
    costs_30 = await get_cost_records(db, days=30)
    ragas_7 = await get_avg_ragas_scores(db, days=7)

    total_cost = round(sum(r.actual_cost for r in costs_30), 6)
    total_queries = sum(r.query_count for r in costs_30)

    return {
        "total_cost_30d": total_cost,
        "total_queries_30d": total_queries,
        "avg_ragas_7d": ragas_7,
    }
