# Aster Harbor improvements and evidence

Aster Harbor now has a verified OrgForge baseline, a time-aware Relate
evidence replay, and a scheduled repair pass for that replay. The next
research step is to test whether employee agents can use the graph to
coordinate and whether overnight consolidation improves authorized work.

## Read the completed run

OrgForge simulated 20 business days across eight departments, starting with
12 agents and applying four staffing changes. The approved signed-in run
logged 948 successful GPT-6.2 Sol Low calls. OrgForge's planner and writers
used its native social network and assembled persona context. Relate was
built from the completed archive. Retain both blocked attempts, the separate
approval, the original exports, and the database supplement. [Run and receipts](README.md)

Use the full Relate viewer's day slider to inspect what a role could know by
each recorded cutoff. Use the native Graph tab to inspect modeled interaction
weights. The operator view includes retrospective coding, which stays outside
the agents' context. [Open the viewer](http://127.0.0.1:8768/#relate) ·
[Reader scope and graph design](../../RELATE-MEMORY.md)

| Work question | What the evidence supports |
| --- | --- |
| Did an owner carry the Orchard Span handoff forward? | SALES-108 links reassignment to Teo's recorded outbound email. Recipient delivery and a signed cutoff remain unverified. |
| Did stronger Flint Pier ties resolve the decision? | The graph exposes growing modeled interaction alongside an open cutoff, equality rule, and escalation ownership question. |
| Did the timestamp problem stop recurring? | Two incidents resolved. The third, ENG-124, remained in review. Design and Product reached a narrower labeling agreement. |

[Decision, handoff, and record analysis](../../evidence/archive-and-preview/aster-harbor-alignment-review/ALIGNMENT.md) ·
[Native run findings](../../evidence/archive-and-preview/aster-harbor-four-weeks/FINDINGS.md)

## Find and maintain evidence

The replay models people, agents, assignments, meetings, messages, mail,
documents, tickets, decisions, commitments, telemetry, and first-class
observations. Source versions and typed relationships anchor the traces.
Jina v3 supports passage retrieval. Leiden communities support discovery at
the final checkpoint. The Daydreamer comparisons cover representative
objects and tool behavior. Full MCP and authorization parity remain open.
[Ontology, observed comparisons, and sensor inventory](../../RELATE-MEMORY.md) ·
[ADR-193](../../../docs/decisions/ADR-193-relate-organizational-memory-parity.md)

The archive covers records from several native OrgForge services. The sensor
design covers permissioned capture from Slack, Gmail, Confluence, Jira,
Zoom, Granola or Fireflies, Google Docs, Notion, Pipedrive, Salesforce,
monday, and Trello. Authorization, source-version readback, and live delivery
require qualification per connector. [Capture adapters](../../RELATE-MEMORY.md#capture-adapters)

The traversal audit found future ties, incorrect email-version links, and
missed exact references. The scheduled 22:15 Santiago pass runs scoped
GITKG, Pitstop, and Fix checks. It verifies evidence, publishes a bounded
repair, and confirms viewer readback. The first batch published 50 changes
and queued 136 references. A repeated slot published no additional changes.
[Traversal audit](../../evidence/archive-and-preview/aster-harbor-relate/gitkg-review/REPORT.md) ·
[Nightly runbook](../../evidence/archive-and-preview/aster-harbor-relate/nightly/README.md)

## Test employee agents and daily outcomes

The [original simulation brief](../../../docs/next-session-aster-harbor-simulation-prompt.md)
records the plan for live qualification and matched runs.

The local fixtures verified PBC startup against all 20 archived rosters.
They also verified attributed observations and a request and reply tied
to the same record. The bounded live qualification added an exchange
between independently invoked, role-bound agents. [Startup and journal receipts](../aster-harbor-pbc/README.md) ·
[Employee-agent workflow](../../../docs/PROJECT_SPEC.md#employee-agent-workflow-for-the-next-aster-harbor-study)

The proposed Coherence Pass uses the simulation clock for semantic
consolidation. Preserve each source term and propose a versioned meaning
for its role, domain, and time. Leave unresolved senses open. Use /learn for
a reusable candidate and /propagate for an accepted change, with a receipt
for each destination. Test whether a fresh agent recovered the evidence and
whether an authorized owner acted. [Coherence Pass and validation](../../../docs/history/VALIDATION_ROADMAP.md#test-the-employee-agent-workflow)

The six-case replay illustrates daily ambiguity and trace coherence. The
paired evaluator passed its initial fixture controls across 20 days. It
also rejected a repackaged version of the same run. The later v08 pair
measured ambiguity and trace coherence. The six-effect follow-up scored
verified, authorized action by deadline and left three outcomes
unassessed. [Preview](../../evidence/archive-and-preview/aster-harbor-coherence-preview/index.html) ·
[Paired protocol](../../../docs/history/VALIDATION_ROADMAP.md#compare-daily-orgforge-coherence) ·
[v08 readout](../orgforge-paired/LIVE08-RESULTS.md) ·
[Six-effect live readout](../orgforge-paired/LIVE-SIX-EFFECTS-02.md)

A [separate receiver replay](../orgforge-paired/RECEIVER-READBACK.md) verified
live evidence exposure in all three unresolved arm-case outcomes. Two
receivers accepted in replay. The full-pair grades remain sealed.
