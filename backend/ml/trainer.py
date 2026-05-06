"""Train the XGBoost cost prediction model on synthetic data."""
import os
import pickle
import random
from datetime import datetime
import numpy as np
from xgboost import XGBRegressor
from backend.ml.feature_engineering import extract_features, FEATURE_NAMES
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

MODELS = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768", "gemma2-9b-it"]


def _generate_synthetic_sample() -> tuple[list[float], float]:
    query_len = random.randint(5, 80)
    num_docs = random.randint(0, 10)
    model = random.choice(MODELS)
    has_web = random.random() < 0.2
    ts = datetime(2024, random.randint(1, 12), random.randint(1, 28), random.randint(0, 23))

    features = extract_features(
        query=" ".join(["word"] * query_len),
        num_docs_retrieved=num_docs,
        model_name=model,
        has_web_search=has_web,
        timestamp=ts,
    )

    # Synthetic cost formula based on tokens and model size
    model_multiplier = {"llama-3.3-70b-versatile": 1.5, "llama-3.1-8b-instant": 0.3, "mixtral-8x7b-32768": 1.0, "gemma2-9b-it": 0.4}
    base = query_len * 0.000001 * model_multiplier.get(model, 1.0)
    doc_cost = num_docs * 0.0000005
    web_cost = 0.001 if has_web else 0.0
    noise = random.gauss(0, base * 0.1)
    cost = max(0.0, base + doc_cost + web_cost + noise)

    return features, round(cost, 8)


def train_cost_model(n_samples: int = 1000) -> None:
    logger.info("Generating %d synthetic training samples", n_samples)
    X, y = [], []
    for _ in range(n_samples):
        features, cost = _generate_synthetic_sample()
        X.append(features)
        y.append(cost)

    X_arr = np.array(X)
    y_arr = np.array(y)

    model = XGBRegressor(
        n_estimators=200,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        verbosity=0,
    )
    model.fit(X_arr, y_arr)

    os.makedirs(os.path.dirname(settings.model_path), exist_ok=True)
    with open(settings.model_path, "wb") as f:
        pickle.dump(model, f)

    logger.info("Cost model saved to %s", settings.model_path)


if __name__ == "__main__":
    train_cost_model()
