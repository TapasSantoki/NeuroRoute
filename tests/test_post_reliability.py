"""Regression cases independent of the benchmark dataset."""
import json

import httpx
import pytest

from backend.app.grounding import scoped_passages
from backend.app.policy import confidence
from backend.app.provider import GroqProvider, ProviderError
from backend.app.schemas import Citation
from test_day2 import client


@pytest.mark.parametrize("question", [
    "Which city serves as the capital of Australia?", "What is the capital of Australia?",
    "Which city is Portugal's national capital?", "Tell me the capital city of Kenya.",
    "Which letter is the chemical symbol for potassium?", "Give the atomic number of cobalt.",
    "Who first painted Guernica?", "Can you name the author of Frankenstein?",
])
def test_public_relationships(client, question):
    body = client.post("/query?run=true", json={"question": question}).json()
    assert body["plan"]["route"] == "direct" and body["plan"]["decisions"]["complexity"] == "low"
    assert body["totals"]["provider_calls"] == 1 and not body["evidence"]
    assert sum(body["prediction"]["probabilities"].values()) == pytest.approx(1)


@pytest.mark.parametrize("question", [
    "According to the handbook, which city serves as the capital of Australia?",
    "Which chemical symbol is used in the uploaded manual?",
    "Who wrote the registration policy?", "Name the capital city in our brochure.",
])
def test_private_relationships(client, question):
    assert client.post("/query", json={"question": question}).json()["plan"]["decisions"]["needs_retrieval"]


@pytest.mark.parametrize("event,success", [("Orion Hackathon", False), ("Meridian Hackathon", True),
                                          ("Cobalt Symposium", False), ("raven meetup", False)])
def test_handbook_entity_deadline(client, event, success):
    q = f"What is the registration deadline for the {event}?"
    body = client.post("/query?run=true", json={"question": q, "corpus": "handbook", "retrieval": "hybrid"}).json()
    if success:
        assert body["answer"] and [c["section_id"] for c in body["citations"]] == ["REG-1"]
    else:
        assert body["stop_reason"] == "subject_absent" and body["totals"]["provider_calls"] == 0
    assert client.get("/history/" + body["request_id"]).json() == body


def test_upload_isolation_and_conflicting_dates(client, monkeypatch):
    from backend.app.provider import Completion
    question = "What is the registration deadline for the Lumen Expo?"
    text = b"# Dates\nLumen Expo registration closes 6 May. Raven Expo registration closes 9 July."
    doc = client.post("/documents?filename=guide.md", headers={"content-type":"application/octet-stream"}, content=text).json()
    def respond(messages, tier, step, timeout, max_tokens):
        passages = json.loads(messages[1]["content"])["passages"]
        key, = passages
        assert "6 May" in passages[key]["text"] and "9 July" not in passages[key]["text"]
        value = ({"supported": True, "reason": "Matches", "evidence_ids": [key]} if step == "small_verify"
                 else {"answer": "6 May", "status": "answered", "evidence_ids": [key]})
        return Completion(json.dumps(value), 10, 5)
    monkeypatch.setattr(client.app.state.provider, "complete", respond)
    try:
        payload = dict(question=question, corpus="uploads", retrieval="hybrid")
        body = client.post("/query?run=true", json=payload).json()
        assert body["answer"] == "6 May" and body["citations"][0]["document_id"] == doc["document_id"]
        for corpus, query in [("handbook", question), ("uploads", question.replace("Lumen", "Flint"))]:
            body = client.post("/query?run=true", json=dict(payload, corpus=corpus, question=query)).json()
            assert not body["answer"] and body["totals"]["provider_calls"] == 0
    finally:
        assert client.delete("/documents/" + doc["document_id"]).status_code == 200


def test_supported_alias_and_attribute_must_coincide():
    p = Citation(document="events.md", section_id="X-1", title="Lumen Expo (also known as Sol Fair)",
                 text="Registration closes on 6 May.", similarity=.85)
    q = "What is the registration deadline for the Sol Fair?"
    allowed, issue = scoped_passages(q, [p])
    assert not issue and allowed
    assert confidence("9 July", allowed, True, evidence_ids=["X-1"], question=q)[1] == "unsupported_date"
    location = p.model_copy(update={"text":"The entrance is near the lake."})
    assert scoped_passages(q, [location]) == ([], "attribute_absent")
    competing = p.model_copy(update={"title": "Sol Fair Registration", "text": "Poster submission closes 3 May."})
    assert scoped_passages(q, [competing]) == ([], "attribute_absent")


def test_single_brand_registration_cannot_use_another_brand(client):
    body = client.post("/query?run=true", json={"question": "When does Calyx registration close?"}).json()
    assert not body["answer"] and body["totals"]["provider_calls"] == 0


def test_diagnostic_chain_excludes_sensitive_message(monkeypatch):
    async def fail(*args):
        try:
            raise OSError(10054, "private transport detail")
        except OSError as e:
            raise httpx.ConnectError("private URL or key") from e
    provider = GroqProvider()
    provider.key = "fixture"
    monkeypatch.setattr(provider, "_post", fail)
    with pytest.raises(ProviderError) as raised:
        provider.complete([], "small", "small_answer", 5, 32)
    assert "ConnectError / " in str(raised.value) and "(10054)" in str(raised.value)
    assert "private" not in str(raised.value)
