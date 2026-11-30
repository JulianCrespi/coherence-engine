# ADR-194 diagnosis offline audit

## Scope and protocol

Run the paired fixture on localhost with fresh disposable `verify_fx` databases.
Use the scripted provider in `test_six_effect_qualification.py`.
Exercise six frozen cases in both arms at one minute early, exactly on time,
and one minute late. Check the diagnostic, actor decision, and independent
grade against each timing pole. Exercise two native terminal declines.

Run the KPI and evaluator packet regressions. Re-score the sealed live pair
into a fresh directory using the original judgments and frozen comparator.
Compare every original export byte and census all 144 eligible arm-case-days.
Keep fixture judgments, perturbations, and all derived output outside actor
context. Exclude no eligible cases. Make no provider calls.

## Critical plan review

- **Assumptions.** Missing case tapes are possible in an exported package.
  Preserve unknown for missing evidence and verify any tape used against its
  sealed ledger. Keep the independent review packet loader strict. If a fixture
  skips or run inputs fail custody checks, record the attempt without credit.
- **Failure modes.** A correct-looking foreign receipt can satisfy a generic
  read check. Require the exact case, action, arm, source version, role, and
  tool ordinal. A budget denial can look like a return in the transcript.
  Require an allowed completion. A later decision can mask a missing read.
  Keep its native record separate from the first unsupported dependency.
- **Blast radius and rollback.** The scorer writes a separate create-once
  artifact. Compare the three original KPI exports byte for byte. The change
  needs no migration and the trials keep their original runtime and grades.
- **Coupling.** The source pin uses the native BSON representation. Reopen
  the business effect through the existing verifier. Compare clocks from
  the frozen deadline and exact evaluator cutoff. A receipt-order substitution
  must fail with the original evidence and record identifiers intact.
- **Maintainability and scope.** Use the existing case ledger and native
  verifier. Keep source validation, scoped reads, typed proposal, applied
  action, and independent effect in one ordered diagnosis. The proposal proves
  the selected native change. Actor clock interpretation remains a later test.
- **Test strength.** Mutate the diagnostic inputs independently of the score.
  Check absent and partial traces, cutoff, foreign action and arm, altered
  source, receipt-order substitution, missing application and effect, denial,
  and terminal decline. Retain full attempts locally. If an assertion fails,
  record it and re-audit the correction in a fresh output directory.

## Steelman alternative

Use independent reviewer notes alone. Notes can capture irregular evidence
that a typed rubric misses, including a human's reason for applying a clock.
They cannot enforce exact receipt identity consistently across 144 rows.
Keep the independent judgments and add the deterministic diagnosis alongside
them. A missing typed record remains unknown.

The protocol qualifies evaluator behavior with scripted controls and a
read-only projection. Actor behavior and comparative benefit remain open.

## Retry review

Attempt 1 reached three non-database controls. Sandbox socket policy stopped
the native test at localhost ping before it created a fixture database.
The historical projection also revealed two different identity
representations. The session ledger stores the frozen agent ID.
The native action stores the human actor. Bind both through the frozen
roster and rerun the same population with localhost access.

Attempt 2 reached all 36 deadline poles. Both terminal-decline controls
failed because the diagnosis hashed the approved change for a decline.
The controller instead binds a decline to its exact recorded reason.
The next attempt uses that same rule. It also verifies that an authority
read precedes the exact approval and that an executor denial with the
matching approval stays distinct from a missing application.
