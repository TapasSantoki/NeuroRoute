# Day 1 | Meridian Build Weekend

## Delivered

- Initialized Git on branch `main` and created a local Python 3.12 virtual environment. The frontend directory reserves its place in the planned layout.
- Wrote three handbook pages with 12 stable section IDs. The dataset contains 90 questions, with 15 training, 5 validation and 10 held-out examples per class. Each held-out case has an answer key or expected abstention. See [dataset notes](data/README.md).
- Implemented offline TF-IDF unigram/bigram training and multinomial logistic regression, pipeline serialization, inference and startup loading. `artifacts/classifier.joblib` and `artifacts/validation.json` are generated locally.
- Added typed request, prediction, plan, response, citation, trace and totals schemas. The planning endpoint returns all three probabilities, ordered candidate steps, a reason and an initial model-call allowance. Its trace records the two local operations it actually ran. An uncertain prediction selects synthesis.

## Reproduce from PowerShell

From the repository root, use the existing virtual environment. For a fresh checkout first run `py -3.12 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

```powershell
.\.venv\Scripts\python.exe -m scripts.train_classifier
.\.venv\Scripts\python.exe -m scripts.check_day1
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

Open the interactive API at `http://127.0.0.1:8000/docs` and submit a question to `POST /query`, for example `{"question":"What does ID stand for?"}`. No provider key is needed. Restart the server after retraining so it loads the new artifact.

## Verified exit checks

Manual verification confirmed HTTP 200 for all three expected route plans, a successful check_day1 run and 14 passing tests. The measured validation accuracy was 12/15 (0.8000) and macro-F1 was 0.7962962962962963.

The saved pipeline reloaded with Scikit-learn 1.9.1. On 15 validation questions its raw class predictions were correct on 12 (80%), with macro-F1 0.7963. Rows below are the reference labels and columns are the classifier's predictions before the routing threshold.

| Actual / predicted | Direct | Lookup | Synthesis |
|---|---:|---:|---:|
| Direct | 4 | 1 | 0 |
| Lookup | 0 | 3 | 2 |
| Synthesis | 0 | 0 | 5 |

The direct unit-conversion question (direct-19) was classified as lookup. The mentor-slot limit and step-free entrance questions (lookup-18 and lookup-19) were classified as synthesis. With the 0.65 threshold, three validation predictions took the uncertainty branch. The final plan mix was 4 direct, 3 lookup and 8 synthesis.

The separate API check loaded the on-disk classifier at startup. Each sample received the following plan through `POST /query`.

| Sample | Winning probability | Ordered plan |
|---|---:|---|
| What does ID stand for? | 0.9647 | Small answer |
| What time does event registration close? | 0.9332 | Retrieve top three, small cited answer |
| Can a guest join our team if the mentor approves? | 0.9234 | Retrieve top three, strong draft, small verifier |

Pytest reported **14 passed, 1 warning in 1.92 seconds**. The suite covers split integrity, reserved vocabulary exclusion, held-out rubric references, model reload, missing artifact errors, threshold boundaries, ordered routes, request validation and API traces. Pip's dependency check found no broken requirements.

## Known issues

- Fifteen validation examples provide limited evidence of generalization. Class probabilities reflect the fitted model's preferences. The routing threshold is provisional until the Day 3 freeze.
- Starlette emits a deprecation warning for its HTTPX-based test client. API checks passed with the pinned versions. In the restricted Windows sandbox, asyncio blocked while creating its loopback socket pair. The completed API checks ran with loopback access.
- The endpoint returns plans only. Held-out answer quality, provider cost savings and end-to-end inference latency remain unmeasured.

## Pending work

Day 2 adds embeddings and FAISS retrieval, the provider adapter, execution and the Next.js form. Day 3 adds answer confidence, verification, escalation, enforced budgets, persisted accounting and the visible trace. Day 4 grades the paired runs on the reserved test split and measures quality, cost and latency.

# Day 2 | Handbook answers

Day 1 checkpoint: `c592128`. The Git index excludes the virtual environment, real environment files, generated classifiers, reports, encoder weights, FAISS index and frontend build output.

## Implementation

- Ingest the handbook in document order and split at its section headings. Each chunk carries its stable section ID, title, document and exact passage. Build normalized MiniLM embeddings and store the FAISS inner-product index, passages, encoder revision and corpus hash together in one atomically replaced file.
- Load the classifier, local encoder and saved index at service startup. Plain `POST /query` preserves the Day 1 contract. The frontend requests `POST /query?run=true`, which dispatches the selected steps. Direct uses one small-model call. Lookup first retrieves three passages and sends them to the same provider with citation instructions. Expand a cited section in the answer to read the indexed source. Synthesis returns its plan pending Day 3 verification.
- All provider calls go from FastAPI to Groq. Unknown provider charges remain null. No live baseline or quality/cost comparison is available at this stage.

## Configuration and startup (Day 2 workflow)

The initial Day 2 workflow has been superseded for the frozen release; do not run its classifier-training step for a normal install. The current clean-clone setup, generated artifacts and startup instructions are documented in [Reproducible installation and startup](#reproducible-installation-and-startup) at the end of this file and in [README.md](README.md).

The current template keeps `GROQ_API_KEY` blank and configures the small and strong model IDs. A key is required only for live provider generation; keep it in the root `.env`, never the frontend. The encoder is pinned and downloads during first-time setup. The original Day 2 browser check sent two live Groq requests; it is historical evidence, not part of setup.

## Day 2 verification

| Check | Observed result |
|---|---|
| Real embeddings and persisted index | Built and reloaded 12 vectors of dimension 384. The registration deadline query retrieved REG-1, REG-2 and REG-3 in that order. |
| Full Python suite after index build | 22 passed, 1 Starlette test-client deprecation warning in 15.28 s. Pip dependency check passed. |
| Frontend | Next.js production build passed using webpack. |
| Browser integration | Headless Edge submitted Direct and Lookup via the built Next.js UI to FastAPI. Both returned HTTP 200. Lookup opened REG-1 and displayed the exact deadline passage. This run used the real classifier and FAISS retrieval with a deterministic provider double. |
| Live Groq browser exit check | Pending a configured GROQ_API_KEY. No live generation, answer-quality measurement or provider charge was observed. |

To repeat the offline browser check, run the built frontend with `npm.cmd --prefix frontend start` and use `.\.venv\Scripts\python.exe -m uvicorn --app-dir tests browser_fixture:app --host 127.0.0.1` as the test backend. The browser script prints the model name `test-double` in this mode. Stop the fixture server before running the live check.

Day 2 closure, 5 December 2026. User confirmed live manual answers. Automated Edge check passed with real Groq, HTTP 200 for both routes and REG-1 opened (returned REG-1 and REG-2). Earlier attempts encountered a time-only answer, a startup race and an invalid citation. The deadline prompt now asks for date, time and timezone.

## Day 3 policy and accounting
Implemented structured evidence verification, confidence signals, bounded revision, fixed baseline and transactional SQLite history. Validation-only gate sweep accepted the expected handbook/general-query split on 15/15 at cutoffs 0.25, 0.30, 0.35 and 0.40. Froze 0.30 with routing threshold 0.65. This proxy measures corpus relevance, not entailment.

Backend exit checks: 30 tests passed with one existing warning. Fixtures demonstrated invalid-citation revision and verification, rejection after four calls, timeout, budget stops and atomic history replay. The three-call accounting fixture recorded USD 0.0014 per provider step and USD 0.0042 total. These are fixture values.

## Dashboard and live verification, 5 December 2026
Production build succeeded. The final live Edge run returned HTTP 200 for all three pathways, opened REG-1, replayed history, and reconciled each displayed estimate with SQLite step charges. Direct: 116 input / 105 output tokens, 1 call, 1081.58 ms, USD 0.00005752, medium confidence. Lookup: 824 / 663, 3 calls, 3404.60 ms, USD 0.00050345. Its first answer had invalid citations, triggering a strong revision and small-model verification, ending high with REG-1. Synthesis: 633 / 640, 2 calls, 2768.23 ms, USD 0.00048409, verified high with REG-2. These are single real requests. An earlier acronym request triggered clarification; the direct prompt now specifies the common meaning. The reported duration covers server inference through response preparation, excluding SQLite commit, network transit and browser rendering. Dollar estimates use provider token counts and configured prices, not an invoice. Day 4 paired evaluation remains pending.

Final regression: 31 passed, 1 non-blocking Starlette deprecation warning in 27.27 seconds. The saved Day 1 classifier also passed all three planning smoke checks. No held-out questions were used to tune thresholds or run paired comparisons.

## Day 4 · Final paired evaluation and submission

- Re-ran Day 3 before implementation: 31 passed, one existing test-client warning, 10.62 seconds. User confirmed manual Direct, Lookup, Synthesis and unsupported modality checks.
- Ran 30 frozen questions in both modes with live Groq generation. Used the same local warmed classifier, encoder, index and request ceilings. Alternated mode order and paused four seconds between requests. Required evidence gates and generation prompts were preserved; HTTP 429 handling exposes Retry-After to the collector. No benchmark case was rerun to replace a miss.
- Graded 60 shuffled, mode-hidden answers with the frozen rubric. Reviewer: coding assistant. A missing fact or unsupported material detail fails; an intentional evidence-based no-answer can pass an ABSTAIN case. Provider failures and timeouts fail. Released raw JSONL, blinded packet, answer-mode key, grade reasons, run manifest and recomputable summary.
- Adaptive 22/30 versus baseline 9/30; by class, 8/9/5 versus 0/7/2. Classifier accuracy 26/30, macro-F1 0.8623. Initial route agreement 24/30 versus 10/30. Median latency 1813.88 versus 2861.01 ms (36.6% lower); p95 7044.18 versus 3802.39 ms (85.3% higher). The latency and quality criterion passed.
- Adaptive 55 calls, 9 escalations, 3 abstentions and 5 clarifications. Baseline 60 calls, no escalations and 21 abstentions. One HTTP 400 and one deadline termination produced unknown usage. Estimated step-cost subtotals were USD 0.01138209 and USD 0.01132916 respectively. Complete mean costs and savings remain unknown.
- Production Next.js build passed. The published report reproduces exactly from raw rows and grades. The archive browser test checked the target, 30 pairs, direct/cited/escalated replay and a 390px viewport. The full Python suite reported 34 passed and one Starlette warning. All three Day 1 plan checks passed.
- Fresh local Git clone installed requirements into a new venv and used npm ci. Offline training reproduced validation macro-F1 0.7962963. The pinned public encoder downloaded and generated a fresh 12-section FAISS index. Windows checkout newline conversion affected the raw CSV checksum, so the submission pins LF for data/queries.csv without changing dataset contents.
- Security review covered reachable Git blobs, new release files, ignore rules, SQL parameterization, client credential boundaries and model artifact trust. No credential matches; pip check passed; npm audit reported zero findings. OSV flagged pip, Sentence Transformers and Transformers in the frozen Python environment. A dependency upgrade needs fresh review and evaluation. Authentication, multi-user isolation and media processing remain outside the local demo scope.
- Reviewed SNH-AI-02 pages 3–5. Classifier, generated graph, retrieval, multi-model verification, confidence, escalation, termination, metering and a measured fixed-pipeline comparison are demonstrated. Retrieval is the only tool. Media-dependent inputs use text clarification rather than vision or audio inference.

Final live smoke check: the first separate browser run reached a terminal synthesis abstention after invalid citations. A repeat with unchanged settings returned HTTP 200 and answers for Direct, Lookup and Synthesis, and reconciled their UI charges against SQLite. Both attempts were outside the held-out run. Fresh-clone regression also passed all 34 tests.
The clean-clone suite reported two dependency deprecation warnings (OpenTelemetry and Starlette), versus one Starlette warning in the original environment.

## Reliability review after the manual demonstration

- Inspected the original failed registration request in SQLite. It selected Lookup with probability 0.9031. REG-1 ranked first at cosine 0.7576. The verifier accepted the deadline, but two local citation checks failed. The historical record omitted the two draft texts. Fresh pre-fix traces showed nonbreaking hyphens and alternative brackets in correct references. The full investigation records which evidence was available for each conclusion. [Incident and live QA log](qa/REVIEW.md)
- Updated grounded generation and verification to use strict structured responses with source IDs constrained to the retrieval result. The executor validates status, answer content, IDs and unsupported calendar years, carries verifier and citation feedback into revisions, and preserves visible model responses and validation reasons. Weak retrieval, invalid citations, rejected drafts, budget stops and service errors still withhold an answer.
- Added specific clarification for missing subjects and common references to an attached image or audio. Kept ordinary text questions about a photo ID eligible for answering. The initial QA matrix exposed an intermediate Groq HTTP 400 on an unnecessary revision after both models agreed that a shuttle number was absent. The final termination rule handles this two-model agreement with an evidence-based abstention.
- Captured 22 pre-fix, 25 intermediate and 25 final API attempts. All six final primary questions ran three times. The final matrix returned 19 supported answers, three clarifications, one abstention and two expected input rejections. All seven final edge cases behaved as expected.
- Rechecked the version manifests. The classifier, CSV and FAISS index have identical SHA-256 hashes across releases. The model IDs, encoder revision, thresholds, prices, token limits, budget and timeout also match. Changes to generation, local confidence checks and execution required a new paired run. The original run remains separately replayable.
- Production build succeeded. The first archive browser check detected a missing favicon in the console. After adding the icon and rebuilding, the same check passed on desktop and mobile, including the original badge-pickup escalation replay.
- Graded the 60 mode-hidden v2 answers against the original facts and source IDs before joining the mode key. Adaptive passed 26/30 and baseline passed 15/30. Adaptive used 37 calls versus 56, with median 1.099 versus 2.408 s and p95 3.156 versus 3.243 s. The plan target passed through quality and median latency. Six strong-draft calls returned HTTP 400 (two adaptive, four fixed). Complete cost and token comparisons are unknown. Each failure remains a miss. [Current benchmark and comparison](README.md#current-benchmark--meridian-v2)
- The upstream error subcode was unavailable in those six traces. Added a diagnostic-only mapping for recognized safe Groq error codes. Unknown codes and upstream free text are withheld. This change occurs after the measured inference commit and affects only the displayed HTTP error description.
- The final test suite passed 50 tests in 25.88 seconds with one Starlette TestClient deprecation warning. The production Edge inference test passed Direct, Lookup and Synthesis with HTTP 200 and reconciled rendered token counts, estimated costs and elapsed time to SQLite. Desktop and 390 px mobile checks passed with no console errors. The latest benchmark and original escalation replay also passed. [Browser responses](qa/browser.jsonl)
- A clean local clone of the release code used the installed Python environment and cached pinned encoder weights. It independently trained the classifier (validation accuracy 12/15, macro-F1 0.796296), generated all 12 FAISS sections, passed all three plan checks and all 50 tests in 27.54 seconds, installed 98 packages with npm ci and completed the production build. The classifier, index and databases were created in the clone. It contained no Groq key. One restricted-shell plan-check process stalled and was stopped. The same script passed in the host environment and clean clone.
- The dependency consistency check passed. The current frontend audit found zero vulnerabilities. Credential-pattern and configured-key scans covered the tracked submission, pending files and reachable Git history. The private environment file and generated databases, weights and indexes are excluded. Existing Python advisory and local-history limitations still apply. Release assessment: suitable for a supervised localhost hackathon demo, with archived traces available during provider failures. Public multi-user deployment needs further work.

## Explicit planning and local calculator · 6 December 2026

Policy `calculator-v3` preserves the trained classifier and adds structured initial decisions for work complexity, retrieval, calculator use, modality, verification, route, reasons and budgets. The executor records successful and rejected calculator steps, elapsed time and the local result in the saved trace. Supported arithmetic and unit conversions use zero provider calls. The dashboard shows the initial plan alongside actual execution and replays stored runs.

The full regression suite passed **77 tests in 53.89 seconds** with one existing Starlette TestClient deprecation warning. Coverage includes decimal arithmetic, percentages, powers, conversions, rejected syntax, resource bounds, deadlines, tool selection/skipping, history replay and archived policy labels. The Next.js production build succeeded for the inference and benchmark pages.

The original benchmark artifacts remain unchanged. Their manifests identify `day3-v1` and `grounded-v2`. No full benchmark was run for `calculator-v3`, so the earlier performance comparisons apply only to the archived releases.

## Four-mode evaluation architecture and live comparison · 6 December 2026

- Preserved the adaptive policy and fixed grounded wire mode `baseline`. Added `always_small` and `always_strong` as fixed one-call controls using the same ungrounded Direct prompt. Both obey the existing call, time and cost ceilings. All attempts use the same executor, accounting and SQLite history.
- Added sequential `POST /compare`, per-arm outcomes, validation and explicit reporting of pending modes skipped after an upstream 429. The comparison dashboard renders actual measurements, pathways, evidence and per-metric changes relative to the adaptive execution.
- Extended the evaluation collector to rotate four modes through the existing 30 cases. New reports require 120 graded rows and compare adaptive with each control. The frozen data, grading criteria, two historical archives and their labels are unchanged. The complete new benchmark remains pending.
- Final regression: 89 passed in 14.82 seconds, one existing Starlette TestClient deprecation warning. An intermediate test run had one failure caused by monkeypatch teardown on shared Starlette state. The corrected test makes retrieval unavailable at the search method. Production Next.js build passed, including /compare.
- Real Edge/Groq comparison for “What is 12% of 250?” returned the following recorded attempts. Latency is server inference time, costs are estimates, and unknown usage stays unknown.

| Mode | Outcome | Calls | Tokens in / out | Latency | Estimated USD |
|---|---|---:|---|---:|---:|
| Adaptive | 30, local calculator | 0 | 0 / 0 | 27.84 ms | 0 |
| Always-small | 30 | 1 | 119 / 29 | 1494.94 ms | 0.00003067 |
| Always-strong | 30 | 1 | 119 / 32 | 751.38 ms | 0.00006199 |
| Fixed grounded | Groq HTTP 400, structured output validation failed | 1 | Unknown | 1006.92 ms | Unknown |

- The comparison browser check opened all four graphs, verified all four history IDs, and checked mobile width. The fixed grounded failure remains in history. The independent existing live browser smoke returned HTTP 200 for Direct, Lookup and Synthesis, with cost, token and latency reconciliation against SQLite. The archive check verified 30 paired rows and original trace replay. These single-request measurements do not establish an aggregate ranking.

## Phase 2 · Advanced RAG and document management

- Added atomic ingestion/removal for UTF-8 TXT, Markdown and extractable PDF documents, with separate upload storage, chunk IDs, page/section metadata and persisted embeddings. The manager reports progress during synchronous indexing and lists committed documents. pypdf 7.2.0 is the only new runtime dependency.
- Policy hybrid-v4 and retrieval bm25-rrf-v1 add selectable hybrid/dense search to single queries and comparisons. Diagnostics record actual dense, BM25 and fused ranks and scores. The existing cosine cutoff operates on selected passages. New defaults were chosen without tuning on held-out questions. The evaluation collector pins handbook/hybrid and records implementation hashes. No new 120-execution benchmark was collected.
- Final Python regression: 104 passed, one existing Starlette TestClient deprecation warning, 16.35 seconds. Production Next.js build passed, including /documents and /compare. Ingestion tests cover encrypted and empty PDFs, and regression fixtures exercise source membership, empty corpus termination, ranking math and deletion consistency.
- First document-browser attempt timed out before sending the upload because the test selected the file before the control was enabled. The corrected check waits for library readiness. The live production browser then uploaded a separate two-section Markdown sample, selected the uploads corpus, received a cited answer, displayed rankings and removed the sample.
- Real request e4d71204-ad31-44ad-8f1d-8e5bf345fe38 returned “16:45 UTC on 22 March” from the Aster Lantern registration section. The cited passage ranked first in FAISS and BM25, cosine 0.92637, BM25 2.78814 and RRF 0.032787. The catering section had no lexical match. One Groq call used 363 input and 80 output tokens, 1241.34 ms server time and estimated USD 0.00009051.
- Existing handbook browser checks passed Direct, cited Lookup (REG-1), verified Synthesis (REG-2), history and SQLite usage reconciliation. The four-mode comparison browser passed with an adaptive calculator answer, both model-only answers and fixed-grounded abstention. Archive replay and mobile width checks passed. These are focused smoke observations. Historical benchmark artifacts, handbook and evaluation questions remain unchanged.

## Live workspace verification

On 6 December 2026 the approved Concept B design was integrated into the existing Next.js application. The nine routes share navigation, local fonts, CSS tokens and persisted appearance preferences. FastAPI exposes public runtime configuration and adds recorded pathway, confidence, call count and escalation count to the existing recent-history response. The AI/ML execution code and historical evaluation archives retain their prior versions.

| Check | Observed result |
|---|---|
| Python regression suite | 106 passed, including the 104 existing tests and two new read-only API tests. One Starlette TestClient deprecation warning. |
| Production build | Next.js generated all nine app routes. A sandboxed rebuild encountered a Windows directory permission error during prerendering. The final Windows production build completed successfully. |
| Production browser matrix | 36 combinations passed across nine pages, two themes and 1440 px / 390 px widths. Checks covered System appearance changes, persistence, navigation, local fonts, real data, calculator execution and SQLite replay. No browser console errors in this matrix. |
| Inference and accounting | The initial live browser run returned HTTP 200 and answered Direct, Lookup and Synthesis. Lookup cited REG-1. Synthesis cited REG-2 and the verifier accepted it. Timings, tokens and estimated cost reconciled with SQLite. |
| Live repeat variability | On the final-build repeat, the Direct probe “What does ID stand for?” selected Direct again. The small model returned INSUFFICIENT_EVIDENCE. Retrieval followed and the executor requested clarification. The harness expected an answer and stopped at this assertion. The initial run had answered “Identification.” Both requests remain in SQLite. |
| Four-mode comparison | Two live batches completed all four arms for “What is 12% of 250?”. In the final batch, adaptive produced 30 locally. Always-small and always-strong each answered in one call. Fixed grounded abstained after two calls. The rendered call counts matched the response, and all four request IDs replayed from SQLite. |
| Uploaded evidence | The browser indexed a two-section Markdown document, retrieved and cited its deadline, displayed dense/BM25/RRF ranks, and confirmed removal. The deadline passage ranked first in both candidate lists and in the fused results. |
| Historical replay | The latest archive displayed 30 paired rows and its published target. Direct, cited and escalated historical traces opened successfully, including a replay from the original archive. |

The desktop Overview and dark mobile Analytics screenshots were captured from the production application and visually inspected. [Desktop](qa/workspace/overview-desktop.png) · [Mobile](qa/workspace/analytics-mobile-dark.png)

Run the workspace checks from the repository root with the API and production frontend running. Set EDGE_PATH if Microsoft Edge is installed elsewhere.

```powershell
node frontend/check-workspace.mjs
node frontend/check-benchmark.mjs
node frontend/check-browser.mjs --day3
node frontend/check-compare.mjs
node frontend/check-documents.mjs
```

The last three commands use the configured Groq account. Archive replay and the workspace matrix require only local services. Analytics describes up to the most recent 50 SQLite records. Aggregate benchmark claims remain tied to their published archive versions.

## 6 December 2026 · Final reliability review

The release retained the approved nine-page frontend and froze inference at `reliability-v5.1`. The full regression suite passed 117 tests. Eight release probes included one provider connection failure. Historical benchmark data and the held-out split were preserved. [Review and retained attempts](qa/RELIABILITY.md)

## 7 December 2026 · Targeted manual regressions

SQLite confirmed both manual regressions under v5.1 with handbook/hybrid selected. Commit `d55bb5d` introduces `scoped-evidence-v6`. All 137 tests passed. The real Playground selected Direct for the Australia paraphrase, rejected the unrelated event before generation and preserved the Meridian deadline. A provider connection reset prevented the final Australia submission from returning an answer. The earlier successful browser submission and every failed live submission remain in the review. The full benchmark is on hold pending deployment of the new backend and stable provider connectivity. [Investigation and evidence](qa/RELIABILITY.md)

## 7 December 2026 · Final scoped-evidence-v6 benchmark

- The operator approved and ran the four-mode benchmark once against all 30 frozen held-out cases: 120 planned and attempted executions, 119 completed, one failed, none interrupted or unattempted. The failed adaptive synthesis request received upstream Groq HTTP 400 and was retained as a rubric miss.
- Independent blind grading produced 65 passes and 55 misses. The grade file, audit and blind packet contain the same 120 unique codes and matching decisions. The failed execution maps to G45 and remains a miss.
- Adaptive scored 23/30 (76.7%), versus 12/30 for each model-only mode and 18/30 for fixed grounded. Adaptive median latency was 1.417 s versus 2.689 s for fixed grounded, but 1.417 s was slower than both model-only medians (1.262 s and 1.217 s). It used 24 fewer calls than fixed grounded and seven more than either model-only control.
- Three executions have unknown token usage and complete cost: two adaptive and one fixed grounded. Full-run token and cost totals for those modes remain unknown. On 28 paired complete-usage questions, adaptive cost was 336.8% higher than always-small, 82.9% higher than always-strong, and 52.7% lower than fixed grounded. These are matched-subset comparisons, not complete-run savings.
- Published the run and its nine original evidence files at `benchmarks/scoped-evidence-v6-final/`; the `meridian-v1` and `meridian-v2` archives were not changed. The Benchmarks page now identifies scoped-evidence-v6, separates execution completion from answer quality, discloses missing usage and replays all four modes. Browser verification passed in light and dark themes, including trace replay and mobile-width checks.
- Final validation: 147 Python tests passed with one existing Starlette TestClient deprecation warning; the production Next.js build and benchmark browser check passed. The generated summary is `benchmarks/scoped-evidence-v6-final/summary.json`.

## Reproducible installation and startup

- The supported clean-clone workflow is `git clone https://github.com/TapasSantoki/NeuroRoute.git`, `Set-Location NeuroRoute`, `.\setup.ps1`, then `.\start.ps1`. Setup requires Windows 10/11 x64, PowerShell 5.1+, 64-bit Python 3.12 and its `py` launcher, and Node.js 20.9+ (Node 24 recommended) with npm 9+. CPU is supported; setup, archived dashboard replay and local calculator queries do not require a Groq key.
- `setup.ps1` creates the virtual environment only when absent, installs pinned `requirements.txt` with `requirements-constraints.txt`, uses `npm ci`, preserves any existing `.env` and generated files, and creates the required artifact/model directories. An existing unmarked `.venv` is validated but not modified; setup-managed environments can resume dependency installation after interruption. The local `.env` is copied from `.env.example` only when missing. Set `GROQ_API_KEY` there only for live provider generation; never put credentials in the frontend or Git.
- The frozen `artifacts/classifier.joblib` is checked into Git and matches the classifier hash recorded in the final benchmark manifest. A clean training run produced a different serialized hash, so ordinary setup deliberately does not train or replace this checkpoint. The frozen questions and handbook source remain tracked; the pinned Sentence Transformers model snapshot and generated `artifacts/handbook.npz` retrieval index are local, checksum-verified setup outputs. `artifacts/validation.json` is optional and not needed to serve.
- `start.ps1` checks prerequisites and required artifacts, refuses occupied ports 8000/3000 without terminating owners, opens backend and frontend windows, and checks `/system` plus archived benchmark replay. Local URLs: dashboard `http://127.0.0.1:3000/`, Playground `/playground`, Benchmarks `/benchmark`, FastAPI docs `http://127.0.0.1:8000/docs`. Stop each service with Ctrl+C in its window. README retains manual two-terminal startup and troubleshooting instructions.
- Isolated Windows clone verification completed: the pinned Python dependencies and locked frontend packages installed; the pinned encoder downloaded; the locally generated handbook index matched the final benchmark manifest; and the classifier remained the exact frozen file. `pip check` reported no broken requirements, npm reported zero vulnerabilities, and `start.ps1` served `/system` and the archived benchmark without running inference. The browser check covered archive replay, historical replay, both approved themes, trace replay and mobile width. A simulated occupied port was refused while its owner remained running.
- Follow-up checks for this installation change: `tests/test_day4.py` passed (5 tests); production Next.js build passed; PowerShell parsing and `git diff --check` passed. No live Groq requests or benchmark collection were made. Full-suite status from the prior benchmark milestone remains 147 passing tests.
- No deployment or push was performed. The final scoped-evidence-v6 archive and historical benchmark directories remain unchanged.
