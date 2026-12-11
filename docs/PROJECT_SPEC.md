# Coherence Engine project specification

**Version 0.3 proposal · November 24, 2026 · Internal working draft.** The founder endorsed the creative direction. This proposal awaits review of the storyboard and build scope. The portable Relate demo uses fictional records from Aster Harbor Instruments and its North and South customer sites.

## Creative objective

Test whether people and their agents can keep a coherent view of a company as work changes across teams and tools. In a knowledge factory, normal work produces records that others can read and build on when they have access. Relate connects those records with their sources, dates, owners, and decisions.

The prototype explores whether teams can use past work they did not witness, including work from people they cannot ask directly. The 20-workday OrgForge archive makes those records inspectable. The separate North case shows what happens to one decision when the relevant link or approval is missing.

The [storyboard](DEMO.md) governs the demonstration experience. The [build plan](BUILD.md) owns implementation sequence, status, and decision gates. The [viewer design](DESIGN.md) describes both interfaces.

Use the [standalone repository](https://github.com/JulianCrespi/coherence-engine) for application changes. The [project handoff](../HANDOFF.md) records current evidence, authority, and continuation. The [validation roadmap](history/VALIDATION_ROADMAP.md) governs research proposals beyond the demo.

## Demonstration behavior

| Moment | Required behavior | Relate contribution |
| --- | --- | --- |
| Orient and remember | Move between role-scoped views. Restart the Delivery agent in a fresh context. Recover its human partner, current position, relevant prior interactions, and unfinished work. Keep the former partnership’s contribution attributable and revoke its active access. | Traverse durable agent, person, assignment, and authorized historical relationships at boot and when switching viewpoints. |
| Respond and verify | Legal publishes a targeted amendment pulse. Delivery resolves the renamed job using an earlier note and a later change record. Operations approves one scoped repair. Independently verify the right recipient and timing, plus unchanged South and monthly schedules. | Store accepted obligation versions, route through current responsibilities, assemble the two premises, and persist the attributed decision, pending effect, and verified outcome. |
| Dream and learn | A bounded Product exploration connects independent Delivery and Customer Success experiences to a Product capability. Propose one owned trial with an explicit compatibility question. Let a later authorized agent recover the proposal and the handoff lesson. | Traverse observations and capability provenance across departments, deduplicate by originating event, and persist the proposed connection and outcome lineage for later retrieval. |
| Compare as Maya | The Commercial Ops agent runs on the simulation clock and alerts Maya’s personal agent when it finds the signed North amendment. Ask the same question in two fresh Sol Low calls. | Store attributed observations, day links, source versions, and the watch’s notification. Return the rule and dependency path available at Maya’s cutoff. |

## Mechanisms the scenes need

**Source custody and admission.** Synthetic contract, work-note, ticket, and Product adapters hold authoritative versions and apply their own access rules. Relate holds approved knowledge, dependencies, and evidence references. Every admitted claim carries author, source ID, version and span, scope, recorded time, effective interval, and disposition where applicable. Record an unsigned or contradictory statement as such. A separately granted institutional derivative can survive source revocation, with its own attribution and safe locator. An unavailable original remains explicitly unavailable to a permitted reader.

**Identity and policy.** Bind each runtime session to its agent and principal outside the model. The Personality Bootstrap Component (PBC) retrieves the stable agent, human relationship, current assignment, and permitted trajectory at each fresh start. Use Agent Reference Frames and Operating Topology to orient the view around the actor and their actual working relationships. Agent-Scoped RACI supplies routing context. The gateway checks policy independently for source and derivative access, each path segment, routing, proposal, approval, and effect. Give agents narrow operations and deny unauthorized changes before any write. Return an equivalent response for restricted and missing records to unauthorized actors, including path counts and locators.

**Coordination and consequences.** One candidate runtime shares an embedded store through a trusted gateway. Legal, Delivery, and Product act from their own context and communicate through attributed graph records. The gateway constrains permitted effects. A graph transaction couples an accepted change with its pending event. Stable effect IDs and a separate receiver ledger support retry and verification. Advance the synthetic clock from fixture events. The scheduler and recipient inbox generate their state from the action that reaches them.

**Discovery and retention.** Run a bounded exploration over authorized observations and capability records. The Product agent inspects source passages, checks whether observations are independent and whether the capability might apply, then records a proposal or an unresolved finding. Persist the evidence, uncertainty, owner, and next check. The authorized handoff result returns as usable memory for the next agent session.

**Live North comparison.** The watch adds the signed amendment observation and notification in one Relate transaction. Its run ID lets the same simulated occurrence run again without duplicating the finding. Keep the event, recording, and effective dates separately queryable. Both model calls receive Maya’s permitted sources. The Relate call also receives the scoped observation, dependency, and watch records. Ask Both is read-only. [Implementation and tests](BUILD.md#live-north-slice)

## Employee-agent workflow for the next Aster Harbor study

The original OrgForge run supplies the archived corpus. Separate matched
runs exercised scoped employee coordination, the Coherence Pass, and
native effect capture in the fictional simulator. The scheduled archive
job verifies deterministic repairs. The public North demo has its own
evidence and scope.
[Research evidence index](../research/pilots/orgforge-four-weeks/IMPROVEMENTS.md)

| Stage | Proposed runtime behavior |
| --- | --- |
| Start through PBC | The controller binds the session to a stable agent, its human principal, and the simulation clock. Retrieve their relationship, active assignment, team, and position in the graph. Restore permitted work history when available. Verify authority separately before each tool call. Stop before model invocation if the binding fails. |
| Capture during work | Each agent can write an attributed observation about itself, its owner, or its assigned work. Record the subject, session, date, source version and witness. Keep first-person reports and interpretations distinguishable from verified decisions, commitments and effects. |
| Coordinate through pulses | An agent can query its permitted graph, decide what is missing, and route a request to the active owner’s agent. Run the recipient in its own context. A reply identifies the original request, shared work and evidence. Keep receipt, acceptance, approval, action and effect distinct. |
| Consolidate at day close | On the simulation clock, a bounded dreaming pass reviews authorized new or changed evidence. Use the ontology to distinguish record, claim and action. Apply memory and GITKG checks to deduplicate by origin and find stale, conflicting or missing links. Record a learning candidate, its scope and unresolved questions. |
| Learn and propagate | Use /learn to propose a reusable change. An authorized owner can accept its exact version. Use /propagate to route the accepted change to affected agents and artifacts. Record each destination's disposition and any independently observed effect. Allow a no-change outcome. |

Prefer a specific, evidence-linked relationship when it answers a concrete
work question. A shared mention, high interaction weight, or similar text
can suggest a connection. Promotion requires a stable referent and a witness.
Dreaming can surface a missing premise while leaving the answer unresolved.

[Startup and journal pilot](../research/pilots/aster-harbor-pbc/README.md) ·
[Implementation and evidence](../research/RELATE-MEMORY.md) ·
[Comparative tests](history/VALIDATION_ROADMAP.md#test-the-employee-agent-workflow)

### Native authorization and effect evidence

Both study arms receive the same operational grants and native action
routes. An active assignment can propose or coordinate work. Explicit
approval binds the concrete operation, scope, and source version. A
separate source or admitted recipient witnesses the committed change.
The recipient reopens the committed version in a separate session and
can accept or decline. The same case tools are available in each arm.

Retain occurrence and recorded times through export. Verify a captured
effect against the original deadline in the paired evaluation. A late effect
remains late, and an incomplete capture stream leaves the deadline
unassessed. See the [six outcome contracts](../research/pilots/orgforge-paired/DEADLINE-EFFECTS.md#next-scored-trial).

When you replay a receiver decision, bind the original cutoff and retain
the original scoring. Use isolated witness storage and keep evaluation
records outside the receiver view. Report evidence exposure, receiver
decision, and independently verified business effect separately.
[Receiver replay](../research/pilots/orgforge-paired/RECEIVER-READBACK.md)

## Minimal checks

- **Continuity and visibility.** A fresh session recovers the same agent and the correct principal from a reopened store. A second viewpoint receives different permitted context. The departed principal and restricted paths fail the access checks.
- **Evidence, proposal, and effect.** Inspect each independently. Hold out either dependency premise and require abstention or escalation. Check the two clocks using a late record, and show an unauthorized approval failing before a write.
- **Receipt and retry.** Observe the scheduler and recipient independently. Confirm one exact change, the unchanged sibling and routine jobs, and the same outcome after delivery-before-acknowledgment recovery.
- **Discovery and replay.** Distinct observations support the opportunity and copied evidence contributes no extra support. A fresh read recovers lineage. The judge can rerun the core path with real database operations and clearly marked model replay.
- **North comparison.** Check the 48-hour and 24-hour cutoffs, the effective date, and the scheduled retry. Compare the packets and verify that both exclude the private path and unsigned draft.

## Reconciliation and limits

| Source | Disposition in this proposal |
| --- | --- |
| v0.1 broad concept and narrative | Preserve the organizational nervous system, continuous capture, situated agents, distributed action, and fast and slow loops. Use one fictional company and a few role activations. The 385-line source in local Downloads matched the handoff’s SHA-256. |
| [v0.2 design](DESIGN-v0.2.md) and [entry draft](APPLICATION.md) | Preserve the two-site handoff, held-out renamed job, separate authority, and independent delivery receipt. Use the earlier comparison-oriented entry text as a historical draft. |
| [Elephant–Goldfish report](goldfish_review_report.md) | Preserve the temporal and access contracts, outcome separation, retry check, and isolated evaluator. Deliver one bounded dreaming scene after the response works. Reserve the larger discovery study and all comparative evaluation for the [validation roadmap](history/VALIDATION_ROADMAP.md). |
| Daydreamer memory and architecture | Use durable person–agent separation, provenance, scoped propagation, and Ghost-style discovery as design precedents. Keep the private graph, history, employer data, and tools outside the contest runtime and public package. |

The [Relate probe](history/relate_probe.py) checks a scoped query and two process-exit cases. The terminal walkthrough exercises a verified simulated handoff and a retained Product proposal. The [judge walkthrough](../README.md#run-the-judge-walkthrough) exercises
three North cases in disposable Relate and SQLite stores. The browser gates
Discover on inspection of the current receipt. Discover projects the
recorded Product replay and keeps the acknowledgment alert trial pending.
The strict replay also reruns graph and simulator operations from its
recorded model calls. The [live North slice](BUILD.md#live-north-slice) passed its functional checks. Human rehearsal, comparative effectiveness, savings, and compounding remain open.

Daydreamer lineage for internal readers includes organizational learning, Agent Reference Frames, PBC, COML, coordination dynamics, and the source-to-reader contract. Material architecture choices follow ADR Forge. The build plan identifies the candidate that needs review.
