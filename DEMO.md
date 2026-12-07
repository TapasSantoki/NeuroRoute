# Three-minute NeuroRoute demo

Start the local API and Next.js using the README. Open [Overview](http://127.0.0.1:3000/), [Inference Playground](http://127.0.0.1:3000/playground), the final benchmark and the [original evaluation](http://127.0.0.1:3000/benchmark?version=meridian-v1) in separate tabs. Use the original for the first two archived trace replays below. Opening a grade uses no provider quota.

| Time | Action | Talking point |
|---|---|---|
| 0:00–0:25 | In Overview, select a recorded pathway and open its execution. | The challenge is to decide how much work a question needs. The model chooses a class, and a policy selects operations and checks their results. |
| 0:25–0:55 | In Benchmarks, open the adaptive grade for “What does RAM stand for?” | Follow the executed graph. The local classifier and policy selected one small-model call. Read the reported tokens and server latency. |
| 0:55–1:40 | Open the adaptive grade for “Which items must I show at badge pickup?” Expand the cited section. | The first lookup produced invalid citations. The strong model revised the draft, the separate small verifier accepted it and REG-3 supports both the confirmation email and photo ID. Compare class probability with answer confidence. |
| 1:40–2:05 | Show Step usage and decisions. | Every attempted operation has its own duration. A request gets at most one escalation and four model calls. Unsupported or unverified answers can be withheld. |
| 2:05–2:45 | Switch to the final scoped-evidence-v6 evaluation. Show the four-mode quality, execution, latency and usage tables. | Separate the 119/120 completed executions from the 65/120 rubric passes. Adaptive scored 23/30 versus fixed grounded's 18/30 and had 47.3% lower median latency; its mean full-run cost is unknown. |
| 2:45–3:00 | Show category results and open a graded miss. | Adaptive improved on both model-only controls overall, but direct general-knowledge results favored those controls. Matched complete-usage cost was higher for adaptive than either model-only mode. Three executions have unknown usage; these 30-question single-run results do not establish generalization. |

For a live Lookup, ask “What time does event registration close?” Open REG-1 and check 18:00 IST on 10 January. For Synthesis, ask “Can a sponsored guest visit the exhibition and then work in Maple Room?” Check exhibition-only guest access and the participant badge requirement in REG-4 and VEN-1, then inspect the separate verifier. For missing evidence, ask “What number do I call for the shuttle bus?” The handbook supplies no number. Expect a withheld answer. These checks succeeded in the final live matrix. Groq output and timing can vary. [All rehearsal attempts](qa/REVIEW.md)

### Calculator variation for the current policy

Replace the live Lookup segment with “Calculate 12% of 200”. Show the planner choosing calculator, skipping retrieval and verification, and allocating zero provider calls. Inspect the local step, result 24, latency and zero estimated provider cost. Reopen it from history. Use “What time does event registration close?” to show calculator skipping on a handbook query. The archived benchmark slides refer to day3-v1 and grounded-v2. They do not measure calculator-v3.

### Single-query comparison variation

Choose **Compare** in the sidebar. Ask “What is 12% of 250?” and select Always-small, Always-strong and Fixed grounded. Click **Run comparison** once. Compare the local calculator node with the model-only calls. Expand the evidence and trace on the grounded card. A withheld answer or provider failure remains visible with its termination reason. When adaptive spends zero, the relative-cost cell shows a dash. Switch to **Benchmarks** to see the final four-mode evaluation and the separately labeled historical releases.

### Uploaded-source variation

Open Documents and upload a TXT file containing “Aster Lantern event registration closes at 16:45 UTC on 22 March.” In Inference Playground choose Uploaded documents and Hybrid. Ask “When does Aster Lantern event registration close?” Expand the cited passage and retrieval rankings. Switch to Dense only to inspect semantic order on the same question. Remove the upload in Documents, then submit again with the uploads corpus selected. With an empty uploads corpus a grounded query should stop for insufficient evidence. Earlier runs remain accessible in history.

### Appearance and analytics

Choose **Settings → Appearance → System**, then use the shell toggle to demonstrate the light and dark palettes. On a phone, open the navigation menu to switch pages. In **Analytics**, filter by execution mode and read the sample size before interpreting latency or cost. Open **Execution History** to inspect the requests behind that sample.

## Reliability demonstration

Ask “When does Zephyr Summit registration close?” with the event handbook selected. Inspect the retrieved Meridian passages, the `subject_absent` stop and zero provider calls. Then ask the same question about Meridian Build Weekend and inspect REG-1. The recorded release attempts are available for replay or discussion if the provider is unreachable. [Release traces](qa/reliability-v5.1.jsonl)
