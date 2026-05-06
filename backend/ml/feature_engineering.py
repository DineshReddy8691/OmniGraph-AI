from datetime import datetime
import re


MODEL_MAP = {
    "llama-3.3-70b-versatile": 0,
    "llama-3.1-8b-instant": 1,
    "mixtral-8x7b-32768": 2,
    "gemma2-9b-it": 3,
    # legacy names kept for backwards compat
    "llama3-70b-8192": 0,
    "llama3-8b-8192": 1,
}


def extract_features(
    query: str,
    num_docs_retrieved: int,
    model_name: str,
    has_web_search: bool,
    timestamp: datetime | None = None,
) -> list[float]:
    """Extract numeric features for the cost predictor."""
    token_count = len(query.split())
    sentences = re.split(r"[.!?]+", query)
    sentences = [s.strip() for s in sentences if s.strip()]
    avg_sentence_len = (
        sum(len(s.split()) for s in sentences) / max(len(sentences), 1)
    )
    query_complexity = round(avg_sentence_len / max(token_count, 1), 4)

    ts = timestamp or datetime.utcnow()
    hour_of_day = ts.hour
    day_of_week = ts.weekday()

    model_encoded = MODEL_MAP.get(model_name, -1)

    return [
        float(token_count),
        float(num_docs_retrieved),
        float(query_complexity),
        float(model_encoded),
        float(hour_of_day),
        float(day_of_week),
        float(int(has_web_search)),
    ]


FEATURE_NAMES = [
    "token_count",
    "num_docs_retrieved",
    "query_complexity_score",
    "model_name_encoded",
    "hour_of_day",
    "day_of_week",
    "has_web_search",
]
