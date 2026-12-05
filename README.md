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
