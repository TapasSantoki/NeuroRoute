import json

import pytest

from backend.app.policy import confidence
from backend.app.provider import Completion, messages_for, output_format
from backend.app.schemas import Citation, Verdict
from test_day2 import client, grounded
from test_day3 import run


def passage():
    return Citation(document="example.md", section_id="ABC-7", title="Workshop",
                    text="The workshop opens on 15 March at 11:00.", similarity=.8)


def test_provider_errors_keep_safe_diagnostics_only():
    import httpx
    from backend.app.provider import provider_error_message

    safe = httpx.Response(400, json={"error": {"code": "json_validate_failed", "message": "private prompt"}})
    assert provider_error_message(safe) == "Groq returned HTTP 400 (structured output validation failed)."
    for upstream in ({"error": {"code": "private prompt"}}, {"error": "private prompt"}, []):
        assert provider_error_message(httpx.Response(400, json=upstream)) == "Groq returned HTTP 400."


def test_constrained_output_restricts_source_ids():
    for step in ["small_cited_answer", "strong_draft", "small_verify"]:
        messages = messages_for("When does it open?", [passage()], step)
        contract = output_format(messages, step)["json_schema"]
        assert contract["strict"]
        schema = contract["schema"]
        assert set(schema["required"]) == set(schema["properties"])
        assert schema["additionalProperties"] is False
        assert schema["properties"]["evidence_ids"]["items"]["enum"] == ["ABC-7"]


def test_sources_independent_of_citation_typography():
    verdict = Verdict(supported=True, reason="Matches opening time", evidence_ids=["ABC-7"])
    for text in ("15 March at 11:00.", "15 March at 11:00 【ABC-7】."):
        band, _, cited = confidence(text, [passage()], True, verdict, ["ABC-7"])
        assert band == "high" and cited == [passage()]
    assert confidence("15 March", [passage()], True, verdict, [])[1] == "missing_citations"
    assert confidence("15 March", [passage()], True, verdict, ["XXX-9"])[1] == "unknown_citation_ids"
    assert confidence("15 March 2031", [passage()], True, verdict, ["ABC-7"])[1] == "unsupported_year"


def test_no_keyword_rejection_for_supported_negative_answer():
    source = passage().model_copy(update={"text": "Extensions are unavailable."})
    assert confidence("The handbook does not provide an extension.", [source], True,
                      evidence_ids=["ABC-7"])[0] == "medium"


def test_confirmed_absence_stops_without_speculative_revision(client, monkeypatch):
    def replies(messages, tier, step, timeout, max_tokens):
        value = ({"supported": False, "reason": "The number is absent.", "evidence_ids": []}
                 if step == "small_verify" else
                 {"status": "insufficient_evidence", "answer": "", "evidence_ids": []})
        return Completion(json.dumps(value), 20, 4)
    monkeypatch.setattr(client.app.state.provider, "complete", replies)
    body = run(client, "Can a volunteer register late if the coordinator approves?")
    assert body["stop_reason"] == "insufficient_evidence" and body["answer"] is None
    assert body["totals"]["provider_calls"] == 2 and not body["escalations"]


@pytest.mark.parametrize("invalid_verdict", [
    "unreadable",
    '{"supported":true,"reason":"","evidence_ids":["REG-1"]}',
    '{"supported":true,"reason":"supported","evidence_ids":["UNKNOWN-99"]}',
])
def test_unusable_verdict_cannot_authorize_a_factual_answer(client, monkeypatch, invalid_verdict):
    def replies(messages, tier, step, timeout, max_tokens):
        section_id = next(iter(json.loads(messages[1]["content"])["passages"]))
        content = invalid_verdict if step == "small_verify" else grounded("Fixture answer", section_id)
        return Completion(content, 20, 4)
    monkeypatch.setattr(client.app.state.provider, "complete", replies)
    body = run(client, "Can a volunteer register late if the coordinator approves?")
    assert body["answer"] is None and body["stop_reason"] == "confidence_insufficient"
    assert body["signals"][:2] == ["verification_failed", "verification_failed"]
    assert body["totals"]["provider_calls"] == 4


@pytest.mark.parametrize("bad", ["this is not JSON", '{"status":"answered","answer":"x"}',
                                 grounded("Opens tomorrow", "XXX-9")])
def test_draft_diagnostics_survive_sqlite_replay(client, monkeypatch, bad):
    def respond(messages, tier, step, timeout, max_tokens):
        return Completion('{"supported":true,"reason":"Fixture","evidence_ids":["REG-1"]}'
                          if step == "small_verify" else bad, 10, 4)
    monkeypatch.setattr(client.app.state.provider,"complete",respond)
    body = run(client)
    saved = client.get("/history/" + body["request_id"]).json()
    assert saved["answer"] is None and saved["status"] == "abstained"
    assert [s["completion"] for s in saved["trace"] if s["component"] in ("small_cited_answer","strong_draft")] == [bad,bad]
    assert saved["signals"][0] in ("unknown_citation_ids","malformed_draft")


@pytest.mark.parametrize("question,reason", [
    ("Please transcribe my audio recording.", "text_required"),
    ("Describe the attached image.", "text_required"),
    ("Where is that?", "missing_subject"),
])
def test_clarification_without_provider(client, question, reason):
    body = run(client, question)
    assert body["status"] == "clarification" and body["stop_reason"] == reason
    assert body["totals"]["provider_calls"] == 0


def test_photo_id_question_is_text(client):
    assert run(client, "Where do I show my photo ID?")["stop_reason"] != "text_required"


@pytest.mark.parametrize("question", ["What is the capital of Peru?", "Name the capital city of Peru."])
def test_uncertain_public_fact_skips_handbook(client, question):
    body = run(client, question)
    assert body["plan"]["reason"] == "public_fact"
    assert body["prediction"]["probability"] < .65
    assert body["totals"]["provider_calls"] == 1 and not body["evidence"]


@pytest.mark.parametrize("name", ["Juniper Conference", "juniper conference"])
def test_wrong_event_with_high_similarity_stops_before_generation(client, name):
    body = run(client, f"When does {name} registration close?")
    assert body["evidence"] and body["stop_reason"] == "subject_absent"
    assert body["totals"]["provider_calls"] == 0 and not body["answer"]


def test_direct_negation_and_followup_do_not_erase_an_answer():
    assert confidence("An insulator does not provide a conductive path.", [], False)[0] == "medium"
    assert confidence("Could you clarify the date?", [], False)[0] == "low"


def test_uncited_neighbour_cannot_supply_confidence():
    weak = passage().model_copy(update={"section_id": "ABC-8", "similarity": .01})
    assert confidence("March", [passage(), weak], True, evidence_ids=["ABC-8"])[1] == "weak_cited_evidence"
    assert confidence("March 【ABC-8】", [passage()], True, evidence_ids=["ABC-7"])[1] == "unknown_citation_ids"


@pytest.mark.parametrize("allowance,expected", [(1, "call_limit"), (2, "answer_complete")])
def test_structured_recovery_uses_same_budget(client, monkeypatch, allowance, expected):
    from backend.app.provider import StructuredOutputError
    def reply(messages, tier, step, timeout, max_tokens, *, json_object=False):
        if not json_object:
            raise StructuredOutputError("Rejected")
        assert "JSON object matching this schema" in messages[0]["content"]
        return Completion(grounded("10 January", "REG-1"), 20, 4)
    monkeypatch.setattr(client.app.state.provider, "complete", reply)
    monkeypatch.setattr(client.app.state.settings, "max_calls", allowance)
    body = run(client)
    assert body["stop_reason"] == expected
    assert body["totals"]["provider_calls"] == allowance
    assert body["totals"]["cost_usd"] is None
    assert body["trace"][3]["validation"] == "structured_output_rejected"


def test_rate_limit_reaches_http_and_history(client, monkeypatch):
    from backend.app.provider import RateLimitError
    def throttled(*args):
        raise RateLimitError("1.7")
    monkeypatch.setattr(client.app.state.provider, "complete", throttled)
    response = client.post("/query?run=true", json={"question": "Define sodium."})
    assert response.status_code == 429 and response.headers["Retry-After"] == "2"
    body = response.json()
    assert body["stop_reason"] == "rate_limited"
    assert client.get("/history/" + body["request_id"]).json() == body


def test_schema_rejection_from_http_preserves_local_validation(client, monkeypatch):
    import httpx
    from backend.app.provider import GroqProvider
    provider = GroqProvider()
    provider.key = "fixture"
    provider.models = client.app.state.provider.models
    seen = []
    async def post(payload, timeout):
        seen.append(payload["response_format"]["type"])
        if len(seen) == 1:
            httpx.Response(400, json={"error": {"code": "json_validate_failed"}},
                           request=httpx.Request("POST", "https://example.invalid")).raise_for_status()
        return {"choices": [{"message": {"content": grounded("Fixture", "UNKNOWN-8")}}]}
    monkeypatch.setattr(provider, "_post", post)
    monkeypatch.setattr(client.app.state.provider, "complete", provider.complete)
    monkeypatch.setattr(client.app.state.settings, "max_calls", 2)
    body = run(client)
    assert seen == ["json_schema", "json_object"]
    assert body["answer"] is None and "unknown_citation_ids" in body["signals"]


def test_document_scoped_acronym_uses_selected_corpus(client):
    question = "What does ID stand for in the uploaded document?"
    body = client.post("/query?run=true", json={"question": question, "corpus": "uploads"}).json()
    assert body["plan"]["decisions"]["needs_retrieval"]
    assert body["answer"] is None and not body["evidence"]
