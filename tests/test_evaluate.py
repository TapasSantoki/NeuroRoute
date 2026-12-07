import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

import scripts.evaluate as evaluate
import scripts.report as reporting
from scripts.evaluate import EVALUATION_MODES, save

MalformedJSON = json.JSONDecodeError


class FakeResponse:
    def __init__(self, status_code, body=None, error=None):
        self.status_code = status_code
        self.body = body
        self.error = error

    def json(self):
        if self.error:
            raise self.error
        return self.body


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def post(self, _path, json):
        self.calls.append(json)
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if isinstance(outcome, BaseException):
            raise outcome
        body = response_body(json["mode"])
        if outcome == "provider_error":
            body.update(status="error", error="Groq returned HTTP 503.", answer=None,
                        stop_reason="execution_failed")
            body["totals"].update(input_tokens=None, output_tokens=None, cost_usd=None)
            return FakeResponse(503, body)
        if outcome == "rate_limit":
            body.update(status="error", error="Groq returned HTTP 429; retry after 9 seconds.",
                        answer=None, stop_reason="rate_limited")
            body["totals"].update(input_tokens=None, output_tokens=None, cost_usd=None)
            return FakeResponse(429, body)
        if outcome == "abstain":
            body.update(status="abstained", answer=None, stop_reason="insufficient_evidence")
            return FakeResponse(200, body)
        if outcome == "malformed_json":
            return FakeResponse(200, error=MalformedJSON("invalid", "", 0))
        if outcome == "missing_answer":
            del body["answer"]
        return FakeResponse(200, body)


def response_body(mode):
    label = "direct"
    return {
        "request_id": str(uuid4()),
        "mode": mode,
        "status": "answered",
        "prediction": {
            "label": label,
            "probability": 0.9,
            "probabilities": {"direct": 0.9, "lookup": 0.05, "synthesis": 0.05},
        },
        "plan": {
            "route": label,
            "steps": ["small_answer"],
            "reason": "predicted_class",
            "model_call_budget": 1,
        },
        "answer": "Paris.",
        "citations": [],
        "trace": [],
        "stop_reason": "answer_complete",
        "totals": {
            "input_tokens": 10,
            "output_tokens": 3,
            "elapsed_ms": 12.0,
            "provider_calls": 1,
            "cost_usd": 0.000003,
        },
        "escalations": [],
    }


def harness(monkeypatch, tmp_path, outcomes=()):
    held = evaluate.cases()[:2]
    client = FakeClient(outcomes)
    retriever = SimpleNamespace(search=lambda _query: [])
    settings = SimpleNamespace(model_dump=lambda: {"policy_version": "scoped-evidence-v6"})
    app = SimpleNamespace(state=SimpleNamespace(
        provider=SimpleNamespace(key="configured", models={"small": "small-model", "strong": "strong-model"}),
        retriever=retriever,
        classifier=object(),
        settings=settings,
    ))
    monkeypatch.setattr(evaluate, "cases", lambda: held)
    monkeypatch.setattr(reporting, "cases", lambda: held)
    monkeypatch.setattr(evaluate, "create_app", lambda: app)
    monkeypatch.setattr(evaluate, "TestClient", lambda _app: client)
    monkeypatch.setattr(evaluate, "classify", lambda *_args: None)
    monkeypatch.setattr(evaluate.subprocess, "check_output", lambda *_args, **_kwargs: "test-commit")
    monkeypatch.setattr(evaluate.time, "sleep", lambda _delay: None)
    return held, client, tmp_path / "run"


def ledger(folder):
    return json.loads((folder / "execution-ledger.json").read_text(encoding="utf8"))


def make_grades(folder, error_pair=None):
    key = json.loads((folder / "key.json").read_text(encoding="utf8"))
    grades = {}
    for code, pair in key.items():
        grades[code] = {
            "pass": tuple(pair) != error_pair,
            "reason": "provider failure" if tuple(pair) == error_pair else "fixture grade",
        }
    save(folder / "grades.json", grades)


def test_successful_collection_is_blinded_and_reportable(monkeypatch, tmp_path):
    held, client, folder = harness(monkeypatch, tmp_path)

    evaluate.collect(folder, 0)

    result = ledger(folder)
    assert len(client.calls) == 8
    assert result["run_status"] == "completed"
    assert result["grading_status"] == "ready"
    assert result["planned_count"] == 8
    assert result["counts"] == {
        "unattempted": 0, "in_progress": 0, "completed": 8, "failed": 0, "interrupted": 0,
    }
    raw = [json.loads(line) for line in (folder / "raw.jsonl").read_text(encoding="utf8").splitlines()]
    blind = json.loads((folder / "blind.json").read_text(encoding="utf8"))
    key = json.loads((folder / "key.json").read_text(encoding="utf8"))
    assert len(raw) == len(blind) == len(key) == 8
    assert {(item["case_id"], item["mode"]) for item in result["executions"]} == {
        (case["id"], mode) for case in held for mode in EVALUATION_MODES
    }
    make_grades(folder)
    report = reporting.make_report(folder)
    assert len(report["pairs"]) == 8
    assert report["collection"] == {
        "planned": 8, "attempted": 8, "completed": 8,
        "failed": 0, "interrupted": 0, "unattempted": 0,
    }
    assert report["modes"]["adaptive"]["mean_ms"] == pytest.approx(12)
    assert report["modes"]["adaptive"]["question_categories"]["direct_general_knowledge"]["n"] == 2
    assert report["matched_comparisons"]["always_small"]["matched_complete_cost_questions"] == 2


def test_provider_error_is_raw_failed_and_unknown_usage_stays_unknown(monkeypatch, tmp_path):
    _held, _client, folder = harness(monkeypatch, tmp_path, ["provider_error"])

    evaluate.collect(folder, 0)

    result = ledger(folder)
    assert result["counts"]["failed"] == 1
    assert result["counts"]["completed"] == 7
    failed = next(item for item in result["executions"] if item["status"] == "failed")
    assert failed["raw_recorded"] and failed["http_status"] == 503
    raw = [json.loads(line) for line in (folder / "raw.jsonl").read_text(encoding="utf8").splitlines()]
    failed_result = next(row["result"] for row in raw if row["result"]["status"] == "error")
    assert failed_result["totals"]["input_tokens"] is None
    assert failed_result["totals"]["output_tokens"] is None
    assert failed_result["totals"]["cost_usd"] is None
    make_grades(folder, (failed["case_id"], failed["mode"]))
    assert len(reporting.make_report(folder)["pairs"]) == 8


def test_rate_limit_keeps_retry_after_pause_without_retrying(monkeypatch, tmp_path):
    _held, client, folder = harness(monkeypatch, tmp_path, ["rate_limit"])
    delays = []
    monkeypatch.setattr(evaluate.time, "sleep", delays.append)

    evaluate.collect(folder, 4)

    result = ledger(folder)
    assert len(client.calls) == 8
    assert result["counts"]["failed"] == 1
    assert delays[0] == 9
    assert delays[1:] == [4] * 7


def test_unanswerable_abstentions_are_separate_from_answerable_accuracy(monkeypatch, tmp_path):
    held, _client, folder = harness(monkeypatch, tmp_path, ["abstain"])
    held[0]["label"] = "lookup"
    held[0]["expected_facts"] = "ABSTAIN"
    held[0]["source_ids"] = ""

    evaluate.collect(folder, 0)

    make_grades(folder)
    adaptive = reporting.make_report(folder)["modes"]["adaptive"]
    assert adaptive["question_categories"]["unanswerable"] == {
        "n": 1, "passed": 1, "failed": 0, "accuracy": 1.0,
    }
    assert adaptive["question_categories"]["answerable_handbook"]["n"] == 0
    assert adaptive["correct_abstentions_unanswerable"] == 1
    assert adaptive["incorrect_abstentions_answerable"] == 0


def test_unexpected_application_exception_is_recorded_and_collection_continues(monkeypatch, tmp_path):
    _held, client, folder = harness(monkeypatch, tmp_path, [RuntimeError("private detail")])

    evaluate.collect(folder, 0)

    result = ledger(folder)
    assert len(client.calls) == 8
    assert result["run_status"] == "incomplete"
    assert result["counts"]["failed"] == 1
    assert result["counts"]["completed"] == 7
    failed = next(item for item in result["executions"] if item["status"] == "failed")
    assert failed["error"] == "application_exception:RuntimeError"
    assert "private detail" not in json.dumps(result)
    assert not (folder / "blind.json").exists()
    with pytest.raises(ValueError, match="incomplete"):
        reporting.make_report(folder)


@pytest.mark.parametrize("outcome,error_fragment", [
    ("malformed_json", "malformed_json:JSONDecodeError"),
    ("missing_answer", "invalid_response:missing_fields:answer"),
])
def test_malformed_responses_are_recorded_and_collection_continues(
    monkeypatch, tmp_path, outcome, error_fragment
):
    _held, client, folder = harness(monkeypatch, tmp_path, [outcome])

    evaluate.collect(folder, 0)

    result = ledger(folder)
    assert len(client.calls) == 8
    assert result["run_status"] == "incomplete"
    assert result["counts"]["failed"] == 1
    assert result["counts"]["completed"] == 7
    failed = next(item for item in result["executions"] if item["status"] == "failed")
    assert failed["error"] == error_fragment
    assert not failed["raw_recorded"]


def test_keyboard_interrupt_preserves_interrupted_and_unattempted_counts(monkeypatch, tmp_path):
    _held, _client, folder = harness(monkeypatch, tmp_path, [None, KeyboardInterrupt()])

    with pytest.raises(KeyboardInterrupt):
        evaluate.collect(folder, 0)

    result = ledger(folder)
    assert result["run_status"] == "interrupted"
    assert result["counts"] == {
        "unattempted": 6, "in_progress": 0, "completed": 1, "failed": 0, "interrupted": 1,
    }
    assert result["raw_response_count"] == 1
    assert not (folder / "blind.json").exists()
    assert not (folder / "key.json").exists()


def test_existing_output_directory_cannot_overwrite_archives(monkeypatch, tmp_path):
    existing = tmp_path / "existing-archive"
    existing.mkdir()
    marker = existing / "marker.txt"
    marker.write_text("preserve", encoding="utf8")

    with pytest.raises(FileExistsError):
        evaluate.collect(existing, 0)

    assert marker.read_text(encoding="utf8") == "preserve"
