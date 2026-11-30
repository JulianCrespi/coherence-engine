# Model-driven nightly review

The treatment schedules one review slot at each frozen business-day cutoff.
A slot calls GPT-6.2 Sol Low for each eligible work scope. If no work is
eligible, an empty-scope call records no change. The native graph retains a
receipt for every slot.

## Attach the runner

1. Initialize the isolated Relate graph. Construct
   `LiveNight` with the full frozen actor schedule and the shared,
   signed-in transport.
2. Pass `after_disruption`, `before_day`, and `after_close` to the native schedule
   hooks. The disruption hook admits only the exact scheduled source.
3. Use `prior_reviews` to supply candidates to a later actor session.
   Pass the current principal, work scope, and clock from the trusted
   scheduler. The query holds the previous evidence cutoff fixed.
4. After all business days exit, call `verify_complete`. Join its request
   and response identities to the transport ledger when auditing live calls.

`NativeCaseRecords` can install the treatment callbacks on the staged flow.
It checks the native disruption record before ingesting each source. Its
scoped search reads the baseline database or the treatment graph under
the same grant and cutoff. Treatment sessions can bind the journal and
retrieve prior review candidates for their assigned work.

The transport supplies the model response, response ID, and actual model
and reasoning settings. The runner validates the returned settings and
records the request fingerprint. Relate verifies exact quoted spans,
evidence versions, source clocks, and work permissions. Candidates remain
proposals until an independently authorized action occurs.

The next native business-day opening verifies the previous slot through a
fresh Relate reader. Night 20 uses a terminal reader under the last frozen
assignment and cutoff. Only a scoped read establishes retrieval. Evidence of
use or action requires a later actor or effect receipt.

## Adversarial offline preflight

A copied old receipt can make a night look complete. Verify the graph,
transport records, and source fingerprints together. Keep distinct
temporary graph and receipt paths. Preserve interrupted slots and require
a fresh run after a partial failure. Repeating a complete slot only verifies
the stored result.

Reject evaluator fields, future sources, changed disruptions, and guessed
roles before provider dispatch. Reject fabricated spans, model substitution,
and missing readback before accepting the result. Compare the role, assignment, and
source view before and after the nightly review. Check all 20 slots and
distinguish an empty slot, no change, and witnessed candidates.

A flat register or deterministic callback can verify these mechanics with
less setup. The fixture tests use native Relate and an injected recorder.
They establish the hook, scope, and receipt contract offline. The integrated
signed-in run must establish live behavior and measured outcomes.
