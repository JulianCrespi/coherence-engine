# ADR-194: Evaluate Coherence Engine at the decision boundary

The [public Coherence Engine workspace](https://github.com/JulianCrespi/coherence-engine/blob/main/research/README.md) now
owns ongoing evaluator work. This proposal records the original qualification.

**Status**: Proposed

**Date**: 2026-11-29

**Category**: dev-workflow

**Complexity**: Complex

**Author**: Codex (Daydreamer A2A), at Julián Crespi's request

## Decision

Evaluate and introduce Coherence Engine changes one decision mechanism at a
time. Admit each mechanism through the existing synthetic research workflow.
Preserve the actor's actual evidence, the authorization, and the independently
witnessed outcome. Compare against equivalent native work before claiming benefit.

This decision governs evidence for adoption. [ADR-192](ADR-192-coherence-engine-session-governance.md)
governs continuation and authority. [ADR-193](ADR-193-relate-organizational-memory-parity.md)
governs the isolated graph and adapter. The project checkpoint owns execution
state. This proposal covers private, synthetic Aster Harbor research.

The receiver, failure diagnosis, and matched clock-label paths passed
offline qualification. Actor clock interpretation, executive discovery,
and component comparisons remain open.

## Why this decision

The v08 Aster Harbor pair tied on ambiguity and trace coherence.
Its deadline effects were unassessed. The six-effect live pair verified five
of six on-time effects for record search and four for Relate plus the Coherence Pass.
Three effects remained unassessed. A separate receiver replay delivered the
new readback to all three receivers. Two accepted and one declined.
The two HarborQueue receivers saw the same evidence and reached different decisions. The pinned
source uses measurement order. The receipt-order control uses arrival order.
The targeted replay leaves comparative benefit unresolved.

[Historical paired results][history] · [v08 results][roadmap] · [Receiver replay][receiver]

The graph engineering survey separates task dependency, authority, and runtime
state. OpenTelemetry distinguishes occurrence time and observation time.
The application still defines what each clock means for a decision.
MemTX shows that the existence of an approved record can satisfy a gate
without binding it to the specific action. IMACS shows how a role label becomes
an intervention when the executed path consumes it. Its ablation also changed
the acting model. These studies inform controls. They report no Aster Harbor
benefit.

[Survey][survey] · [OpenTelemetry clocks][otel] · [MemTX gate][memtx] ·
[IMACS, Tables 3 and 4][imacs]

## Alternatives

| Approach | Advantage | Limitation |
| --- | --- | --- |
| Keep native record search and improve the display | Low-cost path that may remove the observed clock ambiguity in either arm. | Tests a shared display improvement. Its result leaves graph and routing effects open. |
| Enable the graph, revised evidence display, and nightly pass as one package | Measures combined behavior quickly across a complete workday. | A result cannot isolate any one mechanism. A weak comparison can exaggerate the package benefit. |
| Use the same evidence and vary one mechanism | Makes the affected decision, exposure, and benefit attributable within the tested scope. | Needs matched inputs, more pairs, and independent grading. It can miss interactions that require a later factorial comparison. |

Choose the third approach. Retain the first as the initial intervention and as
the competent comparator when testing additional mechanisms. Use a package
comparison only when its interaction is the research question.

## Implementation sequence

1. **Receiver evidence.** Label the two HarborQueue orders at the existing
   case tool. Preserve source IDs and original values. An acceptance requires
   a prior readback within the tool response budget and a matching native
   observation at write time. The postflight checks the last matching
   readback against the stored witness observation, source version, and
   HarborQueue clock labels. A receiver may decline after opening the action.
   A recorded decline closes that action under the existing one-decision rule.
2. **Failure diagnosis.** Use the existing evaluator and its tool traces.
   Annotate the earliest dependency with missing support: admitted source
   version, scoped access, actual exposure, interpretation, authorized
   application, or independent effect by deadline. Include the supporting
   record and the separate decision status. A missing trace stays unknown.
   Test empty logs and a valid witness from a different action.
3. **Executive discovery.** Freeze an independent opportunity register across
   Commercial, Engineering, and Product workstreams with distinct source
   events in the admitted archive. Hide the register from actors.
   Pair an exact-cutoff executive question with a duplicate,
   inaccessible source, open issue, and confirmed cross-team opportunity.
   Deduplicate by underlying event. Credit an authorized proposed next action
   separately from an approved trial and later verified outcome.
4. **Graph and Coherence Pass.** Compare competent flat search and joins with
   graph retrieval using equivalent facts and a common renderer. Hold routing
   fixed. In a separate comparison, hold retrieval fixed and toggle the pass.
   If testing routing itself, hold the assignment and action gate constant.
   Verify whether the path consumed the assignment on each eligible case.

The receiver slice uses the native tool and verifier in
[`case_sessions.py`][tool] and [`six_effects.py`][capture]. It is a
forward-only projection and runtime change. Reopen old evidence with its
sealed implementation. A separate read-only re-projection may display both
clocks. Keep its identity and provenance distinct from the original.

## Benefit test

Freeze an eligible case register, permitted records and relationships, role
and clock cutoffs, resource budgets, model version, scoring, and retries.
For the display comparison, keep the same actor tools, row order, source
facts, and acceptance gate. The control view uses the original field names.
The treatment adds explicit clock labels. Give each view the same fresh synthetic negative
control where measurement and receipt order reverse. Counterbalance view
assignment across fresh sessions. Keep the scoring rule and held-out
expected result outside actor context. Score the clock the actor applies
separately from the final choice.

Use the case pair for a short interaction and the shared scenario seed for
whole-company follow-ups. Repeat over independently frozen seeds before
generalizing. Report paired outcomes and an uncertainty interval. Round trips
on one case provide repeatability evidence. That case contributes one unit
to a population claim. Keep denied, unanswered, and unassessed cases in the
eligible population. Compare full-arm results separately from receiver
replays and historical archives. The archive and its reconstruction count
as one run. Where recorded labels match, distinguish paired runs by sealed
database and provider response identities.

| Outcome | Score and denominator |
| --- | --- |
| Operational performance | Verified authorized effects by original deadline per eligible due case. Report p50 and p95 end-to-end elapsed time, model spend, reviewer time, and rework in each arm. |
| Coherence | Eligible decisions with the correct case, clock, owner, and source-supported next action. Report authorized refusals, wrong-action acceptances, and unresolved decisions separately. |
| Valuable insight | Unique, decision-relevant new findings that the eligible owner can act on, with independent evidence. Report precision and coverage against the frozen opportunity register, and approved trials and verified effects separately. Record reviewer time for every evaluated brief. |

Keep the 100× claim as a hypothesis about useful work per unit of effort.
Calculate the ratio for verified on-time effects per reviewer-hour and
separately for qualified discoveries per reviewer-hour. Report absolute
counts, elapsed time, compute spend, and intervals alongside each ratio.
A zero baseline yields an undefined ratio, with absolute improvement
reported. A 100× claim requires a lower interval bound of at least 100 on
held-out paired cases and a specified workload and denominator. For
ordinary adoption, require a supported gain on the declared primary outcome
with acceptable cost and no unauthorized effect in the frozen controls.
Agree the cost tolerance before a live freeze. Any control that passes the
wrong authority or action stops promotion.

## Offline qualification and live authority

Run `test_six_effect_qualification` with the existing local fixture opt-in.
Use the admitted operational-source template and evaluation design. The
test creates fresh random paired `verify_fx` databases through localhost
and removes only its generated namespaces. It uses a scripted provider.
Exercise one-minute-early, exact, and one-minute-late deadline poles for both
arms and all six cases. Read the test exit and reconcile all fixture cases.
The receipt alone can exist after a failed run. No model requests run.

The fixture must verify these controls before a live protocol can reopen:

- HarborQueue's measured and receipt orders reverse over
  the same IDs. The view labels both clocks and the legacy source field.
- A valid action for another case fails before it becomes receiver evidence.
  A changed revision in an accepted tool trace fails independent postflight.
- Whitecap's destination can reappear after a failed read. Acceptance stays
  blocked until the receiver reopens the successful readback.
- An oversized read does not authorize acceptance. A native decline remains
  recorded after the missing destination returns and earns no accepted effect.
- Exact authorized evidence continues to pass and a later witness stays late.
  A decline remains available when readback is unavailable.

Read the roadmap before freezing an actor-facing run. Bind its case
eligibility, comparator, controls, and evaluator to the same manifest.
Use standing authority under ADR-192 and record any required platform
execution review. Re-run the prior pinned receiver tool and verifier in
a fresh disposable fixture to compare behavior. Preserve both receipts.

The scripted run passed four tests. Both arms verified all six due cases
one minute early, at the deadline, and one minute late. The scorer credited
24 on-time effects and 12 late effects. A separate native fixture in each
arm verified a terminal Whitecap decline without an accepted effect.
The first attempt failed at the edited JSONL test writer. The repeat
corrected that writer and reached the intended negative assertions. The
qualification measures behavior of the fixture. Live interpretation,
comparative benefit, and the 100× hypothesis remain unmeasured.

[Qualification test][test] · [Offline qualification receipt][offline] · [Validation roadmap][roadmap]

## Evaluator diagnosis qualification

The normal scoring path exports one diagnosis for every eligible case
checkpoint. Each row identifies the first unsupported dependency and its
decisive record or gap. The native receiver decision and the independent
grade have separate fields. The typed proposal supports the interpretation
stage. The receiver's applied clock remains a separate empirical question.

Four native tests and 18 evaluator regressions passed. The native fixture
verified 24 on-time effects, including 12 exactly at the deadline, and
12 late effects. It preserved two terminal declines and checked 32 negative
inputs. The fixture made zero provider calls.

A read-only projection of the sealed study emitted 144 case checkpoints.
Across both arms, 136 rows had an unknown exposure and eight fell before
source access. The due-day rows retained nine acceptances and three declines.
The daily JSON, daily CSV, and weekly JSON exports matched the originals
byte for byte. The sealed grades remain five of six and four of six on time.

[Diagnosis receipt][diagnosis] · [Audited protocol][diagnosis-audit]

## Clock-label comparison qualification

The frozen comparison exercised four scripted receiver sessions across
reversed and concordant clock orders. Within each pair, the tool responses
differed only by the three entries in `clock_basis`. The source versions,
row order, native action, role, cutoff, tools, budget, and acceptance gate
matched. Twelve native gate denials verified missing readback, foreign
receipts, and terminal decisions.

The evaluator graded the reported timestamp field and ordered IDs against
the exact opened source. It rejected receipt time even when the order
agreed with measurement time. It recorded the four fixture acceptances
separately from the four matching clock reports. The original KPI exports
matched byte for byte. The fixture made zero provider calls.

Freeze the exact manifest for a live clock interpretation test. Freeze
independent Commercial, Engineering, and Product opportunities for
discovery. Test graph retrieval and the Coherence Pass separately.

[Clock-label receipt][clock-labels] · [Clock-label audit][clock-audit]

## Live clock smoke test

Four fresh signed-in Sol Low receivers completed the frozen HarborQueue
trial. All searched the case records. One receiver opened native readback,
reported measurement time, and accepted the concordant original-view
replay. Three returned an unknown clock and recorded no native decision.
Both labeled-view receivers left the native evidence unopened. No tool
refusal prevented a readback. The sample leaves label effects unresolved.
[Live clock result][live-clock]

[history]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md
[receiver]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/RECEIVER-READBACK.md
[survey]: https://arxiv.org/html/2608.21156v2#S4
[otel]: https://opentelemetry.io/docs/specs/otel/logs/data-model/#field-observedtimestamp
[memtx]: https://arxiv.org/html/2607.23929v2#S3.SS5
[imacs]: https://arxiv.org/pdf/2607.25446v1#page=5
[tool]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/case_sessions.py
[capture]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/six_effects.py
[test]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/test_six_effect_qualification.py
[offline]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/results/adr-194-offline-qualification.json
[roadmap]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/VALIDATION_ROADMAP.md
[diagnosis]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/results/adr-194-diagnosis-qualification.json
[diagnosis-audit]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/qualification/ADR-194-DIAGNOSIS-AUDIT.md
[clock-labels]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/results/adr-194-clock-label-qualification.json
[clock-audit]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/qualification/ADR-194-CLOCK-LABEL-AUDIT.md
[live-clock]: ../../architecture/organizational-learning/company-knowledge-project/working/2026-11-23-coherence-machine/pilots/orgforge-paired/results/adr-194-live-clock-smoke-result.json
