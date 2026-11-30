# Aster Harbor in Relate

[Open the live Knowledge graph](http://127.0.0.1:8768/#relate) and search
`SALES-108`, `ENG-124`, or `Flint Pier`. Set a day, select a node, and follow
its connected records. The center panel runs Relate’s official visualization
adapter over native database results. You can pan, zoom, and open the graph in
another tab. Graph neighborhoods show up to 55 nodes. The filter can address
all materialized source types. [Relate’s Python visualization API](https://relatedb.ai/docs/reference/api/python/#relateviz)

## What it can answer

- **What changed?** Open the original Graph tab for weight changes across
  the same checkpoints. Open Knowledge graph for evidence, actions, and owners.
- **What got passed on?** Follow SALES-108 to Ava’s departure, Teo’s recorded
  work and the Orchard Span email. The Day 17 assignment and the later
  recorded evidence remain separately dated.
- **Where did learning stop?** Follow the Flint Pier pulse to the open
  cutoff and escalation questions. Follow the meeting agreement to the
  learning candidate. Neither trace supplies authority to change terms.

[Full alignment analysis](../aster-harbor-alignment-review/ALIGNMENT.md) ·
[OrgForge verification](../aster-harbor-four-weeks/verification.json) ·
[Archived corpus](../aster-harbor-four-weeks/corpus) ·
[GITKG traversal audit](gitkg-review/REPORT.md) ·
[Nightly GITKG maintenance](nightly/README.md)

[Aster Harbor improvements and verification](../../../pilots/orgforge-four-weeks/IMPROVEMENTS.md) brings together the run, maintenance, and the next trial.

## Employee-agent follow-up

The completed run used OrgForge's native social graph. The Relate viewer
provides a retrospective evidence trace. The separate employee-agent pilot
tested PBC, role-bound observations, and a witnessed request and reply in an
isolated store. The next live trial will exercise independent model sessions,
then test nightly dreaming and pulse routing under matched inputs.
Startup receipt · Journal receipt ·
[Workflow and evidence](../../../../docs/PROJECT_SPEC.md#employee-agent-workflow-for-the-next-aster-harbor-study)


## Local artifacts

| File | Purpose |
| --- | --- |
| aster-harbor-search.rl | Enriched native graph. Includes source evidence, Jina v3 vectors, Leiden groups, and operator-only retrospective trace coding. |
| Comparison and ontology | Conceptual model, actual Daydreamer versus Relate checks, maturity, and connector guidance. |
| [Daydreamer inventory](daydreamer-inventory.json) | Complete live schema names, property types, relationship shapes, indexes, constraints, and observed MCP tool names during the read. |
| Daydreamer lookup evidence | Live exact names, document, method, decision, person and agent, temporal context, and semantic observation probes. |
| Graph verification · MCP verification · Browser verification | Independent native store readback, every day, source witnesses, eight scoped MCP read tools, and negative controls. |
| Embedding receipt · [Relate index receipt](relate-search-receipt.json) | Local Jina v3 CLS encoding, exact frozen source binding, and native cosine self-query. |
| Preflight · Pulse replay | Frozen controls and the three evidence-backed replay traces. |

Use the same local archived directory for source readback. The search corpus
excludes evaluator and operator records from the replay MCP, while the loopback
viewer serves the operator. The operator store must stay outside agent file and
Cypher access. The MCP is a replay reader with eight scoped tools. It uses a single
fictional corpus scope and recorded-date cutoffs. It does not implement tenant
principals, current grant revocation, or historical permission reconstruction.

## Rebuild and operate

Use the project’s Relate Python with version 1.2.0 for `build.py`, `enrich.py`,
`native_view.py`, and `verify.py`. Run `pulse_replay.py` with Python 3.
Use Daydreamer’s local Python for `community.py`, `embed.py`, `mcp_server.py`,
and `verify_mcp.py`. Run in that dependency order. The native viewer uses
`neo4j-viz==1.14.0` from the local `viewer-dependencies` directory.

The evidence index carries local Jina v3 passage vectors. Raw telemetry is
available as archived evidence. Graph discovery excludes periodic interpolated
metrics, terminal snapshots, and evaluator records. Leiden groups describe
the final cutoff and are unavailable in earlier replay queries.
