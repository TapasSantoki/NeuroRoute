from test_day2 import client


def test_history_summary_matches_persisted_trace(client):
    run = client.post("/query?run=true", json={"question": "What is 3+4?"}).json()
    row = client.get("/history").json()[0]
    assert row["id"] == run["request_id"]
    assert row["route"] == run["plan"]["route"] == "calculator"
    assert row["provider_calls"] == run["totals"]["provider_calls"] == 0
    assert row["confidence"] == run["answer_confidence"]
    assert row["escalations"] == len(run["escalations"])


def test_system_reports_only_public_runtime_configuration(client):
    info = client.get("/system").json()
    assert set(info) == {"classifier_loaded", "index_loaded", "settings", "models"}
    assert info["classifier_loaded"] and info["index_loaded"]
    assert info["settings"]["policy_version"] == client.app.state.settings.policy_version
    assert "rates" not in info["settings"]
