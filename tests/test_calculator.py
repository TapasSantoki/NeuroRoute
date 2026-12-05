import pytest

from backend.app.calculator import calculate
from test_day2 import client


@pytest.mark.parametrize("query,expected", [
    ("What is 2+2?", "4"), ("(2+3)^2", "25"), ("10% of 250", "25"),
    ("-2**2", "-4"), ("1/4", "0.25"), ("Convert 1.25 km to m", "1250 m"),
    ("3 min in s", "180 s"), ("0.1+0.2", "0.3"),
])
def test_calculator_values(query, expected):
    assert calculate(query) == expected


@pytest.mark.parametrize("query", ["__import__('os')", "(1).__class__", "2//1", "1/0",
                                    "2^33", "2^-33", "1 kg to m", "1+" * 90, "5%2", "2+"])
def test_calculator_rejects(query):
    with pytest.raises(ValueError):
        calculate(query)


def test_calc_without_provider_and_history(client, monkeypatch):
    monkeypatch.setattr(client.app.state.settings, "max_calls", 0)
    monkeypatch.setattr(client.app.state.settings, "max_usd", 0)
    monkeypatch.setattr(client.app.state.provider, "key", None)
    body = client.post("/query?run=true", json={"question": "What is 12% of 200?"}).json()
    assert body["answer"] == "24" and body["answer_confidence"] == "high"
    assert body["plan"]["decisions"]["needs_tool"]
    assert body["totals"]["provider_calls"] == body["totals"]["cost_usd"] == 0
    assert body["trace"][-1]["completion"] == "24"
    assert client.get("/history/" + body["request_id"]).json() == body


@pytest.mark.parametrize("question,mode,route", [
    ("What is 2+2?", "baseline", "synthesis"),
    ("What time does event registration close?", "adaptive", "lookup"),
    ("What does ID stand for?", "adaptive", "direct"),
    ("Describe the attached image.", "adaptive", "clarification"),
])
def test_plan_tool_skipped(client, question, mode, route):
    plan = client.post("/query", json=dict(question=question, mode=mode)).json()["plan"]
    assert plan["route"] == route and not plan["decisions"]["needs_tool"]
    assert plan["decisions"]["needs_retrieval"] == ("retrieve_top_3" in plan["steps"])


def test_invalid_calculation_and_deadline(client, monkeypatch):
    def run():
        return client.post("/query?run=true", json={"question":"Calculate (1).__class__"}).json()
    assert run()["stop_reason"] == "invalid_calculation"
    monkeypatch.setattr(client.app.state.settings, "seconds", 1e-12)
    assert run()["stop_reason"] == "deadline_exceeded"


def test_narrative_and_code_like_queries():
    from backend.app.calculator import requested
    assert not requested("Calculate 2 registration fees for a team")
    assert requested("Calculate __import__('os')")

def test_node_and_magnitude_limits():
    for query in ["+".join(["1"] * 32), "(10000^20)"]:
        with pytest.raises(ValueError):
            calculate(query)


def test_archived_policy_labels(client):
    for version, policy in [("meridian-v1", "day3-v1"), ("meridian-v2", "grounded-v2")]:
        response = client.get("/evaluation/latest", params={"version": version})
        assert response.headers["X-Policy-Version"] == policy
