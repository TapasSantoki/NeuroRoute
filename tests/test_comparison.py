import json
from pathlib import Path

import pytest

from backend.app.provider import Completion, ProviderError
from backend.app.schemas import ComparisonResponse
from scripts.evaluate import EVALUATION_MODES, save
from scripts.report import load, make_report
from test_day2 import client


def test_all_modes_and_accounting(client, monkeypatch):
    provider = client.app.state.provider
    original = provider.complete
    def reply(messages, tier, step, timeout, max_tokens):
        if step in ("small_answer", "strong_answer"):
            assert "passages" not in json.loads(messages[-1]["content"])
            assert tier == ("small" if step == "small_answer" else "strong")
            return Completion("4", 10, 5)
        return original(messages, tier, step, timeout, max_tokens)
    monkeypatch.setattr(provider, "complete", reply)
    r = client.post("/compare", json={"question": "What is 2+2?", "modes": EVALUATION_MODES})
    assert r.status_code == 200
    batch = ComparisonResponse.model_validate(r.json())
    assert not batch.skipped_modes
    calc, small, strong, fixed = batch.runs
    assert calc.answer == "4" and calc.totals.provider_calls == 0
    for run,model in [(small,"test-double"),(strong,"test-strong")]:
        assert run.answer == "4" and not run.evidence and not run.escalations
        assert run.trace[-1].model == model and not run.verification
        assert run.totals.provider_calls == 1
        assert (run.totals.input_tokens,run.totals.output_tokens) == (10,5)
        assert run.totals.cost_usd == pytest.approx(.00003)
        assert run.totals.elapsed_ms >= sum(s.elapsed_ms for s in run.trace)
    assert fixed.plan.steps == ["retrieve_top_3","strong_draft","small_verify"]
    for run in batch.runs:
        assert client.get(f"/history/{run.request_id}").json() == run.model_dump(mode="json")


@pytest.mark.parametrize("question,modes", [
    (" ",["adaptive","baseline"]), ("x",["adaptive"]), ("x",["unknown","adaptive"]),
    ("x",["adaptive","adaptive"]), ("x",["always_small","always_strong"]),
])
def test_invalid_comparison(client, question, modes):
    assert client.post("/compare",json=dict(question=question,modes=modes)).status_code == 422


@pytest.mark.parametrize("code,expected", [(429,2),(400,3)])
def test_partial_failures(client,monkeypatch,code,expected):
    def fail(*args):
        raise ProviderError(f"Groq returned HTTP {code}.")
    monkeypatch.setattr(client.app.state.provider,"complete",fail)
    payload = {"question":"2+2","modes":["adaptive","always_small","always_strong"]}
    batch = client.post("/compare",json=payload).json()
    assert len(batch["runs"]) == expected
    assert batch["skipped_modes"] == payload["modes"][expected:]
    for run in batch["runs"][1:]:
        assert run["status"] == "error" and run["totals"]["cost_usd"] is None
        assert client.get("/history/"+run["request_id"]).json() == run


def test_four_mode_report_contract(tmp_path):
    # Exercise aggregation only with explicitly duplicated fixture outcomes.
    folder = Path(__file__).resolve().parents[1] / "benchmarks/meridian-v2"
    rows = list(map(json.loads,(folder/"raw.jsonl").read_text(encoding="utf8").splitlines()))
    key, grades = load(folder/"key.json"), load(folder/"grades.json")
    lookup = {tuple(pair):code for code,pair in key.items()}
    with (tmp_path/"raw.jsonl").open("w",encoding="utf8") as out:
        for row in rows:
            original = row["result"]["mode"]
            for mode in ([original] if original=="adaptive" else ["baseline","always_small","always_strong"]):
                row["result"]["mode"] = mode
                out.write(json.dumps(row)+"\n")
                if mode != original:
                    code = lookup[row["case"]["id"],original]
                    key[mode+code] = [row["case"]["id"],mode]
                    grades[mode+code] = grades[code]
    save(tmp_path/"key.json",key)
    save(tmp_path/"grades.json",grades)
    save(tmp_path/"manifest.json",dict(started_utc="fixture",modes=EVALUATION_MODES))
    report = make_report(tmp_path)
    assert len(report["pairs"]) == 120
    assert set(report["change_pct_by_control"]) == set(EVALUATION_MODES)-{"adaptive"}

@pytest.mark.parametrize("mode,expected_tier", [("always_small","small"),("always_strong","strong")])
def test_model_only_general_knowledge_without_retriever(client,monkeypatch,mode,expected_tier):
    def unavailable(*args):
        raise AssertionError("A model-only control must skip retrieval")
    monkeypatch.setattr(client.app.state.retriever,"search",unavailable)
    def answer(messages,tier,step,timeout,max_tokens):
        assert tier == expected_tier
        assert json.loads(messages[-1]["content"]) == {"question":"What is a rainbow?"}
        return Completion("An arc of colors formed by light in water droplets.", 40, 12)
    monkeypatch.setattr(client.app.state.provider,"complete",answer)
    payload = {"question":"What is a rainbow?", "mode":mode}
    result = client.post("/query?run=true",json=payload).json()
    assert result["status"] == "answered" and result["answer_confidence"] == "medium"
    assert not result["citations"] and not result["verification"]
    monkeypatch.setattr(client.app.state.settings,"max_calls",0)
    capped = client.post("/query?run=true",json=payload).json()
    assert capped["stop_reason"] == "call_limit" and capped["totals"]["provider_calls"] == 0


def test_invalid_single_mode(client):
    assert client.post("/query?run=true",json={"question":"hello","mode":"other"}).status_code == 422
