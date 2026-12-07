"""Collect live paired results. Supply a NEW output directory for every run."""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.classifier import MODEL_PATH, ROOT, classify
from backend.app.main import create_app
from backend.app.retrieval import INDEX, ENCODER, REVISION
from backend.app.schemas import QueryResponse
from scripts.train_classifier import DATA_PATH


EVALUATION_MODES = ("adaptive", "always_small", "always_strong", "baseline")
EXECUTION_STATUSES = ("unattempted", "in_progress", "completed", "failed", "interrupted")
REQUIRED_RESPONSE_FIELDS = {
    "request_id", "mode", "status", "prediction", "plan", "answer", "citations",
    "trace", "stop_reason", "totals",
}


def cases():
    with DATA_PATH.open(encoding="utf8", newline="") as stream:
        held = [row for row in csv.DictReader(stream) if row["split"] == "test"]
    if len(held) != 30 or len({r["id"] for r in held}) != 30:
        raise ValueError("Expected 30 unique held-out cases")
    return held


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def save_atomic(path, value):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def persist_ledger(path, ledger, raw_response_count):
    ledger["updated_utc"] = datetime.now(timezone.utc).isoformat()
    ledger["counts"] = dict(Counter(item["status"] for item in ledger["executions"]))
    for status in EXECUTION_STATUSES:
        ledger["counts"].setdefault(status, 0)
    ledger["raw_response_count"] = raw_response_count
    save_atomic(path, ledger)


def validate_response(response, expected_mode):
    try:
        body = response.json()
    except Exception as exc:
        return None, f"malformed_json:{type(exc).__name__}"
    if not isinstance(body, dict):
        return None, "invalid_response:expected_object"
    missing = sorted(REQUIRED_RESPONSE_FIELDS - body.keys())
    if missing:
        return None, "invalid_response:missing_fields:" + ",".join(missing)
    try:
        QueryResponse.model_validate(body)
    except ValidationError as exc:
        locations = sorted({
            ".".join(str(part) for part in error["loc"])
            for error in exc.errors(include_input=False)
        })
        return None, "invalid_response:fields:" + ",".join(locations[:8])
    if body["mode"] != expected_mode:
        return None, "invalid_response:mode_mismatch"
    if body["status"] == "planned":
        return None, "invalid_response:execution_not_run"
    return body, None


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
    planned = []
    for index, case in enumerate(held):
        offset = index % len(EVALUATION_MODES)
        order = EVALUATION_MODES[offset:] + EVALUATION_MODES[:offset]
        planned.extend((case, mode) for mode in order)
    pairs = [(case["id"], mode) for case, mode in planned]
    if len(pairs) != len(set(pairs)):
        raise ValueError("Evaluation plan contains duplicate case/mode pairs")

    started = datetime.now(timezone.utc).isoformat()
    ledger = {
        "schema_version": 1,
        "run_status": "running",
        "grading_status": "not_started",
        "started_utc": started,
        "planned_count": len(planned),
        "counts": {},
        "raw_response_count": 0,
        "executions": [
            {"case_id": case["id"], "mode": mode, "status": "unattempted",
             "started_utc": None, "finished_utc": None, "http_status": None,
             "request_id": None, "raw_recorded": False, "error": None}
            for case, mode in planned
        ],
    }
    ledger_path = out / "execution-ledger.json"
    persist_ledger(ledger_path, ledger, 0)
    rows = []
    try:
        app = create_app()
        with TestClient(app) as client:
            if not app.state.provider.key or app.state.retriever is None:
                raise RuntimeError("Configure Groq and build the FAISS index first")
            classify(app.state.classifier, "warmup")
            app.state.retriever.search("warmup")
            manifest = dict(started_utc=started,
                            git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                            modes=EVALUATION_MODES, corpus="handbook", retrieval="hybrid", models=app.state.provider.models,
                            encoder=ENCODER, revision=REVISION, execution_ledger=ledger_path.name,
                            settings=app.state.settings.model_dump(), pause_seconds=pause,
                            hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                    for p in (DATA_PATH, MODEL_PATH, INDEX, ROOT/"backend/app/provider.py",
                                              ROOT/"backend/app/policy.py", ROOT/"backend/app/executor.py",
                                              ROOT/"backend/app/retrieval.py", ROOT/"backend/app/ranking.py",
                                              ROOT/"backend/app/grounding.py")})
            save(out/"manifest.json", manifest)
            with (out/"raw.jsonl").open("x", encoding="utf8", buffering=1) as raw:
                for (case, mode), execution in zip(planned, ledger["executions"]):
                    execution["status"] = "in_progress"
                    execution["started_utc"] = datetime.now(timezone.utc).isoformat()
                    persist_ledger(ledger_path, ledger, len(rows))
                    try:
                        response = client.post("/query?run=true", json=dict(question=case["question"],
                                               case_id=case["id"], mode=mode, corpus="handbook", retrieval="hybrid"))
                        body, diagnostic = validate_response(response, mode)
                        http_status = response.status_code
                    except KeyboardInterrupt:
                        raise
                    except Exception as exc:
                        body, diagnostic, http_status = None, f"application_exception:{type(exc).__name__}", None

                    delay = pause
                    if diagnostic:
                        execution["status"] = "failed"
                        execution["error"] = diagnostic
                    else:
                        row = dict(case=case, result=body, http_status=http_status)
                        raw.write(json.dumps(row, ensure_ascii=False) + "\n")
                        raw.flush()
                        rows.append(row)
                        execution["raw_recorded"] = True
                        execution["request_id"] = body["request_id"]
                        if http_status >= 400 or body["status"] == "error":
                            execution["status"] = "failed"
                            execution["error"] = "error_response"
                        else:
                            execution["status"] = "completed"
                        error = body.get("error") or ""
                        if "HTTP 429" in error:
                            retry = re.search(r"retry after ([\d.]+)", error)
                            delay = max(delay, float(retry[1]) if retry else 60)

                    execution["http_status"] = http_status
                    execution["finished_utc"] = datetime.now(timezone.utc).isoformat()
                    persist_ledger(ledger_path, ledger, len(rows))
                    print(len(rows), case["id"], mode, execution["status"], flush=True)
                    time.sleep(delay)

        if len(rows) != len(planned):
            ledger["run_status"] = "incomplete"
            ledger["grading_status"] = "not_generated"
            persist_ledger(ledger_path, ledger, len(rows))
            return

        ledger["run_status"] = "finalizing"
        ledger["grading_status"] = "staging"
        persist_ledger(ledger_path, ledger, len(rows))
        packet, key = blind_rows(rows)
        blind_stage = out / "blind.json.staged"
        key_stage = out / "key.json.staged"
        save_atomic(blind_stage, packet)
        save_atomic(key_stage, key)
        os.replace(blind_stage, out / "blind.json")
        os.replace(key_stage, out / "key.json")
        ledger["run_status"] = "completed"
        ledger["grading_status"] = "ready"
        persist_ledger(ledger_path, ledger, len(rows))
    except BaseException as exc:
        for execution in ledger["executions"]:
            if execution["status"] == "in_progress":
                execution["status"] = "interrupted" if not isinstance(exc, Exception) else "failed"
                execution["error"] = (f"interrupted:{type(exc).__name__}" if not isinstance(exc, Exception)
                                      else f"collector_exception:{type(exc).__name__}")
                execution["finished_utc"] = datetime.now(timezone.utc).isoformat()
        ledger["run_status"] = "interrupted" if not isinstance(exc, Exception) else "failed"
        ledger["grading_status"] = "not_ready"
        persist_ledger(ledger_path, ledger, len(rows))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pause", type=float, default=4)
    args = parser.parse_args()
    if args.pause < 0:
        parser.error("pause must be nonnegative")
    collect(args.directory, args.pause)
