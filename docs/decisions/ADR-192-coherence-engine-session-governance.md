# ADR-192: Resume Coherence Engine through a project skill and checkpoint

**Date**: 2026-11-26

**Status**: Proposed

**Category**: dev-workflow

**Complexity**: Complex

**Author**: Codex (Daydreamer A2A), at Julián Crespi's request

## Context and forces

Coherence Engine started with a public synthetic app and a separate Daydreamer workspace for research and rehearsal. A returning session needs the working state, the next creative increment, and the decisions Julián owns.

## Decision

Use one project skill, `coherence-engine`, to open and update the [public project checkpoint](https://github.com/JulianCrespi/coherence-engine/blob/main/HANDOFF.md) across sessions.

| Surface | Owns |
| --- | --- |
| [Public checkout](https://github.com/JulianCrespi/coherence-engine) | Executable app, synthetic fixtures, paired evaluator, research reports, checkpoint, contributor instructions, and license. Its [AGENTS.md](https://github.com/JulianCrespi/coherence-engine/blob/main/AGENTS.md) serves public contributors. |
| [Historical archive](../history/HANDOFF.md) | Dated handoffs, build records, and branch references. |
| Daydreamer ADR index | Local redirects to published decisions. The public project owns the editable ADRs. |
| Daydreamer project record | Attributed facts and decisions with evidence pointers. Use the existing `Coherence Machine` record for the entry named Coherence Engine. |
| Project skill | Reusable resume and wrap-up procedure. The Codex installation points to the canonical repo copy under ADR-168. |

At entry, the skill directs the session to read the checkpoint and compare it with the checkout. At wrap-up, record material changes on the owning surface. Update the checkpoint when the next action, evidence, or authority changes.

Julián authorized the skill and synchronization. He retains authority over licensing, submission, external contact, and changes to project direction. Continue through attended sessions. Use the existing authority in ADR-184 for handoff transport and ADR-185 for cross-surface coordination.

Reconcile the active documents for this change. Preserve earlier runs and drafts as dated evidence.

### Standing authority for runs

On 2026-11-29, Julián granted standing authority for requested Coherence
Engine runs under the signed-in account's normal data terms. Use that
authority directly when dispatching a requested run. The frozen manifest
binds the auditable inputs, runner, evaluator, and budget. Use the
platform execution review when it applies and record its actual outcome.

### Public working repository

On 2026-11-29, Julián designated the [public repository](https://github.com/JulianCrespi/coherence-engine)
as the working home for Coherence Engine. Start there for the demo, synthetic
study code, fixtures, and research. Use its
[checkpoint](https://github.com/JulianCrespi/coherence-engine/blob/main/HANDOFF.md)
and [validation roadmap](https://github.com/JulianCrespi/coherence-engine/blob/main/research/VALIDATION_ROADMAP.md)
for new work. Aster Harbor Instruments is the fictional company in the
demo and the paired study. North and South are its demo customer sites.

Keep the dated Daydreamer branches as historical evidence and retain the
source identity when publishing a projection. Keep local credentials,
account metadata, and service state in the execution environment. The
public repository retains its evaluation license.

## Alternatives

| Approach | Advantage | Trade-off |
| --- | --- | --- |
| Public repository instructions only | Any contributor can use the same entry point. | Private evidence and authority need another route. |
| Chat history or project memory alone | Preserves earlier reasoning and attribution. | The successor must reconstruct executable state and the next action from historical records. |
| Private checkpoint alone | Gives an attended successor concise state and a next action. | It depends on the user supplying the path or the session already knowing it. |
| Project skill and existing checkpoint | Provides an attended entry point that can route to both kinds of evidence. | Requires discoverability and checkpoint upkeep. |

## Evidence and consequences

| Source | Scope |
| --- | --- |
| [Agent Skills specification](https://agentskills.io/specification) | Name and description support discovery. Instructions load on activation. Discovery alone leaves an activation gap. |
| [Anthropic's long-running harness experiments](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) | A progress file and Git history helped recover work in the tested harness. Apply that pattern to a scoped handoff and verify executable state. |
| [Build evidence](../BUILD.md#standalone-hackathon-package) | The public baseline passed 27 tests and reproduced 12 recorded calls. Live Ask Both and the rehearsal have separate receipts. |

The public checkpoint and contributor instructions support returning sessions and new readers. Dated Daydreamer records preserve the earlier evidence.

## Verification and review

Verify the installed skill appears in Codex's catalog. Have a fresh reader use the checkpoint to select the next action and explain how replay differs from live Ask Both. Check that ambiguous continuation leaves license, submission, and external contact with Julián.

In a real follow-up, record whether ordinary project wording activates the skill or the session needs explicit invocation. Compare with a direct checkpoint entry before claiming improved continuation. Adoption and long-run benefit remain open.

## Evidence update · 2026-11-29

The project checkpoint now routes to a completed bounded receiver replay and
a separate CEO archive reader. Each has its own evidence and scope.
The public North checkout remains the judge entry point. The governance
branch owns the research readouts. The published CEO branch owns the reader.
The receiver replay used separate one-run authorization for three fictional
sessions. Requested follow-ups use the standing authority in this decision.
[Project checkpoint](../history/HANDOFF.md)

### Closure and source routing

The project README, checkpoint, session guide, decisions, and evidence
index live in the public repository. The installed skill routes to those
files. Daydreamer keeps the same project and ADR identities. Its decision
index files link to the public sources and its memory observations cite
the public evidence and publication commit.
