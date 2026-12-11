# Coherence Engine project checkpoint

This repository is the working home for the demo and research. Make new
project changes here. Use the [changelog](CHANGELOG.md) to record shipped
work and the [validation roadmap](research/VALIDATION_ROADMAP.md) to choose
the next study.

## What works

[Watch the 90-second film](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4) or select **Watch the demo** on [Home](https://juliancrespi.github.io/coherence-engine/).
The player uses the browser’s playback controls. The [film guide](docs/DEMO.md#judge-walkthrough-and-film) links each scene to the evidence and includes the [transcript](docs/DEMO.md#transcript).
The film opens on North’s deadline, visits the separate Slack and Jira case, and returns to the independent North receipt.
The workday scene shows Slack threads, Jira tickets and emails. The closing figures describe the graph for that same 20-workday archive.

Devpost confirmed submission on December 11, 2026. The entry embeds the film and links to the interactive walkthrough. Home and the README link back to the entry. [Submitted project](https://devpost.com/software/coherence-engine) · [Unlisted YouTube film](https://youtu.be/1EvjvhJgi6o)

The [North verifier](https://juliancrespi.github.io/coherence-engine/#respond) explains why each path produces its outcome. The [November 29 assessment](docs/hackathon-review/README.md) links to the submitted build and keeps its historical score below the current instructions.

The default branch contains the walkthrough source. The Pages builder, North graph builder, and optional Ask Both server live under `coherence_engine/`. Use the module commands in the README to rebuild either output. GitHub Pages serves the generated site from `gh-pages`. [Build and deployment](README.md#build-the-github-pages-export)

The [repository layout](docs/README.md#repository-layout) maps the demo commands, application modules, tests, and research artifacts. Historical study runners use the root simulator. The [Relate storage probe](docs/history/relate_probe.py) sits beside its [recorded output](docs/history/relate_probe_result.txt).

The [GitHub Pages demo](https://juliancrespi.github.io/coherence-engine/) presents the Flint Pier case and 20 workdays from the synthetic archive. North controls open verified scenario snapshots. The [hosted Neo4j Browser](https://juliancrespi.github.io/coherence-engine/#relate) runs read-only Cypher against the complete Relate archive in a browser worker. The local walkthrough reruns the controls and can serve the archive over Bolt. [Build the Pages export](README.md#build-the-github-pages-export)

The public demo follows Aster Harbor Instruments, a fictional company
with two customer sites, North and South. In the judge viewer, change the North
rename link, withhold or grant simulated Operations approval, and inspect the
independent scheduler and inbox readback. The recorded replay remains available.
The optional North Ask Both view runs a live, read-only comparison at Maya's cutoff.
The viewer passed 52 tests, the three North scenarios and strict replay of all 12 recorded calls. The Flint Pier walkthrough passed desktop and portrait browser checks.
An attended browser walkthrough also reached the Verifier receipt and
Product’s recorded Discover view. [Demo setup](README.md) ·
[Build evidence](docs/BUILD.md#north-judge-controls-mvp)

The [Relate showcase](https://juliancrespi.github.io/coherence-engine/#relate) opens on two Slack reports and a Jira recurrence. Compare their passage vectors, trace an attributed source and inspect the eight stored communities. The [GraphRAG section](https://juliancrespi.github.io/coherence-engine/#relate/graphrag) compares three retrieval methods and shows why a later Jira comment changes the answer. **Favorites → Aster Harbor questions** opens twelve editable queries. Use Jules’s records to try dragging and expanding a crowded graph. [Graph verification](docs/BUILD.md#github-pages-graph-exploration)

Home shows how one team’s work can become evidence for the next. It links to the archive and the controlled North case. Its rename preview uses two verified scenario results and keeps the full experiment independent. North opens directly from the Devpost link and shows the current step. Delivery traces the renamed job. Operations reviews the exact change. Verifier checks the scheduler and inbox. The two source passages remain accessible across the rename test. Inspecting a verified receipt unlocks Product’s recorded follow-up.

The six sections share a compact header. Each Flint Pier chapter opens on an attributed record and the responsible person. Judges can inspect the source and add its relationships to the chapter graph. Workday opens on one dated record, with the full activity log available beneath it. The Browser opens the selected Cypher query in its editor. Research leads with the paired outcomes and links the OrgForge simulation, ontology, and agent workflow to their evidence.

The Workday archive shows the complete evaluator event log by assigned day. November 24 is Day 17 and contains 54 logged events and 29 dated or linked source files. The browser labels final app exports and separates the 19 events recorded on November 25 from events recorded on November 24.

The paired evaluator follows a separate 20-business-day scenario at the
same fictional company. It reports the first point where the evidence
chain breaks and records the receiver's decision separately. Scripted
qualification verified 24 on-time and 12 late effects, two terminal
declines, and 32 negative controls without model calls.
[Research and verification](research/README.md)

## What the studies establish

Record search verified 5 of 6 effects on time in the sealed 20-day pair.
Relate plus the Coherence Pass verified 4 of 6. Three effects remain
unassessed. The receiver replay and the four-session clock-label smoke
test have separate records. Comparative benefit remains open.
[Paired study and receiver readout](research/RESULTS.md)

The packaged archive viewer verified all 20 daily checkpoints and opened
the audited business graph and stored vectors. The CEO reader passed its
read-only cutoff checks. Both historical executive briefs centered on
Tideglass. Discovery breadth remains an open question.
[Archive and viewer](research/archive/README.md) ·
[CEO readout](research/pilots/aster-harbor-ceo/README.md)

## Next work

The application record lists the submitted fields, signed-out access checks, and the project’s evaluation license. [Application record](docs/APPLICATION.md#devpost-project-record)

1. **Rehearse the North judge path with unfamiliar users.** Use the
   [judge walkthrough and expected outcomes](docs/hackathon-review/README.md#reproduce-the-north-experiment).
   Time an unaided first-time judge from setup to the receipt. Record any
   help and whether they can explain why the target disappears, who authorizes
   the repair, and what evidence closes the handoff.
   Run the [three-case check](docs/hackathon-review/verify_north_decision.py)
   from the repository root. Then verify setup on a separate machine.
2. **Test exact evidence delivery through the existing handoff.** Only one
   of four receivers opened the exact record in the clock smoke test.
   Neither labeled view was opened. Check the normal receiver path, then
   test whether the existing handoff can supply the same authorized
   record and remove a separate lookup. The offline comparison is queued.
   [Receiver protocol](research/VALIDATION_ROADMAP.md#receiver-evidence-delivery)
3. **Test executive discovery breadth.** Freeze distinct admitted
   opportunities across Commercial, Engineering, and Product. Include
   duplicate, inaccessible, and unresolved controls. Score unique
   discoveries, readiness, approvals, verified effects, and person-time
   separately. [Discovery protocol](research/VALIDATION_ROADMAP.md)

Then compare graph retrieval and the Coherence Pass in separate trials.
Hold the other mechanism fixed. Preserve the sealed scores and keep the
expected answer outside actor inputs. [Evaluation decision](docs/decisions/ADR-194-coherence-engine-evidence-evaluation.md)

The [documentation index](docs/README.md) leads to design and submission
materials. The [evidence index](research/evidence/README.md) links to the
source receipts and exact-copy or public-projection hashes.
