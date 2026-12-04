"""Run from the repository root with python -m scripts.train_classifier."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

import joblib
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.pipeline import Pipeline

from backend.app.classifier import MODEL_PATH, ROOT, classify, load_classifier
from backend.app.policy import ROUTING_THRESHOLD, select_plan

DATA_PATH = ROOT / "data" / "queries.csv"
LABELS = ["direct", "lookup", "synthesis"]


def train(data_path: Path, model_path: Path) -> dict:
    with data_path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    training = [row for row in rows if row["split"] == "train"]
    validation = [row for row in rows if row["split"] == "validation"]
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("classifier", LogisticRegression(C=12, max_iter=500, random_state=42)),
    ])
    pipeline.fit([row["question"] for row in training], [row["label"] for row in training])
    model_path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=model_path.parent, delete=False) as temporary:
        pipeline_path = Path(temporary.name)
    try:
        joblib.dump(pipeline, pipeline_path)
        pipeline_path.replace(model_path)
    finally:
        pipeline_path.unlink(missing_ok=True)
    restored = load_classifier(model_path)
    actual = [row["label"] for row in validation]
    predicted = restored.predict([row["question"] for row in validation])
    plans = [select_plan(classify(restored, row["question"])) for row in validation]
    return {
        "model": "tfidf-logreg-v1", "sklearn": sklearn.__version__,
        "data_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
        "training_count": len(training), "validation_count": len(actual), "label_order": LABELS,
        "validation_macro_f1": f1_score(actual, predicted, labels=LABELS, average="macro"),
        "routing_threshold": ROUTING_THRESHOLD,
        "validation_selected_routes": dict(Counter(plan.route for plan in plans)),
        "validation_uncertain_predictions": sum(plan.reason == "uncertain_prediction" for plan in plans),
        "confusion_actual_by_predicted": confusion_matrix(actual, predicted, labels=LABELS).tolist(),
        "misclassified_ids": [row["id"] for row, pred in zip(validation, predicted)
                              if row["label"] != pred],
    }


if __name__ == "__main__":
    report = json.dumps(train(DATA_PATH, MODEL_PATH), indent=2)
    MODEL_PATH.with_name("validation.json").write_text(report + "\n", encoding="utf-8")
    print(report)
