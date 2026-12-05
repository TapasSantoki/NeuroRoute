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


class FixtureProvider:
    key = "fixture"
    models = {"small": "test-double", "strong": "unused"}

    def generate(self, question, passages):
        return Completion("Fixture: 18:00 IST on 10 January [REG-1]." if passages else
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
    assert body["totals"]["cost_usd"] is None


def test_execute_lookup(client):
    body = client.post("/query?run=true", json={"question": "What time does event registration close?"}).json()
    assert body["status"] == "answered"
    assert [s["component"] for s in body["trace"]][-2:] == ["retrieve_top_3", "small_cited_answer"]
    citation, = body["citations"]
    assert citation["section_id"] == "REG-1"
    assert "18:00 IST on 10 January" in citation["text"]
    assert body["trace"][-1]["output_tokens"] == 5


def test_synthesis_stays_planned(client):
    body = client.post("/query?run=true", json={"question": "Can a guest join our team if the mentor approves?"}).json()
    assert body["stop_reason"] == "synthesis_pending"
    assert body["totals"]["provider_calls"] == 0


def test_provider_configuration(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("STRONG_MODEL", "alternate-model")
    provider = GroqProvider()
    assert provider.models["strong"] == "alternate-model"
    with pytest.raises(ProviderError, match="GROQ_API_KEY"):
        provider.generate("Example", [])


def test_missing_citation_exposes_failure(client, monkeypatch):
    monkeypatch.setattr(client.app.state.provider, "generate",
                        lambda *args: Completion("Fixture with invalid citation [REG-999]", 10, 5))
    response = client.post("/query?run=true", json={"question": "What time does event registration close?"})
    assert response.status_code == 503
    body = response.json()
    assert body["answer"] is None and body["citations"] == []
    assert body["trace"][-1]["status"] == "failed"


def test_missing_key_makes_no_calls(client, monkeypatch):
    monkeypatch.setattr(client.app.state.provider, "key", None)
    response = client.post("/query?run=true", json={"question": "What does ID stand for?"})
    assert response.status_code == 503
    assert response.json()["totals"]["provider_calls"] == 0


def test_provider_adapter(monkeypatch):
    import httpx

    def mock_post(url, *, headers, json, timeout):
        assert headers["Authorization"] == "Bearer fixture"
        assert json["model"] == "example-small"
        assert "[REG-1]" in json["messages"][1]["content"]
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": "Fixture [REG-1]"}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10}})

    monkeypatch.setenv("GROQ_API_KEY", "fixture")
    monkeypatch.setenv("SMALL_MODEL", "example-small")
    monkeypatch.setattr(httpx, "post", mock_post)
    response = GroqProvider().generate("When does registration close?", read_sections(HANDBOOK)[:1])
    assert response == Completion("Fixture [REG-1]", 100, 10)
