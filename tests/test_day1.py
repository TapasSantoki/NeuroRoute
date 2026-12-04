import csv
from collections import Counter, defaultdict

import pytest
from fastapi.testclient import TestClient

from backend.app.classifier import ROOT, classify, load_classifier
from backend.app.main import create_app
from backend.app.policy import select_plan
from backend.app.schemas import Prediction
from scripts.check_day1 import EXAMPLES
from scripts.train_classifier import DATA_PATH, LABELS, train


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    path = tmp_path_factory.mktemp("models") / "classifier.joblib"
    report = train(DATA_PATH, path)
    assert report["training_count"] == 45
    assert sum(map(sum, report["confusion_actual_by_predicted"])) == 15
    return path


def test_dataset_contract():
    with DATA_PATH.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == len({row["id"] for row in rows}) == 90
    assert len({row["question"].casefold() for row in rows}) == 90
    assert Counter((r["label"], r["split"]) for r in rows) == {
        (label, split): count for label in LABELS
        for split, count in [("train", 15), ("validation", 5), ("test", 10)]
    }
    groups = defaultdict(set)
    sections = {line.split()[1] for path in (ROOT / "data/handbook").glob("*.md")
                for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("## ")}
    for row in rows:
        groups[row["group"]].add(row["split"])
        if row["split"] == "test":
            assert row["expected_facts"]
            ids = row["source_ids"].split()
            assert set(ids) <= sections
            if row["label"] != "direct" and row["expected_facts"] != "ABSTAIN":
                assert ids
    assert all(len(splits) == 1 for splits in groups.values())


@pytest.mark.parametrize("label,score,route,steps,budget", [
    ("direct", .65, "direct", ["small_answer"], 1),
    ("lookup", .8, "lookup", ["retrieve_top_3", "small_cited_answer"], 1),
    ("synthesis", .9, "synthesis", ["retrieve_top_3", "strong_draft", "small_verify"], 2),
    ("lookup", .649, "synthesis", ["retrieve_top_3", "strong_draft", "small_verify"], 2),
])
def test_policy(label, score, route, steps, budget):
    probs = {name: score if name == label else (1 - score) / 2 for name in LABELS}
    plan = select_plan(Prediction(label=label, probability=score, probabilities=probs))
    assert (plan.route, plan.steps, plan.model_call_budget) == (route, steps, budget)
    assert plan.reason == ("uncertain_prediction" if score < .65 else "predicted_class")


def test_reload_inference(artifact):
    result = classify(load_classifier(artifact), "What does ID stand for?")
    assert set(result.probabilities) == set(LABELS)
    assert sum(result.probabilities.values()) == pytest.approx(1)
    assert result.probability == max(result.probabilities.values())


def test_training_excludes_reserved_questions(tmp_path):
    with DATA_PATH.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    for row in rows:
        if row["split"] != "train":
            row["question"] += " reservedonlymarker"
    dataset = tmp_path / "queries.csv"
    with dataset.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    path = tmp_path / "model.joblib"
    train(dataset, path)
    assert "reservedonlymarker" not in load_classifier(path)["tfidf"].vocabulary_


def test_missing_model(tmp_path):
    with pytest.raises(FileNotFoundError, match="train_classifier"):
        load_classifier(tmp_path / "absent.joblib")


@pytest.mark.parametrize("route,question", EXAMPLES.items())
def test_query_plans(artifact, question, route):
    with TestClient(create_app(artifact)) as client:
        response = client.post("/query", json={"question": question})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "planned"
    assert body["plan"]["route"] == route
    assert [step["component"] for step in body["trace"]] == ["classifier", "policy"]
    assert body["answer"] is None and body["answer_confidence"] is None
    assert body["totals"]["provider_calls"] == body["totals"]["cost_usd"] == 0


@pytest.mark.parametrize("payload", [{}, {"question": "   "}, {"question": "x" * 4001}])
def test_invalid_question(artifact, payload):
    with TestClient(create_app(artifact)) as client:
        assert client.post("/query", json=payload).status_code == 422
