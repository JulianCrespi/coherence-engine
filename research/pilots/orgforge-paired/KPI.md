# Measured KPI custody

Run the scoring adapter after the native verifier confirms all 20
checkpoints in each arm. Keep the evaluator plan, judgments, native seals,
and KPI output outside actor and nightly prompts.

## Freeze the evidence

Call `measured_kpi.seal_arm(db, schedule, plan, output, run_id=run_id,
model_receipt=ledger)` after the live native loop. Use the frozen
`evaluator/plan.json`. The seal verifies the native database and all
closed checkpoints against the common schedule. It preserves the native
record bytes for the reviewed collections with exact record IDs and hashes.

The terminal ledger includes `arm`, `run_id`, `input_sha256`, `status`,
`model`, `reasoning_effort`, `route`, and `calls`. Each call identifies a
unique `session_id`, its `day`, model, effort, phase, and status.
A completed call also carries a distinct `response_id`. The live seal
requires a completed Sol Low simulation call on every frozen day.
The adapter reads the controller's receipt and does not contact a provider.

## Prepare independent judgments

After both live arms seal, run
`review_inputs.py PLAN BASELINE RELATE OUTPUT` with the frozen plan and arm
directories. It produces one private paired packet at each exact daily
cutoff. The packets retain native citations and independently linked case
tool receipts. A delivered reply helps explain a trace. A primary action
grade still requires the separate native authorization and effect records.

Supply a JSON object with `arm`, `run_id`, `plan_sha256`,
`native_receipt_sha256`, `corpus_sha256`, `reviewer`, and `judgments`.
Each judgment names the exact `day`, `case_id`, `cutoff`, and `reason`.
Use native citations with `collection`, `id`, and `version` from the
sealed corpus. A measured judgment needs at least one citation linked
to its case. When a mutable record's historical version is missing,
leave measurements that depend on that version unassessed.

Judge the known case evidence at the cutoff using the frozen rubric.

- Use `certainty` values `resolved`, `open`, `conflicting`, or
  `unassessed`. Use true, false, or null for `trace` and each harm.
- Use `action` values `pending`, `verified`, `incorrect`, or
  `unassessed`. The adapter qualifies verified actions using independent
  native effects and the frozen actor grants.
- On a due day, use `deadline_action` values `verified`, `missed`, or
  `unassessed`. The live scorer refuses a miss until independently sealed
  capture coverage can establish both streams through the deadline.
  Preserve incomplete cases as unassessed and retain late evidence.
  Offline fixture misses cite the close version and both capture streams.
- For reviewed time, use `review_minutes` from typed native effort
  records. Null preserves unknown effort.
- For an unresolved reviewed case, include `follow_up` with an active
  employee `owner`, a future `next_check_at`, and `evidence_needed`.

The controller can persist `paired_authorized_action` and
`paired_independent_effect` as structured native events. Use one actor
and exact zoned `facts.recorded_at` matching the native event timestamp.
Keep the same `facts.case_id`, `facts.effect`, and `facts.action_id` on
both events. The actor must be active. The action actor must be authorized.
The effect actor must differ and its event must follow the action.
A verbal assurance, candidate, message send, or generic ticket change
cannot establish a verified effect.

For a six-effect package, the scorer reopens each event against the sealed
operational grant, the exact source and committed native revision, the
active roles, and the separate receiver record. Use the original cutoff to
separate on-time effects from late recovery. Retain unresolved cases
when complete live effect-stream coverage is unavailable.
[Six-effect qualification](DEADLINE-EFFECTS.md#next-scored-trial)

When two live manifests share a run label, bind the comparison to their
distinct database names and disjoint provider responses. Keep the sealed
run labels and source receipts as provenance.

The [bounded receiver replay](RECEIVER-READBACK.md) has a separate
diagnostic outcome ledger. Keep its accepted and declined receipts
outside the original deadline scorecard.

## Export and verify

```sh
python3 -B measured_kpi.py PLAN.json COMPARATOR.py BASELINE RELATE \
  BASELINE-JUDGMENTS.json RELATE-JUDGMENTS.json OUTPUT
```

The CLI writes daily JSON and CSV with per-arm coverage, explicit deadline
misses, and uncertainty bounds. Weekly JSON includes Days 5, 10, 15, and 20,
documented changes, cited records, and follow-ups. Missing judgments stay in
the eligible denominator as unassessed.

The scorer also writes `case-diagnosis.json` for each eligible arm and case
checkpoint. Each row gives the earliest unsupported dependency with a
versioned native record, a tool completion locator, or a named evidence
gap. It carries the native receiver decision and independent grade separately.
A successful read requires the exact recorded role, source, and action.
The interpretation check uses the explicit native proposal. The clock the
actor applies requires its own test.

The diagnosis uses case tapes when the native package sits in its original
run directory. An exported package without those tapes can still report
unknown exposure, and a native decision can remain identifiable.
Legacy packages without a six-effect grant report unknown admission.
For historical projection, always use a fresh output directory.
[Qualification receipt](results/adr-194-diagnosis-qualification.json)

## Preflight

The audit checks same-day future evidence, incomplete or relabeled runs,
changed native versions, forged authority, and self-witnessed effects.
The native cutoff and paired evidence validation remain separate from
the semantic judgment. The adapter refuses an asserted miss if the
sealed case contains an on-time native action and effect.

A direct comparator call is a useful fixture control for metric arithmetic.
The sealed adapter adds native record custody before it invokes that
comparator and preserves fixture origin in every experiment output.
