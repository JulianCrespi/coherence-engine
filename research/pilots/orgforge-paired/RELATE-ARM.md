# Isolated Relate arm

The paired treatment reads versioned records from a dedicated native Relate
file. It resolves the frozen employee assignment at each simulated cutoff.
The day-close review records a candidate or no-change disposition and
reopens the graph to verify the same record scope and witnesses.

Pass the shared PBC roster and the trusted mapping of simulated work keys
to current owners. Initialize an empty treatment path with `initialize()`.
Ingest normalized source versions with `ingest(records)`. The native
controller supplies the employee name, cutoff, and optional lexical
query to `read()`. For this study, both the effective and recorded timestamps
must fall at or before the evidence cutoff. Pass only the returned records.
For historical evidence, pass an earlier `known_by` time. The controller
still supplies the current simulation cutoff for assignment admission.

For day close, call `day_close(day, cutoff, scopes, adjudicate)`. A scope
names the simulated work, its authorized owner, and the source IDs to
review. An injected callback receives the active assignment, work key,
cutoff, and permitted versions. It can propose a candidate with exact
quotes or record no change. A candidate does not grant approval or prove
a downstream effect. An eligible fresh session can retrieve it with
`read_reviews()`.

## Offline preflight

The archival nightly job does not admit fresh runtime evidence. The two-day
qualification uses three authored records and one fixed work item. This
adapter exercises treatment capture and day-close reuse for declared work
using the same authorities and clocks as the paired controller.

- Use a new temporary Relate file and an explicit fixture roster. Admit
  frozen Jira and Slack sources. Exclude evaluator and unrecognized records.
- Query a cutoff with a late source and a restricted source that would
  outrank the eligible hit. Refuse unknown, departed, and pre-hire identities.
- Exclude a record whose effective time falls after the cutoff. Read that
  exact version with both source clocks after it becomes effective.
- Refuse a departed identity at the current cutoff, including when the query
  requests a historical record from its former assignment.
- Check exact repeated ingestion and block a conflicting version. Retain
  source hashes and two clocks after an independent file reopen.
- Challenge fabricated spans, an assignment mismatch, collapsed meanings,
  and a claimed approval. Confirm that a repeated slot invokes no callback.
- Remove native witness edges in a disposable fixture. Expect independent
  verification to report failure. Exercise no change without a candidate.
- Replay the frozen source schedule through 20 native Relate slots with a
  deterministic no-change callback. Check source visibility at each cutoff
  and repeat the final slot without invoking the callback.

A scripted comparison can reveal the same controls through a flat register.
These tests verify native Relate persistence, access, and candidate lineage.
They do not estimate a graph benefit or exercise a live model, viewer, or
external effect. Exact spans permit semantic review of the proposed meanings.
