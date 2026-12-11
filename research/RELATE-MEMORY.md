# Aster Harbor organizational memory on Relate

Aster Harbor’s graph connects who did the work, what they said or recorded,
what they decided, who took it next, and what the archive verifies.
[ADR-193](../docs/decisions/ADR-193-relate-organizational-memory-parity.md)
defines the proposed path to Daydreamer capability parity.

## Ontology and knowledge factory

The knowledge factory hypothesis is that people and their agents can keep a
coherent view of company work as they read and contribute across several
tools. A shared graph preserves each record’s origin and version so another
team can inspect the evidence and use it in a later decision when authorized.
The archive makes these links inspectable. North isolates the effect of one
missing relationship and one withheld approval in a controlled case.

| Layer | What it owns | Aster Harbor application |
| --- | --- | --- |
| Capture | Provider event, stable record identity, source revision, digest, and acquisition result. | Archive adapters read all verified file paths and their content. Event references without a resolving record remain available. |
| Evidence | Versions, spans, attribution, and capture provenance. | Meeting utterances, Slack messages, Jira and PR comments, MIME bodies, Confluence passages, CRM touchpoints, and Datadog rows. |
| Organization and work | Person, reusable role, assignment, area, team, project, product, event, action and resulting record. | Eight teams, four staffing changes, operative handoffs, decisions, and incidents. Formal reusable role and delegation authoring remain to qualify. |
| Temporal | Occurrence, record, acquisition, and validity time, plus calendar navigation. | Separate business-day assignments from source timestamps. Preserve source days, months and years. Treat expired or missing clock evidence explicitly. |
| Retrieval | Entity and lexical search, Jina v3 vectors, bounded traversal, and thematic discovery. | Source witnesses return with local matches. Leiden groups support end-of-run discovery. Whole-run membership stays unavailable to earlier queries. |
| Worker and curator | Flags, cases, evidence-backed lessons and proposed updates. | Existing gap events and three retrospective traces. Candidate statuses preserve unanswered questions. |
| Authorization and propagation | Named owner, approved revision and scope, routed change, acknowledgement and receipt. | Commercial handoff has a recorded send. Flint Pier remains an unclosed candidate. Replay does not send a notification. |
| Feedback and evaluation | Verified effects, adverse outcomes, misses, recipient workload, and retained comparisons. | Separate contact weights, active work, and decisions. Retain evaluator data outside worker reads. |

A meeting is an event. Its transcript and notes are separate information
records. A Jira ticket describes work and can contain updates. Assignment,
acceptance, implementation, and effect require their own evidence. A modeled
weight is a measurement on a person pair. It cannot supply agreement evidence.

### Organizational pulses

Memory links the idea to **Organizational Nervous System**, **Organizational
Pulses**, **Attention-Aware Pulse Routing**, **Organizational Knowledge Sensors**,
and **Knowledge Activation Chain**. The capture analogy supplies the input.
A pulse carries proposed work or a decision to the affected owner. A receipt
shows when the recipient or target has taken up the change.

**/extract** freezes the source and evidence selectors. **/mem** builds stable
subjects, observations, and bridges. **/gitkg** diagnoses scope, witness
integrity, and derived freshness before repairing anything. **/learn** proposes
a small reusable change after comparing witnesses and alternatives.
**/propagate** follows downstream teams, decisions, and artifacts, preserving
the exact approved version and each destination’s disposition.

The replay opens three paths. Ava’s departure routes SALES-108 to Teo. A
recorded Orchard Span send closes the email work, while the terms remain open.
Product and Design agree on labels in a meeting. The question of broader
authority survives as a learning candidate. Flint Pier’s exact threshold
and escalation owner stay open. The priority, recipient load, and impact of
an automated routing workflow still need a matched test.

### How the graph affected the completed run

OrgForge used its weighted social network to select participants and route
some work. The model received role and task context selected by the simulator.
Some Slack discussions were generated in one call across multiple voices.
The richer Relate evidence graph was built after the run. It can show where
a decision led to action and where a stronger working tie coexisted with an
unresolved question. The run supplies no test of employee agents using
Relate tools during work.

Product and Design agreed on freshness labels, and Teo took over Ava's work
and sent the Orchard Span email. The exact customer threshold stayed open.
Flint Pier's signed threshold and escalation owner also remained unresolved
despite stronger cross-team ties. [GPT-6.2 Sol Low alignment review](evidence/archive-and-preview/aster-harbor-alignment-review/ALIGNMENT.md)

### Replay maintenance

The local nightly repair job checks temporal eligibility, source versions,
reference targets, and viewer readback. Its receipt records the bounded
changes it can verify. The v08 live Coherence Pass recorded its semantic
review and later employee readback in separate receipts. [Nightly maintenance](evidence/archive-and-preview/aster-harbor-relate/nightly/README.md)

### During the day and at day close

During work, a PBC-bound agent writes evidence-linked observations and can
use pulses to coordinate a specific decision or handoff. At day close, a
proposed dreaming pass checks identities, origins, clocks, permissions and
useful connections. /learn captures a candidate lesson. /propagate routes
an accepted revision to affected owners and artifacts. Approval and verified
effect remain distinct.

The operator viewer and replay tools support retrospective analysis. The
startup and journal fixture verified local writes and graph readback.
The v08 live pair exercised employee-agent tools, scoped peer delivery,
and the treatment's nightly consolidation. A later employee read 35
treatment candidates. All six deadline effects per arm remain unassessed.
[Live paired evidence](pilots/orgforge-paired/LIVE08-RESULTS.md)
[Employee-agent workflow](../docs/PROJECT_SPEC.md#employee-agent-workflow-for-the-next-aster-harbor-study) ·
[Validation roadmap](../docs/history/VALIDATION_ROADMAP.md#test-the-employee-agent-workflow)

The paired native action and effect adapters belong to both arms. Relate
can retrieve admitted evidence and preserve its links. An independent
source or recipient verifies the effect from committed native state.
The separately cleared six-effect follow-up exercised these routes in
both arms. The live readout preserves three unassessed outcomes and
records the offline receiver repair.
[Native effect evidence](pilots/orgforge-paired/DEADLINE-EFFECTS.md#next-scored-trial) ·
[Six-effect live readout](pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md)

## Direct tests against each memory

These are live capability checks over two different evidence populations.
Daydreamer reads personal research and operating history. Relate reads the
fictional company. A known paper and an actual Jira record answer different
questions. This comparison establishes the paths tested and de-risks the
adapter design. Comparative recall and decision accuracy need one frozen
corpus, the same permissions and cutoffs, and equal context budgets.

| Reader question | Daydreamer live result | Aster Harbor Relate result |
| --- | --- | --- |
| Can I identify papers and documentation? | Exact lookup found Microsoft GraphRAG Paper as `document` with six observations. Raw lookup resolved ADR-172 to a `decision` with its source path. | Exact native lookup found the Jira issue. Typed discovery returns Confluence, Jira and transcript records. Aster Harbor admitted no scholarly paper fixture, so paper discovery on the replay corpus remains untested. An isolated Relate fixture found the same public paper by exact name and resolved its publisher identifier and evidence. |
| Can I identify topics, concepts, frameworks and ideas? | Exact lookup returned Organizational Pulses as a concept, COML Diagnostic Framework as a method, and Ontology Meaning Ownership as a method. Global GraphRAG returned five related communities. | Native topic links and scoped local retrieval recover freshness, replay, and their source records. End-of-run Leiden returns groups with passages. Published methods and independent framework identity remain open. |
| Can I distinguish a person, role or agent? | Exact results returned Julian Crespi as `person` and Codex (Daydreamer A2A) as `ai_agent`. | Native traversal follows assignment to the simulated person Teo and tracks periods of team membership. Agent runtime identity separate from its persona is a parity gap. |
| Can I retrieve observations and comments with time and evidence? | Semantic observation search ran. Temporal context returned recorded and happened views. Live Cypher found 41,221 dated observations across 387 occupied days when queried. It found 103 exact `EVIDENCED_BY` links from Observation to Chunk. | Passage search, exact witness resolution, comment type, business-day range, 20 native checkpoint reconciliations, and exclusion of future or evaluator records passed. Captured timestamps support this replay, independently of production knowledge-at and revocation semantics. |
| Can I follow a knowledge path? | The live local neighborhood linked Organizational Pulses to Attention-Aware Pulse Routing through an incoming `EXTENDS` edge. | Native Cypher followed SALES-108 through propagation to Teo and through a send receipt to the archived email. Flint Pier stayed without a verified effect. |

The exposed Daydreamer MCP showed 12 tools. Released Relate replay MCP tests
cover calendar, vocabulary, exact record lookup, day context, lexical
observations, local hybrid retrieval, end-of-run communities, and witness
resolution. Daydreamer’s alias resolution,
general temporal as-of behavior, arbitrary Cypher, authorized writes and
multi-principal lineage need separate conformance. Daydreamer stores authored
knowledge and supported methods even when a source span is missing. Exact
witness requirements are a distinct test from the ability to retrieve prose.

## Capture adapters

Provider events are hints. A reader must resolve a permitted version using
a source-scoped identifier. The capture envelope carries provider, tenant,
object identity, version or digest, selector, evidence kind, occurrence and
record clocks, known-at when established, capture disposition, and a policy
reference. Cursor, replay, retry, delivery IDs and webhook verification stay
inside each connector.

| Source | Capture approach | Aster Harbor |
| --- | --- | --- |
| Zoom | Meeting instance UUID and transcript ID. A scoped transcript completion event can trigger a permitted pull. [Zoom Meetings API](https://developers.zoom.us/docs/api/meetings/) | Archived transcripts. |
| Granola and Fireflies | Capture the permitted note or transcript version after an event. Distinguish generated notes from utterances. [Granola](https://docs.granola.ai/help-center/sharing/integrations/webhooks) · [Fireflies](https://docs.fireflies.ai/graphql-api/webhooks-v2) | Design only. |
| Slack and Gmail | Workspace, channel and message timestamp for Slack. Account and message ID for Gmail. Gmail push reports a cursor, which leads to message reads. [Slack](https://docs.slack.dev/apis/events-api/) · [Gmail](https://developers.google.com/workspace/gmail/api/guides/sync) | Archived Slack and MIME email. |
| Jira and Confluence | Site plus issue or page ID. Resolve versions and visibility through API queries. [Jira](https://developer.atlassian.com/cloud/jira/platform/webhooks/) · [Confluence](https://developer.atlassian.com/cloud/confluence/rest/v2/api-group-page/) | Archived work and pages. |
| Google Docs and Notion | Fetch the allowed document or block tree after a change hint. Retain tab/block and revision identity when available. [Google Drive](https://developers.google.com/workspace/drive/api/guides/manage-changes) · [Notion](https://developers.notion.com/reference/webhooks) | Design only. |
| Salesforce and Pipedrive | Use tenant-scoped object IDs. Salesforce CDC can expose rows beyond the recipient’s record sharing. Resolve per-recipient record reads and handle replay gaps. [Salesforce CDC security](https://developer.salesforce.com/docs/platform/change-data-capture/guide/cdc-security-considerations.html) · [Pipedrive](https://pipedrive.readme.io/docs/guide-for-webhooks-v2) | Archived Salesforce accounts and opportunities. Pipedrive design only. |
| monday.com and Trello | Tenant and item/card IDs, with board context and separate event IDs. Read the scoped state after a trigger. [monday.com](https://developer.monday.com/api-reference/reference/webhooks) · [Trello](https://developer.atlassian.com/cloud/trello/guides/rest-api/webhooks/) | Design only. |

## Verification receipts

Native readback passed 42 checks across all 20 checkpoints. A separate
stdio client exercised eight replay read tools. The browser used the
actual 8768 viewer, confirmed native rendering, and changed from Day 20
to Day 1 and back. See [the receipt manifest](evidence/archive-and-preview/relate-evidence.json).
The manifest binds the local evidence files to digests for later readback.

## Archived graph business perspective

The [archive audit](archive/AUDIT.md) distinguishes the full evidence
graph from the linked business view. Its temporal guards carry dated
assignment and source evidence while the archived graph remains available
for native Cypher and source drilldown.

## Archived graph detail

Open **Open detailed graph** from the archived graph or a standalone native neighborhood.
This view labels the complete audited business projection and lists each visible relationship.
Use **Styling** to set node size and type order, or **Filter by person** to read all direct native neighbors at the selected scope.

The archive stores 1,771 Jina v3 evidence vectors across four source passage types.
**Embedded passages** reads each stored vector by node ID and reports whether a selected node has a vector.
See the [operator guide](archive/original-detail/README.md) for the scope and verification commands.

## Employee-agent startup and writing

The [employee-agent pilot](pilots/aster-harbor-pbc/README.md) tests PBC
and scoped observation writes against Relate. Startup checks every employee
against the historical roster. Agent and human owner have distinct identities
and an explicit relationship. The journal records attribution, subject,
effective work permission, and source evidence. Specific requests and replies
link across agents through their shared work. The v08 simulation verified
eight requests and separate recipient replies in each arm. Its deadline
effects remain unassessed.
[v08 readout](pilots/orgforge-paired/LIVE08-RESULTS.md)

## Matching the next test population

Freeze one evidence set across both systems, including a paper, a framework,
a role-bound agent, an expired mandate, a late amendment, an unsupported
curator proposal, and a pair of records with the same upstream origin.
Include a graph-free reader with equivalent evidence and permissions.
Record exact lookup effort, observed context and citations, effect receipts,
missed candidates, and false promotion. Keep three claims separate.
Retrieval conformance, improved decisions, and cumulative organizational
learning each need evidence at their own level.

References and modeling tests are maintained in the
/ontologies organizational evidence guide.
