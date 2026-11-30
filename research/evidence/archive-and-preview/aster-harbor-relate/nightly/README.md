# Nightly Aster Harbor GITKG HEAL

The local LaunchAgent runs at 22:15 Mac time. At login, it catches a missed
maintenance slot. A completed slot cannot publish a second batch. If the Mac
sleeps through the scheduled time, macOS defers the job until wake.
[Apple launchd scheduling](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html)

Each pass checks the admitted graph, exact source hashes, Jina index binding,
and all 20 modeled relationship snapshots. It revisits prior reference gaps on
every run. It can correct overwritten email links, resolve exact email and
department-plan identifiers, and label explicit incident recurrence and
postmortem links. A plan reference leads to the creation event with the agenda.

A run can make up to 50 verified mutations. It copies the previous generation,
applies a bounded diff, and compares the native graph with the operator
projection. It publishes one pointer after checking both surfaces against the
same inputs. A failed batch leaves the previous generation active. The full
Relate viewer reads the published generation. The corpus-only MCP keeps its
original evidence scope. [Relate read-only stores](https://relatedb.ai/docs/guides/storage/read-only-and-follow/)

A receipt records the source fingerprints, changes, unresolved references,
retrieval gaps, and any failure. The nightly pass tracks the SALES-108 search
miss and leaves Flint Pier's unverified decisions open. It requires source
evidence for each graph repair.

## Nightly Pitstop and Fix

The existing 22:15 job runs scoped Pitstop checks before repair and after
readback. It verifies the loaded launchd calendar, the active native and
projection digests, the slot receipt, and the viewer's generation and time
cutoff. An unavailable viewer gets its own health finding. A graph integrity
failure blocks publication and keeps the same incident identity on repeat
checks.

The Fix step can rebuild a damaged completion index from a verified active
generation or a completed no-change receipt. It records the precondition,
source witness, and post-check. It does not repeat the graph write. The original
receipt and graph files remain available.

Maintenance preflight ·
[Live scheduled receipt](state/runs/20261128T160801597307Z-09feff04.json) ·
[Regression and interruption tests](test-pitstop-integration.log)

## Installation verification

The first scheduled launch published 50 changes and queued another 136.
The live viewer read the published generation. A second trigger in the same
slot skipped publication. In the replay MCP, naming SALES-108 put its ticket
first in both lexical and Jina v3 search. The linked email still requires
navigation through the recorded handoff. First run ·
[Live viewer check](viewer-live.json) · Search checks

## Scope of the next trial

This job repairs deterministic issues in the archived Relate replay. The
proposed semantic Coherence Pass will use the simulation clock, propose
context-specific interpretations, and record authorized routing separately.
Keep its pre/post evidence and later agent outcomes distinct.
Daily coherence method ·
[Paired evaluation](../../aster-harbor-coherence-preview/comparison/README.md)

## Operate the pass

- [Run receipts](state/runs) record each attempt and the remaining work.
- Active generation identifies the graph the viewer reads.
- Preflight documents the publication and rollback controls.
- Functional test records bounded publication, failure handling, and a converged rerun.

From the Relate artifact directory, preview the next batch with:

```sh
local-artifact/python nightly/heal.py --dry-run
```

For a read-only health check, choose a new output file:

```sh
local-artifact/python nightly/aster_pitstop.py --output /tmp/aster-harbor-health.json
```

To inspect the scheduled job, run:

```sh
launchctl print "gui/$(id -u)/com.daydreamer.aster-harbor-gitkg"
```

The source bundle belongs to the completed Aster Harbor run. Admit a new
bundle for the next simulation or for new connector activity. The pass uses
deterministic source rules. Nightly semantic consolidation and live employee
agent routing remain separate experiments.
