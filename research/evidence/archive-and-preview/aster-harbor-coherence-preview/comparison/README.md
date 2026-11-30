# Compare daily coherence across OrgForge runs

Use one scorecard to judge the same organizational work in either arm.
Record evidence from Jira, Slack, email, incident events, or another
admitted source. Either arm can earn credit from the same kind of evidence.

The evaluator passed fixture checks across 20 days and scored zero experimental
runs. [Fixture verification](cli-verification.json)

## The two arms

| Arm | What agents can use |
| --- | --- |
| **OrgForge baseline** | Native OrgForge, including its modeled social network. Give agents ordinary search over their eligible records, with the same role, permissions, and ability to act. |
| **Relate + Coherence Pass** | The same OrgForge setup and eligible input records. Agents can also traverse Relate and use the versioned output of the nightly pass. |

This comparison estimates the effect of the package. To attribute the effect,
add matched conditions for ordinary search plus a backend-neutral pass and
Relate without the pass. Keep operating policy and source coverage equivalent.
Use the same frozen evidence in both readers for a separate retrieval test.
[NIST experimental design guidance](https://itl.nist.gov/div898/handbook/pri/section3/pri3.htm)

Pair fresh runs on the initial company, staffing dates, supported tools,
permissions, work budgets, and the GPT-6.2 Sol Low route. Freeze separate
streams or explicit schedules for exogenous events. Let employee choices,
generated records, and downstream work diverge. Replicate using multiple
matched seeds. Analyze differences across pairs because checkpoints within a
run share history. Model inference can still vary.
[Kelton on common random inputs in simulation](https://homepages.uc.edu/~keltonwd/Paper-34thSimulationSymposiumKeynote.pdf)

## What to score

| Layer | Measure and unit | Evidence that earns credit |
| --- | --- | --- |
| Knowledge | **Decision ambiguity** per eligible daily question | A missing premise, unresolved meaning, or contradictory authority. An unassessed question stays visible. |
| Work coordination | **Trace coherence** per eligible daily question | A dated source and either a verified outcome or a named next action with an accountable owner. |
| Cross-team delivery | Accepted handoff by the deadline | The successor acknowledges the specific work and can recover its evidence or next step. |
| Operations | Verified recovery by the deadline, recurrence, and rework | A qualified recovery receipt or monitored effect. Reassignment alone earns no recovery credit. |
| Customer and commercial | Correct, authorized action by the deadline | A sent communication or other recorded action that respects the signed scope. A draft earns no delivery credit. |
| Business trade-offs | Rework, missed commitments, and review effort | Witnessed time, work, or a priced event under frozen fictional rate rules. Retain effort spent keeping memory current. |

Use **verified, authorized action by its deadline** as the primary outcome.
Show ambiguity and trace coherence daily as diagnostic signals. An open
question can have a coherent trace. Reducing ambiguity by guessing can
increase incorrect or unauthorized actions. Track those alongside recovery.

Freeze **case eligibility** from the common scenario schedule before opening
results. A case enters both denominators even if one arm never notices it.
Report unassessed cases, with lower and upper bounds. Track newly discovered
questions separately from the common case cohort. Keep late resolution visible
while preserving the original deadline result.

For each case, define the trigger, due date, responsible function, required
approval, acceptable effect witness, and false-positive example. Keep the
rubric outside agent context. Review original records with graders blinded to
the assigned arm where feasible. Score from records available by that day's
cutoff. Agree on review rules and reconcile disagreements without rewriting
the first grades. Use the same role and cutoff on both arms.

## Preflight and interpretation

- Freeze the manifest, admissions, evaluator, outcome rules, cost assumptions,
  scoring code, and source versions under the existing simulation review.
- Treat an absent case-day grade as an instrumentation failure. The evaluator
  can explicitly mark a case unassessed. Suppressing it cannot improve a score.
- Preserve repeated attempts. Reject same-run replay, post-hoc enrichment
  presented as a second arm, mismatched input fingerprints, and future witnesses.
- Use the match for the package effect. An ontology-only or graph-only claim
  needs its own contrast. A same-day before-and-after score measures an
  operational change to available knowledge. Subsequent employee action tests
  whether that change mattered.
- Keep the results in simulation units. Attribute memory-related loss only
  when the evidence shows prior usable knowledge, loss of access or usability,
  and a consequential outcome. Value other causes separately.

A smaller alternative is to score an identical frozen corpus in two readers.
That isolates evidence retrieval, needs fewer runs, and leaves business impact
unmeasured. The original 20-day Aster Harbor archive is useful for that sort of
development check. The Relate reconstruction and nightly maintenance occurred
after the run, so the preview supplies no matched business-outcome estimate.

## Evaluator utility

Use `compare.py` to aggregate one independently reviewed pair. The input schema
and exact controls are in [DATA-CONTRACT.md](DATA-CONTRACT.md). The utility
checks pairing, case-day completeness, witnesses, and time bounds. The blinded
evaluator retains responsibility for deciding what each source supports.
