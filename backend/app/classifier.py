from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline

from .schemas import Prediction

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "artifacts" / "classifier.joblib"


def load_classifier(path: Path = MODEL_PATH) -> Pipeline:
    if not path.is_file():
        raise FileNotFoundError("Train the local model first with python -m scripts.train_classifier")
    return joblib.load(path)


def classify(model: Pipeline, question: str) -> Prediction:
    scores = model.predict_proba([question])[0]
    probabilities = dict(zip(model.classes_, scores.tolist(), strict=True))
    winner = model.classes_[scores.argmax()]
    return Prediction(label=winner, probability=probabilities[winner], probabilities=probabilities)
