# NeuroRoute technical interview

**What decision does the classifier make?** It predicts the work needed for a query: Direct, Lookup or Synthesis. The saved Scikit-learn pipeline combines word TF-IDF unigrams and bigrams with logistic regression. It was fit on 45 labeled questions. The policy uses Synthesis when the winning probability falls below 0.65.

**What makes a route more than model selection?** A Direct plan calls the small model. Lookup adds local retrieval and a citation-bearing answer. Synthesis retrieves, drafts with the strong model and verifies with the small model. Each execution records the components that actually ran.

**Why use an exact FAISS index?** There are 12 sections. Exact inner-product search over normalized 384-dimensional MiniLM vectors returns the three highest cosine similarities. Each vector maps to a stable document and section ID. Approximate indexing would buy little at this scale.

**What does a high confidence band mean?** The draft was substantive, cited retrieved IDs and passed a separate structured evidence check. The verifier returns a boolean, a reason and supporting IDs. A verifier can agree with a wrong claim. Class probabilities measure a different quantity.

**How does the system terminate?** The adaptive policy permits one revision and at most four model calls. It checks the remaining deadline and reserves a conservative input estimate plus the full output allowance against a USD ceiling before dispatch. Weak retrieval can request clarification without generation. A failed final check withholds the draft.

**How is cost measured?** The backend multiplies each reported input and output token count by the configured per-million price. It sums all calls, including revisions. Missing usage produces an incomplete total. Monotonic timers measure server work and each executed step. SQLite commits each completed request and its trace together.

**Why did the deadline query sometimes abstain?** Retrieval found the deadline, but the old code parsed citation punctuation from generated prose. The current grounded draft carries an answer, a status and a separate list of evidence IDs constrained to the retrieved sections. The backend checks those IDs, guards against unsupported calendar years and keeps visible completions and validation outcomes in the trace. A factual draft that fails verification can still be revised. An explicit missing-evidence draft corroborated by the verifier can stop immediately.

**How was the archived fixed grounded baseline made comparable?** It uses the same executor, prompts for each operation, provider adapter, evidence, per-call output allowance and request limits. It always requests retrieval, strong drafting and a separate verifier with no adaptive revision. Both modes run the classifier for instrumentation. This deliberately grounded baseline can abstain on general-knowledge questions.

**How did you prevent test leakage?** Paraphrase groups were assigned to one split. Training, validation and held-out counts are 45, 15 and 30. Routing and retrieval gates were frozen before evaluation. Both modes received every held-out query in alternating order. Grading used shuffled responses, a shared answer key and supporting citations. Per-response grades and evidence are published.

**Can another judge reproduce the numbers?** The report can be regenerated exactly from the recorded rows and grades. Fresh live generation can vary with model output, rate limits and network latency. A single paired run of 30 cases does not establish generalization beyond the demonstration corpus.

**Where does this prototype stop?** It processes text, exposes FAISS lookup as its tool and asks for text when it recognizes an unsupported attachment request. It has no vision/audio model, general tool agent, authentication or multi-tenant history isolation. Run it on a trusted local machine.


**Why compare against two model-only controls?** They test the value of changing the model tier while holding the Direct prompt and information constant. Either can answer general knowledge without calling retrieval. Fixed grounded tests a different question: how does adaptive execution compare with always buying retrieval, strong generation and verification? Report outcomes by query class because each arm has different access to event evidence.

**How do live results relate to the evaluation?** Live comparison executes one question in the selected order and shows each request's metrics and failures. The collector rotates the four modes across 30 frozen questions, warms the local models, and emits a shuffled, mode-hidden grading packet. The completed scoped-evidence-v6 run has 120 attempted executions and 65 rubric passes. The two older published runs remain historical two-mode cohorts with their original policy labels.

**What did the final four-mode run show?** Independent blind grading found 23/30 passes for adaptive, 12/30 for each model-only control, and 18/30 for fixed grounded. Adaptive was 47.3% faster at median latency than fixed grounded and used 24 fewer calls, but it was slower than both model-only controls and its matched complete-usage cost was higher than theirs. Against fixed grounded the matched 28-question cost was 52.7% lower. Three executions have unknown usage, so adaptive and fixed-grounded full-run token and cost totals are incomplete; the matched cost is not a full-run saving claim. This is one run over a small frozen set, not a general performance guarantee.

**How were the final grades checked?** The independent grader received the shuffled blind packet and frozen rubric without `key.json` or `raw.jsonl`. The supplied grade file and audit each cover the same 120 unique response codes and agree on all decisions. The one failed adaptive provider execution was graded as a miss. The reporter joins grades to modes only after grading and validates the ledger and all 120 pairs.

**How are lexical and semantic matches combined?** FAISS ranks normalized MiniLM embeddings. BM25 scores term overlap with inverse document frequency and length normalization. Equal-weight reciprocal rank fusion adds 1/(60 + rank) for each participating ranked list. A passage that both methods rank highly can outrank a single-method match. The executor uses actual cosine for evidence sufficiency and validates cited IDs against the retrieved chunks.

**What happens during document replacement or deletion?** Filename and content determine identity. A changed upload gets a new ID. A SQLite transaction stores all chunks and embeddings together, and each upload search reads a consistent snapshot. Removal affects subsequent searches, while saved traces preserve the evidence used at execution time. Evaluation always specifies the separate handbook corpus.

## Why can a valid citation still support the wrong answer?

An intermediate live run used a real Meridian section to answer a question about a different summit. The section ID existed and registration was topically relevant. The release carries document scope into generation, checks recognizable event names against retrieved and cited evidence, and applies the similarity gate to cited passages. The final named-event probes stopped before generation. Alias resolution and general entailment remain limitations. [Failure and follow-up traces](qa/RELIABILITY.md)
