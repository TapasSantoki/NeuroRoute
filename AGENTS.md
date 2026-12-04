# Working on NeuroRoute

NeuroRoute is a four-day prototype for SNH-AI-02. A judge should be able to submit two different queries, see which operations each one triggered, and inspect what those choices saved or cost. Use [PLAN.md](PLAN.md) for the architecture, phase order, thresholds and acceptance cases. The challenge text spans pages 3–5 of the AI Track PDF in this directory.

## Module boundaries

- Keep one Next.js and Tailwind interface and one Python FastAPI service. The browser renders the server's recorded decisions. Keep provider credentials and model calls in the backend.
- Train the Scikit-learn classifier offline. Use the same saved pipeline for validation and serving. Load it and the Sentence Transformers encoder and FAISS index once at service startup.
- Keep route selection and stop conditions in the policy module. Give it explicit inputs and return an ordered list of steps, budgets and reason codes. Keep HTTP, SQLite and provider SDK calls outside this module.
- Use one executor for adaptive and baseline runs. Record every attempted step, including failures, through the same instrumentation. Keep one provider adapter with configurable model IDs and prices.
- Keep reference documents, labeled examples, split assignments and evaluation rubrics reviewable. Record model, index, policy and dataset versions with each evaluation. Keep credentials, generated indexes and local SQLite databases out of version control.

## Development workflow

Build the vertical slice for each day in PLAN.md before adding more pathways. Use local fixtures and a deterministic provider double for route, failure and budget tests. Use real provider runs for reported cost, latency and answer quality. If usage is unavailable, expose that uncertainty in the trace and report.

Keep all paraphrases of a question in one split. Tune on validation data and freeze parameters before the paired evaluation. Record misses and abstentions alongside successful answers. A change to prompts, routing thresholds, model IDs or prices requires a new run before reusing comparative claims.

A phase is ready when its exit check can be reproduced from the documented inputs. For the final demo, retain representative traces and both modes' raw evaluation rows so a reviewer can reconstruct the summary.
