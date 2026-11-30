# Shared native genesis audit

This scope generates and freezes Aster Harbor's starting records once.
The original simulation database and exports stay outside the execution
scope. The shared genesis run produces no case grades or business days.

## Critical plan

- Freeze the actor inputs, runtime, source tree, provider adapter, and local
  database destination. Use a new genesis database in the dedicated Atlas
  container and an empty export directory.
- Verify signed-in ChatGPT authentication before inference. Use the same
  pinned GPT-6.2 Sol Low adapter for native planner and writer calls. Reject
  unexpected tools, missing receipts, and use beyond the declared budget.
- Run native initialization and the native genesis phase. Prevent day-loop
  or post-export execution. Keep the staging tree free of private archives,
  real accounts, evaluator data, and host tools.
- Capture native collections, initial in-memory events, exports, social
  graph, simulation state, and random state. Verify separately that both
  future arm stores reproduce the same snapshot before either launches.
- Refuse stale manifests and occupied output or database scopes. Preserve
  partial data if a failure interrupts staging or capture.

## Devil's advocate

Separate genesis calls could produce different facts and easier evidence
for one arm. A later export replay could carry choices that the starting
employees never made. The admitted path runs one native genesis on the
fictional configuration and seals its initial state before any business
day. The authored disruptions and evaluator remain in their own stores.

A fully scripted seed is a credible offline negative control, but it has
different provenance. Clear this manifest only for native shared genesis.
Separate scored arms require their own reviewed execution manifests.
