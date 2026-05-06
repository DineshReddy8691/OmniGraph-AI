import os
import pickle
from datetime import datetime
from typing import Optional
import numpy as np
from backend.ml.feature_engineering import extract_features
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_model = None


def load_model():
    global _model
    if _model is None:
        if os.path.exists(settings.model_path):
            with open(settings.model_path, "rb") as f:
                _model = pickle.load(f)
            logger.info("Loaded cost model from %s", settings.model_path)
        else:
            logger.info("No cost model found — training now")
            from backend.ml.trainer import train_cost_model
            train_cost_model()
            with open(settings.model_path, "rb") as f:
                _model = pickle.load(f)
    return _model


def predict_cost(
    query: str,
    num_docs_retrieved: int = 5,
    model_name: Optional[str] = None,
    has_web_search: bool = False,
    timestamp: Optional[datetime] = None,
) -> float:
    model = load_model()
    model_name = model_name or settings.groq_model
    features = extract_features(
        query=query,
        num_docs_retrieved=num_docs_retrieved,
        model_name=model_name,
        has_web_search=has_web_search,
        timestamp=timestamp,
    )
    arr = np.array([features])
    prediction = float(model.predict(arr)[0])
    return max(0.0, round(prediction, 8))
