# Reliability review, 6 December 2026

## Release decision, 7 December 2026

**The collector reliability correction is implemented and verified.** At this preflight stage, the final 120-run benchmark awaited separate operator approval. The operator restarted the backend on the current checkout, and six sequential authenticated provider probes succeeded. These short probes do not rule out intermittent connectivity. The operator later approved and completed the benchmark once; the results are recorded below. Commit `d55bb5d` changes the policy from `reliability-v5.1` to `scoped-evidence-v6`. The historical decision and traces below describe the prior release.

## Final benchmark readiness preflight · 7 December 2026

The operator confirmed the restarted backend reports `scoped-evidence-v6` from `/system`. Four manual regressions then passed:

| Scenario | Verified result |
|---|---|
| Australia capital paraphrase | Direct route and correct answer |
| Orion Hackathon deadline | Abstained with `subject_absent`; zero provider calls, tokens and estimated provider cost; 71 ms |
| Meridian Hackathon deadline | Correct grounded answer |
| Calculator | Correct deterministic answer with zero provider calls |

Six authenticated requests through the existing `GroqProvider` used the factual question “What is the capital of France?”, an eight-second timeout, and four-second pauses. Tiers alternated, with three requests per configured model. No retries were made. The adapter returned token usage on every successful response; answer text and credentials are intentionally not recorded here.

| Attempt | Model | Outcome | Latency | Input / output tokens | Sanitized error |
|---:|---|---|---:|---:|---|
| 1 | `openai/gpt-oss-20b` | Success | 1193.2 ms | 117 / 16 | — |
| 2 | `openai/gpt-oss-120b` | Success | 943.4 ms | 117 / 21 | — |
| 3 | `openai/gpt-oss-20b` | Success | 883.0 ms | 117 / 16 | — |
| 4 | `openai/gpt-oss-120b` | Success | 1331.5 ms | 117 / 21 | — |
| 5 | `openai/gpt-oss-20b` | Success | 1002.0 ms | 117 / 16 | — |
| 6 | `openai/gpt-oss-120b` | Success | 1031.4 ms | 117 / 21 | — |

The frozen input has 90 rows (45 train, 15 validation, 30 held out), 30 unique test IDs and no question groups split across assignments. The two historical manifests record the same dataset SHA-256 as the current CSV. The four modes are `adaptive`, `always_small`, `always_strong` and `baseline`. The rubric in `data/README.md` specifies required facts, source IDs, equivalent wording and expected abstentions.

`app.state.settings.model_dump()` is safe for the current manifest: `Settings` contains policy/runtime settings, model rates and thresholds, but no credential field. `GROQ_API_KEY` belongs to the provider object and is not included. No secret values were inspected or written.

The collector creates its requested output directory with `exist_ok=False`, so it will not overwrite either historical archive; raw output is line-buffered and each normal HTTP response is written before the next request. However, `TestClient` uses its default exception-raising behavior and the loop does not catch exceptions from `client.post()` or `response.json()`. An uncaught TestClient/application exception or malformed JSON can terminate collection without recording that attempted arm. For ordinary returned responses, the raw row is saved before `body["status"]` is printed, so a malformed response shape can also stop the run after one row. `blind.json` and `key.json` are written only after all 120 responses; `scripts.report` rejects missing or duplicate pairs. A partial `raw.jsonl` is manually inspectable, but there is no resumable run state or explicit record of unattempted case/mode pairs.

The approved correction adds `execution-ledger.json`, with one unique entry per planned case/mode pair and status, timestamps, HTTP status, request ID, raw-recorded flag and sanitized diagnostic. The ledger is atomically persisted before dispatch and after every arm. Valid provider-error responses retain the existing raw-row format and are marked failed; unexpected application exceptions and malformed or invalid responses are recorded without exposing exception messages, and collection continues. Those invalid responses have no raw row, so the run is marked incomplete and blind/key files are not generated. KeyboardInterrupt marks the active arm interrupted and leaves later arms unattempted. An abrupt stop leaves the last persisted state, which may contain an in-progress arm; the report will not treat that run as complete. No automatic resume is attempted.

The report generator now requires a complete, internally consistent ledger for new ledger-backed runs, in addition to the existing 120-pair, blind-grade and key checks. Historical reports without a ledger retain their existing contract. The collector still requires a new positional output directory; the bare `python -m scripts.evaluate` command does not start collection. Its four-second default pause and existing HTTP 429 Retry-After delay are unchanged. The live benchmark was not run and historical archives were not modified.

### Final four-mode benchmark · scoped-evidence-v6

The approved command ran once over the 30 frozen held-out cases. The ledger records 120 planned and attempted executions: 119 completed, one failed, zero interrupted and zero unattempted. All four modes attempted 30 cases. One adaptive synthesis execution failed after an upstream Groq HTTP 400; the raw response and failure category were retained, and blind grade G45 scored it as a miss.

The independent blind grade file and audit agree on all 120 unique response codes in the blind packet: 65 rubric passes and 55 misses. The reporting step used `key.json` only to map already-assigned grades to case/mode pairs. It did not alter grades. The report separated execution status from rubric outcomes and included results by Direct general knowledge, Lookup, Synthesis, answerable handbook and unanswerable categories.

| Mode | Completed / attempted | Passes | Mean / median / p95 latency | Calls | Tokens in / out | Full-run cost |
|---|---:|---:|---:|---:|---:|---:|
| Adaptive | 29 / 30 | 23/30 | 1.753 / 1.417 / 3.119 s | 37 | Unknown (15,938 / 3,566 known) | Unknown ($0.00543009 known subtotal) |
| Always-small | 30 / 30 | 12/30 | 1.279 / 1.262 / 1.783 s | 30 | 3,589 / 1,629 | $0.00119657 |
| Always-strong | 30 / 30 | 12/30 | 1.292 / 1.217 / 1.875 s | 30 | 3,589 / 2,420 | $0.00290257 |
| Fixed grounded | 30 / 30 | 18/30 | 2.817 / 2.689 / 3.858 s | 61 | Unknown (33,066 / 6,116 known) | Unknown ($0.01137423 known subtotal) |

Three executions have unknown input/output usage and complete cost: two adaptive and one fixed-grounded. Adaptive gained 11 passes over either model-only control and five over fixed grounded. Its median latency was 47.3% lower than fixed grounded but higher than either model-only mode; it used 24 fewer calls than fixed grounded and seven more than either model-only mode. Matched comparisons over 28 pairs with complete usage found adaptive cost +336.8% versus always-small, +82.9% versus always-strong and −52.7% versus fixed grounded. These are not full-run cost totals or general savings claims. The target was met on median latency against fixed grounded with the quality condition; full-run adaptive cost is unknown. A single run over 30 cases does not establish run-to-run variance or broader generalization.

The generated archive is `benchmarks/scoped-evidence-v6-final/`, containing the manifest, ledger, raw responses, blind packet, key, supplied grades and audit, normalized grades and summary. The historical `meridian-v1` and `meridian-v2` archives were preserved. The Benchmarks page shows actual results for all four modes, explicit incomplete usage, separate completion and rubric quality, matched cost comparisons and question-category outcomes. Production browser checks verified light and dark themes, all 30 paired rows, trace replay, historical `meridian-v1` replay and 390-pixel width without horizontal overflow. No new provider requests were made during report generation or UI verification.

### Incident reconstruction

The frontend on port 3000 and the API on port 8000 both reported v5.1 before changes. The built Next.js rewrite points at loopback port 8000. OS process inspection identified frontend PID 16756 in the frontend directory and backend PID 29348 in the repository root. The latter was launched by the project's venv Python (PID 21428) as `-m uvicorn backend.app.main:app --port 8000`. Windows ran the child with its Python 3.12 base executable. A fresh import from this venv and working directory resolved main and policy to this checkout's `backend/app/`. The temporary server logged those module paths, the provider path and its executable at startup. The original interpreter does not expose its in-memory module table over HTTP.

- Two saved handbook/hybrid Australia attempts, including `e56b3cb2-4b2c-49b9-ae15-f6d0a67bd7a4`, predicted Direct 0.2953, Lookup 0.2637 and Synthesis 0.4410. Neither the learned prediction nor the prefix-specific public-fact exception selected Direct. No selected passage approached the 0.30 evidence threshold. Prior geography probes tested only two recognized formulations.
- Orion request `db707181-a7d5-43b7-b76a-fa1fc97f5bbb` retrieved REG-1 first in dense and BM25 rankings. The passage gave the right date for Meridian Build Weekend. The entity extractor missed a trailing name ending in “Hackathon”. The verifier confirmed the date, local validation accepted the citation and the unsupported attribution earned high confidence. Two preceding handbook attempts failed at the provider in approximately 16.7 s. Earlier upload-corpus attempts are distinguishable in SQLite. They do not explain the handbook failure.
- Meridian request `51475314-44d5-4160-9889-8b74e12be7bb` also cited REG-1. All three handbook files identify Meridian Build Weekend. The user's Meridian Hackathon wording is a short event-name variant. The previous tests covered named summits and conferences, without the failing suffix, word order, paraphrase or positive alias control.

### Corrections

The planner recognizes the public relationship requested across question prefixes, preserves the classifier output, records `public_fact` and reports Direct complexity as low. Source-scoped language takes precedence. The trained classifier, 0.65 routing threshold and 0.30 evidence threshold are unchanged.

Named-entity matching now runs against each passage. It considers the requested name before or after an attribute, source metadata, explicit names in sentences and the short “Hackathon” form of a scoped Build Weekend. The distinctive name must match. For registration deadlines it selects statements linking registration with a cutoff. Competing events and unrelated deadlines are excluded before drafting. The model and verifier receive the eligible excerpts. Local checks use eligible citation IDs and compare named calendar dates against the cited text. The trace retains the full retrieval results as well as the accepted citation excerpts. The benchmark collector now hashes the new grounding module.

These English rules have limited vocabulary. Unrecognized relationships, complex negation, implicit antecedents and ambiguous aliases remain limitations. Neither the local checks nor the model verifier prove general entailment.

### Verification

| Submission | First API | First Playground | Final Playground |
|---|---|---|---|
| Australia paraphrase | Direct, 503 connection reset | Direct, low complexity, Canberra, 1 call | Direct, low complexity, 503 connection reset, 1 attempted call |
| Orion Hackathon deadline | Abstained before generation | Same, 0 calls | Same, 0 calls |
| Meridian Hackathon deadline | 18:00 IST on 10 January, REG-1 | Same, high confidence, 2 calls | Same, high confidence, 2 calls |
| 12% of 250 | 30, 0 calls | Same | Same |

All runs used Adaptive, Event handbook and hybrid retrieval. The browser explicitly selected both dropdowns, submitted via the real Playground, checked rendered output and compared the full API object with the SQLite row. The first matrix preceded two final guards for a single brand before “registration” and an unrelated submission date under a registration heading. The final browser pass tested the committed implementation. Every submitted result is retained. [API and first browser matrix](post-release.jsonl) · [Final browser matrix](post-browser-final.jsonl)

Uploading a two-event Markdown file returned 201. Real hybrid search returned its chunk for the uploaded event. The live draft encountered a transport reset. The same query in the handbook stopped with zero provider calls. Removal succeeded. A deterministic API test additionally checked that only the matching deadline reached the provider and that the correct upload ID was cited. A real four-mode comparison returned and persisted all four unsupported-modality stops. Automated comparisons separately exercise generation, distinct control paths, usage and partial failures. [Integration records](post-integration.jsonl)

The full suite passed **137 tests**, with one existing Starlette TestClient warning. An intermediate run had 134 passes and two failures. The positive alias case exposed inconsistent normalization of the canonical heading, and Windows supplied a more specific socket exception subclass than the test expected. Both were fixed. An initial browser selector timed out before submitting a query. The isolated production build initially failed because the staging directory lacked the Documents page's relative handbook path. Providing the normal directory layout and running from the frontend directory completed the build.

### Transport diagnosis and process handoff

IPv4 DNS resolved from the venv. Direct verified TLS and unauthenticated HTTPS controls timed out during connection setup. Two authenticated model-list probes at an eight-second timeout recorded HTTPX ConnectTimeout, httpcore ConnectTimeout and TimeoutError, with no HTTP response. Python reported no active proxy schemes, no proxy or CA environment overrides, certificate verification required and hostname checking enabled. Later successful model answers demonstrate functional authenticated HTTPS on some requests. [Bounded connectivity probes](post-connectivity.jsonl)

Live generation failures exposed HTTPX ConnectError, an inner ConnectError, BrokenResourceError and Windows ConnectionResetError/OSError code 64. Recorded failures took 15.8–18.7 seconds. The original v5.1 traces discarded their underlying exception chains, so their precise cause is unrecoverable. These observations locate fresh failures in connection setup/transport; attribution to the provider, local network or an intermediary remains unproven.

The adapter uses HTTPX directly. Each generation creates an async client, uses the remaining request deadline for HTTPX phase timeouts and wraps the complete exchange in an asyncio timeout. The configured request budget was 25 seconds. There is no Groq SDK or automatic application retry for transport/authentication errors. The single budgeted schema-validation retry and 429 Retry-After behavior are retained. Unknown usage and cost remain null on failed attempts. The change records exception classes and numeric OS codes without recording headers or upstream exception messages.

Original processes on ports 3000 and 8000 remained running on v5.1. The temporary UI and API on ports 3198 and 8197 were stopped. Restart the operator-managed FastAPI process from the checkout before using the default Playground for v6. Confirm `/api/system` reports `scoped-evidence-v6`. The benchmark archive, grading data, UI, themes, models, dependencies and pre-existing untracked design directory were preserved.

## Historical review of v5.1

**Release decision.** Policy `reliability-v5.1` at commit `6360fa3` is ready for a separate, supervised four-mode benchmark. Public multi-user deployment remains blocked by shared unauthenticated data, resource isolation and unresolved package advisories. The 120-run collector was not invoked. Both historical benchmark directories and the evaluation dataset are unchanged. The classifier, thresholds, model IDs and price configuration were retained. No quality, savings or latency estimate from an earlier benchmark applies to this policy.

## Failures and changes

| Observation | Cause and correction |
|---|---|
| Two requests for the same capital city both asked for a source passage | The learned classifier favored Direct at approximately 0.56 and 0.37. The 0.65 uncertainty rule selected Synthesis, then the cosine gate rejected the event handbook. The planner now recognizes a limited set of unscoped public-fact forms and records the override alongside the original probabilities. Explicit requests for a document can promote Direct to Lookup. |
| Groq applied Meridian's closing date to Zephyr Summit | The source IDs were valid. Retrieval ranked a passage about the same activity, and its text omitted the handbook's event name. Preserving the document heading, filename and section title in prompts helped provide context. The intermediate live run proved that the prompt alone still failed. The policy now checks recognizable named events against retrieved and cited source context. The released probes cover title-case and lowercase versions. |
| A weak cited passage could borrow another passage's cosine score | Grounded acceptance now requires the existing evidence threshold among the cited passages. Bracketed inline IDs are also checked across common Unicode variants. Verifier rejection and malformed responses still withhold the answer. Valid IDs, event names and cosine similarity remain imperfect evidence of entailment. |
| Substantive negative answers could be rejected; missing facts could trigger speculative revisions | The Direct check previously matched refusal phrases anywhere or rejected all answers ending in a question mark. It now recognizes refusal and clarification forms. A well-formed empty Lookup abstention terminates. Invalid drafts with purported answers still go through the confidence and budget checks. |
| HTTP 400 during constrained generation | The historical upstream response retained only the HTTP status. Its exact cause is unrecoverable. For an explicit Groq schema-validation error, the executor can retry once in JSON-object mode with the schema in the prompt. Both attempts are traced, budgeted and locally validated. Failed attempts with unknown usage keep totals incomplete. This path was verified using an injected HTTP response. No live structured-output 400 occurred in the release cohort. |
| Provider errors and accounting | Previously the adapter combined network failures with unreadable responses and the API converted throttling to 503. Network failures now have a connection-specific message. A real adapter 429 maps to HTTP 429 with Retry-After, and the batch stops subsequent modes. Timeout, exhausted budget and missing usage tests verify that unchecked answers are withheld. Generation uses temperature zero. Provider availability remains variable. |

## Verification and reproduction

Run `python -m scripts.build_index --offline` against the pinned local encoder, then `python -m pytest -q` in the project environment. The final full suite passed **117 tests** with one existing Starlette TestClient deprecation warning. The first isolated sandbox run stalled after partial progress and was stopped. An intermediate edit caused 10 collection errors due to Windows source encoding. After correction the 106 pre-existing tests passed. A later 115-pass/1-failure run exposed a new test that removed the shared fixture provider during teardown. The final run includes that repair. No cases were skipped or removed.

The tests exercise planner decisions and probabilities, four adaptive pathways, failure and escalation traces, budget and deadline stops, all comparison modes, unknown charges, SQLite replay, input and modality handling, retrieval isolation, and the report contract. A separate real-encoder check uploaded, retrieved and removed one text PDF, one Markdown document and one TXT document in an isolated database. Each was found by dense and hybrid search. PDF page provenance survived indexing. The upload browser workflow displayed the cited March deadline, retrieved the right upload ID and removed the file.

Repeat the eight independent synthetic QA submissions with `python -m scripts.reliability_probe qa/<new-name>.jsonl` and a backend Groq credential. The runner creates a fresh database, verifies each response against saved history and requires a new output filename. The traces include failed attempts, provider text, calls, timings and reported usage.

| Live QA cohort | Outcome |
|---|---|
| [Before](reliability-before.jsonl) | Seven submissions. Two supported answers, three clarifications including the two geography misses, two provider errors. A Windows console encoding error occurred after the seventh response had been recorded and reconciled. |
| [Intermediate](reliability-after.jsonl) | Both geography forms returned Lima. The wrong-event probe incorrectly returned the Meridian date. |
| [Named-event fix](reliability-final.jsonl) | Four answers, one justified clarification, one wrong-event abstention and one connection error across seven submissions. |
| [Frozen policy](reliability-v5.1.jsonl) | Eight submissions. Four supported answers, one missing-subject clarification, two wrong-event abstentions and one HTTP 503 on the first geography query. Its paraphrase returned Lima. Correct Meridian Lookup cited REG-1 in one call. Synthesis cited REG-2 after an independent verifier. Both event mismatches stopped before any provider call. |
| [Browser run history](reliability-browser.jsonl) | Isolated SQLite runs from the browser review include earlier failed requests and subsequent successful workflows. These are operational checks, outside the benchmark denominator. |

The production Edge checks passed for all nine pages at 1440 and 390 CSS pixels in both explicit themes. System followed emulated OS theme changes and persisted across reload. The browser checked horizontal overflow, bundled fonts, mobile navigation, theme and source preferences, SQLite history and console errors. Both archive versions replayed correctly. Live Direct, Lookup and Synthesis responses reconciled with database step counts, tokens, USD totals and elapsed times. The calculator returned 30 with zero provider calls. In the four-mode live comparison both standalone model controls also returned 30, and the fixed grounded control abstained. The UI showed each recorded outcome and cost.

Browser scripts are `frontend/check-{workspace,benchmark,browser,compare,documents}.mjs`. Run them with Node against a running production UI and API. Set `UI_URL` for an isolated server and `QA_RUNS_DB` for the database used by `check-browser.mjs --day3`. The initial build encountered a sandbox mkdir error. A subsequent npm invocation rendered all routes but exited on a Windows libuv assertion. Running the Next CLI directly with `node node_modules/next/dist/bin/next build --webpack` succeeded. The first test servers also encountered a busy default port and an unreachable sandbox loopback address. Isolated ports in the browser's network context resolved those failures. Live browser attempts initially encountered provider connection errors in the upload, comparison and playground checks. Each workflow subsequently passed.

## Security and deployment

- The file endpoint counts streamed bytes, validates filename, type and content, and limits pages, decoding work, chunk length, chunk count and corpus size. Uploads use transactional SQLite storage. Tests cover unsupported or unreadable content and deletion. Authenticated per-user storage, request admission limits and process isolation for parsing/embedding are still required for shared hosting. The corpus cap applies after encoding.
- The calculator walks an allowlisted AST with bounded input length, node count, exponent and decimal range. Ordinary numeric and invalid inputs are covered by fixtures. The provider receives passages as untrusted user data, including source metadata. This instruction and local citation checks cannot prevent every semantic prompt injection. Uploaded content can be sent to Groq when used as evidence.
- The tracked-file credential check found only the environment example among environment files and no matching Groq or OpenAI-style key patterns. The browser uses same-origin API rewrites. Deployment must protect local credentials, joblib, the encoder directory and SQLite. History and upload deletion currently share a single unauthenticated trust boundary. There is no enforced retention period, tenant budget or global concurrency ceiling.
- The live npm lockfile audit reported zero advisories across 143 dependencies. OSV batch matching against 55 installed Python distributions flagged pip 24.0, sentence-transformers 5.1.2 and transformers 4.57.6. The encoder advisory applies when someone can influence the local model directory. Keep trusted artifacts read-only and validate a patched environment before public deployment. `pip check` reported no broken requirements. No dependencies were upgraded. [Encoder advisory](https://osv.dev/vulnerability/GHSA-jhr6-gm9c-rqjv)
- General-fact patterns, named-event checks and ambiguity detection cover limited English forms. Aliases, unfamiliar names and multi-entity questions can still be mishandled. Direct answers use the model's general knowledge. Real-provider 429 and structured-output recovery remain fixture-verified. The review measured single-user behavior and did not establish availability, throughput, or a production security guarantee.
