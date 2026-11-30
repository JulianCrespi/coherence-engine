# Coherence Engine validation roadmap

Use synthetic inputs and freeze the population, permissions, cutoffs,
scoring, and run budget in advance. Keep evaluator expectations outside
actor inputs. Preserve the original decision and grade when adding a
diagnosis or running a receiver replay.
[Observed results](README.md#observed-results)

## Receiver evidence delivery

Inspect the normal receiver path first. If the handoff already supplies
the exact authorized readback, record the duplicate proposal and stop.
Otherwise compare the separate lookup with the same readback delivered in
the existing handoff. Count actual required actions by role and check for
extra preparation or verification work.

Use a matched offline test of this delivery change. Keep the case,
native record and version, actor permissions, response budget, cutoff,
clock labels, and decision gate fixed. Score exposure only when a
successful tool response returns the exact readback at the admitted
cutoff. Retain denied or missing reads. Record the decision and any
independently verified effect as separate outcomes.

If both conditions deliver the evidence, use a fresh matched comparison
to test clock interpretation. Include cases where measurement and
receipt order agree and where they differ. Score the reported clock as
well as the resulting order.
[Clock smoke result](pilots/orgforge-paired/results/adr-194-live-clock-smoke-result.json)

## Remaining comparisons

| Question | Next comparison |
| --- | --- |
| Does explicit clock labeling help a receiver interpret evidence? | Measure evidence delivery first. Hold values, row order, source, tools, budget, and cutoff fixed. Compare original and explicit labels in independent reversed and concordant clock blocks. Score the clock the receiver actually applies. |
| Can an executive discover distinct opportunities across departments? | Freeze admitted opportunities across Commercial, Engineering, and Product. Include duplicate, inaccessible, and unresolved controls. Count underlying events once. Score proposals, approvals, and verified effects separately. |
| Does graph retrieval improve outcomes? | Provide the same facts to competent flat search and ordinary joins. Hold routing and evidence rendering fixed. |
| Does the Coherence Pass improve outcomes? | Hold retrieval fixed. Compare a fresh actor's evidence and verified outcomes with and without the pass. |

Report verified effects and qualified discoveries per reviewer-hour
separately. A comparison with a zero baseline has an undefined ratio.
