"""Serve completed, shareable evaluation artifacts only."""
import json

from fastapi import APIRouter, HTTPException

from .classifier import ROOT

router = APIRouter(prefix="/evaluation")


def latest():
    candidates = []
    for path in (ROOT / "benchmarks").glob("*/summary.json"):
        report = json.loads(path.read_text(encoding="utf8"))
        candidates.append((report["started_utc"], path.parent, report))
    if not candidates:
        raise HTTPException(404, "No completed benchmark")
    return max(candidates, key=lambda item:item[0])


@router.get("/latest")
def summary():
    return latest()[2]


@router.get("/latest/runs/{request_id}")
def replay(request_id: str):
    _, folder, _ = latest()
    with (folder/"raw.jsonl").open(encoding="utf8") as source:
        for line in source:
            row = json.loads(line)
            if row["result"]["request_id"] == request_id:
                return row["result"]
    raise HTTPException(404, "Unknown benchmark request")
