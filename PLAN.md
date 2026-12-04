# NeuroRoute | Four-day MVP

## Demo contract

Build an assistant for a small, fictional event handbook. Ask it to define an acronym, find a registration deadline, or resolve an eligibility question across two policies. The screen shows the answer, the evidence used, the steps taken, and their cost and duration. The handbook is a proposed demo domain that gives judges checkable answers.

SNH-AI-02 requires a complexity estimator, per-input model/tool graph generation, execution, a confidence check, and escalation or termination. Expected outputs include at least three computational components, dynamic routing, confidence estimation, cost and latency tracking, automatic escalation, and measured improvement over a fixed pipeline. The timings on page 4 are illustrative. [Challenge statement, pp. 3–5](AI%20Track%20_%20SpectoV%20National%20Hackathon.pdf)

## Request lifecycle

1. **Estimate.** FastAPI validates a single text question. A fitted Scikit-learn TF-IDF and logistic regression pipeline predicts one of three labels below and returns all class probabilities. Label by the work needed to answer correctly. Include mixed-intent and paraphrased examples. Route ambiguous predictions conservatively.
2. **Plan.** A Python function turns predicted class, probability and available budget into an ordered list. Each step consumes the preceding output. This list plus the conditional escalation edge is the execution graph. Reject empty input and flag requests requiring unavailable image or audio evidence with a request for text. The MVP accepts text and exposes retrieval as its tool. Media processing and general external actions are deferred.
3. **Execute.** One runner dispatches named operations to the retriever or provider adapter, carrying the original question, evidence and candidate answer. Use two configurable model tiers from one API. A verifier receives the question, evidence, and draft and returns a structured verdict with a reason.
4. **Check and stop.** Apply the confidence rules below, execute at most one escalation, and return an answer, clarification or abstention. Return a typed error for service failures. Persist the actual path even if a step fails.

| Predicted work | Initial steps | Example | Initial allowance |
|---|---|---|---|
| Direct | Small model answers | “What does FAQ stand for?” | 1 model call |
| Lookup | Retrieve top 3 chunks, small model answers with citations | “When does event registration close?” | 1 model call plus retrieval |
| Synthesis or consequential policy decision | Retrieve top 3 chunks, strong model drafts, small model verifies claims against passages | “Can a late registrant qualify under the volunteer exception?” | 2 model calls plus retrieval |

**Evidence.** Index a handful of versioned Markdown handbook pages offline, chunked by section with stable document and chunk IDs. Normalize document and query vectors from the same Sentence Transformers model. Search a FAISS inner-product index and resolve returned IDs to source text. The prompt includes those IDs and passages. The response links cited chunks to their document and section. Record the encoder and corpus version with the index.

**Confidence and escalation.** Start with a routing threshold of 0.65. Below it, start on the synthesis path. Track routing probability separately from answer confidence. Use an interpretable low/medium/high answer-confidence band and record the contributing signals. Direct answers start at medium when the route is confident and the model returns a substantive answer. For handbook answers require top cosine similarity above a validation-tuned cutoff, a substantive answer and valid citations. These checks earn medium confidence. A verifier pass on supporting evidence earns high confidence. Missing signals, a request for missing facts, or a failed verification yield low confidence. Similarity and citation membership alone cannot establish entailment.

On low confidence, escalate a direct answer to retrieval plus a strong grounded answer, or a lookup answer to a strong revision with verification. On the synthesis path, permit one strong revision using verifier feedback followed by a fresh check. If retrieval yields inadequate evidence, stop and request the missing information. After escalation apply the destination path's checks. If confidence stays low, abstain. Bound each request to one escalation, four total provider calls and a configurable deadline. Reserve the maximum next-step tokens and estimated charge before dispatch against a per-request USD ceiling. On timeout or insufficient remaining budget, record the stop reason and withhold an unchecked draft.

## Interfaces and accounting

- **API and UI.** `POST /query` accepts a question and returns request ID, status, answer, citations, predicted class and probability, answer-confidence band, ordered trace, stop reason and totals. A single Next.js page renders these fields and expands step details. A comparison panel reads the latest completed paired evaluation from `GET /evaluation/latest`.
- **Storage.** SQLite holds one request row per run and ordered step rows keyed by request ID and sequence. Requests include mode, evaluation case ID when applicable, outcome and end-to-end elapsed milliseconds. Steps include component/model, decision reason, status, elapsed milliseconds, input/output tokens, cost estimate and usage source. Save prices and currency with the run. Commit final status and totals together.
- **Measurement.** Use a monotonic clock from API entry through response preparation. Time individual steps independently. Estimate provider USD as (input tokens × input price + output tokens × output price) / 1,000,000 using prices per million tokens. Local steps have zero provider charges and measured latency. Label estimated token counts. Keep unknowable charges unknown and mark affected totals incomplete.

## Proposed repository layout

```text
frontend/app/                Next.js query page, trace and evaluation views, Tailwind styles
backend/app/
  main.py                    FastAPI endpoints and startup loading
  classifier.py              Saved pipeline inference
  policy.py                  Plan selection, budgets, confidence and stop rules
  executor.py                Step dispatch and timing
  retrieval.py               Encoder, FAISS search and source lookup
  provider.py                Generation, verification and token accounting
  store.py                   SQLite request and step records
scripts/                     Train classifier, build index, run paired evaluation
data/                        Handbook, labeled queries, split manifest and grading rubric
artifacts/                   Generated models, index, SQLite and evaluation outputs
tests/                       Policy, integration and evaluation fixtures
```

## Baseline and success criteria

Prepare 90 short labeled questions as a starting dataset, balanced across the three classes. Allocate 15 training, 5 validation and 10 held-out questions per class, grouping paraphrases before splitting. Include insufficient-evidence questions and policy exceptions. Attach expected facts, acceptable source IDs or expected abstention to each held-out case. Validate classifier macro-F1, inspect confusion pairs and set retrieval and routing thresholds before opening the test set.

Run every held-out question through both modes. The fixed baseline always retrieves three chunks, generates with the strong model and verifies with the small model, then accepts or abstains. Use the same executor, corpus, grading rules, per-component prompts, token limits, pricing, deadline and cost ceiling. Warm models and index once, alternate mode order by question, disable answer caching and run sequentially. Grade shuffled answers without mode labels. Award a pass for required facts with supporting citations where needed, or the expected abstention. Count errors and unwarranted abstentions as misses.

Report paired case rows, pass counts overall and by class, classifier macro-F1 and confusion matrix, escalation and abstention rates, provider calls, mean USD per query and median/p95 end-to-end latency by mode. Show absolute values and relative changes. Flag incomplete cost data. Proposed demo target on 30 held-out queries: at least 20% lower mean provider cost or median latency, with at most one fewer correct answer than baseline. Report the actual trade-off if the target is missed. Treat the small sample as demo evidence.

## Four-day delivery sequence

| Day | Work | Exit check |
|---|---|---|
| 1 | Write handbook and labels, assign splits, train classifier, define request and trace fields. | Reload the saved classifier, inspect validation confusion matrix, and produce three candidate plans from sample inputs. |
| 2 | Build the index, provider adapter and executor. Connect FastAPI to one Next.js query form. | Submit direct and lookup queries from the browser and open a cited passage for the lookup. |
| 3 | Add verifier, confidence checks, escalation, limits, SQLite accounting and trace display. | Exercise an escalation and a terminal abstention. Reconcile the displayed charges to stored step rows. Freeze settings on validation data. |
| 4 | Run paired evaluation with real models, grade responses, populate comparison view and rehearse. | Preserve paired rows, report quality/cost/latency, and replay a direct answer, a cited answer and an escalation. |

## Acceptance tests

| Case | Observable pass condition |
|---|---|
| Classifier and graph | Reload artifact and classify unseen phrasing. Display class probabilities and record the selected plan. With fixed prediction fixtures, all three classes produce the distinct paths above and a score below 0.65 selects synthesis under the initial settings. |
| Direct request | A confident direct fixture returns an answer with one small-model step and no retrieval. |
| Grounded lookup | A known deadline retrieves its labeled section among the top three. The answer gives the reference date and cites a returned chunk whose text supports it. |
| Verification | A two-policy fixture invokes retrieval, strong generation and a separate verifier. High confidence requires a passing verdict and valid evidence. |
| Automatic escalation | Inject an invalid citation into a lookup draft with good retrieval. The trace shows low confidence, a strong revision, verification and termination with a valid citation. A second failed check yields abstention. |
| Missing evidence and modality | A handbook question with no supporting passage terminates without a factual answer. An audio-dependent request asks for a transcript. Both expose the reason. |
| Limits and failures | A cap too small for the next step prevents dispatch. A timed-out provider call produces a recorded failed step. Every fixture stays within four calls and one escalation. |
| Accounting | For a fixture with 1,000 input and 100 output tokens at USD 1 and USD 4 per million, the step costs USD 0.0014. Include escalated calls in totals. Recorded request time covers every executed step. |
| Evaluation and UI | Each of 30 held-out IDs has one row per mode, including failures. Recompute pass counts and savings from those rows and match the displayed report. Show whether the proposed improvement target was met. |
