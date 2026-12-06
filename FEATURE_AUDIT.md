# NeuroRoute feature coverage audit

**Decision, 5 December 2026.** Submit the current project as a supervised text-based inference demo. Lead with the actual change in work between a one-call answer and a retrieved, independently verified answer. The strongest evidence is the paired evaluation and replayable execution history. The most important gap against the challenge wording is deciding when to invoke an external tool and demonstrating a positive case. The strongest evaluation improvement would be a fixed comparator allowed to answer general knowledge from model knowledge.

## Implementation update after this audit

Policy **calculator-v3** implements the two essential recommendations. [Planner decisions](backend/app/policy.py) now describe the initial route, complexity, modality, retrieval, calculator, verification, reasons and budgets. [The bounded calculator](backend/app/calculator.py) runs as a local traced operation or is skipped. [Focused regression cases](tests/test_calculator.py) cover arithmetic, conversions, rejection, deadline handling, history and compatibility. C05 is implemented as a local deterministic tool independent of handbook retrieval. C01 remains partial against the broader wishlist because it has no dedicated risk estimator. S02 now has deterministic implementation and regression coverage. U02/U03 expose planner decisions and tool results after completion. The numbered findings, counts and effort estimates below retain their original audit date. The measured archives predate this change.

### Comparison phase update

C11 and E15 now have four-mode execution, collection, blind grading and reporting support. The four-mode held-out measurement remains pending. U05/U06 and S12 now have a live same-question screen with actual outcomes, traces, costs and latency. A01 accepts two additional fixed model choices. Historical archives and the original counts below describe the original audited release. [Comparison contract](README.md#live-comparison)

### Advanced RAG implementation update

Under hybrid-v4, R01 now supports text PDF/Markdown/TXT uploads, R05–R07 implement BM25, dense/lexical fusion and RRF, and U10/A02/S11 have a working document manager and upload-to-cited-answer workflow. R09 and R10 now expose per-candidate ranking diagnostics, stable upload IDs and PDF page provenance. Dense-only remains selectable. Handbook and uploaded documents have separate storage and lookup paths. These gains describe implemented capability. Historical evaluation scores predate hybrid retrieval.

### Live frontend implementation

The nine-page Next.js workspace uses the approved Concept B palette, local typography and responsive navigation. The playground renders the server's initial decisions and recorded execution graph, including local tool results and verifier outcomes. Compare reads all attempted arms from the comparison response. Documents supports upload, indexing, ranked evidence and confirmed removal. Analytics and History use the most recent 50 SQLite records. The policy version on Benchmarks comes from the selected archive's manifest. The runtime configuration shown in Settings comes from the read-only system endpoint. [Verification record](PROGRESS.md#live-workspace-verification)

## Scope and counting

Audited local commit `2ea774b`. Inspected the tracked implementation, typed contracts, dependencies and configuration example, handbook, CSV split manifest, test sources, both releases' evaluation artifacts and recorded QA responses. Read [AGENTS](AGENTS.md), [PLAN](PLAN.md), [README](README.md), [PROGRESS](PROGRESS.md), [DEMO](DEMO.md), [INTERVIEW](INTERVIEW.md), [the QA investigation](qa/REVIEW.md) and pages 3–5 of the [original challenge](AI%20Track%20_%20SpectoV%20National%20Hackathon.pdf). Test results below are historical. This audit used static inspection and existing records only.

| Requested category | Implemented | Partially Implemented | Missing | Unverified | Total |
|---|---:|---:|---:|---:|---:|
| Core | 6 | 4 | 1 | 0 | 11 |
| RAG | 6 | 1 | 5 | 0 | 12 |
| Differentiators | 2 | 1 | 5 | 0 | 8 |
| Frontend | 7 | 2 | 6 | 0 | 15 |
| **Feature IDs** | **21** | **8** | **17** | **0** | **46** |

The 46 IDs describe a wishlist. Their completion fraction is not a score for compliance with the PDF. The API, evaluation and demonstration tables below give separate counts because they examine many of the same capabilities from different perspectives. Status codes in all tables are **I** = Implemented, **P** = Partially Implemented, **M** = Missing, **U** = Unverified. Missing means the inspected contracts and reachable implementations have no such operation. Unverified means a specific behavior might occur but lacks sufficient evidence. Short source names below refer to the linked evidence index.

**Effort convention.** Estimates are engineering hours for one developer familiar with this repo, including focused tests and documentation. An implemented row carries zero remaining implementation hours. Difficulty rates the remaining increment, or the existing mechanism for a completed row. P0 closes an explicit challenge gap, P1 strengthens the submission, P2 is optional. “Keep” means preserve existing behavior. Estimates for overlapping rows are alternatives or dependencies and should not be summed.

## Original challenge coverage

Page 3 starts this problem after the preceding challenge's outputs. Page 5 completes its expected outputs before SNH-AI-03 begins. The medium model, high-risk path and example timings on page 4 illustrate possible routes. The PDF does not prescribe algorithms, a particular tool, a number of LLM tiers, a UI, or a numerical improvement target.

| PDF decision, architecture or output | Coverage | Evidence and boundary |
|---|---|---|
| Estimate complexity and choose model(s) | Implemented working proxy | TF-IDF/logistic regression predicts required work, then policy assigns tier and operations. Explicit risk or numeric difficulty fields are proposed extensions. |
| Decide whether to retrieve and whether to verify | Implemented | Direct skips retrieval, Lookup retrieves, Synthesis retrieves and verifies. Lookup can acquire verification through escalation. |
| Decide whether vision/audio processing is needed | Partial | Text-pattern checks recognize some references and return a request for text. Planning alone omits these checks. No general modality detector, attachment input or media inference. The decision is explicit in the PDF. A native media stack is an additional implementation choice. |
| Decide whether an external tool should be called | Gap | Local handbook search is a real tool, but the PDF lists external-tool invocation separately from retrieval. There is no independent tool decision or executable external-tool branch. A bounded calculator is the smallest convincing demonstration. |
| Allocate computational budget and decide when to stop | Implemented in bounded form | Routes initially request one or two calls. Escalation may change the work. Service-wide limits and confidence signals bound each execution. Per-query user overrides and a cumulative token allowance would extend this. |
| Generate a model/tool graph, execute, check confidence, escalate or terminate | Implemented for available operations | Ordered route templates and conditional edges produce different paths on different inputs. Trace replay shows what actually ran. General-purpose DAG synthesis is optional. |
| At least three components/models and dynamic routing | Implemented | Small LLM, strong LLM and local encoder/FAISS retrieval are distinct compute components. Verification is another call reusing the small tier. The estimator is also learned. |
| Confidence estimation and automatic escalation | Implemented | Three interpretable bands, citation and verdict checks, at most one escalation. Historical badge-pickup replay demonstrates successful revision. Correctness probabilities and self-consistency sampling are optional. |
| Cost and latency tracking | Implemented | Recorded per-step and per-request inference time and token-priced USD estimates. Incomplete usage remains unknown. Billing and full browser round-trip time are outside this measure. |
| Measured improvement over a fixed pipeline | Implemented for one comparator | v2 gained 11 rubric passes and reduced median latency by 54.4% against fixed grounded Synthesis. Complete mean-cost savings are unknown. Multiple baselines would test a broader claim. |

## Evidence index

- **Estimation and planning** — [training](scripts/train_classifier.py), [inference](backend/app/classifier.py), [policy](backend/app/policy.py), [schemas](backend/app/schemas.py), [dataset](data/queries.csv) and [grading contract](data/README.md).
- **Execution** — [executor](backend/app/executor.py), [provider](backend/app/provider.py), [accounting](backend/app/accounting.py), [FastAPI app](backend/app/main.py), [SQLite store](backend/app/store.py).
- **RAG** — [retrieval and index persistence](backend/app/retrieval.py), [index CLI](scripts/build_index.py), [validation sweep](scripts/validate_policy.py), [handbook](data/handbook).
- **Evaluation** — [collection and blinding](scripts/evaluate.py), [grading aggregation](scripts/report.py), [archive endpoints](backend/app/evaluation.py), [v1](benchmarks/meridian-v1), [v2](benchmarks/meridian-v2).
- **UI** — [Home](frontend/app/page.jsx), [RunDetails](frontend/app/RunDetails.jsx), [Benchmark and Chart](frontend/app/benchmark/page.jsx), [proxy routes](frontend/next.config.mjs).
- **Verification** — [T1 classification/plans](tests/test_day1.py), [T2 retrieval/API](tests/test_day2.py), [T3 execution/accounting](tests/test_day3.py), [T4 archive integrity](tests/test_day4.py), [TR reliability](tests/test_reliability.py), [inference browser checks](frontend/check-browser.mjs), [benchmark browser checks](frontend/check-benchmark.mjs). **QA** refers to the [three rehearsal cohorts](qa/REVIEW.md), [final live responses](qa/final.jsonl) and [browser responses](qa/browser.jsonl). Fixtures establish branch behavior, while the archives establish measured provider outcomes.

## Core features

| ID and feature | Status | Implementation, evidence and limitation | PDF scope | Difficulty · remaining effort · priority |
|---|---|---|---|---|
| C01 Complexity estimator | P | `classify` returns label, winning probability and all three probabilities. `select_plan` infers work. T1 reload/boundary tests and saved QA responses. No explicit complexity/risk or retrieval/tool/vision fields. The media guard runs later. | Estimation and need decisions explicit. Exact fields and risk scale optional. | Moderate · 6–10 h · P0 for need decisions |
| C02 Dynamic plan generator | I | `select_plan`, `PATHS`, `next_steps` select ordered operations and conditional extensions. T1 three plans, T3 escalation, QA actual paths. Initial plan is a template, and its call count describes the initial path. | Explicit | Moderate · 0 h · Keep |
| C03 Three or more components | I | `GroqProvider.models`, `Retriever.search` and `execute` dispatch two distinct LLM tiers and local RAG. Small verifier reuses a model. Browser traces exercise all three routes. No third LLM tier or general external tool. | Minimum three components explicit. Proposed roster optional. | Moderate · 0 h · Keep |
| C04 Adaptive RAG | I | `PATHS` omits retrieval on Direct. Direct escalation adds it. T2 Direct/Lookup, T3 low-Direct fixture, live RAM/deadline traces. Always-on retrieval only in fixed mode. | Retrieval decision explicit | Moderate · 0 h · Keep |
| C05 External tool invocation | M | `Operation` and `execute` expose retrieval and model calls only. No callable arithmetic, web or code tool, no dispatch or corresponding trace/test. A provider API call is model inference. | Tool decision explicit. Tool type optional. | Moderate · 8–14 h · P0 |
| C06 Verifier model | I | `messages_for`, `output_format`, `Verdict` and `execute` use a distinct small-model call on strong drafts. TR malformed verdict and T3 rejection tests. QA guest case has two cited sections. Verification can accept incomplete answers. | Verification decision explicit. Separate model call is the project's method. | Moderate · 0 h · Keep |
| C07 Confidence scoring | P | `adequate` uses top cosine, `confidence` checks substantive text, IDs, years and structured verdict where applicable. TR and QA. Returns low/medium/high. No multisample agreement or calibrated probability of correctness. | Confidence explicit. Self-consistency optional. | Moderate · 8–16 h · P2 |
| C08 Automatic escalation | I | `next_steps` gives Direct retrieval + strong answer, Lookup/Synthesis strong revision + verifier. Direct escalation does not always verify. T3 covers recovery and four-call rejection. v2 has one attempted escalation, v1 badge replay a successful one. | Explicit | Moderate · 0 h · Keep |
| C09 Budget control | P | `Settings`, `reserve_charge`, `budget_stop`, `execute` enforce default 25 s, four calls, one escalation and estimated USD 0.02. Output allowance 1,024 per call plus conservative input/price reservation. T3 budget/timeout fixtures. No aggregate input+output token cap or client budget contract. | Allocation and stopping explicit. Exact controls optional. | Moderate · 4–8 h · P1 |
| C10 Cost and latency | I | `Rate.charge`, `summarize`, `Store.save` and browser SQL reconciliation. Local operations carry zero provider charge. Unknown usage propagates. Server timing stops before storage/serialization. | Explicit | Moderate · 0 h · Keep |
| C11 Fixed pipeline benchmarking | P | `baseline_plan`, `collect`, `make_report` compare adaptive to fixed retrieve + strong + verify. T3/T4 and two archives. Missing distinct always-small and always-large ungrounded controls. | One fixed comparison explicit. Three controls optional. | Moderate · 10–18 h · P1 |

**Modality detail.** The API accepts a 1–4,000 character trimmed string. `execute` matches textual references such as an attached image or “my audio recording” and asks for a description or transcript before model calls. TR covers the photo-ID exception. QA shows both final modality cases used zero calls. There is no image/audio payload, transcription, vision model or ability to inspect actual media. Recognition of arbitrary paraphrases or mixed inputs is unverified.

## RAG features

| ID and feature | Status | Implementation, evidence and limitation | PDF scope | Difficulty · effort · priority |
|---|---|---|---|---|
| R01 Document ingestion | P | `read_sections` scans local `*.md`. Index CLI, three handbook files and recorded clean-clone build. No PDF or TXT parsing. Reading the challenge PDF for this audit adds no app capability. | Optional formats | Moderate · 6–12 h · P2 |
| R02 Meaningful chunks | I | `read_sections` splits level-two sections, checks duplicate IDs and blank content, retains filename, title, ID and body. T2 duplicate fixture and 12 real chunks. Large sections have no token-length subdivision. | Optional method | Easy · 0 h · Keep |
| R03 Vector embeddings | I | `load_encoder`, `build_index`, `search` use pinned CPU MiniLM and normalized vectors for documents and questions. Manifest records revision. T2 uses a fixture encoder, live QA uses the actual index. | Optional method | Moderate · 0 h · Keep |
| R04 FAISS store | I | `IndexFlatIP` exact search, serialized index, sections and metadata in one atomically replaced NPZ. `Retriever` checks encoder identity and returns up to three sections. T2 and QA scores. Offline rebuild for corpus updates. | Optional method | Moderate · 0 h · Keep |
| R05 BM25 | M | `Retriever.search` has a dense score only. Classifier TF-IDF is unrelated to passage retrieval. No lexical ranker or tests. | Optional | Easy · 3–6 h · P2 |
| R06 Hybrid search | M | No sparse candidate list or dense/sparse combination in `search`. Existing retrieval QA covers dense only. | Optional | Moderate · 4–8 h after R05 · P2 |
| R07 Reciprocal Rank Fusion | M | `search` returns FAISS order directly. No rank fusion, weights or overlap tests. | Optional | Easy · 2–4 h after two rankers · P2 |
| R08 Reranking | M | `search` resolves ranked IDs to text. No second-stage cross-encoder/scorer or ordering tests. | Optional | Moderate · 8–16 h · P2 |
| R09 Source citations | I | `GroundedDraft.evidence_ids`, `output_format`, `confidence` and `RunDetails` constrain IDs, resolve cited text and display original filename. TR typography/unknown-ID checks, QA REG-1. Membership alone cannot establish factual entailment. | Optional evidence mechanism | Moderate · 0 h · Keep |
| R10 Retrieval confidence | I | `adequate` gates on top cosine ≥0.30. Weak adaptive retrieval returns clarification. `validate_policy` and T3 empty retrieval, QA incident scores. No per-claim relevance probability. | Optional confidence signal | Easy · 0 h · Keep |
| R11 Query rewriting | M | `execute` calls `retriever.search(question)` on original text. Ambiguity clarification and draft revision do not rewrite search queries. No corresponding tests. | Optional | Moderate · 6–12 h · P2 |
| R12 Missing evidence | I | Weak retrieval, structured insufficient evidence, corroborated absence and failed final checks have terminal paths. T3/TR and final shuttle case. Six benchmark provider errors have distinct failure outcomes. | Supports explicit stopping | Moderate · 0 h · Keep |

## Differentiating features

| ID and feature | Status | Implementation, evidence and limitation | PDF scope | Difficulty · effort · priority |
|---|---|---|---|---|
| D01 Outcome-trained router | M | `train` fits TF-IDF/logistic regression on human work labels. `select_plan` maps label/probability to steps. T1 and CSV prove a trained classifier. There are no per-alternative outcome targets, objective balancing quality/cost/time, or learned-policy vs heuristic experiment. | Optional. Complexity estimation itself exists. | Hard · 24–48 h plus outcome collection · P2 |
| D02 Threshold tuning | P | `validate_policy.py` sweeps eight retrieval cutoffs on 15 validation rows using “requires handbook evidence” as a proxy. PROGRESS records 15/15 at 0.25–0.40 and the chosen 0.30. T1 tests the 0.65 routing boundary. A joint routing/confidence optimization, calibration study or recorded validation search for 0.65 is absent. | Optional | Moderate · 8–16 h · P1 |
| D03 Pareto analysis | M | `metrics` and `Chart` compare modes for individual metrics. No evaluated grid of policies, dominance computation or frontier. Existing artifacts contain incomplete costs. | Optional | Moderate · 6–10 h after measured points · P1 |
| D04 Semantic cache | M | `Store.get` keys by request UUID. `execute` never performs similarity lookup on previous answers. QA repetitions trigger model calls. No cache hit, savings ledger, invalidation or tenant boundary. | Optional | Hard · 18–32 h · P2 |
| D05 Online feedback | M | `Store` defines requests/steps, and `Home` submits questions. No rating endpoint, per-tier outcome updates or threshold adaptation. No feedback tests. | Optional | Hard · 16–32 h · P2 |
| D06 Early exit | I | `execute` returns immediately on an adequate answer, confirmed absence, weak retrieval or a limit. Final RAM one call, T3/TR termination fixtures. Multisample agreement is optional and absent. | Stop decision explicit | Easy · 0 h · Keep |
| D07 Risk override | M | `select_plan` reads label and winning probability only. Synthesis labels can represent consequential handbook questions. No independent risk taxonomy, override or high-risk regression set. | High-risk route is an example. Domain override optional. | Moderate · 6–12 h · P1 |
| D08 Graceful degradation | I | `complete` bounds HTTP time, reports 429 delay, maps known safe errors. `execute` withholds failed answers and persists failed steps. T3 timeout, TR safe diagnostics, six real v2 HTTP 400s. Collector pauses before the next case. No transparent same-request retry or second provider. Safe termination satisfies this alternative. | Supports explicit termination. Recovery strategy optional. | Moderate · 0 h · Keep |

## Frontend features

| ID and feature | Status | Implementation, evidence and limitation | PDF scope | Difficulty · effort · priority |
|---|---|---|---|---|
| U01 Live node updates | M | `Home.submit` awaits one JSON response. `TraceStep.status` is completed/failed and `RunDetails` renders after completion. Browser checks wait for the response. No running-node stream, SSE or polling protocol. | Optional | Hard · 14–24 h · P2 |
| U02 Dynamic graph | I | `RunDetails` maps the actual ordered trace to nodes, arrows, status and timing, including escalation steps. Both browser checks exercise graph/replay. Linear executed path visualization. | Graph generation explicit. Visualization optional. | Easy · 0 h · Keep |
| U03 Answer card | I | `RunDetails` groups answer, confidence, calls, tokens, estimated USD and latency, with per-step models and expandable cited passages in adjacent sections. Browser checks open REG-1 and reconcile totals. | UI optional | Easy · 0 h · Keep |
| U04 Classification visualization | I | `RunDetails` renders each class probability and predicted class separately from chosen route and confidence. QA payloads, T1 probability checks and component source. No explicit risk scale. | UI optional | Easy · 0 h · Keep |
| U05 Router vs baseline toggle | M | `Home.submit` sends only question. API accepts mode and CLI can send both. No interactive live toggle or test for one. | Optional | Easy · 2–4 h · P1 |
| U06 Side-by-side results | P | `Benchmark` shows paired grades and aggregate metrics side by side. Each grade opens one `RunDetails` dialog. Browser replay checks this. No simultaneous per-question answers, calls and paths or paired live view. | Optional | Moderate · 5–10 h · P1 |
| U07 Metrics dashboard | P | `Benchmark.measures` and `Chart` display benchmark totals, median/p95, mean estimated cost where known, class counts and rates. `Home` lists recent executions. No operational summary of all requests, mean runtime, route mix or time ranges. | Metric tracking explicit. Operational dashboard optional. | Moderate · 6–12 h · P2 |
| U08 Benchmark page | I | `Benchmark`, `evaluation.latest` and `replay` use recorded data, target status and 30 paired rows. T4 and benchmark browser checks cover both archive versions. Requires local API. | Fixed comparison explicit. Page optional. | Moderate · 0 h · Keep |
| U09 Pareto chart | M | `Chart` draws two bars per measure. No trade-off scatterplot, dominated points or efficient frontier. No corresponding test. | Optional | Easy · 3–6 h after D03 · P1 |
| U10 Document manager | M | `Home` contains a question form and history. No upload, management endpoint or chunk inventory. Index CLI is a separate offline workflow. | Optional | Moderate · 8–16 h after ingestion/API · P2 |
| U11 Execution history | I | `Store.recent/get`, `Home.open` and `RunDetails` replay persisted results. T3 history equality and browser click-through. Latest 50 in the list, local shared history. | Optional | Easy · 0 h · Keep |
| U12 History filters | M | `recent` orders by row ID with a fixed limit. No filter parameters, selectors or UI tests for route/model/status/escalation. | Optional | Easy · 4–8 h · P2 |
| U13 Feedback controls | M | No vote controls in `Home`/`RunDetails`, underlying rating model or test. | Optional | Easy · 2–4 h after feedback API · P2 |
| U14 Responsive design | I | Responsive grids, wrapping graph, scrollable step table and modal width. Both browser scripts check 390 px overflow. Inference script exercises history at mobile width. Broader device/accessibility coverage unverified. | Optional | Easy · 0 h · Keep |
| U15 Error/loading states | I | `Home` disables blank/busy submissions and shows alerts. `RunDetails` uses error/stop reason and validation signals. `Benchmark` has loading/error states. QA covers 422, clarification, abstention and provider failure. Unexpected malformed API responses get generic feedback. | Optional | Easy · 0 h · Keep |

## API inventory

Statuses in this table grade the proposed **HTTP contract**. A missing HTTP route can have a working CLI equivalent. All exact endpoint names and protocols are optional under SNH-AI-02. Counts for the six proposed routes are **1 I, 1 P, 4 M, 0 U**.

| ID and requested contract | Status | Actual entry point, evidence and gap | Difficulty · effort · priority |
|---|---|---|---|
| A01 POST /query | P | `create_app.query`, `QueryRequest/QueryResponse`. Body accepts question, optional adaptive/baseline mode and case_id. Default returns a plan. `?run=true` executes, persists and returns trace, evidence and totals. T1, T2, T3, QA. No supported per-request budget or forced Direct/Lookup/Synthesis. Unknown body keys use Pydantic's default extra handling, so callers should not infer support from acceptance alone. | Moderate · 4–8 h for validated overrides · P2 |
| A02 POST /docs/upload | M | No registered upload route. `scripts.build_index` indexes local Markdown offline and prints total sections. R01/R02 exist. No upload response, document ID/chunk count contract or upload tests. | Moderate · 8–16 h after R01 · P2 |
| A03 GET /metrics/summary | M | `evaluation.summary` supplies archived benchmark aggregates. `Store.recent` lists requests. Neither queries operational aggregates across SQLite history. | Easy · 3–6 h · P2 |
| A04 POST /eval/run | M | Equivalent paired execution via `scripts.evaluate.collect`, followed by blind grading and `scripts.report.make_report`. Two preserved 60-row releases. No HTTP job/selection surface. CLI keeps expensive runs operator-controlled. | Moderate · 8–16 h · P2 |
| A05 POST /feedback | M | No request-rating schema or handler in `create_app`, evaluation router or `Store`. No associated tests. | Easy · 3–6 h · P2 |
| A06 GET /evaluation/latest | I | `evaluation.summary/latest` select newest completed summary by timestamp or named `?version=`. T4 checks known and unknown versions. Published files drive it. | Easy · 0 h · Keep |

**Additional implemented routes.** `GET /history` returns up to 50 recent rows. `GET /history/{key}` accepts a UUID, replays the saved response and returns 404 for a missing request. `GET /evaluation/latest/runs/{request_id}` reads the selected archive's raw row and also supports `?version=`. T3, T4 and both browser scripts exercise these surfaces. Next.js rewrites the five backend paths under `/api/`. The standard FastAPI OpenAPI/Swagger/ReDoc endpoints follow from default app construction. There is no custom health/readiness endpoint or independent source-document GET endpoint. Cited passage metadata and text travel in the query/history/replay payload. A successful OpenAPI response would not establish model/index readiness.

## Evaluation evidence and fairness

The following inventory grades support for each requested measurement. Existing measurements carry zero outstanding implementation effort. “Ops” below refers to `scripts.report.metrics`, “report” to `make_report`, “collector” to `scripts.evaluate.collect`. **18 I, 1 P, 1 M, 0 U** across 20 checks.

| ID and capability | Status | Source, existing evidence and scope/limitation | PDF scope · difficulty · effort · priority |
|---|---|---|---|
| E01 Held-out dataset | I | `cases()` selects 30 unique test IDs. CSV and T1/T4. Same set is reused across releases. | Supports comparison · Easy · 0 h · Keep |
| E02 Split separation | I | 45 train, 15 validation, 30 test, balanced per class. `train` fits training only. T1 checks family assignment and excluded vocabulary. | Optional protocol · Easy · 0 h · Keep |
| E03 Classifier accuracy | I | `report.classifier` compares predicted labels with truth. v2 26/30. Validation matrix gives 12/15. | Optional diagnostic · Easy · 0 h · Keep |
| E04 Classifier macro-F1 | I | sklearn `f1_score` in training/report. Validation 0.7963, held-out 0.8623. T4 recomputation. | Optional · Easy · 0 h · Keep |
| E05 Confusion matrix | I | `train` and `report`. Held-out actual rows/predicted columns in Direct, Lookup, Synthesis order are [9,1,0], [1,7,2], [0,0,10]. | Optional · Easy · 0 h · Keep |
| E06 Initial routing accuracy | I | Ops compares selected route with work label. v2 24/30 adaptive, 10/30 fixed. Distinct from component-level success or optimality. | Supports routing · Easy · 0 h · Keep |
| E07 Answer correctness | I | Blinded packet, key, grades with reasons, report enforces unique pairs and rejects graded-as-pass service errors. 26/30 vs 15/30. Correct abstentions count. One grader. | Supports explicit improvement · Moderate · 0 h · Keep |
| E08 Average estimated API cost | I | Ops implements mean only with complete usage. v2 mean unknown in both modes. Price-derived estimates, no invoice. T3 pricing and T4 nullable aggregation. | Cost tracking explicit · Easy · 0 h · Keep |
| E09 Median and p95 latency | I | Ops uses median and interpolated percentile over all 30 server inference times per mode. T4 recomputation, browser reconciliation. | Latency explicit · Easy · 0 h · Keep |
| E10 Provider calls | I | `execute` increments before dispatch. Ops includes failed calls. v2 37/56. T3 fixtures. | Supporting metric · Easy · 0 h · Keep |
| E11 Input/output tokens | I | `complete`, `summarize` and Ops preserve reported counts and missing values, browser checks both. Six requests missing complete usage in v2. | Supporting metric · Easy · 0 h · Keep |
| E12 Escalation rate | I | Ops counts requests with escalation entries. v2 1/30 vs 0/30. Successful recovery is a different metric. | Supports explicit escalation · Easy · 0 h · Keep |
| E13 Abstention and clarification | I | Ops counts statuses separately. v2 abstentions 0/30 vs 12/30, clarifications 5/30 vs 0/30. | Supports termination · Easy · 0 h · Keep |
| E14 Provider errors | I | `execute`, Ops, raw rows and TR safe-error diagnostics. Six v2 HTTP 400 failures, each retained. Historical upstream subcodes unavailable. Timeout may appear as a deadline abstention rather than HTTP error. | Supporting reliability · Easy · 0 h · Keep |
| E15 Multiple fixed policies | M | `MODES`, `baseline_plan` and T3 expose one fixed policy only. C11 covers the existing single comparison. | Extra baselines optional · Moderate · 10–18 h · P1 |
| E16 Threshold sweep and Pareto | P | `validate_policy` runs retrieval-only validation sweep. No outcome-based routing sweep or Pareto set in report or UI. | Optional · Moderate · see D02/D03/U09 · P1 |
| E17 Reproducible configuration | I | Collector records git, hashes, settings, model IDs, encoder revision, time and pause. T4 reproduces saved results. Live model outputs/timing vary. | Supports comparison · Moderate · 0 h · Keep |
| E18 Raw result preservation | I | Collector creates a new directory, appends one raw row per attempt. Each released raw file has 60 rows and 60 distinct case/mode pairs. T4 rejects missing pairs. | Supports comparison · Easy · 0 h · Keep |
| E19 Incomplete usage handling | I | `all_known_sum` returns null if any value is unknown. Ops separately sums known steps, including those in partially measured requests. T4 and v1/v2 summaries. | Supports honest accounting · Easy · 0 h · Keep |
| E20 Previous benchmark versions | I | v1/v2 each contain manifest, raw, blind packet, key, grades, summary. `evaluation.latest/replay` and T4 support version selection. | Optional reproducibility feature · Easy · 0 h · Keep |

| Archived measure | v1 adaptive | v1 fixed | v2 adaptive | v2 fixed |
|---|---:|---:|---:|---:|
| Rubric passes / 30 | 22 | 9 | 26 | 15 |
| Direct / Lookup / Synthesis passes out of ten | 8 / 9 / 5 | 0 / 7 / 2 | 8 / 9 / 9 | 0 / 9 / 6 |
| Calls | 55 | 60 | 37 | 56 |
| Median / p95 seconds | 1.814 / 7.044 | 2.861 / 3.802 | 1.099 / 3.156 | 2.408 / 3.243 |
| Known input / output tokens, partial | 15,127 / 15,543 | 17,261 / 14,344 | 11,766 / 3,930 | 20,676 / 5,542 |
| Known step estimated USD, partial | 0.01138209 | 0.01132916 | 0.00460889 | 0.00791264 |
| Requests with incomplete cost | 1 | 1 | 2 | 4 |

**What the experiment establishes.** The collector warms local models, alternates mode order per case and uses the same corpus, shared operation prompts, prices and ceilings. Each mode receives the same frozen questions and rubric. Failed attempts stay in the denominator. v2 adaptive used 33.9% fewer calls, had 54.4% lower median and 2.7% lower p95 latency, and gained 36.7 percentage points of rubric accuracy. It met the project's predefined quality/median target. The PDF itself sets no 20% threshold. v1 also met the median criterion but its adaptive p95 was 85.3% higher than fixed.

**Where the comparison is asymmetric.** Fixed mode always tries retrieval, then strong grounded generation and small verification, subject to failures and limits. The grounded prompt restricts answers to handbook passages, and inadequate retrieval prevents acceptance. Adaptive can answer Direct cases from model knowledge. Eight of the eleven extra v2 passes came from the ten general-knowledge cases. On handbook cases alone the archived counts are 18/20 adaptive and 15/20 fixed. That supports a narrower claim than universal superiority over strong models. Four fixed and two adaptive provider errors also affect the comparison. Incomplete usage precludes an overall cost-improvement percentage.

**External validity.** One real attempt per case/mode/release, one coding-assistant grader, 30 cases, a fictional 12-section corpus and a shared machine/provider. Some public rehearsal examples overlap the held-out set. Rehearsal success measures repeatability on known inputs. Repeated release evaluation is weaker evidence of generalization than a new independently authored blind set. Replaying saved grades is deterministic. Live results, original failure subcodes, performance under load and actual provider billing cannot be reconstructed from these files.

## Demonstration readiness

Statuses grade the requested scenario end to end, including its specified interaction. Default effort for a verified replay is zero. **10 I, 2 P, 2 M, 1 U**. The recorded regression suite previously reported 50 passes and one deprecation warning. Its clean-clone exercise reused the installed Python environment and cached encoder weights, retrained the classifier, rebuilt the index, and completed the suite and production build. The final existing QA matrix contains 19 answers, three clarifications, one evidence-based abstention and two expected HTTP 422 responses. It preserved the preceding cohorts of 22 and 25 attempts, including failures.

| ID and scenario | Status | What a judge can see and where the evidence stops | PDF scope · difficulty · effort · priority |
|---|---|---|---|
| S01 Simple general knowledge | I | QA final RAM x3, one `small_answer` each, medium confidence and stop. Archived Direct replay. | Core example · Easy · 0 h · Keep |
| S02 Arithmetic, e.g. 2+2 | U | Exact answer/route for this prompt is unverified. There is no calculator branch. Existing v2 adaptive `direct-24` (seconds in three minutes) routed to Synthesis and asked for clarification. Do not promise a reliable arithmetic demo. | Tool decision explicit, example optional · Moderate · 8–14 h through C05 · P0 |
| S03 Document-based lookup | I | Both deadline phrasings in QA final x3 each, 18:00 IST on 10 January, REG-1. Browser test opens the cited text. | Retrieval decision explicit · Easy · 0 h · Keep |
| S04 Multi-document synthesis | I | QA final sponsored guest/Maple Room x3. REG-4 and VEN-1 are in separate Markdown documents. Trace contains retrieval, strong answer and small verifier. | Core example · Moderate · 0 h · Keep |
| S05 Low confidence and escalation | I | Original v1 badge-pickup replay shows escalation and recovery. T3 injects invalid IDs and verifies the revision. v2's one escalation failed upstream. Use the documented historical replay for a predictable demo. | Explicit · Moderate · 0 h · Keep |
| S06 High-risk override | M | No topic-risk decision in `select_plan`. No archived risk-specific override test. Incidental Synthesis selection is possible. | Example, explicit override optional · Moderate · 6–12 h · P1 |
| S07 Missing information | I | QA final shuttle number withheld after both models found no support. Subjectless deadline requests clarification. TR covers corroborated absence. | Stop decision explicit · Easy · 0 h · Keep |
| S08 Unsupported image/audio | I | Both final examples ask for text with zero provider calls. Limited phrase recognition. Media processing itself is absent. | Need decision explicit · Easy · 0 h for these cases · Keep |
| S09 Provider failure | I | v2 HTTP 400 rows recorded without an unchecked answer, T3 timeout fixture. Show safe termination and incomplete usage. No evidence of automatic failover. | Safe termination supports architecture · Easy · 0 h · Keep |
| S10 Semantic repeat/cache hit | M | Repetitions in QA are new generations. No cache key, hit trace or savings record. | Optional · Hard · 18–32 h · P2 |
| S11 Upload through retrieval | P | Existing offline Markdown-to-index pipeline and retrieved sections are demonstrated. User upload, PDF/TXT processing and an end-to-end upload trace are missing. | Optional · Moderate · combine R01/A02/U10 · P2 |
| S12 Adaptive vs fixed | I | Collector executes both modes and dashboard replays each measured trace. Same fresh question can be submitted twice through API modes. Live one-click UI comparison absent. | Fixed comparison explicit · Moderate · 0 h for archived demo · Keep |
| S13 Measured improvements on dashboard | I | v2 `Benchmark` shows target, paired grades, median and incomplete cost. Benchmark browser script checks 30 rows and replay. | Measured improvement explicit, UI optional · Easy · 0 h · Keep |
| S14 Threshold/Pareto presentation | P | Validation retrieval sweep and results documented. No measured multi-policy frontier or chart to demonstrate. | Optional · Moderate · see D02/D03/U09 · P1 |
| S15 History and trace replay | I | `Store.get` and `Home.open` return saved tracing/usage. T3 and browser replay evidence. | Optional · Easy · 0 h · Keep |

## Five additions in implementation order

Effort here is per milestone, including tests. These ranges consolidate overlapping rows above. External quota time and human grading turnaround are additional. The ordering puts the clearest PDF gap first, then improves the scientific strength of the interview story. No recommendation depends on a paid service beyond the already configured provider.

| Order and priority | Build and acceptance evidence | Dependencies, risk and evaluation impact | Effort |
|---|---|---|---|
| 1. P0 Explicit per-query decisions | Expose work class, retrieval need, modality need, external-tool need and initial allocation with reasons. Derive from the same planner used for execution. Distinguish unsupported media from a request answerable from text. Publish true/false/unknown cases and keep the existing response fields. Add a separately documented P1 risk flag/override only with labeled development examples and a conservative safe outcome. | Existing classifier/schema/policy. No new model needed. Risk is divergence between declared and executed paths, or clinical/legal keyword false positives. Check plans and traces on paraphrases, negations and ordinary photo-ID queries. Purely additive reporting is cheap. Any dispatch change needs a new evaluation. Strong architecture/interview value. | 6–10 h core, plus 6–12 h optional risk override |
| 2. P0 Bounded calculator as a separate tool | Add a deterministic local arithmetic component with a narrow input grammar and resource bounds. Positive arithmetic, irrelevant numeric text, ambiguous units and unsupported expressions need distinct results. Meter the tool, show its node, and demonstrate both invoke and skip decisions. | Uses #1's tool decision and existing trace/accounting. A standard-library decimal/arithmetic parser suffices. Avoid general code execution. Main risk is silently misinterpreting natural language. Zero provider calls for supported arithmetic is a design goal to test. Record a new benchmark and an independent tool-specific demo set. Highly visible evidence for the PDF. | 8–14 h |
| 3. P1 Fair fixed controls | Keep the original fixed grounded control. Add fixed small-only and strong-only controls with equivalent access to general knowledge. Predeclare the context and allowed abstentions for each arm, keep shared questions/grades/budgets, report per-class outcomes and errors. Extend mode IDs and versioned report schema with legacy readers. | Independent of #1/#2 for implementation. Measure the approved final behavior once. Raw exposure to documents differs by control, so state the information each receives. New multi-arm collection required. On 30 questions, two extra arms imply 60 additional request attempts beyond the existing two-arm design. Blind grading and quota required. Highest evaluation/interview value. | 10–18 h plus collection/grading time |
| 4. P1 Paired comparison in the UI | First show two archived traces side by side for one case. Then add explicit opt-in to run a fresh same-question pair and label each answer, status, graph, provider calls and estimate, including one-sided failure. | Archived version can ship independently against current endpoints. Existing mode support suffices for initial live pairs. Later consume #3's comparator names. Two executed requests spend both request budgets. UI-only changes leave historical metrics usable. Browser checks should exercise unequal outcomes, mobile stacking and unknown cost. High demo value. | 7–14 h |
| 5. P1 Validation operating points and Pareto chart | Predefine a small grid of policies, evaluate accuracy and latency on validation data, plot nondominated points. Only show a cost frontier for complete comparable cost observations. Pick and freeze the operating point before the next blind run. Keep splits and raw observations versioned. | Can start from existing validation tooling. Meaningful frontier needs comparable measured points at several settings. Report sample sizes and budget for repeated validation calls. With 15 validation cases one pass changes accuracy by 6.7 points. Avoid choosing thresholds on the released test set. Moderate benchmark risk and high ML interview value. | 14–24 h plus collection/grading time |

**Minimal delivery.** Steps 1 and 2 take an estimated **14–24 engineering hours** without the optional risk override. Together they address the remaining tool/modality decision story without changing model tiers or document search. If time allows one additional milestone, choose #3. For a judging session with no live quota, the archived half of #4 can proceed in parallel with the evaluation design. The five milestones total **45–80 engineering hours**, excluding optional risk logic, provider waiting and grading.

### Remaining priorities and trade-offs

| Addition | Value, dependencies and trade-off | Priority and estimated effort |
|---|---|---|
| Aggregate token budget and optional overrides | Useful for resource-control interviews. Reuse charge reservation and output caps, clamp client limits to server ceilings, and state behavior with unknown usage. Policy changes require a new paired run. Forced pathways are mainly useful for debugging. | P1 aggregate cap 4–8 h. P2 client controls 4–8 h, overlapping. |
| Markdown/PDF/TXT upload manager | Strong usability if judges bring their own documents. Add text extraction, stable document/version IDs, bounded upload size, staged index rebuild and atomic activation. Keep the benchmark corpus separate. CPU embeddings and PDF extraction increase cost and setup. Scanned PDFs would need a separately scoped OCR capability. Local shared history needs isolation before hosting uploads. | P2 20–40 h integrated. Formats → ingestion API → manager. |
| BM25 + FAISS + RRF | Useful IR ablation if independent validation examples demonstrate lexical misses. Add sparse retrieval, fuse rank lists, log both ranks and evaluate recall@k. RRF scores have a different scale from cosine. Preserve a meaningful evidence gate. CPU-only option, new retrieval evaluation needed. With 12 sections the added machinery may yield little. | P2 9–18 h combined |
| Reranking or rewriting | Likely useful only after documented retrieval misses. A cross-encoder adds local latency/weights, a model rewrite may add one call and change user intent. Revalidate grounding, latency and budget use. | P2 8–16 h reranking, 6–12 h rewriting |
| Self-consistency | Additional independent samples may expose disagreement. They also consume calls within the four-call ceiling and can agree on the same wrong answer. Require evidence that extra samples improve held-out quality. | P2 8–16 h |
| Semantic answer cache | Repeated queries could save model calls. Scope reuse by corpus hash, model/prompt/policy version, user/context and mode. Exclude errors and unverified drafts, expire stale entries, test negation, new deadlines and cross-user leakage. Report cache lookup time, actual charge and counterfactual savings separately. Disable reuse in cold benchmark arms. | P2 18–32 h. Depends on versioning and isolation. |
| Genuine live graph | Good demo polish but does not improve inference. Emit real start/finish events with sequence IDs, request correlation, reconnect handling and a final persisted result. SSE is sufficient. Avoid timer-driven fake progress. Adds transport and concurrency tests. | P2 14–24 h. Independent of model work. |
| Operational metrics and filters | SQLite aggregate queries and indexes can support route mix, mean latency, escalation and partial-cost counts. Separate benchmark traffic from human requests. Low inference risk, no new provider calls. | P2 8–16 h integrated |
| Feedback and outcome-trained routing | Start with consented ratings linked to request IDs, distinguish helpfulness from factual correctness, collect outcomes for competing policies, then compare a learned policy to a simple heuristic offline. Ratings alone cannot reveal how an unchosen tier would have performed. Sparse, biased or adversarial feedback makes automatic threshold changes premature. Outcome collection requires substantial new calls and a new evaluation. | P2 16–32 h feedback/statistics, 24–48 h outcome router after sufficient labels |
| Eval API, streaming jobs or automatic provider retries | Existing CLI is sufficient for judges. A public eval trigger needs quota control and job isolation. Any live retry must respect remaining time, spend, call count and provider delay, and record each attempt. A second provider adds setup and makes comparisons harder. | P2 8–16 h eval endpoint, 4–8 h bounded retry if evidence warrants |

## Submission assessment

The project demonstrates all six named expected outputs on the bounded text task. Against the broader challenge questions, its least convincing area is external-tool selection. Modality need recognition is narrow, and budget selection combines route-specific initial allowances with common ceilings. These are the points most likely to invite a substantive interview question. Cite the v2 measurements alongside the baseline's grounding constraint and six retained failures. Present the trained component as a supervised work classifier plus a policy. Describe the UI as a replay of actual execution, with local SQLite costs estimated from reported tokens.

The operating scope is a trusted local machine. There is no per-user history isolation, and stored requests can contain user questions, passages and visible model outputs. The prior security review recorded Python dependency advisories. This audit did not reassess deployment security. A public production release, universal cost savings, reliable arbitrary arithmetic and autonomous outcome learning each require evidence beyond this submission.

## Release verification

The latest audit covers live comparison, all nine pages, persisted themes, document lifecycle in both retrieval modes, citation scope, bounded provider recovery and stored execution accounting. The feature and security evidence includes the earlier failed attempts and the remaining limits on entity matching and public deployment. [Reliability review](qa/RELIABILITY.md)
