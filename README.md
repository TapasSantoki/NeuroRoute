# NeuroRoute

NeuroRoute is a four-day prototype for **SNH-AI-02, Self-Optimizing AI Inference Architecture**. The challenge asks how much computation an input needs. A fixed pipeline can overspend on simple questions and give complex ones too little evidence or verification. NeuroRoute answers general questions and questions about a fictional event, Meridian Build Weekend. Each response comes with the plan, the actual operations and the reason execution stopped. [Original challenge, pages 3–5](AI%20Track%20_%20SpectoV%20National%20Hackathon.pdf)

## Architecture

```mermaid
flowchart TD
  UI[Next.js dashboard] --> API[FastAPI]
  API --> C[TF-IDF + logistic regression]
  C --> P{Route policy}
  P -->|Direct| S[Small LLM]
  P -->|Lookup| R[Retrieve top three sections]
  P -->|Synthesis| R
  R -->|Lookup| S
  R -->|Synthesis| L[Strong LLM]
  L --> V[Small verifier]
  S --> H{Confidence check}
  V --> H
  H -->|Low, budget available| E[One escalation]
  E --> L
  H -->|Done or limits reached| T[Answer, clarification or abstention]
  T --> DB[(SQLite trace and usage)]
  DB --> UI
```

- **Classification.** Word TF-IDF unigrams/bigrams and Scikit-learn logistic regression predict Direct, Lookup or Synthesis. The 90 labeled questions comprise 45 training, 15 validation and 30 held-out examples. The winning classifier probability is shown separately from answer confidence. Below 0.65 the router selects Synthesis.
- **Retrieval.** A pinned Sentence Transformers MiniLM encoder produces normalized 384-dimensional embeddings. FAISS exact inner-product search returns three of the 12 handbook sections. Citations open their original text. The validation-selected similarity gate is 0.30.
- **Generation and verification.** Groq GPT-OSS 20B handles direct answers, cited lookups and verification. GPT-OSS 120B drafts synthesis answers and revisions. The verifier checks the proposed answer against the passages and returns a verdict, a reason and supporting IDs. Confidence bands reflect available signals and can be wrong.
- **Escalation and termination.** Low confidence can send a direct answer through retrieval and strong generation, or a lookup/synthesis draft through strong revision and verification. Inadequate evidence can prompt clarification. Unreliable final drafts are withheld. The default ceiling is one escalation, four calls, 25 seconds and an estimated USD 0.02 per request.
- **Observability.** Monotonic timers, reported tokens and per-model prices feed the actual graph and request history. Missing usage remains unknown. SQLite stores each request and its steps transactionally. The benchmark dashboard reads only published completed evaluations and can replay archived traces without a key.
- **Stack.** Python 3.12, FastAPI, Scikit-learn, Sentence Transformers, FAISS, HTTPX, Groq and SQLite. The frontend uses Next.js, React and Tailwind CSS. Tests use pytest and Playwright with Chromium.

## Install and run

Tested on Windows PowerShell with Python 3.12 and Node 24. Use a trusted local checkout. Initial dependency and model downloads require network access.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python -m scripts.train_classifier
.\.venv\Scripts\python -m scripts.build_index
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

For live generation, set `GROQ_API_KEY` in the root `.env` and restart FastAPI. The backend reads it. Leave the frontend free of credentials. The model IDs are configurable via `SMALL_MODEL` and `STRONG_MODEL`. When changing a model, set its input/output prices per million tokens in `MODEL_RATES_JSON`. `MAX_MODEL_CALLS`, `REQUEST_TIMEOUT_SECONDS` and `MAX_REQUEST_USD` control the limits. [Create a Groq key](https://console.groq.com/keys) · [Model pricing](https://console.groq.com/docs/models)

Run each command from the repository root in a separate terminal:

```powershell
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
npm.cmd --prefix frontend run dev -- --hostname 127.0.0.1 --port 3000
```

Open [Inference](http://127.0.0.1:3000), [Benchmark comparison](http://127.0.0.1:3000/benchmark) or [API docs](http://127.0.0.1:8000/docs). Ask “What time does event registration close?” and expand REG-1. For synthesis try “Can a late volunteer register on January 11 if the coordinator approved in writing?” Plain `POST /query` plans without executing. Add `?run=true` to execute. Set the JSON field `mode` to `baseline` for the fixed path.

## Evaluation protocol

Every held-out question runs once per mode. A single warmed service alternates mode order by question, pauses between sequential requests and preserves failures. The baseline always requests retrieval, strong drafting and small verification before accepting or abstaining. Both modes use the same corpus, prompts for each shared operation, models, prices and ceilings. The baseline’s grounding requirement disadvantages it on general-knowledge questions.

The grading packet shuffles answers and hides mode labels. Review each against the frozen expected facts, passage IDs and expected abstentions. Accept equivalent wording. Count missing facts, insufficient citations, incorrect answers, erroneous abstentions and service errors as misses. The reviewed grades and mapping back to recorded requests are shareable. The benchmark’s relative change is (adaptive − baseline) / baseline. Latency is server inference before SQLite commit and HTTP serialization. p95 uses linear interpolation. Cost is estimated from provider-reported tokens and configured prices.

```powershell
# Recompute published metrics without making any API calls.
.\.venv\Scripts\python -m scripts.report benchmarks/meridian-v1

# Collect a NEW live run with the existing local classifier and index.
.\.venv\Scripts\python -m scripts.evaluate artifacts/new-evaluation
```

For a new run, grade only `blind.json`, producing `grades.json` keyed by blind code with a boolean `pass` and a short `reason`. Run `scripts.report` on that directory. Each scored run needs 60 unique case/mode pairs. Publish a reviewed run under `benchmarks/` to make it available to the dashboard. Raw runs inside `artifacts/` are Git-ignored.

## Verification

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m scripts.check_day1
npm.cmd --prefix frontend run build
# With both servers running:
node frontend/check-browser.mjs --day3
node frontend/check-benchmark.mjs
```

The first browser script makes live calls. The second replays archived data. Both default to local Microsoft Edge. Set `EDGE_PATH` to another Chromium executable when needed. The full setup, scoring artifacts and measured results are intended for local review. See [progress](PROGRESS.md), [three-minute demo](DEMO.md) and [technical interview](INTERVIEW.md).

## Final benchmark · 5 December 2026

**The demo target was met on median latency and answer quality.** The complete estimated mean-cost comparison is unavailable. See the [raw responses and traces](benchmarks/meridian-v1/raw.jsonl), [blind grades](benchmarks/meridian-v1/grades.json), [configuration and hashes](benchmarks/meridian-v1/manifest.json) and [recomputable summary](benchmarks/meridian-v1/summary.json).

| Metric | Adaptive | Fixed baseline |
|---|---:|---:|
| Correct answers | 22/30 (73.3%) | 9/30 (30.0%) |
| Direct / Lookup / Synthesis passes out of ten each | 8 / 9 / 5 | 0 / 7 / 2 |
| Selected initial route matches label | 24/30 | 10/30 |
| Dispatched model calls | 55 | 60 |
| Reported input / output tokens, partial | 15,127 / 15,543 | 17,261 / 14,344 |
| Known provider-step estimated USD, partial | $0.01138209 | $0.01132916 |
| Median / p95 server latency | 1.814 s / 7.044 s | 2.861 s / 3.802 s |
| Escalations | 9/30 | 0/30 |
| Terminal abstentions / clarification requests | 3 / 5 | 21 / 0 |

Adaptive gained 13 passes (+43.3 percentage points), dispatched 8.3% fewer calls and reduced median latency by 36.6%. Its p95 increased 85.3%. The classifier itself got 26/30 labels right with macro-F1 0.8623. The confidence gate changes the selected route for some predictions. Baseline route agreement simply reflects its constant Synthesis plan.

One adaptive execution received provider HTTP 400. One baseline execution timed out. Each was retained and graded a miss, including the timeout on an otherwise unanswerable question. Their unavailable usage prevents computing complete total tokens, costs or a cost-change percentage. The subtotals include reported steps within incomplete requests. These are price estimates rather than billing records.

## Scope, security and next steps

The MVP implements the challenge’s classifier, per-input graph, at least three computational components, evidence checks, escalation, termination and measured comparison. Retrieval is its only tool. It recognizes some text references to unsupported media and requests a transcript or description. It has no media understanding or general external action execution.

Use localhost for the demo. The history API exposes local questions and answers without user isolation. Only train/load trusted local joblib artifacts and trusted pinned encoder weights. The frozen environment’s advisory scan flagged pip 24.0, sentence-transformers 5.1.2 and transformers 4.57.6. Upgrading and revalidating those packages is deployment work. The frontend lockfile audit reported zero advisories at verification time.

This is one run on a shared machine with one blinded grading pass by the coding assistant. Groq output and latency vary. Similarity and verifier agreement do not guarantee entailment. Before deployment, repeat the evaluation with independent graders and broader queries, harden authentication and retention, review dependency updates, and measure the quality/latency trade-off under concurrency.

## Judging and submission

1. Start with the archived [benchmark comparison](http://127.0.0.1:3000/benchmark). The 60 answers, grades and traces are included in Git. The benchmark page needs the local API and startup artifacts, but replay requires no Groq credential.
2. Follow [DEMO.md](DEMO.md) for the three-minute presentation. Use the inference dashboard for new questions when a Groq key is configured.
3. Review the final commits with `git log --oneline -3`. To submit the private GitHub repository, push with `git push origin main` and grant the intended judges read access, or submit a source archive according to the organizer's instructions. Share only tracked files; the environment file, SQLite history, encoder weights and generated indexes belong on the local machine.
