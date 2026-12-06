"""Collect live paired results. Supply a NEW output directory for every run."""
import argparse
import csv
import hashlib
import json
import random
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.classifier import MODEL_PATH, ROOT, classify
from backend.app.main import create_app
from backend.app.retrieval import INDEX, ENCODER, REVISION
from scripts.train_classifier import DATA_PATH


EVALUATION_MODES = ("adaptive", "always_small", "always_strong", "baseline")


def cases():
    with DATA_PATH.open(encoding="utf8", newline="") as stream:
        held = [row for row in csv.DictReader(stream) if row["split"] == "test"]
    if len(held) != 30 or len({r["id"] for r in held}) != 30:
        raise ValueError("Expected 30 unique held-out cases")
    return held


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def blind_rows(rows):
    shuffled = list(rows)
    random.SystemRandom().shuffle(shuffled)
    packet, key = [], {}
    for i, row in enumerate(shuffled):
        code = f"G{i+1:02}"
        body = row["result"]
        case = row["case"]
        packet.append(dict(code=code, question=case["question"], required=case["expected_facts"],
                           sources=case["source_ids"], answer=body["answer"], citations=body["citations"],
                           status=body["status"], stop_reason=body["stop_reason"]))
        key[code] = [case["id"], body["mode"]]
    return packet, key


def collect(out, pause):
    held = cases()
    out.mkdir(parents=True, exist_ok=False)
    app = create_app()
    with TestClient(app) as client:
        if not app.state.provider.key or app.state.retriever is None:
            raise RuntimeError("Configure Groq and build the FAISS index first")
        classify(app.state.classifier, "warmup")
        app.state.retriever.search("warmup")
        manifest = dict(started_utc=datetime.now(timezone.utc).isoformat(),
                        git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                        modes=EVALUATION_MODES, corpus="handbook", retrieval="hybrid", models=app.state.provider.models, encoder=ENCODER, revision=REVISION,
                        settings=app.state.settings.model_dump(), pause_seconds=pause,
                        hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (DATA_PATH, MODEL_PATH, INDEX, ROOT/"backend/app/provider.py",
                                          ROOT/"backend/app/policy.py", ROOT/"backend/app/executor.py",
                                          ROOT/"backend/app/retrieval.py", ROOT/"backend/app/ranking.py",
                                          ROOT/"backend/app/grounding.py")})
        save(out/"manifest.json", manifest)
        rows = []
        with (out/"raw.jsonl").open("x", encoding="utf8", buffering=1) as raw:
            for i, case in enumerate(held):
                offset = i % len(EVALUATION_MODES)
                order = EVALUATION_MODES[offset:] + EVALUATION_MODES[:offset]
                for mode in order:
                    response = client.post("/query?run=true", json=dict(question=case["question"],
                                           case_id=case["id"], mode=mode, corpus="handbook", retrieval="hybrid"))
                    body = response.json()
                    row = dict(case=case, result=body, http_status=response.status_code)
                    raw.write(json.dumps(row, ensure_ascii=False) + "\n")
                    rows.append(row)
                    print(len(rows), case["id"], mode, body["status"], flush=True)
                    delay = pause
                    error = body.get("error") or ""
                    if "HTTP 429" in error:
                        retry = re.search(r"retry after ([\d.]+)", error)
                        delay = max(delay, float(retry[1]) if retry else 60)
                    time.sleep(delay)
    packet, key = blind_rows(rows)
    save(out/"blind.json", packet)
    save(out/"key.json", key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pause", type=float, default=4)
    args = parser.parse_args()
    if args.pause < 0:
        parser.error("pause must be nonnegative")
    collect(args.directory, args.pause)
