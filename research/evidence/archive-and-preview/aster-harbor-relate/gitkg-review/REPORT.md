# Aster Harbor graph traversal audit

[Follow-up: scheduled repairs and live viewer verification](../nightly/README.md)

The graph can trace a completed handoff across staffing, Jira, and email. It still makes it hard to recover the evidence behind a decision. Natural-language search can miss decisive records, and the viewer previously introduced some relationships before their first recorded appearance.

## What the graph could answer

| Question | What the traversal established |
| --- | --- |
| Did Ava's departure leave Orchard Span outreach stranded? | On Day 13, SALES-108 transferred from Ava to Teo. OrgForge assigned the send to Day 17. The outbound email became visible on recorded Day 18. Teo sent an explanation of reading age and left the signed cutoff open. Jira · [Recorded email](../../aster-harbor-four-weeks/corpus/emails/outbound/2026-11-24/teo_to_orchard_span_produce_SALES-108.eml) · Native path receipt |
| Did Engineering stop the false-Current incidents? | ENG-110 and ENG-117 closed. ENG-124 was still in review on Day 20. ENG-117 and ENG-124 both cite ENG-110 and its postmortem. The records describe different failure mechanisms. ENG-110 · ENG-117 · ENG-124 · Postmortem |
| What knowledge did Talia pick up after joining? | Sora explained original sample time and delivery time. Talia agreed to compare a replay trace with the console. In that exchange, the sensor identifier was still missing. It establishes teaching and a requested verification. Day 9 Slack |
| Who could settle the Flint Pier freshness dispute? | Jules was to check the renewal notes. Lian owned getting agreement on the escalation route. The checked records leave the signed cutoff, equality rule, and accepted escalation owner open. Engineering review · Escalation proposal · Open follow-up |
| Could an employee agent recover another agent's work? | The separate PBC store recovered Talia's role, team, and start day. The journal fixture traversed Teo's exact request to Jules's witnessed reply and back to the same work item. The original simulation made no calls to the Relate reader. PBC verification · Journal verification · Native path receipt |

The send receipt witnesses the simulated outbound action. Customer receipt and contract resolution need their own witnesses. Flint Pier's final review refers to a design document for ownership, but the linked document still requires someone to accept the role.

## Where the graph failed

### The Day slider disclosed future ties

The live Day 9 Talia neighborhood included a modeled tie to Emil. The Day 15 checkpoint records the relationship for the first time. The old projection stamped all ties on Day 0, making 30 ties eligible before their first measurement on Days 1–8 and 15 on Days 9–14.

The reader and builder use each tie's first present measurement. Across 20 checkpoints, all 100 modeled tie identities became eligible on the correct day. A fresh HTTP test exercised the regular and native Relate routes. The first audit preceded the viewer reload. The maintained viewer later
read the published generation and excluded the tested future tie.
[Reload verification](../nightly/viewer-live.json) · Live baseline capture · Checkpoint guard · Fresh viewer receipt

### Some relationships pointed to the wrong record version

Seven database email rows linked to a different version of the file at the same path. The checked Relate copy matches every retained email to its timestamp, subject, and body. It marks the seven earlier rows as sharing the export path. The original graph retains its original fingerprint. Repair receipt · Checked Relate copy

The checked copy also resolves 28 inbound-email aliases, making the database record reachable from 238 previously unresolved references. It adds the two source-declared incident recurrence links and both references to the prior postmortem. The Jira fields and incident-opening records agree. The dated control returns zero recurrences on Day 10 and only ENG-117's on Day 12. Independent source and readback checks

The original graph also has 140 unresolved department-plan references. Each identifier has a matching creation event in the ledger. Promote the plan identifier and its source-backed agenda to a traversable record. Link later work items when the source identifies the relevant plan.

### Search found relevant passages and missed decisive ones

I ran six queries through a fresh replay MCP process with lexical scoring and local Jina v3 fusion. Both approaches missed the SALES-108 ticket and its outbound email in the first eight results for the outreach question. Exact ticket lookup returned SALES-108. The targeted Talia-and-Sora question surfaced one message in each ranking. A broader handoff question surfaced none from their thread. For Flint Pier, each method returned a different decisive document. Neither placed the open ticket in the first eight. Reader trials

Exact person lookup returned zero results for Teo and Talia. The corpus interface admits source passages while keeping standalone roster identities outside its scope. The live operator graph can find both people. An agent needs a scoped way to follow an author, speaker, owner, or recipient through the specific evidence it can read.

The Day 20 SALES-108 panel returned 55 nodes. The display deprioritized 28 of them, including chronology and evidence metadata. The full panel showed the email. A focused path can surface it directly and leave the other context available on demand.

The native database contains eight terminal discovery communities. Earlier days correctly withhold that full-run index. The viewer projection omits the community nodes and 443 membership links. If the story needs topic evolution, compute it from evidence available through each checkpoint.

The Jina scorer emitted 18 arithmetic warnings on the six queries despite finite outputs. The repaired scorer returned the same ordered hits without warnings and refused an injected non-finite result. Before-and-after guard

## What I would improve first

1. **Give every work item an evidence path.** Admit exact IDs first, then follow a bounded path across recorded owners, handoffs, decisions, and receipts. In the Relate viewer, show that path before expanding adjacent dates, mentions, and observations. Keep each hop inspectable and label steps with the recorded clock. For Flint Pier, surface who has each next action and what witness would resolve it. [Relate path patterns](https://relatedb.ai/docs/reference/cypher/patterns/) · [GraphRAG local search](https://microsoft.github.io/graphrag/query/local_search/)
2. **Run nightly consolidation against that path.** Use /mem to capture attributed observations, /ontologies to assign precise meanings, and /gitkg to verify candidate links against both endpoints and dated sources. Use /learn to capture a verified lesson. Use /propagate to route it to an affected owner and record acceptance or an effect when it occurs. The recurrence and overwritten-email cases provide repeatable tests. [W3C PROV-O](https://www.w3.org/TR/prov-o/)
3. **Test actual agent coordination separately.** Bootstrap agents with PBC identity, represented person, current assignment, permissions, and graph position. Have an agent retrieve an open issue, route a request to an authorized peer, and journal the reply against the same work item. Compare continuity and dated evidence recovery with the same records and permissions. Record each agent's tool call and resulting action so the next run can show what changed.

## Coverage and receipts

The native census covered 40,369 nodes, 73,103 relationships, 1,771 embedded passages, and eight communities. The viewer projection contained 40,361 nodes and 72,660 relationships, with zero dangling relationships and zero isolated nodes. Each count measures structure. The reader trials measure whether specific questions recover their critical records.

I checked the retained corpus and all 20 checkpoints and queried the native Relate database in read-only mode. The provenance experiment wrote to the separate checked copy. The corpus-only MCP trials excluded evaluator evidence. The PBC and journal fixtures ran as separate readbacks. Live agent coordination and nightly consolidation remain untested. The local Daydreamer memory lookup returned no matching audit records. Coverage and frozen archive checks · Preflight · [Relate read-only guide](https://relatedb.ai/docs/guides/storage/read-only-and-follow/)
