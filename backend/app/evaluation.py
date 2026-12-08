"""Serve completed, shareable evaluation artifacts only."""
import json

from fastapi import APIRouter, HTTPException, Response
from scripts.retrieval_eval import evaluate_archive

from .classifier import ROOT

router = APIRouter(prefix="/evaluation")


def latest(version=None):
    candidates = []
    for path in (ROOT / "benchmarks").glob("*/summary.json"):
        if version and path.parent.name != version:
            continue
        report = json.loads(path.read_text(encoding="utf8"))
        candidates.append((report["started_utc"], path.parent, report))
    if not candidates:
        raise HTTPException(404, "No completed benchmark")
    return max(candidates, key=lambda item:item[0])


@router.get("/latest")
def summary(response: Response, version: str | None = None):
    _, folder, report = latest(version)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    response.headers["X-Policy-Version"] = manifest["settings"]["policy_version"]
    public_report = dict(report)
    if folder.name == "scoped-evidence-v6-final":
        public_report["retrieval_quality"] = evaluate_archive(folder)
    return public_report


@router.get("/latest/runs/{request_id}")
def replay(request_id: str, version: str | None = None):
    _, folder, _ = latest(version)
    with (folder/"raw.jsonl").open(encoding="utf8") as source:
        for line in source:
            row = json.loads(line)
            if row["result"]["request_id"] == request_id:
                return row["result"]
    raise HTTPException(404, "Unknown benchmark request")
