# Aster Harbor archive graph audit

The archive is small for Neo4j storage and oversized as a business working graph. The excess comes from what the replay materializes. Evidence, observations, telemetry rows, and social-weight measurements account for 36,557 of 40,369 nodes. Those four types account for 90.6% of the graph. The view becomes hard to inspect long before a database reaches its storage limits. [Native census](native-census.json) · [Neo4j store formats](https://neo4j.com/docs/operations-manual/current/database-internals/store-formats/) · [Neo4j focused graph perspectives](https://neo4j.com/docs/bloom-user-guide/current/bloom-perspectives/perspective-creation/)

The graph does make business sense as a versioned evidence archive. The strongest result is a dated path from a work item to who held an obligation, what was recorded, and what remained open. It also contains generated telemetry and generic connections that do not establish business events or results. This audit adds a **Business work** perspective to the same viewer. Its entirely archived scope contains 489 connected nodes and 748 relationships, with zero isolated nodes. It retains 35 unlinked work-family records in the full archive, including 16 CRM touchpoints and nine external parties. Five case-specific relations expose missed responsibilities and requested work. The view also links 81 Jira assignees to their final export only. Nineteen known-time corrections and visibility guards apply to historical views. [Business perspective](http://127.0.0.1:8768/?view=work#relate) · [Verified applied rules](reviewed-work-policy-with-assignees.json) · [Projection verification](audited-work-projection.json) · [Remaining unlinked work](remaining-unlinked-work.json)

## Scale and structural health

| Full native archive | Observed |
| --- | --- |
| Nodes and relationships | 40,369 and 73,189 |
| Active Relate file | 73,584,640 bytes |
| Physical isolates and dangling edges | 0 and 0 |
| Weakly connected components | 19, with 40,333 nodes in the largest |
| Mean undirected degree and density | 3.63 and 0.009% |
| Duplicate stable IDs and physically equivalent edges | 0 and 0 |
| Record-heavy types | 13,172 Evidence, 12,332 Observation, 9,603 TelemetryRecord, and 1,450 WeightMeasurement |

For a scale illustration, the same all-in rate over 250 business days would yield about 505,000 nodes and 915,000 relationships. This linearly scales repeated evidence and interpolated telemetry along with the meaningful work. It does not forecast year-one capture or query latency. Keeping the business working set proportionate depends on intake and traversal policy. Neo4j store limits do not prescribe a number of nodes per employee. [Native census and arithmetic](native-census.json) · [Neo4j data modeling](https://neo4j.com/docs/getting-started/data-modeling/)

Topology is sensitive to what counts as a meaningful link. Removing chronology links exposes 61 isolates. Removing generic concept and terminal community links as well exposes 77. The largest raw hub is one telemetry export with 9,601 links. The generic Operator freshness concept has 1,452 links. Connectivity through an archive container, a date, or a concept cannot supply a work owner or an acceptance receipt. The business view keeps separate evidence-backed components where the corpus does not warrant a bridge. [Layered topology](native-census.json) · Disconnected component and work-family inventory before export assignees

## Ontology and capture

| Area | What the archive preserves | What belongs in a business working graph |
| --- | --- | --- |
| People, roles, and work | Person, assignment events, reported owners, native Jira work and approval discussions | Separate a task assignee, a contract owner, an evidence-check owner, and the authorized approver. Each needs its own scope and date. |
| Decisions and effects | One modeled Decision, three operator decision events, and a modeled send receipt | Preserve proposal, acceptance, publication, execution, independent effect, and valid abstention as separate states. A recorded send supplies one of those states. |
| Sources and observations | Source locations, digest-bearing witnesses, attributed text, and conflicting statements | Lift only case-relevant assertions into the work graph. Follow the exact version to its source. Keep the full evidence available for investigation. |
| Email | A MIME export and a database record for one correspondence, often with a specific representation link | Use one logical message identity when supported, with both source representations. Keep contextual reply inference distinct from provider delivery. |
| Clocks | Simulation assignment day, occurrence, record time, operational timestamp, and terminal export | Use the correct clock for the question. A dated index supports navigation. It cannot establish when a statement was available or whether a clause applied. |
| Telemetry | 9,600 post-run interpolated rows, three simulated alerts, and modeled snapshots | Keep raw samples and interpolations in the evidence layer. Link a relevant versioned input, threshold, matched replay and result only when a case needs them. |

The physical schema stores the node kind both as a concrete label and a property on all 40,369 nodes. The 72,746 ordinary edges also store source, target, and kind values that repeat their native endpoints and type. On 12,776 Evidence rows, the display name equals the selector. These are measurable denormalization costs. The business view carries compact node identities and relationship endpoints instead of those repeated properties. The archival Cypher endpoint retains the original schema.

There are 28 repeated directed endpoint/type combinations. All carry distinct remaining properties under the exact comparison. There are 48 within-type repeated text groups covering 87 additional rows. Identical prose can describe an independently recorded occurrence. The audit found no collision on the combined kind, source locator and selector. It retained the original evidence and its hashes. [Property, duplicate, source, and relationship census](native-census.json)

## Reproduced defects and repairs

- **Recorded-time leakage.** The two retrospective documents were indexed at Day 0. Their simulator events place them on Days 9 and 19. The historical viewer now applies those verified dates. It also withholds the PR-104 review recorded November 30 from Day 20 and withholds the final SALES-108 description as historical assignment evidence when no field-level version exists. Relationship display uses the later of its own date or either endpoint’s known date. This guards the two ENG-124 PR links stamped Day 17 whose PRs first appear on Day 18. [Raw witnesses and applied policy](reviewed-work-policy-with-assignees.json) · [Negative and positive readbacks](audited-work-projection.json)
- **Operational task loss.** The title-only ENG-125 assigned Imani an exact replay evidence check tied to ENG-124, but the evidence reader omitted its sole snapshot passage and the incident neighborhood had no direct work link. The business view now exposes a dated `PROPOSES_VERIFYING` relation from that title. The work is pending. A typed source-created test request cannot certify execution. [ENG-125 and its source span](reviewed-work-policy-with-assignees.json)
- **Authority boundaries.** Jules accepted the Flint Pier Support-to-resolution route during the Day 19 meeting. Imani accepted a separate mapping and account-wording check. Day 20 shows Lian’s still-open publication task. The Day 20 Slack exchange records Inez’s temporary operator escalation coverage. These are different responsibilities. The reviewed links preserve each scope and source. They leave the signed clause and a witnessed routed effect open. [Meeting and Slack witness selectors](reviewed-work-policy-with-assignees.json)

## Adversarial review

**Target.** The archive as a working graph for company decisions, commercial follow-up, and field operations. The baseline structural lens ran a complete native census and date/duplicate replay. Independent business, commercial and operations reviewers each grounded a read-only pass in native Relate plus versioned source files.

### Must-fix

1. **Business.** Title-only work could disappear from evidence retrieval even when the exact Jira ID existed. PROD-116 remained To Do and the surviving mention could not carry the owner or disposition. The curated view exposes it and the source-backed publication obligation. The existing general lexical ranker remains a separate, unverified consumer of these additions. [Source and status](reviewed-work-policy-with-assignees.json)
2. **Commercial.** `SALES-108` spans Flint Pier and Orchard Span material. Its Day 13 ticket handoff is distinct from CRM account ownership, signed terms, and proposed escalation authority. The outdated opportunity snapshot says it is awaiting a reply. The Day 18 Orchard Span MIME text acknowledges the prior explanation and asks for a below/equal/above-cutoff demo. It has no RFC reply or delivery headers. Keep acknowledged content, inferred thread linkage, and signed acceptance independent. [Frozen corpus source](../../../archive-and-preview/aster-harbor-four-weeks/corpus) · [Commercial source checks](ADVERSARY-WITNESSES.md)
3. **Operations.** ENG-124’s claims and the two source-declared recurrences to ENG-110 do not prove a shared mechanism. The ticket description and cause field disagree about the direction of timestamp substitution. The Day 20 local replay pass is an author assertion. Reviewers still asked for paired source and display fields, and ENG-125 remained To Do. Interpolated rows supply no independent matched replay. [Operational source checks](ADVERSARY-WITNESSES.md)
4. **Maintainability.** Zero isolates and a nonempty ranker conceal the three failures above. An outcome guard needs negative controls for future evidence, conflicting source statements, an unresolved account role, and no effect. The repaired view verifies dated admission and cited work. Actual effect remains open. [Validation receipt](audited-work-projection.json)

### Should-fix

1. **Business.** Query through the intended reader with the actual role and cutoff. The exact PROD-116 node exists on Day 20, while lexical evidence returned a Slack mention. The original all-node canvas does not test a successor’s ability to find decisive evidence. [Reader failure witnesses](ADVERSARY-WITNESSES.md)
2. **Commercial.** Retain contradictory wording explicitly. Retrospectives claim Ava recorded the clause and cutoff. The source page still says Ava will verify, and the final SALES-103 comment says the clause is unverified despite the ticket being Done. The signed contract remains the missing authority. [Commercial sources](ADVERSARY-WITNESSES.md)
3. **Operations.** Measure volume by capture family and utility by named work questions. Put long telemetry streams and transport metadata behind evidence references. Preserve trigger, affected time interval, raw reading identity, threshold, and result when a case uses them. [Native counts and provenance](native-census.json)

### Nice-to-have

Show topic clusters as optional discovery after presenting the work and source trail. A terminal community reflects the full archive. A date-limited view needs date-limited evidence. [Native scope receipt](audited-work-projection.json)

### Steelman alternative

Keep a small decision and acceptance register in the work tracker. Give each case one active owner, named next step, due date, governing source version, approval disposition and independent effect. It gives a successor a single lookup and makes operational gaps countable. Use the archived graph to recover cross-system context when the register and search fail. The completed paired study found no ambiguity or trace advantage and could not assess deadline effects. [Paired live results](../LIVE08-PAIRED-READOUT.md)

### Skipped rows

- No migration against Daydreamer Neo4j or rewriting of the archival Relate file. The scope was the fictional Relate archive and its readers.
- No claim of production effect, contractual approval, provider delivery telemetry, broad semantic rank improvement, or a year-scale latency benchmark. The inspected evidence does not qualify those claims.
