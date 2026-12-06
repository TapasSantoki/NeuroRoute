"""Focused live QA with synthetic inputs. Supply a fresh output filename per run."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from backend.app.main import create_app


def main(path):
    questions = [
        "What is the capital of Peru?", "Name the capital city of Peru.",
        "Define photosynthesis.", "Where is that?",
        "When does Zephyr Summit registration close?",
        "When does Meridian Build Weekend registration close?",
        "Can a Meridian volunteer register late with written coordinator approval?",
        "When does zephyr summit registration close?",
    ]
    with Path(path).open("x", encoding="utf8") as log, TemporaryDirectory() as folder:
        with TestClient(create_app(db_path=Path(folder) / "runs.sqlite3")) as client:
            for question in questions:
                response = client.post("/query?run=true", json={"question": question})
                body = response.json()
                print(json.dumps({"question": question, "http": response.status_code, "result": body}), file=log, flush=True)
                assert client.get("/history/" + body["request_id"]).json() == body
                print(question, response.status_code, body["plan"]["route"], body["answer"], body["stop_reason"], body["error"], flush=True)
                if body["error"] and "HTTP 429" in body["error"]:
                    break


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    main(sys.argv[1])
