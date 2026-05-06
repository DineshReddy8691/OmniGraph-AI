"""Standalone script to train / retrain the XGBoost cost model."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.ml.trainer import train_cost_model

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Train OmniGraph cost prediction model")
    parser.add_argument("--samples", type=int, default=1000)
    args = parser.parse_args()
    train_cost_model(n_samples=args.samples)
