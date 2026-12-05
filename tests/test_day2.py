import json
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.provider import Completion, GroqProvider, ProviderError
from backend.app.retrieval import HANDBOOK, Retriever, build_index, read_sections
from scripts.train_classifier import DATA_PATH, train


class FixtureEncoder:
    def encode(self, texts, *, normalize_embeddings):
        assert normalize_embeddings
        return np.array([[1, 0] if "registration" in text.lower() else [0, 1]
                         for text in texts], dtype="float32")


def grounded(text, *ids):
    return json.dumps({"status": "answered", "answer": text, "evidence_ids": list(ids)})


class FixtureProvider:
    key = "fixture"
    models = {"small": "test-double", "strong": "test-strong"}

    def complete(self, messages, tier, step, timeout, max_tokens):
        if step == "small_verify":
            return Completion('{"supported":true,"reason":"Fixture support","evidence_ids":["REG-1"]}', 10, 5)
        return Completion(grounded("Fixture: 18:00 IST on 10 January.", "REG-1") if step != "small_answer" else
                          "Fixture: identification.", 10, 5)


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    directory = tmp_path_factory.mktemp("day2")
    model, index = directory / "model.joblib", directory / "index.npz"
    train(DATA_PATH, model)
    encoder = FixtureEncoder()
    assert build_index(HANDBOOK, index, encoder) == 12
    retriever = Retriever(index, encoder)
    with TestClient(create_app(model, index, retriever, FixtureProvider())) as service:
        from backend.app.accounting import Rate
        for model_id in FixtureProvider.models.values():
            service.app.state.settings.rates[model_id] = Rate(input=1, output=4)
        yield service


def test_duplicate_section_rejected(tmp_path):
    (tmp_path / "bad.md").write_text("## A-1 Entry\nFirst\n## A-1 Again\nSecond")
    with pytest.raises(ValueError, match="duplicate"):
        read_sections(tmp_path)


def test_execute_direct(client):
    body = client.post("/query?run=true", json={"question": "What does ID stand for?"}).json()
    assert body["status"] == "answered" and body["citations"] == []
    assert [s["component"] for s in body["trace"]] == ["classifier", "policy", "small_answer"]
    assert body["totals"]["provider_calls"] == 1
    assert body["totals"]["cost_usd"] == pytest.approx(.00003)


def test_execute_lookup(client):
    body = client.post("/query?run=true", json={"question": "What time does event registration close?"}).json()
    assert body["status"] == "answered"
    assert [s["component"] for s in body["trace"]][-2:] == ["retrieve_top_3", "small_cited_answer"]
    citation, = body["citations"]
    assert citation["section_id"] == "REG-1"
    assert "18:00 IST on 10 January" in citation["text"]
    assert body["trace"][-1]["output_tokens"] == 5


def test_synthesis_stays_planned(client):
    body = client.post("/query", json={"question": "Can a guest join our team if the mentor approves?"}).json()
    assert body["stop_reason"] == "planning_complete"
    assert body["totals"]["provider_calls"] == 0


def test_provider_configuration(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("STRONG_MODEL", "alternate-model")
    provider = GroqProvider()
    assert provider.models["strong"] == "alternate-model"
    with pytest.raises(ProviderError, match="GROQ_API_KEY"):
        provider.generate("Example", [])


def test_missing_citation_exposes_failure(client, monkeypatch):
    monkeypatch.setattr(client.app.state.provider, "complete",
                        lambda *args: Completion(grounded("Fixture with invalid citation", "REG-999"), 10, 5))
    response = client.post("/query?run=true", json={"question": "What time does event registration close?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] is None and body["citations"] == []
    assert body["status"] == "abstained" and len(body["escalations"]) == 1


def test_missing_key_makes_no_calls(client, monkeypatch):
    monkeypatch.setattr(client.app.state.provider, "key", None)
    response = client.post("/query?run=true", json={"question": "What does ID stand for?"})
    assert response.status_code == 503
    assert response.json()["totals"]["provider_calls"] == 0


def test_provider_adapter(monkeypatch):
    import httpx

    async def mock_post(self, payload, timeout):
        assert self.key == "fixture"
        assert payload["model"] == "example-small"
        assert "REG-1" in payload["messages"][1]["content"]
        return {
            "choices": [{"message": {"content": "Fixture [REG-1]"}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10}}

    monkeypatch.setenv("GROQ_API_KEY", "fixture")
    monkeypatch.setenv("SMALL_MODEL", "example-small")
    monkeypatch.setattr(GroqProvider, "_post", mock_post)
    response = GroqProvider().generate("When does registration close?", read_sections(HANDBOOK)[:1])
    assert response == Completion("Fixture [REG-1]", 100, 10)
