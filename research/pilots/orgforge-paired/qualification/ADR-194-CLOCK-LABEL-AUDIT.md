# ADR-194 clock-label comparison audit

## Prespecified protocol

Freeze the paired HarborQueue receiver inputs, runner, evaluator, and this
review. The fixture uses the native Aster Harbor case controller, the same
record-search backend for both views, and disposable localhost MongoDB.
The original view retains every field and value except the additive
`clock_basis` dictionary shown in the explicit view.

Use one reversed-clock block and one concordant-clock block. Within a block
hold the committed action, source ID and version, ordered rows, neutral
receiver prompt, role, cutoff, tools, call budget, and gate fixed. Run
original then explicit for reversal, and explicit then original for
concordance. Use fresh receiver sessions. Restore the same pre-receive state
between them, and archive the exact native witness and tape before reset.

The normal HarborQueue case requires reversed orders so its original
control discriminates the two clocks. The disposable fixture permits
concordance as an experimental control. It uses the same native role,
source, receipt, readback, and decision gates for both presentations.
The concordant source has its own version. No historical packet is rewritten.

## Adversarial review (critical/plan)

**Target** Four scripted receiver sessions and separate custody, gate, and
interpretation checks.

**Persona** Hostile staff engineer, pre-mortem.

**Grounding** Checked `SixEffectCapture.inspect`, `transition`, `verify_sessions`,
and `CaseOperations.call`. Read the original receiver replay and ADR-194.

### Must-fix

1. The original trial predates full native readback. Comparing to those older
   tool replies would add evidence. Reuse the repaired view and remove only
   the label dictionary for control. Assert exact equality of the remainder.
2. A different database or reused witness changes action identities or leaves
   a prior decision visible. Use one private fixture namespace per case.
   Retain each witness independently and verify identical state before
   invoking the next receiver.
3. Coincidentally identical orders or a real acceptance can look correct.
   The evaluator requires an explicit timestamp field, ordered IDs, and the
   exact opened source. Score a receipt-clock answer as wrong in both blocks,
   even when it lists the same IDs in the concordant block.
4. A changed tool response can pass a display-only assertion. Run both
   presentations through the same role-bound budget and one-decision gate.
   Check missing readback, foreign action, terminal lock, and exact success.

### Additional controls

Keep the scoring policy and prespecified answers in an evaluator-only file.
The launcher checks the approved manifest hash and the bytes of every named
input before opening localhost. Refuse changed files, absent authorization,
and additional evidence within the frozen packets. The fixture performs
no requests to a model provider and has no live execution route.

### Steelman alternative

Compare two pre-rendered static screenshots. Static inputs make matching easy
and can isolate the visual intervention in a later human test. They cannot
show whether the provided evidence survived the real scoped read and receipt
gate. Use the scoped native path for this qualification.

### Skipped rows

None. The test uses isolated storage, makes no changes to the historical
corpus, and introduces no schema migration. A failure retains the available
session tapes and produces no successful qualification receipt.

## Devil's advocate

A scripted actor can pass by following the fixture's implementation, while
real readers might copy the exposed order, infer the choice from a label, or
use receipt order despite choosing the correct IDs. The two deterministic
blocks cannot estimate an effect of labels. Proceed with functional
qualification only. For any later model or human experiment, require fresh
readers, counterbalanced assignments across independent cases, explicit
source-bound clock reports, and equal evidence access. Obtain authorization
and normal review for the exact live manifest. Attribute results to label
visibility only after results support that inference.

The distinction between an event timestamp and an observation timestamp has
an established parallel in telemetry. The application defines which one
governs the decision. [OpenTelemetry logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/#field-timestamp)
