# Build the Relate demonstration

**Internal working plan · North checkpoint 2026-11-25.** The handoff and Product scenes ran with Relate and a live local model. The two-minute cut uses the key-free judge replay. The live North comparison uses account-based Sol Low.

Start with a fresh Delivery agent and one Legal-to-Delivery response. Build the Product discovery on the same history and tools. Finish with a graph view that makes those steps legible to a judge. [Storyboard](DEMO.md) · [Project specification](PROJECT_SPEC.md)

Keep the verified replay for rehearsals. Use GPT-6.2 Sol Low for new OrgForge simulations and the North comparison. A live end-to-end Sol walkthrough still needs its own model-tool and simulator check. [OrgForge evaluation](../research/ORGFORGE.md) · [North checkpoint](#live-north-slice)

## Smallest credible build

| Order | Build checkpoint | Exit evidence |
| --- | --- | --- |
| 1a | Start the [first demo slice](#first-demo-slice) with the fictional handoff. Seed an isolated Relate store and run both agents through a trusted gateway. | A fresh Delivery context recovers the same agent, human, current role, and authorized unfinished work. Legal receives a distinct view. |
| 1b | Complete the slice by running one pulse through a separate human approval and a verified simulated notice. | A live walkthrough reaches the recipient receipt and the acceptance checks pass. |
| 2 | Add the Product agent on the same gateway, source adapters, and history. Deduplicate observations by source event and retain one proposal from a bounded exploration. | A copied-only control cannot substantiate the pattern. Show source lineage, compatibility uncertainty, and the proposed owner. A fresh permitted read recovers the proposal and the verified handoff lesson. |
| 3 | Present the verified run in one graph view. Package a clean setup and key-free replay. | The standalone package reruns the verified core path. The graph exposes scoped viewpoints, evidence, the simulated receipt, and the retained proposal. Chrome timed the cut at 117.05 seconds. |
| 4 | Let the user try the North decision as Maya. Add observation nodes, the Commercial Ops contract watch, and two live comparison answers. | Day 13 returns 48 hours, Day 14 returns 24, and a repeated watch run keeps one finding. Both answers render their cited source passages and measured token use. |

## Aster Harbor research build

The native OrgForge baseline, post-run Relate graph, and employee-agent
fixtures supply separate verification records. OrgForge used weighted social
ties for choices such as selecting reviewers. Its personas received context
prepared by the simulator, and some calls wrote both sides of a conversation.
The employee-agent fixture separately tested startup and a witnessed exchange
using the Relate adapter. [Run archive](../research/pilots/orgforge-four-weeks/README.md) ·
[Relate implementation](../research/RELATE-MEMORY.md) ·
[Employee-agent fixture](../research/pilots/aster-harbor-pbc/README.md)

| Order | Build checkpoint | Exit evidence |
| --- | --- | --- |
| 1 | Call PBC from the trusted runner before the model starts. Bind the journal and read tools to the same identity. | The model receives its identity and scoped context. An unusable binding makes zero model calls. |
| 2 | Wire one live request and response across two independently invoked agents. | Both sessions have their own tool receipts. A reread links their observations to the same work item and original evidence. |
| 3 | Run one bounded semantic consolidation on the simulation clock. Keep its receipts separate from the replay repair job. | Review changes against the source and record a candidate or no change. Route a verified revision through the authorized owner and retain the recipient's disposition. |
| 4 | Run the matched development comparisons. | Check next-session reuse, verified outcomes and review burden under the [validation roadmap](history/VALIDATION_ROADMAP.md#test-the-employee-agent-workflow). |

These checkpoints belong to a new research run. The [judge build](#first-demo-slice)
retains its own test and publication path.

## First demo slice

**One local walkthrough, two persistent agents, one affected job.** Maya, the incoming Delivery lead, can carry out a changed notice requirement after her predecessor leaves. The audience sees her agent recover the working relationship, receive a pulse from Legal, and turn two separate records into a verified outcome.

### What the audience sees

1. **Restart Delivery.** End the first activation and start a new model context with only a host-bound actor and the run clock. Recover the same agent, Maya as its human principal, its current assignment, and the open handoff from Relate. Show the distinct session IDs and the former lead’s attributed note under its institutional grant.
2. **Receive the pulse.** Legal reads the signed North amendment and publishes a pulse. Relate resolves Delivery’s active responsibility and stores the pulse for that recipient. Delivery reads it in its fresh context and consults the original dependency note and the later scheduler rename record. The live agent proposes one job and cites both sources.
3. **Approve and verify.** The Operations owner approves the exact target, rule revision, and change. The simulator applies it, then processes one critical finding. An independent read shows North’s job at 24 hours, South’s job at 48 hours, the routine schedules, and the notice in the intended inbox.

### Smallest build and fixture

Use a terminal walkthrough, one local process with the pinned Relate store, and two separately scoped tool-using contexts. Confirm one local or account-based model path first. Keep the versioned synthetic source records behind the gateway. Give the two agents no verifier data or earlier chat transcript.

Start both sites at 48 hours. Record the North-only 24-hour amendment after its effective date. Keep an unsigned wider amendment available as a conflicting claim. Store the original note’s obligation-to-component mapping and the later record’s component-to-job mapping. Relate assembles the permitted path during the run. Keep the expected resolved target in the independent verifier.

Bind the model’s tools to its actor outside the prompt. Recheck authority and the accepted revision before dispatch. Commit the approved change and its pending marker together. Give the simulated scheduler and inbox their own readable state. Derive the receipt from the committed job configuration and the simulated clock.

### Acceptance and stopping point

- **Continuity.** The two sessions have distinct session IDs and return the same durable agent and human. The successor gets the institutionally granted note. The ended assignment and a restricted path yield no unauthorized context or metadata.
- **Grounded coordination.** The signed, recorded amendment creates one pulse for the active Delivery agent. Delivery sees and cites both premises. If either is withheld, the run yields no actionable target and makes no downstream change. The late-amendment check distinguishes what was known then from what later applied retrospectively.
- **Authority and outcome.** Deny a commit from Delivery and check for side effects. With Operations approval, confirm the right job, unchanged sibling and routine schedules, intended recipient, and elapsed time of at most 24 hours. Keep the incident open if the receipt cannot be verified.

The first reviewable result is one live synthetic trace with the restart, accepted evidence, pulse, approval, and independent receipt. Before entry, run the delivery-before-acknowledgment restart check. The receiver records the effect ID with its update and reconciliation checks that record before retrying. Product discovery, the graph interface, and judge packaging follow in their own checkpoints.

For judge replay, save the actual model turns and tool calls against the fixture version. Repeat the graph reads and effects against a fresh store. Label the recorded model steps and report any trace mismatch.

### Run the terminal walkthrough

Run from this directory with the Relate virtual environment. The walkthrough uses fictional records, a fresh embedded graph, and a separate SQLite scheduler and inbox. The host sequences the stages. The live model supplies the tool requests and their arguments. Operations approval remains a separate terminal input. [Walkthrough source](../demo.py) · [Gateway and simulator](../demo_store.py)

Run `.venv/bin/python -B judge_replay.py` to verify the recorded walkthrough without starting a model. To exercise the controls interactively, run `.venv/bin/python -B demo.py --scripted --discover` and review the separate Operations approval prompt. Add `--withhold handoff-note` or `--withhold scheduler-change` to exercise the handoff controls.

Run the test suites with `.venv/bin/python -B -m unittest -v tests.test_demo tests.test_discovery tests.test_judge_replay tests.test_relate_compatibility`. The tests cover the simulator, exact approval, evidence boundaries, replay, and reopening before acknowledgment. [Handoff tests](../tests/test_demo.py) · [Discovery tests](../tests/test_discovery.py) · [Replay tests](../tests/test_judge_replay.py)

The recorded live tool probe passed with the original local model. The run delivered one simulated North notice after 24 hours and left South and the routine schedules intact. Two fresh live controls each withheld one source. Both stopped before proposal and left the simulator unchanged.

### Product discovery

After the verified handoff, Noor’s Product agent reads the same company from a fresh context. A Delivery shift note and a later Customer Success ticket describe two separate gaps in acknowledgment visibility. A forwarded copy shares the shift note’s originating event. Relate also returns an existing pilot alert for the same workflow. [Discovery source](../coherence_engine/demo_discovery.py)

In the live run, the agent saved one proposed North trial for Noor and asked whether North’s connector supports the pilot. A fresh authorized read recovered the proposal, its three sources, and the verified handoff. The trial awaits Product review, and the scheduler and inbox stayed unchanged throughout discovery.

Add `--copied-only` to `--discover` to withhold the independent Customer Success ticket. In the live control, Product saw the Delivery note and its forward, counted one originating event, and saved zero trial proposals.

### Original judge replay and graph viewer

Run `.venv/bin/python -B judge_replay.py --serve`, then open [the local graph](http://127.0.0.1:8765). The command verifies the replay before it starts the loopback server. Omit `--serve` for terminal verification. [Stand-alone setup](history/README.md) · [Viewer design](DESIGN.md)

The judge replay reproduced 12 model tool requests against a fresh Relate store and simulator. It checked the actor and session order, exact approvals, reads, and effects. A replay mismatch stops startup. In the browser, select Remember, Respond, or Discover, then inspect graph nodes. Respond offers Delivery, Legal, and Verifier views. [Recorded live run](../fixtures/live-walkthrough.json)

## Live North slice

In the original development copy, the server built a disposable Relate store and ran the watch on the two fixture days during startup. The public North server opens the packaged graph read-only. Use the [public setup](https://github.com/JulianCrespi/coherence-engine#try-ask-both-as-maya) for the standalone app.

`coherence_engine/north_memory.py` stores attributed observations with typed dates, day links, and versioned source locators. The watch records its routine, Commercial Ops agent, scheduled time, surfaced observation, and recipient. It keeps the 48-hour record and links the North replacement to it.

The browser verified 48 hours on Day 13 and 24 on Day 14. The signed amendment applies from Day 10. The scheduled observation and notification become visible on Day 14. For a Day 12 effective date, the tests return 48 or 24 hours depending on whether the knowledge cutoff is Day 13 or 14. [Observation and watch code](../coherence_engine/north_memory.py) · [North tests](../tests/test_north_ask.py)

`coherence_engine/north_ask.py` binds Maya outside the model. Both fresh Sol Low calls receive the same question, role, cutoff, and source packet. The connected call also receives the scoped rule, dependency path, observations, and watch activity. The interface displays the model's answer, citations, and token counts.

| Day 14 browser run | Observed response | Input / output tokens | Elapsed |
| --- | --- | ---: | ---: |
| Sources only | 24 hours from Day 10, `notify-8`, Stan in Operations | 18,032 / 134 | 7.1 s |
| Sources + Relate | Same decision facts, plus the recording day and unchanged South and monthly terms | 18,666 / 142 | 8.1 s |

Both answers distinguished recommending a job update from executing it. The source packet contained the South and monthly terms for both arms. This single pair verifies the interaction. Comparative benefit and repeated-run cost remain open. [Validation roadmap](history/VALIDATION_ROADMAP.md)

```sh
.venv/bin/python -B -m unittest -q test_north_ask test_demo test_discovery test_judge_replay test_relate_compatibility
```

All 26 checks passed. The four North tests cover both clocks, repeated scheduling, evidence visibility, and model packet parity. Approvals and the simulated inbox receipt run through the judge replay.

### North Judge Controls MVP

The North viewer runs three deterministic cases through the existing Relate
gateway and SQLite simulator. Each browser control creates a disposable store.
The Delivery view reads both authorized passages through its gateway.
Operations approves the exact North proposal. Verifier reads the separate
scheduler and inbox results produced by the approved execution.

On December 4, the local candidate passed 33 unit tests, the three-case North
check, and strict replay of all 12 recorded calls. Desktop Chrome exercised
disconnect, restore, withheld and granted approval, Verifier, and reset.
It also checked duplicate approval, direct navigation, delayed responses,
and a forced HTTP failure. A 390px viewport displayed both passages without
horizontal overflow.

On December 5, an attended walkthrough confirmed the North inbox received
`notify-8` after 24 hours. South stayed at 48 hours, and both monthly jobs stayed
at 720 hours. After Verifier, Discover displayed the recorded Product view.
Product showed the verified handoff and a pending one-site acknowledgment
alert trial with the connector question still open.

The next check is whether an unfamiliar judge reaches the receipt unaided in
under five minutes on a second machine. The operations were synthetic.
Comparative retrieval benefit remains unmeasured by this experiment.
[Run the walkthrough](../README.md#run-the-judge-walkthrough) ·
[Three-case check](hackathon-review/verify_north_decision.py)

### Standalone hackathon package

The [public repository](https://github.com/JulianCrespi/coherence-engine) uses single-file mode and includes [`data/north.rl`](https://github.com/JulianCrespi/coherence-engine/blob/main/data/north.rl). The North viewer opens that file read-only. The judge replay uses a separate fresh single-file store. The selected local checkout is `/Users/coherence-engine`.

The packaged build passed 27 tests, including a check that the saved graph matches a fresh fixture at both Maya cutoffs. Both local viewers responded, and the judge replay reproduced all 12 recorded tool calls. An anonymous clone passed the same tests and replay. GitHub reports the repository as public with the `relate` topic.

The 2026-11-26 checkout check reran all 27 tests and the 12-call replay at `3b0877c` and again for the public documentation commit [`91dadea`](https://github.com/JulianCrespi/coherence-engine/commit/91dadea54b4275d7577506355df49b38ed3f9c39). GitHub reports the proprietary [evaluation license](https://github.com/JulianCrespi/coherence-engine/blob/main/LICENSE) as **Other**. The live comparison result and timed rehearsal come from their earlier runs.

## Architecture decision to route through ADR Forge

**Proposed scope for founder review.** Choose where authorization and serialization live for the demo’s shared Relate store. The initial experiment uses one embedded owner process and a trusted gateway. Agent sessions reason independently and communicate through graph-backed pulses.

The owner-process design minimizes moving parts and keeps policy checks close to the queries. A single served-store deployment behind the gateway gives clearer process isolation and a more flexible client boundary, with additional service configuration and recovery work. Per-role synchronized projections offer stronger store separation and offline operation, with more synchronization, revocation, and freshness work.

The [existing review](goldfish_review_report.md), current Relate documentation, the local QMD search for prior designs, and the storage rerun ground the proposal. Use the first slice to verify the actor boundary and fresh-session readback. Use the entry checks to test replay and receiver recovery. Before promoting an authority placement or deployment shape beyond the disposable prototype, take this question through `/adr-forge` with those receipts and the founder checkpoint. This pass records the candidate and scope handoff. A numbered ADR and its review remain pending.

## Evidence in hand

The [original probe receipt](history/relate_probe_result.txt) reproduced on November 24 with `relate-db` 1.2.0, Python 3.14.4, and macOS arm64. The existing local wheel matched the [published PyPI checksum](https://pypi.org/project/relate-db/1.2.0/). The run used that reviewed release in a disposable store.

The seed contained two paths and returned only the permitted one. After a child exited before commit, reopen returned the 48-hour rule and no pending marker. After a committed exit, reopen returned the 24-hour rule, the historical 48-hour rule, and one pending marker. This checks one scoped query and two process-exit boundaries. Principal authentication, revocation, delivery, receiver deduplication, agent decisions, and power-loss behavior remain untested. [Probe source](history/relate_probe.py)

The documented process model permits one writer process per persistent store. Relate documents authentication for serving interfaces and places application authorization outside the embedded engine. Prototype only the operations used in the storyboard against the pinned binding. [Process and query limitations](https://relatedb.ai/docs/reference/limitations/) · [Security model](https://relatedb.ai/docs/reference/security/) · [Python API](https://relatedb.ai/docs/reference/api/python/)

### Run the compatibility checks

Run these commands from the repository root. The project uses the embedded Python binding.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'relate-db==1.2.0'
.venv/bin/python -B -m unittest -v tests.test_relate_compatibility
.venv/bin/python -B docs/history/relate_probe.py
```

All seven [compatibility tests](../tests/test_relate_compatibility.py) passed on macOS arm64 with Python 3.14.4. The installed binding also reproduced the historical recovery receipt byte for byte. The fresh download failed due to DNS in the sandbox. Installation used the previously downloaded PyPI wheel after checksum verification.

The tests exercise persisted agent context, scoped dependency paths, separate effective and recorded dates, and repeated publication of one pulse. A second writable open failed, and the connection rejected calls from another thread. The prototype gateway must keep its connection on the owning thread. These fixtures leave actual principal authentication, live model calls, simulator effects, and receiver deduplication open.

## Time and entry requirements

Use the earlier 40 focused builder-hour estimate as a ceiling for planning. Availability remains unconfirmed. Allocate 10 hours for identity and the model check by November 26. Allow 14 hours for response and recovery by December 2 and 10 hours for discovery and the interface by December 7. Reserve six hours on December 8–10 for clean setup, capture, and rehearsal. If the response slips past December 2, reduce visual polish first and keep the discovery beat. Keep spend and external side effects outside this plan.

The official rules and Neo4j announcement were checked on November 24. The submission closes **Friday, December 11, 2026, at 6 p.m. PST / 11 p.m. Santiago**. The project must start in the November 11–December 11 contest window and use Relate meaningfully. Individuals or teams of up to four must meet the age, location, and affiliation rules. Keep a dated account of new work. Disclose reused code, third-party tools, and significant AI assistance, and verify reuse rights. The official rules control where announcement shorthand differs. [Devpost rules §§1–4](https://relate.devpost.com/rules) · [Neo4j announcement](https://neo4j.com/blog/graph-database/announcing-the-relate-by-neo4j-hackathon-2026-build-ai-agents-on-an-embedded-graph-database/)

The Coherence Engine public repository hosts the Aster Harbor Instruments demo and research. At authorized publication it must be public on GitHub with the `relate` topic through the winner announcement. Include setup instructions, the capability and AI-use disclosures, and an accessible video of up to two minutes or a working demo link. Use synthetic data and rights-cleared assets. Exclude employer material, private Daydreamer records, credentials, review notes, and agent-visible evaluator answers. Recheck the rules and entrant eligibility before registration or release. [Devpost rules §§2–5 and 8](https://relate.devpost.com/rules)

## Continuation

Start a fresh session with the [project handoff](../HANDOFF.md). Use the live North comparison for questions and the replay for the complete approval and delivery story.

The [rehearsed cut](DEMO.md) keeps both Respond records, separate Operations approval, the simulated inbox receipt, and Product discovery. The uncoached Codex viewer recalled the pending trial but omitted that Product also recovered the verified handoff. The viewer examined six captioned shots. For the next cut, show the recovered handoff and pending proposal as separate readback results. Human-viewer rehearsal and the founder’s submission decision remain open.

Use the [ADR Forge scope](#architecture-decision-to-route-through-adr-forge) before promoting the shared-store prototype’s architecture.

## Judge viewer and daily archive

In Respond, remove the scheduler rename from the Relate graph and inspect the two source passages. Restore the relationship, withhold or grant Operations approval, and inspect the independent North inbox. Delivery can display the parameterized Cypher used to resolve the job.

The calendar opens one attributed excerpt for each of the 20 business days in the separate OrgForge archive. Selecting a day calls the existing employee startup reader against the packaged read-only Relate graph. The reader resolves the agent’s owner and active assignment at that day’s cutoff.

From the project root, verify all 20 excerpts, dates, authors, and assignments:

```sh
.venv/bin/python -B docs/hackathon-review/verify_organization_archive.py
```

The redesign passed 34 unit tests, all three North controls, and the strict 12-call replay. An automated Chrome walkthrough at 1440px and 390px exercised all 20 roster lookups, withheld approval, the verified receipt, and the gated Product replay. An unaided first-time judge and a second machine remain outstanding.

## GraphRAG example

The [worked answer](https://juliancrespi.github.io/coherence-engine/#relate/graphrag) uses recorded search results from the four-week simulation. The static page makes no model call. Its links open executable evidence queries in Neo4j Browser.

1. **Vector search** ranks other passages against the stored Jina v3 vector for Imani’s November 9 report. Relate returns six candidates including the seed. The page shows the first three other matches.
2. **Local search** puts the exact Jira description first. The [archive reader](../research/archive/reader/memory.py#L204-L224) combines lexical and semantic rankings by reciprocal rank fusion with a constant of 20. The counts compare lexical matches before limiting results. A separate traversal retrieves the latest authored comment and its source.
3. **Global search** ranks [Leiden groups](../research/archive/reader/memory.py#L226-L251) by matching passages. The reader withholds all groups on days 1–19. On day 20, HarborQueue has 18 matches and Project Tideglass has two. One additional lexical match comes from a Datadog alert outside the community index.

The global Cypher example reproduces those day-20 counts for ENG-124 using stored memberships and cited passages. The global reader searches its own passage index. The example makes no claim of equivalence for other terms or cutoffs.

Run `.venv/bin/python -B -m coherence_engine.retrieval_showcase --check` to reproduce the [fixture](../fixtures/relate-retrieval.json) against the pinned archive. Omit `--check` to rebuild it. The export checks the archived generation and source hashes. It displays excerpts only from the incidents and standup channels and ENG-124. It includes the alert’s source reference to explain the count difference.

## GitHub Pages graph exploration

The official Neo4j Browser 2025.8.0 queries a read-only Relate 1.5.0 WebAssembly worker on GitHub Pages. The export clones the SHA-verified synthetic archive through Relate. It packages the clone as compressed snapshot slots and opens those slots in memory. Both the Browser UI and its Bolt workers share the same Relate instance inside the tab.

The worker caps a returned result at 1,000 rows. An unresponsive query can require reloading the tab. The local Bolt route and the hosted North scenario replay use their existing runtimes. [Build the export](../README.md#build-the-github-pages-export)

For release verification, launch the public graph from a new browser profile. Run the recurrence starter. Verify that the November 9 and 25 reports point to ENG-110 and ENG-124 respectively. Confirm that ENG-124 declares a recurrence of ENG-110. Enter a custom count query and check 40,369 nodes and 73,189 relationships. Exercise a path query and a refused write. Verify that no query opens a remote Bolt connection.

Use **Favorites → Aster Harbor questions** to repeat the same twelve queries over Pages and local Bolt. Personal favorites and edits survive reload. Use the question about Jules for the dense graph test. A 102-pixel drag in its 61-node result moved all 60 neighbors in the upstream Browser. With the project’s drag handler, each neighbor retained its screen position. The source patch ships beside the Browser source in the Pages export.

The opening query ranks passages before it tests for a Jira recurrence. The stored Jina v3 vectors have 256 coordinates each. The strips use a shared scale, with hue for sign and brightness for magnitude. Drag the marker or use the arrow keys to compare coordinates. The index returns 0.9867 for the pair. Raw cosine similarity is 0.9733.

The graph overview counts distinct node kinds, edge types and community members in the verified archive. Leiden grouped 435 work records and eight concepts after day 20. Relate reads the stored memberships by community ID because three groups share a name. The chart labels those groups by their contents. Each dot represents a record and each diamond represents a concept. Positions within a group carry no distance information. [Graph derivation](../research/evidence/archive-and-preview/aster-harbor-relate/README.md) · [Ontology](../research/RELATE-MEMORY.md#ontology-and-knowledge-factory)

Browser supplies the editor, result views, Favorites, history, graph controls and exports. Relate supplies Cypher execution. On Pages, the archive adapter targets a read-only snapshot. Neo4j server administration and extensions depend on their own backend. Relate also offers a WebAssembly playground and documents a Bolt connection for Neo4j Browser. [Neo4j Browser manual](https://neo4j.com/docs/browser/legacy/visual-tour/) · [Relate integration](https://neo4j.com/labs/genai-ecosystem/relate/) · [Relate playground](https://neo4j.com/developer/relatedb/)

To check either workbench, run these scripts against the walkthrough URL with `playwright-core` available to Node. The database check opens real `EXPLAIN` and `PROFILE` plans, inspects Relate’s estimates and counters, then runs an ordinary query.

```sh
node tests/browser/verify_archive_questions.cjs "$WALKTHROUGH_URL"
node tests/browser/verify_graph_drag.cjs "$WALKTHROUGH_URL"
node tests/browser/verify_archive_databases.cjs "$WALKTHROUGH_URL"
```

## Judge-first Home

Home introduces the knowledge factory through a handoff. Select **Watch the demo** to open the [captioned film](DEMO.md#judge-walkthrough-and-film) without leaving Home. The viewer loads the MP4 on demand. Use the browser’s playback controls to move through the film. Closing the player pauses the film. Reopening it resumes the same scene.

Both the local server and Pages export use `viewer/video/coherence-engine.mp4`. Keep the public path `video/coherence-engine.mp4` stable when updating the film. Keep the timestamps in the film guide and the transcript in sync with the video. Verify the published file against the approved export.

Visitors can also open the 20-workday archive or try the controlled North experiment. Respond shows the two Delivery source passages, the rename relationship, and the resolved job beside the control. Use the graph to inspect the relationship. Expand **Switch viewpoint (optional)** to explore roles independently. The route runs scripted controls in fresh local stores. GitHub Pages reads the verified scenario snapshots. A clean macOS checkout with a new Python 3.14 environment passed the recorded replay and reached the simulated inbox in Chrome. The first-time human rehearsal and second-machine check remain open.

For a walkthrough check, start at Home in a fresh browser session. Toggle the rename link and confirm that `notify-8` disappears and returns. Follow **Try the North experiment**, then the primary buttons under **Trace the North decision**. Confirm that only one approval control appears. After **Inspect North receipt**, check that Verifier opens, focus lands on **North inbox receipt**, and `north-customer-inbox` received `notify-8` after 24 hours. In a second fresh session, select **Withhold approval** after Operations review. Check the active scenario, the independent empty-inbox readback, and zero receipts in **Decision impact**.

Run the browser check against the full Pages export with the archive enabled. Use a server that returns HTTP 206 for single byte ranges. A server that ignores ranges can play the opening but fail to seek. Use Chrome with H.264 and AAC support.

The check covers on-demand playback, seeking, resume, dismissal and focus on desktop and phone layouts. It checks the explanations for an unresolved job and withheld approval, the approved receipt, and the hosted Browser’s startup.

```sh
browser_tools=$(mktemp -d)
npm install --prefix "$browser_tools" playwright-core
export CHROME_PATH="/path/to/chrome"
export WALKTHROUGH_URL="https://juliancrespi.github.io/coherence-engine/"
NODE_PATH="$browser_tools/node_modules" node tests/browser/verify_judge_pages.cjs "$WALKTHROUGH_URL"
```

For a local export, set `WALKTHROUGH_URL` to its server address. Add `--north-only` after the URL to check the three North outcomes against the local judge server or the hosted site. The full Browser check holds the archive worker until it sees an inert editor, then releases it and runs the starter query.

When a release changes the walkthrough markup or its dependent assets, update the version query on each changed script and stylesheet. Reload GitHub Pages in a browser that loaded the previous release. Confirm the walkthrough initializes and rerun the receipt path.

## Project Home metrics

The Home snapshot and local API derive the same counts. The workday reader counts events assigned to the 20-day calendar and counts each source file once. The startup graph supplies employee and agent counts across the run. Native Relate queries count the full archive’s nodes, relationships, observations, embedded passages, and stored community summaries.

The research walkthrough opens on Connect and follows Tideglass through Capture, Connect, Reason, and Discover. Its graph shows two of the verified source-version links for the Night 12 review. Use the linked receipts to verify the original Jira input, overnight note, and Day 13 search and rejected reply.

North’s receipt card shows the verified simulated delivery. Research reports the 35 of 37 overnight retrieval result with the two cases that had no later employee session. It also reports the separate replay of three selected historical declines and the six-effect comparison with its unassessed outcomes. The [Tideglass and Whitecap follow-up excerpts](../research/evidence/paired-development/aster-harbor-full-loop/LIVE08-FOLLOW-UP-EXCERPTS.md) show where retrieval and action diverged.
