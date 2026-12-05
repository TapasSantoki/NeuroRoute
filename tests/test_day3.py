import sqlite3

import pytest

from backend.app.provider import Completion
from test_day2 import client, grounded

LOOKUP = "What time does event registration close?"


def run(client, question=LOOKUP, mode="adaptive"):
    return client.post("/query?run=true", json={"question": question, "mode": mode}).json()


def test_escalate_verify_and_reconcile(client, monkeypatch):
    def replies(messages, tier, step, timeout, max_tokens):
        content = {"small_cited_answer": grounded("Wrong", "REG-999"), "strong_draft": grounded("10 January", "REG-1"),
                   "small_verify": '{"supported":true,"reason":"Deadline matches","evidence_ids":["REG-1"]}'}
        return Completion(content[step], 1000, 100)
    monkeypatch.setattr(client.app.state.provider, "complete", replies)
    body = run(client)
    assert body["answer_confidence"] == "high"
    assert body["signals"] == ["unknown_citation_ids", "verified_evidence"]
    assert len(body["escalations"]) == 1
    with sqlite3.connect(client.app.state.store.path) as db:
        costs = db.execute("SELECT cost_usd FROM steps WHERE request_id=? AND model IN (?,?) ORDER BY sequence",
                           (body["request_id"], "test-double", "test-strong")).fetchall()
    assert costs == [(0.0014,)] * 3
    saved = client.get("/history/" + body["request_id"]).json()
    assert saved == body
    assert sum(x[0] for x in costs) == pytest.approx(body["totals"]["cost_usd"])
    assert client.get("/history").json()[0]["id"] == body["request_id"]


def test_fixed_baseline(client):
    body = run(client, mode="baseline")
    assert body["plan"]["reason"] == "fixed_baseline"
    assert body["escalations"] == []
    assert [s["component"] for s in body["trace"]][2:] == ["retrieve_top_3", "strong_draft", "small_verify"]


@pytest.mark.parametrize("attribute,limit,reason,calls", [
    ("max_calls", 1, "call_limit", 1), ("max_usd", .000001, "cost_limit", 0),
    ("seconds", .000001, "deadline_exceeded", 0)])
def test_budget(client, monkeypatch, attribute, limit, reason, calls):
    monkeypatch.setattr(client.app.state.settings, attribute, limit)
    body = run(client, mode="baseline")
    assert body["answer"] is None and body["stop_reason"] == reason
    assert body["totals"]["provider_calls"] == calls


def test_timeout(client, monkeypatch):
    def fail(*args):
        raise TimeoutError
    monkeypatch.setattr(client.app.state.provider, "complete", fail)
    body = run(client)
    assert body["stop_reason"] == "deadline_exceeded"
    assert body["trace"][-1]["status"] == "failed"
    assert body["totals"]["cost_usd"] is None and body["answer"] is None


def test_empty_retrieval_and_audio(client, monkeypatch):
    monkeypatch.setattr(client.app.state.retriever, "search", lambda question: [])
    assert run(client)["stop_reason"] == "insufficient_evidence"
    assert run(client, "Please transcribe this audio.")["stop_reason"] == "text_required"


def test_rejected_synthesis_stops_after_four(client, monkeypatch):
    def reply(messages, tier, step, timeout, max_tokens):
        text = ('{"supported":false,"reason":"Missing support","evidence_ids":[]}'
                if step == "small_verify" else grounded("Draft", "REG-1"))
        if step == "strong_draft" and "revision_instruction" in messages[1]["content"]:
            assert "Missing support" in messages[1]["content"]
        return Completion(text, 12, 4)
    monkeypatch.setattr(client.app.state.provider, "complete", reply)
    body = run(client, "Can a volunteer register late if the coordinator approves?")
    assert body["status"] == "abstained" and body["answer"] is None
    assert len(body["verification"]) == 2 and len(body["escalations"]) == 1
    assert body["totals"]["provider_calls"] == 4


def test_low_direct_escalates_to_retrieval_and_strong_answer(client, monkeypatch):
    from backend.app.schemas import Citation

    monkeypatch.setattr(client.app.state.retriever, "search", lambda q: [
        Citation(document="fixture", section_id="REG-1", title="Fixture", text="Fixture text", similarity=.8)])
    def replies(messages, tier, step, timeout, max_tokens):
        if step == "small_answer":
            return Completion("INSUFFICIENT_EVIDENCE", None, None)
        assert tier == "strong"
        return Completion(grounded("An identification document", "REG-1"), 20, 8)
    monkeypatch.setattr(client.app.state.provider, "complete", replies)
    body = run(client, "What does ID stand for?")
    assert body["answer_confidence"] == "medium" and len(body["escalations"]) == 1
    assert body["totals"]["cost_usd"] is None
    assert body["totals"]["input_tokens"] is None
    assert body["trace"][-1]["cost_usd"] > 0
