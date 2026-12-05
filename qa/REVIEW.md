# Local release review

## The reported registration failure

SQLite request `50745985-03f6-4141-99c8-a8805e78a445` selected Lookup with probability 0.9031. FAISS returned Registration (REG-1, 0.7576), Volunteers (REG-2, 0.4443) and Entry (REG-3, 0.3862). REG-1 states that standard registration closes at 18:00 IST on 10 January.

The small answer failed the citation check. The executor escalated to a strong revision and a small verifier. The verifier accepted REG-1 and said the closing time was correct. Local citation validation still failed on the revised draft, producing `invalid_citations → invalid_citations → confidence_insufficient`. The three calls used 821 input and 759 output tokens in 3.593 s, estimated at USD 0.00056359.

The old trace discarded intermediate drafts. Its exact answer text, bracket characters and submitted IDs cannot be recovered. Separate pre-fix live reproductions captured correct answers using both 【REG-1】 and nonbreaking hyphens that the prose citation parser failed to recognize. One accepted volunteer answer also added an unsupported year.

## Live demo attempts

Each JSONL line is one submitted HTTP request, including rejected inputs. The harness sends the real requests through FastAPI and Groq, records returned provider text and keeps SQLite data outside Git. The questions and traces here contain only fictional demo inputs. Production users' histories should stay private.

| Cohort | Attempts | Observations |
|---|---:|---|
| [Before fixes](before.jsonl) | 22 | 13 of 15 primary requests answered. Two warranted answers were withheld and one accepted answer invented a year. The sign-up paraphrase also abstained. A subjectless question guessed a deadline and an audio request got the wrong clarification. Eight escalations overall. |
| [Structured grounding](after.jsonl) | 25 | All 18 primary runs answered, including three repetitions of the exact DEMO.md deadline wording added to this cohort. The missing shuttle number produced HTTP 503 after Groq returned HTTP 400 on an unnecessary revision. |
| [Final](final.jsonl) | 25 | 19 supported answers, three appropriate clarifications, one evidence-based abstention and two HTTP 422 validations. No escalations or provider errors in this cohort. |

| Final case | Attempts | Observed outcome |
|---|---:|---|
| RAM expansion | 3 | Random Access Memory, one small call |
| Badge pickup | 3 | Confirmation email and photo ID, REG-3 |
| Two deadline phrasings | 6 | 18:00 IST on 10 January, REG-1 |
| Sponsored guest and Maple Room | 3 | Exhibition access only, participant badge required for the room, REG-4 and VEN-1, separate verifier passed |
| Approved volunteer on 11 January | 3 | Eligible under the written-approval exception, REG-2, separate verifier passed |
| Ordinary-participant sign-up paraphrase | 1 | Correct deadline and REG-1 after Synthesis |
| Unspecified due date | 1 | Asked which deadline, zero model calls |
| Shuttle phone number | 1 | Strong draft and verifier agreed the evidence was missing, two calls, no invented number |
| Attached image and audio | 2 | Requested text, zero model calls |
| Blank and numeric input | 2 | HTTP 422 |

The RAM and badge questions also appear in the released held-out set and were already part of the public demo script. These rehearsals measure repeatability on known examples. The final benchmark separately runs the original 30 pairs with their existing rubric. No QA attempts enter its denominator.

## Feature coverage

| Area | Evidence |
|---|---|
| Classification, probabilities, routing, limits | Artifact reload and saved dataset tests, three distinct live paths, threshold-boundary, budget and timeout fixtures |
| Embeddings, FAISS and RAG | Live pinned MiniLM retrieval against the 12 handbook sections, top-three scores, source text and linked citations |
| Model tiers, verification, confidence, escalation | Live calls with recorded draft and verdict, separate probabilities and evidence bands, deterministic unknown-ID, malformed-response and failed-verification fixtures |
| Requests, trace, usage, cost and latency | Transactional SQLite records, history replay, unit-priced provider tokens, unknown totals on missing usage, browser reconciliation |
| Dashboard and fixed baseline | Production frontend with local API rewrites, actual graph and history, blind grades, versioned benchmark reports and archived trace replay |

The short clarification rules cover common text references to missing subjects and attachments. They do not resolve arbitrary ambiguity. A valid evidence ID and a model verdict can still accompany an incorrect interpretation. Direct answers are unverified. More independently written questions and graders would give a better estimate of field reliability.
