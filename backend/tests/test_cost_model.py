import os
import tempfile
import pytest
from unittest.mock import patch
from backend.ml.feature_engineering import extract_features, FEATURE_NAMES
from datetime import datetime


def test_extract_features_length():
    features = extract_features(
        query="What is machine learning?",
        num_docs_retrieved=5,
        model_name="llama3-70b-8192",
        has_web_search=False,
    )
    assert len(features) == len(FEATURE_NAMES)


def test_extract_features_types():
    features = extract_features(
        query="Explain transformers in deep learning",
        num_docs_retrieved=3,
        model_name="llama3-70b-8192",
        has_web_search=True,
    )
    assert all(isinstance(f, float) for f in features)
    assert features[6] == 1.0  # has_web_search = True


def test_extract_features_web_search_false():
    features = extract_features(
        query="Hello world",
        num_docs_retrieved=0,
        model_name="llama3-8b-8192",
        has_web_search=False,
    )
    assert features[6] == 0.0  # has_web_search = False


def test_cost_model_train_and_predict(tmp_path):
    model_path = str(tmp_path / "test_cost_model.pkl")
    with patch("backend.config.settings.model_path", model_path):
        from backend.ml.trainer import train_cost_model

        train_cost_model(n_samples=100)
        assert os.path.exists(model_path)

        import pickle
        import numpy as np

        with open(model_path, "rb") as f:
            model = pickle.load(f)

        features = extract_features(
            query="What are transformers?",
            num_docs_retrieved=5,
            model_name="llama3-70b-8192",
            has_web_search=False,
        )
        pred = float(model.predict(np.array([features]))[0])
        assert pred >= 0.0
        assert pred < 1.0  # sanity check — shouldn't predict $1+


def test_predict_cost_function(tmp_path):
    model_path = str(tmp_path / "test_model.pkl")
    with patch("backend.config.settings.model_path", model_path):
        from backend.ml.trainer import train_cost_model
        from backend.ml import cost_model

        train_cost_model(n_samples=100)
        cost_model._model = None  # reset singleton

        with patch.object(cost_model, "_model", None):
            from backend.ml.cost_model import predict_cost

            # Patch the model path so it loads the temp model
            with patch("backend.ml.cost_model.settings") as mock_settings:
                mock_settings.model_path = model_path
                mock_settings.groq_model = "llama3-70b-8192"
                cost_model._model = None

                import pickle, numpy as np
                from backend.ml.trainer import train_cost_model as tcm

                tcm(n_samples=100)
                with open(model_path, "rb") as f:
                    cost_model._model = pickle.load(f)

                cost = predict_cost("What is AI?", num_docs_retrieved=5)
                assert isinstance(cost, float)
                assert cost >= 0.0
