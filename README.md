# NeuroRoute

NeuroRoute is a four-day prototype for **SNH-AI-02, Self-Optimizing AI Inference Architecture**. The challenge asks how much computation an input needs. A fixed pipeline can overspend on simple questions and give complex ones too little evidence or verification. NeuroRoute answers general questions and questions about a fictional event, Meridian Build Weekend. Each response comes with the plan, the actual operations and the reason execution stopped. [Original challenge, pages 3–5](AI%20Track%20_%20SpectoV%20National%20Hackathon.pdf)

### Challenge requirements and implementation evidence

The challenge statement describes a complexity estimator, per-input model/tool graph generation and execution, confidence checking, escalation or termination, cost and latency tracking, and measured comparison with a fixed pipeline. It calls for at least three computational components. The table maps those requirements to this prototype; it does not imply broader production readiness.

| Challenge requirement | Implemented behavior | Evidence |
|---|---|---|
| Estimate input complexity and route dynamically | A saved TF-IDF/logistic-regression classifier predicts Direct, Lookup or Synthesis; the policy uses its probabilities and budgets to choose the initial route. | [Classifier](backend/app/classifier.py), [policy](backend/app/policy.py), [routing tests](tests/test_day1.py) |
| Generate and execute a per-input computation graph with multiple components | The policy returns ordered steps; one executor records actual local, retrieval, generation, verification and escalation attempts. The UI distinguishes the initial plan from the recorded execution. | [Executor](backend/app/executor.py), [execution trace UI](frontend/app/RunDetails.jsx), [executor tests](tests/test_day3.py) |
| Check confidence and escalate or stop | Evidence, citations and verification inform bounded escalation, clarification or abstention; call, time and cost limits constrain execution. | [Grounding checks](backend/app/grounding.py), [policy](backend/app/policy.py), [reliability tests](tests/test_reliability.py) |
| Track computational cost and latency | Per-step and request traces record measured duration, provider usage and price estimates; unavailable usage remains unknown. | [Accounting](backend/app/accounting.py), [provider adapter](backend/app/provider.py), [SQLite store](backend/app/store.py) |
| Compare adaptive execution with a fixed pipeline | One frozen 30-case evaluation records four modes, 120 attempted executions and blind rubric grades. Adaptive scored 23/30 versus 18/30 for fixed grounded; limitations and incomplete usage are reported below. | [Frozen manifest](benchmarks/scoped-evidence-v6-final/manifest.json), [raw rows](benchmarks/scoped-evidence-v6-final/raw.jsonl), [grades](benchmarks/scoped-evidence-v6-final/grades.json), [summary](benchmarks/scoped-evidence-v6-final/summary.json) |

## Live workspace

Open [Overview](http://127.0.0.1:3000/) and choose **Open playground** to run a query. The pathway explorer opens saved adaptive executions. The performance strip identifies the published benchmark used for its metrics.

| Screen | What it reads or changes |
|---|---|
| Inference Playground | Runs the selected corpus and retrieval strategy through FastAPI. Inspect the initial plan, executed steps, confidence, verification, citations and usage. |
| Compare | Executes the same input in two to four modes, with side-by-side measurements and per-run traces. |
| Documents | Shows the bundled handbook, indexes uploads and confirms removal from future searches. |
| Analytics and Execution History | Read the latest 50 SQLite requests across all modes. Analytics filters that sample by mode. History opens the original saved response by request ID. |
| Benchmarks | Shows the final scoped-evidence-v6 four-mode evaluation and replays its graded traces; the historical day3-v1 and grounded-v2 archives remain available. |
| System Architecture and Settings | Explain service boundaries, show the running configuration and store browser preferences for theme, corpus and retrieval strategy. |

Light is the initial appearance. Choose Dark or System in Settings, or switch directly with the shell toggle. Manrope and JetBrains Mono load locally. [Desktop screenshot](qa/workspace/overview-desktop.png) · [Mobile screenshot](qa/workspace/analytics-mobile-dark.png)

## Document management and hybrid retrieval (hybrid-v4)

Open **Documents** on the dashboard. Upload a text PDF, UTF-8 Markdown or TXT file. After indexing, select **Uploaded documents** on the inference or live comparison page. The default corpus is the frozen event handbook. The strategy selector switches between hybrid and dense-only retrieval. Selecting a corpus affects retrieval steps. Direct and calculator routes can still answer without searching it.

| Endpoint | Contract |
|---|---|
| `POST /documents?filename=guide.md` | Raw file bytes with `Content-Type: application/octet-stream`. Returns HTTP 201 and indexed metadata after embedding succeeds. |
| `GET /documents` | Indexed uploads with filename, ID, byte size, chunk count, status and the configured per-file limit. |
| `DELETE /documents/{document_id}` | Remove the upload and its vectors. Missing ID returns 404. |
| `POST /query?run=true` and `POST /compare` | Optional JSON fields `corpus` (handbook/uploads) and `retrieval` (hybrid/dense). Results include corpus choice, version and retrieval diagnostics when search ran. |

Set `UPLOAD_MAX_BYTES` in the backend environment (default 2 MiB). PDF extraction uses pypdf 7.2.0 with parser limits, up to 100 pages and no OCR. Extraction rejects encrypted, empty and malformed PDFs, unsupported formats, unsafe filenames and binary text. Per extracted page/text unit limit is 250,000 characters. Heading/paragraph boundaries and 800-character wrapping define up to 200 chunks per document and 2,000 across the uploaded collection.

IDs derive from the filename and file bytes, then the chunk ordinal. Re-uploading identical bytes under the same name is idempotent. Changed bytes or a new filename create a separate document. Metadata and normalized embeddings are committed together to local SQLite. An upload search takes a consistent snapshot and builds an in-memory FAISS index from persisted vectors. Later searches exclude deleted documents. In-flight requests and historical traces can retain the old snapshot. Uploaded files never enter the handbook index or benchmark collector. This small synchronous library is shared by local users and has no tenant isolation. Retrieved passages can be sent to the configured LLM provider.

**Retrieval version bm25-rrf-v1.** FAISS ranks normalized embeddings by cosine. BM25 independently scores case-folded word tokens in section titles and text (k1=1.2, b=0.75, positive IDF). Only positive lexical matches enter fusion. Each candidate receives a contribution of 1/(k + one-based rank) from each list in which it appears. Equal fused scores follow the insertion order of the dense candidates first. `RETRIEVAL_CANDIDATES` defaults to 8 per list (range 3–50), and `RRF_CONSTANT` defaults to 60 (1–1000). Both modes send at most three passages. The evidence gate requires at least one selected passage with actual cosine ≥0.30. RRF ranks candidates and has no probabilistic interpretation. Dense-only uses FAISS order with the same evidence gate. The trace shows the constituent ranks, scores and chosen sources.

Source passages are untrusted data in both generation and verification prompts. Valid citation IDs must belong to the retrieved set. These checks reduce risk but cannot guarantee model adherence or factual entailment. The 0.30 cutoff was validated on the handbook and has no calibration guarantee for arbitrary uploads. Hybrid settings are initial defaults. This release has no new held-out performance estimate.

## Planner and calculator (introduced in calculator-v3)

`POST /query` returns the classifier prediction and an initial plan. The plan includes the selected route, reasons, initial call count and decisions for complexity, retrieval, calculator use, input modality, verification and resource ceilings. These requirements describe the initial path. The execution graph records later escalation. Complexity is a work estimate derived from the existing classifier, with a low-complexity override for recognized arithmetic. Recognized media-dependent questions plan text clarification.

In adaptive mode, try `What is (2+3)^2?`, `Calculate 12% of 200` or `Convert 1.25 km to m`. Append `?run=true` to execute. Expect 25, 24 and 1250 m respectively, with high deterministic confidence, one local calculator step, zero provider calls and zero estimated provider cost. The step result and duration survive history replay. Fixed baseline retains its grounded model pipeline for arithmetic.

Use decimal literals, +, -, *, /, parentheses, integer powers (^ or **), literal percentages and same-dimension conversions among mm/cm/m/km, s/min/h or g/kg. Arithmetic uses 28 significant digits, a 160-character expression limit, a bounded syntax tree and integer exponents from -32 to 32. Arbitrary Python, algebra and general word problems are outside this grammar. Invalid calculations request clarification. Existing request deadlines apply. Local computation still consumes CPU time.

The archived meridian-v1 report measured **day3-v1**. The archived meridian-v2 report measured **grounded-v2**. Neither measures calculator-v3. Timing and quality claims below apply only to their named archive.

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
- **Grounded answer format.** Generation returns a status, answer text and evidence IDs constrained to the retrieved passages. The verifier independently returns its verdict, reason and supporting IDs. The server validates both responses and retains the model's visible completions and validation reasons in the local execution trace. Configured replacement models must support Groq strict JSON schema output. When the draft and verifier both report missing support, execution can terminate before a revision.
- **Stack.** Python 3.12, FastAPI, Scikit-learn, Sentence Transformers, FAISS, HTTPX, Groq and SQLite. The frontend uses Next.js, React and Tailwind CSS. Tests use pytest and Playwright with Chromium.

## Install and run · Windows PowerShell

### Prerequisites

- Windows 10/11 x64, PowerShell 5.1 or later, Git, 64-bit Python 3.12 with the `py` launcher, and Node.js 20.9 or later (Node 24 recommended) with npm 9 or later.
- Internet access for the pinned Python packages, npm packages and the first download of the pinned Sentence Transformers encoder. Allow enough disk space for the Python/PyTorch environment and model files. CPU is supported; no GPU or Groq key is needed for setup and archive replay.

The setup script checks these versions. It does not install or upgrade Python, Node.js or system software.

### Quick start

```powershell
git clone https://github.com/TapasSantoki/NeuroRoute.git
Set-Location NeuroRoute
.\setup.ps1
.\start.ps1
```

`setup.ps1` creates `.venv` only when absent, installs the versions in `requirements.txt` with the inference-critical constraints in `requirements-constraints.txt`, and runs `npm ci` from the frontend lockfile. An existing unmarked `.venv` is checked against the pinned versions and left unchanged; if it is incompatible, setup stops with an explanation rather than changing it. Setup-managed environments can be completed safely after an interrupted install. It creates `.env` from `.env.example` only if no `.env` already exists. Existing environment files and generated artifacts are preserved.

The final benchmark's frozen `artifacts/classifier.joblib` is tracked and checksum-verified; setup never retrains or replaces it. `artifacts/validation.json` is an optional local report produced by the separate training script, not a serving prerequisite. The frozen question CSV and handbook source files are also tracked. Setup downloads the encoder `sentence-transformers/all-MiniLM-L6-v2` at its pinned revision to `artifacts/models/` and builds the local `artifacts/handbook.npz` index if absent. It verifies the dataset, frozen classifier and generated index against the final benchmark manifest. The encoder and index files, SQLite databases and user uploads remain local and ignored by Git. Setup does not make Groq requests or rerun a benchmark.

### Environment configuration

`.env` stays in the backend repository root and is never copied to the frontend. The template supplies the two configured model IDs. For live model generation, set `GROQ_API_KEY` locally in `.env`, then restart the backend. Do not commit or share the key. A key is **not** required to open the dashboard, replay the final or historical benchmark traces, inspect the system, or run local calculator queries. Without a key, live requests requiring an LLM return a provider-configuration error.

Keep the configured models and rates unchanged when comparing against published measurements. Model IDs and `MODEL_RATES_JSON` affect reported costs; request limits and retrieval settings are also configurable for experiments, but changing them means the published measurements no longer describe that configuration. [Create a Groq key](https://console.groq.com/keys) · [Model pricing](https://console.groq.com/docs/models)

### Startup, shutdown and URLs

`start.ps1` checks dependencies, `.env`, the classifier, the pinned encoder/index and the tracked final benchmark archive. It refuses to start if either port 8000 or 3000 is occupied, reports the owning process, and never terminates processes. It opens separate backend and frontend windows, checks `/system` and the dashboard's archived-report proxy, then prints the local URLs. Press **Ctrl+C** in each service window to stop it.

- Dashboard: [http://127.0.0.1:3000/](http://127.0.0.1:3000/)
- Playground: [http://127.0.0.1:3000/playground](http://127.0.0.1:3000/playground)
- Final benchmark: [http://127.0.0.1:3000/benchmark](http://127.0.0.1:3000/benchmark)
- FastAPI docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Backend system check: [http://127.0.0.1:8000/system](http://127.0.0.1:8000/system)

Startup checks only read the archived report; they do not execute inference or collect benchmark cases.

### Manual fallback

If you prefer individual commands, run setup steps from the repository root in a fresh checkout. These commands install into `.venv`; do not run them over a virtual environment you need to preserve. The `setup.ps1` workflow protects an existing unmarked environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements-constraints.txt
npm.cmd --prefix frontend ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
New-Item -ItemType Directory -Force artifacts, artifacts\models
```

The classifier is supplied as the frozen tracked artifact; do not run `scripts.train_classifier` for a normal install. To build the handbook index on a fresh checkout (only if `artifacts\handbook.npz` is absent):

```powershell
.\.venv\Scripts\python.exe -m scripts.build_index
```

The first index build downloads the pinned encoder. If the exact encoder snapshot is already present locally, `.\.venv\Scripts\python.exe -m scripts.build_index --offline` avoids network access. Do not rebuild over an existing frozen index.

Start the services in two PowerShell windows from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

```powershell
npm.cmd --prefix frontend run dev -- --hostname 127.0.0.1 --port 3000
```

Stop each with **Ctrl+C** in its own window. For a production frontend, run `npm.cmd --prefix frontend run build`, then `npm.cmd --prefix frontend run start -- --hostname 127.0.0.1 --port 3000` instead of the development command.

### Troubleshooting

- **A PowerShell script is blocked:** if your execution policy prevents running local scripts, use a process-scoped setting for that terminal: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then rerun the script. This does not change the machine-wide policy.
- **Port 8000 or 3000 is occupied:** `start.ps1` prints the owner name and PID and stops without killing anything. Inspect that process and stop it yourself if appropriate, then retry. Manual startup commands also report the bind error.
- **Missing Python modules or `node_modules`:** run `.\setup.ps1`; inspect its first failed step. It uses pinned requirements and `npm ci`, not package upgrades.
- **Encoder download fails:** ensure Hugging Face model downloads are reachable, then rerun `.\setup.ps1`. Partial downloads are left in the local model directory for the downloader to resume. No existing index is overwritten.
- **An artifact checksum fails:** setup stops rather than substituting a different classifier or index. Preserve the local artifact and compare it with the tracked final benchmark manifest before repairing the checkout.
- **Live query reports missing `GROQ_API_KEY`:** set the key in the root `.env` and restart the backend. Benchmark replay and local calculator queries still work without it.

## Live comparison

Open [Live comparison](http://127.0.0.1:3000/compare), enter a question and select one or more controls. Each card contains one independently persisted execution. Expand its details for retrieved passages, citations, verification, model steps and termination signals. Relative differences use (control − adaptive) / adaptive for the same question. A zero or unknown reference has no percentage. Errors and short-circuited calls can look fast, so read the outcome before interpreting latency.

| API mode | Components for supported text | Interpretation |
|---|---|---|
| `adaptive` | Existing calculator-v3 policy with optional retrieval, model calls, verification and escalation | Can stop locally on calculator tasks. |
| `always_small` | One small LLM answer using the Direct prompt | Uses model knowledge. No handbook retrieval, calculator, independent verifier or escalation. |
| `always_strong` | One strong LLM answer using the same Direct prompt | Same information and output allowance as always-small. |
| `baseline` (fixed grounded) | Top-three retrieval, strong draft, small verifier | Preserves the historical mode and evidence requirement. May withhold general-knowledge answers or terminate early on failure. |

All modes run classifier instrumentation and share the provider adapter, token pricing, deadlines, cost/call caps, trace format and SQLite store. Medium confidence on a model-only answer indicates a substantive response without independent verification. Grounded questions can require citations under the frozen rubric, which limits what model-only controls can score. Compare class-level results as well as totals.

`POST /query?run=true` accepts any mode above. `POST /compare` requires a question and two to four distinct modes including adaptive. It returns the question, an ordered list of full query responses in `runs`, and `skipped_modes`. Invalid selections return HTTP 422. A valid batch returns HTTP 200 with individual statuses, errors and request IDs. Arms execute sequentially with independent budgets. On a Groq 429 the failed attempt is saved and pending arms are skipped to avoid additional calls during the rate limit. The dashboard proxy allows 120 seconds for the default four-arm batch.

```powershell
$payload = @{question='What is 12% of 250?'; modes=@('adaptive','always_small','always_strong','baseline')} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/compare -ContentType application/json -Body $payload
```

## Evaluation protocol

Every held-out question runs once per mode. A single warmed service rotates the four-mode order by question, pauses between sequential requests and preserves failures. The baseline always requests retrieval, strong drafting and small verification before accepting or abstaining. All modes use identical prices, ceilings and prompts for shared operations. The grounded paths use the same corpus. The baseline’s grounding requirement disadvantages it on general-knowledge questions.

The grading packet shuffles answers and hides mode labels. Review each against the frozen expected facts, passage IDs and expected abstentions. Accept equivalent wording. Count missing facts, insufficient citations, incorrect answers, erroneous abstentions and service errors as misses. The benchmark’s relative change is (adaptive − baseline) / baseline. Latency is server inference before SQLite commit and HTTP serialization. p95 uses linear interpolation. Cost is estimated from provider-reported tokens and configured prices.

```powershell
# Recompute published metrics without making any API calls.
.\.venv\Scripts\python -m scripts.report benchmarks/meridian-v2
.\.venv\Scripts\python -m scripts.report benchmarks/meridian-v1

# Collect a NEW live run with the existing local classifier and index.
.\.venv\Scripts\python -m scripts.evaluate artifacts/new-evaluation
```

For a new run, grade only `blind.json`, producing `grades.json` keyed by blind code with a boolean `pass` and a short `reason`. Run `scripts.report` on that directory. New runs need 120 distinct rows (30 questions × four modes). The manifest declares the mode order. Historical two-mode runs retain their 60-row contract. New reports include adaptive percentage changes against each control. The original success target still refers to fixed grounded. Publish a reviewed run under `benchmarks/` to make it available to the dashboard. Raw runs inside `artifacts/` are Git-ignored.

The collector also writes `execution-ledger.json` before dispatching requests and atomically updates it as each case/mode pair moves through `unattempted`, `in_progress`, `completed`, `failed` or `interrupted`. Valid provider-error responses remain in `raw.jsonl` and must be graded as misses. Unexpected application exceptions and malformed or invalid responses are recorded with sanitized diagnostics; collection continues, but these missing raw pairs make the run incomplete. KeyboardInterrupt records the current arm as interrupted and leaves later arms unattempted. An abrupt process stop leaves the last atomic ledger state (possibly `in_progress`) and never claims completion. No automatic resume is attempted. The collector creates a new output directory only; the four-second default pause remains in effect, and an HTTP 429 still extends the pause according to Retry-After. `scripts.report` refuses ledger-backed runs unless all planned pairs, raw responses, blind grades and key mappings match. Four-mode reports include execution completion separately from rubric quality, question-category results and matched complete-usage cost comparisons. Incomplete runs cannot produce aggregate comparisons.

## Live reliability checks

The final 25-request demo matrix produced 19 supported answers, three clarifications, one appropriate abstention and two expected HTTP 422 responses. The six primary scenarios each ran three times. The registration deadline was supported by REG-1 on every repetition of either wording. The compound guest-access answer cited both REG-4 and VEN-1 in all three attempts. The sign-up paraphrase also succeeded. The review preserves all 72 API attempts across three cohorts, including pre-fix failures and the intermediate Groq error. [Trace investigation and scenario results](qa/REVIEW.md)

To repeat the matrix with live Groq, use a new output filename. The harness records each response, including invalid input, and uses a separate local demo SQLite database.

```powershell
.\.venv\Scripts\python -m scripts.demo_qa artifacts/demo-attempts.jsonl
```

## Verification

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m scripts.check_day1
npm.cmd --prefix frontend run build
# With both servers running:
node frontend/check-browser.mjs --day3
node frontend/check-benchmark.mjs
```

The live browser scripts can make provider calls; the archive browser check replays saved data. They default to local Microsoft Edge. Set `EDGE_PATH` to another Chromium executable when needed. The final regression suite passed **153 tests**, including the six retrieval-evaluation tests, with no failures or skips and one existing Starlette test-client deprecation warning. The production frontend build passed. Browser checks covered the nine routes, presets, local calculator and abstention behavior, archived trace replay, execution details, retrieval metrics, both themes and 390-pixel mobile layout.

For the judge walkthrough, see [DEMO.md](DEMO.md). Detailed retained QA and reliability evidence is in [qa/REVIEW.md](qa/REVIEW.md) and [qa/RELIABILITY.md](qa/RELIABILITY.md).

## Final benchmark · scoped-evidence-v6

The final four-mode run covers the frozen 30-case held-out split: 120 planned and attempted executions, with 119 completed and one failed. Independent blind grading used the frozen rubric without access to `key.json` or `raw.jsonl`. The supplied grades and audit contain the same 120 unique codes and decisions: **65 passes and 55 misses**. The failed adaptive synthesis execution, upstream Groq HTTP 400, was graded as a miss. See the [recomputable summary](benchmarks/scoped-evidence-v6-final/summary.json), [manifest](benchmarks/scoped-evidence-v6-final/manifest.json), [execution ledger](benchmarks/scoped-evidence-v6-final/execution-ledger.json), [blind packet](benchmarks/scoped-evidence-v6-final/blind.json), [grades](benchmarks/scoped-evidence-v6-final/grades.json), [grading audit](benchmarks/scoped-evidence-v6-final/blind_grading_audit.json), and [raw responses](benchmarks/scoped-evidence-v6-final/raw.jsonl).

| Metric | Adaptive | Always small | Always strong | Fixed grounded |
|---|---:|---:|---:|---:|
| Execution completion | 29/30 (1 failed) | 30/30 | 30/30 | 30/30 |
| Rubric passes | 23/30 (76.7%) | 12/30 (40.0%) | 12/30 (40.0%) | 18/30 (60.0%) |
| Mean / median / p95 latency | 1.753 / 1.417 / 3.119 s | 1.279 / 1.262 / 1.783 s | 1.292 / 1.217 / 1.875 s | 2.817 / 2.689 / 3.858 s |
| Provider calls | 37 | 30 | 30 | 61 |
| Input / output tokens | Incomplete (15,938 / 3,566 known) | 3,589 / 1,629 | 3,589 / 2,420 | Incomplete (33,066 / 6,116 known) |
| Estimated provider cost | Incomplete ($0.00543009 known subtotal) | $0.00119657 | $0.00290257 | Incomplete ($0.01137423 known subtotal) |
| Provider failures | 1 | 0 | 0 | 0 |
| Executions with unknown usage | 2 | 0 | 0 | 1 |
| Correct unanswerable abstentions | 4/4 | 3/4 | 2/4 | 4/4 |
| Incorrect answerable abstentions | 0 | 9 | 9 | 10 |

| Quality category | Adaptive | Always small | Always strong | Fixed grounded |
|---|---:|---:|---:|---:|
| Direct general knowledge | 7/10 | 9/10 | 10/10 | 0/10 |
| Lookup | 10/10 | 2/10 | 2/10 | 10/10 |
| Synthesis | 6/10 | 1/10 | 0/10 | 8/10 |
| Answerable handbook | 12/16 | 0/16 | 0/16 | 14/16 |
| Unanswerable | 4/4 | 3/4 | 2/4 | 4/4 |

Adaptive gained 11 passes (+36.7 percentage points) over each model-only control and five (+16.7 points) over fixed grounded. It was slower than both model-only controls (mean latency +37.0% versus always-small and +35.6% versus always-strong), but faster than fixed grounded (mean −37.8%, median −47.3%, p95 −19.1%) and used 24 fewer calls than fixed grounded. On 28 paired questions with complete usage, adaptive's measured cost was 336.8% above always-small and 82.9% above always-strong, but 52.7% below fixed grounded. These are matched-subset results, not full-run totals.

Three executions have unknown input/output usage and complete cost: two adaptive and one fixed-grounded. The known cost subtotals above are not complete-run costs. The target was met against fixed grounded on the measured median-latency criterion and quality condition; this does not establish a cost saving. Each mode is represented by one run over 30 cases, so the results do not estimate run-to-run variance or broader generalization. Historical `meridian-v1` and `meridian-v2` results below retain their original labels and data.

### Retrospective retrieval evaluation

These are deterministic source-level retrieval metrics derived from the existing `scoped-evidence-v6-final` archive, not additional benchmark measurements or new provider runs. The evaluated mode is adaptive. The ranking is the archived hybrid candidate ranking (before selecting the passages forwarded to the model), deduplicated by source-section ID while preserving first rank. Relevance labels are the source-section IDs in the frozen rubric, not independently annotated passage labels.

Of the 120 archived execution rows, 16 adaptive answerable Lookup/Synthesis cases are eligible; the other 104 rows are excluded because they are other modes, Direct cases or expected abstentions. All 16 eligible cases have usable candidate diagnostics, including one failed execution whose ranking was recorded. Each ranking contains 8–12 distinct sources, so all support K=1, 3 and 5. Direct and unanswerable cases have no applicable required source set and are not included.

For each query, Hit@K is 1 when any required source appears in the top K, Recall@K is the fraction of required sources retrieved, Precision@K is relevant sources in the top K divided by K, and reciprocal rank is the inverse rank of the first required source (or zero when none appears). Reported values are macro-averages over all 16 cases. Since every ranking has at least five sources, the fixed-K precision denominator is available for every case.

| K | Hit rate@K | Recall@K | Precision@K |
|---:|---:|---:|---:|
| 1 | 100.00% | 81.25% | 100.00% |
| 3 | 100.00% | 100.00% | 45.83% |
| 5 | 100.00% | 100.00% | 27.50% |

**MRR: 1.000.** This small source-labeled set measures candidate retrieval only. It does not measure final forwarded-evidence relevance, answer correctness or factual entailment, and it does not establish universal retrieval quality. Reproduce the calculation without provider calls with `.\.venv\Scripts\python.exe -m scripts.retrieval_eval benchmarks\scoped-evidence-v6-final`; the implementation is [scripts/retrieval_eval.py](scripts/retrieval_eval.py), with focused cases in [tests/test_retrieval_eval.py](tests/test_retrieval_eval.py).

## Historical benchmark · meridian-v2

**Adaptive passed 26/30 frozen cases and met the quality and median-latency target.** Fixed baseline passed 15/30. Each question ran once per mode. A pass includes withholding an answer when the rubric requires it. [Raw requests and provider responses](benchmarks/meridian-v2/raw.jsonl) · [Blind grades](benchmarks/meridian-v2/grades.json) · [Manifest](benchmarks/meridian-v2/manifest.json) · [Recomputable summary](benchmarks/meridian-v2/summary.json)

| Metric | Adaptive | Fixed baseline |
|---|---:|---:|
| Rubric passes | 26/30 (86.7%) | 15/30 (50.0%) |
| Direct / Lookup / Synthesis passes | 8 / 9 / 9 | 0 / 9 / 6 |
| Initial route matches label | 24/30 | 10/30 |
| Provider calls | 37 | 56 |
| Reported input / output tokens, partial | 11,766 / 3,930 | 20,676 / 5,542 |
| Estimated USD on steps with usage, partial | $0.00460889 | $0.00791264 |
| Requests with unknown full cost | 2 | 4 |
| Median / p95 server latency | 1.099 s / 3.156 s | 2.408 s / 3.243 s |
| Escalations / terminal abstentions / clarifications | 1 / 0 / 5 | 0 / 12 / 0 |
| Upstream HTTP 400 errors | 2 | 4 |

Within v2, adaptive gained 36.7 percentage points of quality, dispatched 33.9% fewer calls and reduced median latency by 54.4% and p95 by 2.7%. Six failed strong-draft calls lacked usage. Both total token counts and mean estimated cost are incomplete. Two answerable general questions also ended in adaptive clarification. The fixed baseline missed three partial policy answers despite verifier acceptance. The frozen classifier scored 26/30 with macro-F1 0.8623.

Compared with the original run below, adaptive gained four passes and baseline gained six. Adaptive calls fell from 55 to 37, median latency fell 39.4%, and p95 fell 55.2%. These runs occurred at different times on a shared machine and provider. The change in elapsed time cannot be attributed entirely to the code. The [original dashboard](http://127.0.0.1:3000/benchmark?version=meridian-v1) and all original grades remain available.

## Original benchmark · meridian-v1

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

The MVP implements the challenge’s classifier, per-input graph, at least three computational components, evidence checks, escalation, termination and measured comparison. The current policy also supports local deterministic arithmetic. It recognizes some text references to unsupported media and requests a transcript or description. It has no media understanding or general external action execution.

Use localhost for the demo. The history API exposes local questions and answers without user isolation. Only train/load trusted local joblib artifacts and trusted pinned encoder weights. The frozen environment’s advisory scan flagged pip 24.0, sentence-transformers 5.1.2 and transformers 4.57.6. Upgrading and revalidating those packages is deployment work. The frontend lockfile audit reported zero advisories at verification time.

Each release has one paired run on a shared machine and one blinded grading pass by the coding assistant. Groq output and latency vary. Similarity and verifier agreement do not guarantee entailment. Before deployment, repeat the evaluation with independent graders and broader queries, harden authentication and retention, review dependency updates, and measure the quality/latency trade-off under concurrency.

## Judging and submission

1. Start with the [final four-mode benchmark](http://127.0.0.1:3000/benchmark). Its 120 paired responses, grades, ledger and summary are included in Git. Historical two-mode archives remain available from the Benchmarks page. Replay requires the local API and startup artifacts, but no Groq credential.
2. Follow [DEMO.md](DEMO.md) for the three-minute presentation. Use the inference dashboard for new questions when a Groq key is configured.
3. Review the final commits with `git log --oneline -3`. To submit the private GitHub repository, push with `git push origin main` and grant the intended judges read access, or submit a source archive according to the organizer's instructions. Share only tracked files; the environment file, SQLite history, encoder weights and generated indexes belong on the local machine.

## Current reliability release

The checkout uses `scoped-evidence-v6`. Restart FastAPI after updating and check the policy version at `/api/system` through the Playground host. The release corrects the Australia paraphrase and wrong-event deadline, and records sanitized provider transport failures. The final 120-execution benchmark is complete; it retained one upstream HTTP 400 and three executions with unknown usage. Intermittent provider connectivity remains possible. [Investigation, benchmark record and browser results](qa/RELIABILITY.md)
