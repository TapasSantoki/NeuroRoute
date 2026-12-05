# NeuroRoute
Adaptive inference for Meridian Build Weekend (SNH-AI-02). FastAPI classifies each question and plans the operations. Next.js submits it for execution and opens the supporting handbook sections.

## Run locally (PowerShell)
From the project root, use Python 3.12 and Node 24.
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python -m scripts.train_classifier
.\.venv\Scripts\python -m scripts.build_index
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```
Set GROQ_API_KEY in the root .env file. Start each process in its own terminal.
```powershell
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
npm.cmd --prefix frontend run dev -- --hostname 127.0.0.1 --port 3000
```
Open http://127.0.0.1:3000 after the API reports startup complete. Run `node frontend/check-browser.mjs` with both services running to exercise two live queries. Run `.\.venv\Scripts\python -m pytest -q` for local tests.

## Verified Day 2
Headless Edge returned HTTP 200 for Direct and Lookup with Groq's openai/gpt-oss-20b and opened REG-1. An earlier live answer omitted the date and another lacked valid citations. The successful rerun returned REG-1 and REG-2. See [progress](PROGRESS.md) for the run history.

## Execution policy
Adaptive execution can escalate once. A separate small-model call verifies strong drafts against retrieved passages. Use mode=baseline in the JSON request to run the fixed retrieve/draft/verify policy. GET /history lists the latest 50 completed executions and GET /history/{id} reopens a run. SQLite writes its request and all steps in one transaction.

Defaults: four model calls, one escalation, 25 seconds and USD 0.02 per request. Set MAX_MODEL_CALLS (0–4), REQUEST_TIMEOUT_SECONDS and MAX_REQUEST_USD in .env and restart FastAPI. MODEL_RATES_JSON accepts a JSON object mapping model IDs to [input,output] USD per million tokens. A custom model needs configured prices. Unknown usage stays null. Request text, evidence and responses are retained locally in artifacts/runs.sqlite3.

## Dashboard and acceptance checks
Submit a query and inspect the executed graph, classification bars, confidence signals, reviewer verdicts, retrieved sections, and inference charges. Open any recent request to replay its stored result without another model call. Run node frontend/check-browser.mjs --day3 from the project root with both servers running. It checks live Direct, Lookup and Synthesis, history replay and agreement between displayed USD and SQLite step costs. Local deterministic escalation and abstention checks run with .\.venv\Scripts\python -m pytest tests/test_day3.py -q. A returned clarification or abstention withholds the draft. A provider/configuration failure returns HTTP 503 with trace details.

### Manual scenarios

| Question or action | Inspect |
|---|---|
| What does ID stand for? | The Direct route, small model and class probabilities. |
| What time does event registration close? | The Lookup route. Open REG-1 and compare the date and time with the answer. |
| Can a late volunteer register on January 11 if the coordinator approved in writing? | The Synthesis route, strong-model draft, separate verifier verdict and REG-2. |
| Please transcribe this audio. | Text clarification, zero dispatched model calls. |
| Open an earlier run from Execution history. | Its original response, steps, confidence and costs. |

For one fixed-path smoke test, send a POST to http://127.0.0.1:8000/query?run=true with JSON `{"question":"What time does event registration close?","mode":"baseline"}` via the interactive API at http://127.0.0.1:8000/docs. The trace should include retrieval, strong draft and small verifier. The final paired benchmark belongs to Day 4.

Rates for the default models come from [Groq's model table](https://console.groq.com/docs/models). The dashboard reports server inference latency and estimated USD. Request history is intended for a trusted local machine.
