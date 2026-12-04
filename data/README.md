# Meridian Build Weekend dataset v1

The three fictional handbook documents are the event's source of truth. Section IDs remain stable across edits. The CSV doubles as the split manifest and grading key. Each row describes the work needed for an ideal answer. Direct questions use general knowledge, lookup questions need one handbook fact, and synthesis questions combine constraints or ask for a consequential decision. An unanswerable question retains the label for the work required to investigate it.

Keep question families together using the group column. Train on the 45 training questions. Use the 15 validation questions to diagnose classification and routing. Reserve the 30 test questions for the paired evaluation. Day 1 tests check the held-out metadata only.

For later blinded grading, accept equivalent wording for every required fact. For event answers, check supporting sections against source_ids. ABSTAIN marks a question for which the handbook lacks evidence. Score a pass only when the answer acknowledges that gap and avoids inventing a fact. Direct questions require no handbook citation.
