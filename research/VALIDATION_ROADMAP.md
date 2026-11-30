# Coherence Engine validation roadmap

Use synthetic inputs and freeze the population, permissions, cutoffs,
scoring, and run budget in advance. Keep evaluator expectations outside
actor inputs. Preserve the original decision and grade when adding a
diagnosis or running a receiver replay.
[Observed results](README.md#observed-results)

## Measure improvements in a fresh pair

The primary outcome is an authorized effect independently verified by its deadline. Freeze each case, required effect, authorized actor, deadline and twenty daily cutoffs before either arm runs.
Compare both arms on every case from its opening day through day 20, overall and by business layer. Each checkpoint is a repeated observation of the same pair.
Keep the earlier results sealed. The six-effect readout assessed deadlines and left ambiguity, trace coherence, harms and effort unassessed. [Original readout](pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md)

| Measure and desired change | Change to try | Acceptance evidence at the checkpoint |
| --- | --- | --- |
| Lower avoidable ambiguity. Count open or conflicting cases among all opened cases that day. | Deliver the admitted record that distinguishes two plausible decisions. | Cite the resolving source, version and timestamp. An independent grader keeps genuinely unresolved or conflicting evidence open. |
| Raise trace coherence. Count true trace grades among all opened cases that day. | Put the active commitment, owner, dependency and source witnesses together. | A grader can reconstruct the decision or justified refusal from records available by that cutoff, including any unresolved step. |
| Raise verified action. Count verified cases among all opened cases that day. | Connect a proposal to the authorized actor and return the recipient's independent readback. | Match action ID and expected effect across the action and a different actor's effect witness, in time order. A send alone fails. |
| Raise on-time verification. Count verified due-day dispositions among all cases due by that checkpoint. | Deliver the evidence to the owner early enough to act and obtain a receipt. | The independent effect timestamp meets the frozen deadline. Assign a miss only with complete deadline coverage. Keep other unknowns unassessed. |
| Recover genuine misses sooner. Report late recovery separately among cases with a documented miss, alongside unassessed due cases. | Reopen the failed handoff at the next opportunity. | Record the first qualifying post-deadline effect and its delay. A later daily verified grade preserves the due-day miss, including same-day recovery. |
| Reduce wrong actions today and ever. Both use all opened cases that day. The cumulative count includes each affected case once. | Exercise wrong-target and unauthorized requests. Preserve earlier acts after correction. | A typed incorrect-action witness establishes harm. A later correct receipt cannot erase it. Prior unknown days keep the cumulative grade uncertain unless a wrong action is known. |
| Reduce rework and recurrence. Each counts affected cases among all opened cases that day. | Retain the repair owner and corrected setting. Reopen a duplicate request and later repeat the original trigger. | Cite a typed rework witness for repeated correction or a typed recurrence witness for a returning problem. Keep unknowns where follow-up is incomplete. |
| Lower review effort at equal coverage and safe outcomes. Count all opened cases that day, measured minutes and cases lacking measurement. | Put exact evidence in the receiver's ordinary handoff. Check for extra preparation upstream. | Reconcile daily minutes to distinct effort records. Break out work by role before claiming savings. Missing time stays unknown. |
| Raise assessment coverage. For each bounded metric, derive assessed cases as its denominator minus its unassessed count. | Reconcile native records, exact versions and permitted receiver reads with the evaluator catalog. | Publish assessed, unassessed and total per metric and layer. Keep denied and missing reads. Report a newly assessable case separately from an improved outcome. |

The [comparator](pilots/aster-harbor-paired-evaluator/compare.py) supplies the daily rates.
The [scorecard](pilots/aster-harbor-paired-evaluator/scorecard.py) checks exact cutoffs and supplies the deadline, harm and effort measures.
Late recovery, delay, work by role and assessment coverage require separate summaries of those records. An empty denominator has no rate.
For bounded rates, report confirmed positives divided by all eligible cases and the upper bound that also counts every unknown as positive.
Use the paired difference bounds before claiming a direction. Report supported declines and unsafe acceptances alongside gains in verification.
For attribution, compare equal-information retrieval with the pass fixed, then compare the pass with retrieval fixed.

For receiver tests, count exact readbacks per assigned slot, decisions per assigned slot, and independent effects separately. Retain denied or unopened evidence.
For executive discovery, count distinct qualified opportunities against the frozen opportunity register. Report duplicate or unsupported proposals and verified effects separately.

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
