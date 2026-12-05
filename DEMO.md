# Three-minute NeuroRoute demo

Start the local API and Next.js using the README. Open the inference dashboard and its Benchmark comparison link in separate tabs. For a predictable three-minute presentation, use the shipped run for trace replay. Opening a grade uses no provider quota.

| Time | Action | Talking point |
|---|---|---|
| 0:00–0:25 | Show the inference dashboard. | The challenge is to decide how much work a question needs. The model chooses a class, and a policy selects operations and checks their results. |
| 0:25–0:55 | In Benchmark comparison, open the adaptive grade for “What does RAM stand for?” | Follow the executed graph. The local classifier and policy selected one small-model call. Read the reported tokens and server latency. |
| 0:55–1:40 | Open the adaptive grade for “Which items must I show at badge pickup?” Expand the cited section. | The first lookup produced invalid citations. The strong model revised the draft, the separate small verifier accepted it and REG-3 supports both the confirmation email and photo ID. Compare class probability with answer confidence. |
| 1:40–2:05 | Show Step usage and decisions. | Every attempted operation has its own duration. A request gets at most one escalation and four model calls. Unsupported or unverified answers can be withheld. |
| 2:05–2:45 | Close the trace and read the comparison cards. | Both modes saw the same 30 questions. Adaptive passed 22, baseline 9. Median latency fell 36.6%, while p95 rose 85.3%. The latency and quality target was met. Full cost savings are unknown because two requests had incomplete usage. |
| 2:45–3:00 | Point to the paired answers and open a miss. | Every grade can be inspected. The corpus and sample are small, and the fixed grounded baseline struggles with general knowledge. The next test should use more independently labeled paraphrases and repeat the timing measurements. |

For a live variation, ask “What time does event registration close?” Open REG-1 and inspect the actual graph and charge estimate. The provider may answer, escalate or abstain differently from the archived run.
