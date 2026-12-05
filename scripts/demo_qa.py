"""Fixed live smoke matrix. Each attempt is saved, including rejected HTTP inputs."""
import argparse
import json
import re
import time
from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.classifier import ROOT
from backend.app.provider import GroqProvider

PRIMARY = {
    "ram": "What does RAM stand for?",
    "badge": "Which items must I show at badge pickup?",
    "deadline": "When does event registration close?",
    "demo_deadline": "What time does event registration close?",
    "multi": "Can a sponsored guest visit the exhibition and then work in Maple Room?",
    "volunteer": "Can a late volunteer register on January 11 if the coordinator approved in writing?",
}
EXTRAS = {"paraphrase":"By what date and time do ordinary participants need to sign up?",
          "ambiguous":"When is it due?", "missing":"What number do I call for the shuttle bus?",
          "image":"Describe the attached image.", "audio":"Please transcribe my audio recording.",
          "empty":"   ", "invalid":42}


def run(path):
    app = create_app(db_path=ROOT/"artifacts/demo-qa.sqlite3")
    with TestClient(app, raise_server_exceptions=False) as client, path.open("x", encoding="utf8", buffering=1) as log:
        provider = app.state.provider
        if not isinstance(provider, GroqProvider) or not provider.key:
            raise RuntimeError("The live demo requires the configured Groq provider and GROQ_API_KEY.")
        send = provider.complete
        calls = []
        def capture(*args):
            reply = send(*args)
            calls.append({"step":args[2], "text":reply.text})
            return reply
        provider.complete = capture
        for label, question in list(PRIMARY.items()) * 3 + list(EXTRAS.items()):
            calls.clear()
            response = client.post("/query?run=true",json={"question":question})
            try:
                body = response.json()
            except ValueError:
                body = {"status": "error", "error": "Non-JSON HTTP response"}
            log.write(json.dumps(dict(label=label, question=question, http=response.status_code,
                                      response=body, completions=calls),ensure_ascii=False)+"\n")
            print(label,response.status_code,body.get("status"),body.get("signals"),flush=True)
            wait = re.search(r"retry after ([\d.]+)",body.get("error") or "")
            time.sleep(max(4,float(wait[1]) if wait else 0))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    run(parser.parse_args().path)
