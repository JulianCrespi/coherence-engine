# Native paired world

Run native Genesis once in an isolated staging database. Seal its Mongo
documents and indexes, in-memory event history, export tree, social graph,
initial simulator state, and Python random state. Restore the same snapshot
into both empty arm stores before constructing their native world.

## Offline test audit

The fixture uses scripted collaborators with the pinned upstream daily loop.
It sends zero model requests. The actor-independent schedule and source scope
are declared before any run. Verify the following failure modes in addition
to the successful restore and 20-day run.

- A manifest or snapshot changes after capture.
- A partial or unrelated database receives a restore.
- A staged arm starts with a different social graph.
- A copied business calendar or disruption omits or delays evidence.
- The planner returns no plan. The runner preserves the partial attempt.
- The previous checkpoint predates day-close writes or binds a later cutoff.
- Global incident randomness generates extra exogenous inputs.

A full database clone alone would preserve native collection values.
The simulation also reads in-memory history and initial export artifacts.
The snapshot captures these surfaces and verifies each side of the restore.

## Run the stage

Call `require_new_database` before constructing native Memory.
The constructor creates empty collections. In the Genesis subprocess, call
both native `genesis.initialize` and `OrgForgeSimulation.genesis_phase`.
Then call `capture_genesis` and retain its manifest digest.

In each arm subprocess, restore into a distinct database and export folder.
Construct the native simulation, verify it with `verify_initial_world`, and
call its staged `daily_cycle` after `install_schedule`. The verified native
loop uses the configured planner and writers. It records the shared cutoffs
and preserves each arm's native summary clock. `verify_native` reconciles
the complete business calendar, staffing, disruption witnesses, and closes.

Call `require_search_ready` before starting either arm. Atlas can report an
index as ready while its first query still omits persisted records. The
guard compares the full indexed row count with the frozen source population
for the Confluence and event indexes.

The staged flow saves each checkpoint after native day-close work. Each
paired close binds that checkpoint and native day summary to the common
Santiago cutoff. Records with a simulated timestamp past the common cutoff
remain in native evidence for later assessment.

Frozen disruption records live in a dedicated native collection. The
native ledger carries an ID and digest witness. The launcher's common
scoped adapter exposes each admitted record to its authorized audience as
of the applicable simulated time. The overlay replaces automatic incidents
derived from planner theme or random draws. An explicitly scheduled fault
can call the existing native incident path. Activity-driven customer
responses and all participant choices remain endogenous.

## Isolated Atlas runtime

The former loopback port timed out. The guest listener forwarded to a stopped
container. The new port `27031` uses a separate container and volumes from
the cached Atlas Local image. The archive container stayed stopped.
[Runtime receipts](../../evidence/paired-development/aster-harbor-paired-native/runtime-readiness.json)

The real Atlas fixture recreated both native databases from one sealed
synthetic snapshot. It checked BSON types, export bytes, event history,
native social graph, both index populations, and a Confluence search.
The fixture ran with zero model calls.
[Atlas fixture receipt](../../evidence/paired-development/aster-harbor-paired-native/native-world-atlas.json)

## Native Genesis finalization

The live Genesis readback found two constructor differences. Confluence
finalization increments the artifact count and primes the simulator clock.
Restore those fields in place because the native clock and writers hold
references to the same state. Verify the social graph, stress, and other
state fields before admitting the arm.

The native registry seeds Confluence IDs from the generic artifact
collection. Genesis writes its pages into the dedicated collection.
Restore the exact registered IDs from the sealed pages to preserve
the next native allocations. The independent native readback verified
`CONF-ENG-003` and `CONF-MKT-003` as the next IDs.
[Observed constructor differences](../../evidence/paired-development/aster-harbor-paired-native/genesis-native-delta.json) ·
[Native restore verification](../../evidence/paired-development/aster-harbor-paired-native/genesis-native-restore-verification.json)
