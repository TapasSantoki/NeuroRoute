import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.evaluation import router
from fastapi import FastAPI
from scripts.report import all_known_sum, load, make_report

RUN = Path(__file__).resolve().parents[1] / "benchmarks/meridian-v1"


@pytest.mark.parametrize("directory", sorted(p.parent for p in RUN.parent.glob("*/summary.json")))
def test_published_report_recomputes(directory):
    assert make_report(directory) == load(directory / "summary.json")
    assert all_known_sum([.001, None, .002]) is None


def test_missing_pair_rejected(tmp_path):
    rows = (RUN / "raw.jsonl").read_text(encoding="utf8").splitlines()
    (tmp_path/"raw.jsonl").write_text("\n".join(rows[:-1]), encoding="utf8")
    for name in ["grades.json", "key.json", "manifest.json"]:
        (tmp_path/name).write_bytes((RUN/name).read_bytes())
    with pytest.raises(ValueError, match="pair"):
        make_report(tmp_path)


def test_latest_and_replay():
    service = FastAPI()
    service.include_router(router)
    with TestClient(service) as client:
        report = client.get("/evaluation/latest").json()
        assert len(report["pairs"]) == 30 * len(report["modes"])
        for pair in report["pairs"]:
            body = client.get("/evaluation/latest/runs/" + pair["request_id"]).json()
            assert body["mode"] == pair["mode"] and body["request_id"] == pair["request_id"]
        assert client.get("/evaluation/latest/runs/unknown").status_code == 404
        original = client.get("/evaluation/latest", params={"version": "meridian-v1"}).json()
        assert original == load(RUN / "summary.json")
        request = original["pairs"][0]["request_id"]
        assert client.get("/evaluation/latest/runs/" + request, params={"version": original["run"]}).status_code == 200
        assert client.get("/evaluation/latest", params={"version": "unknown"}).status_code == 404
