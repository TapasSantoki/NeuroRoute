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
