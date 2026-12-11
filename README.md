# Coherence Engine

**One team’s work becomes evidence for the next.**

Coherence Engine is a prototype **knowledge factory for people and AI agents**, built on [Relate](https://relatedb.ai/) by [Neo4j](https://neo4j.com/).
A decision might start in Gmail, change in Slack, and end up in Jira.
Relate connects the records in a shared graph. The next team can see who decided what, when it changed, and which sources support the decision.

**[Watch the demo · 1:30](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4)** · [Read the transcript](docs/DEMO.md#transcript) · [Try it in your browser](https://juliancrespi.github.io/coherence-engine/) · [Run locally](#run-the-judge-walkthrough) · [Hackathon project on Devpost](https://devpost.com/software/coherence-engine)

## Use case

A customer site called North needs a critical sensor notice within **24 hours**. The scheduler still allows **48**.
Maya has taken over Delivery at Aster Harbor Instruments, a fictional sensor maker. She needs to change the right job without affecting another customer.

### Verify one decision at North

[Try the North experiment](https://juliancrespi.github.io/coherence-engine/#respond). Ari’s handoff names the component that sends notices. A later Operations record links it to a renamed scheduler job.
Follow the link between the two records, then disconnect it. Maya’s agent can still read both, but it can no longer identify the job.

Restore the link and withhold approval. North’s simulated inbox stays empty.
Approve the exact repair as Operations. A separate inbox check confirms delivery at 24 hours. South’s schedule stays at 48.
[Reproduce all three outcomes](#run-the-north-notice-test)

[![Watch the 90-second demo. The illustration shows how Relate connects records so people and agents can use them across teams.](docs/assets/coherence-engine-hero.png)](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4)

### Explore 20 simulated workdays

In a separate archive, old sensor readings look fresh again. Where did the team see this before?

[Trace two Slack reports in Relate](https://juliancrespi.github.io/coherence-engine/#relate). Vector search finds a similar report.
Jira explicitly links the later incident, `ENG-124`, to `ENG-110`.
The team can start with [Imani’s earlier diagnosis](fixtures/relate-retrieval.json#L86-L96).
The console measured age from the time a reading arrived. That made an old reading look new after a network outage.

[Browse the workday archive](https://juliancrespi.github.io/coherence-engine/#daybook). OrgForge simulated 14 employees and their agents working across 10 apps at Aster Harbor.
The people, records, and business systems in both examples are fictional.

## How it uses Relate

At North, a signed amendment sets the deadline. Maya’s agent has permission to read Ari’s handoff, which names `north-critical`.
A Cypher query follows the `REVISED_BY` relationship to the scheduler change that names `notify-8`.
That connection lets Maya’s agent propose a specific repair. Only Operations can authorize it.

| What you open | What runs |
| --- | --- |
| [North experiment](https://juliancrespi.github.io/coherence-engine/#respond) | GitHub Pages displays verified scenario snapshots for each choice. |
| [Local walkthrough](#run-the-judge-walkthrough) | Each choice reruns the case in fresh Relate and SQLite stores. A separate check reads the scheduler and recipient inbox. |
| [Archive explorer](https://juliancrespi.github.io/coherence-engine/#relate) | Your browser runs live, read-only Cypher against the workday archive with Relate WebAssembly. |

**Relate mode** · Single file. You can reopen the [packaged North graph](data/north.rl) locally without a database server. [Inspect the graph](#where-the-data-lives)

## Setup and run

### Run the judge walkthrough

Install Git and Python 3.14. The commands use a macOS or Linux shell and install `relate-db==1.2.0`. The walkthrough requires no API key, model account, or model weights.

```sh
git clone https://github.com/JulianCrespi/coherence-engine.git
cd coherence-engine
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B judge_replay.py --serve
```

Open the [local judge viewer](http://127.0.0.1:8765/#respond). If port 8765 is busy, add `--port 0` and open the printed URL, then select **North experiment**. Keep the server running during the walkthrough. If the viewer displays **Failed to fetch**, restart the server and reopen its URL.

### Run the North notice test

1. Select **Disconnect rename**. Both source records stay visible. The job becomes unresolved and the proposal disappears. **View the Cypher lookup** shows the traversal.
2. Select **Restore rename**, then **Review as Operations**. Check the proposed job and deadline. Select **Withhold approval**. The proposal remains, the inbox stays empty, and North’s schedule stays at 48 hours.
3. Select **Return to decision**, then **Approve notify-8 at 24h**.
4. Select **Inspect North receipt**. The independent receipt confirms that `north-customer-inbox` received the simulated notice from `notify-8` after 24 hours. South stays at 48 hours.

**Restart experiment** restores the pending proposal and original schedule. The local approval run includes independent scheduler and inbox readback. The **Verifier** displays those results.

**Remember** and **Discover** rerun the effects of the recorded model requests. **Respond** uses scripted tool calls for the North experiment. The [film guide](docs/DEMO.md#judge-walkthrough-and-film) maps each scene to the evidence you can inspect.

## Where the data lives

The [saved North graph](data/north.rl) contains the temporal observations, versioned evidence, and Commercial Ops notification behind the handoff. To inspect the packaged graph locally, open the [read-only North comparison](#try-ask-both-as-maya). To query the separate workday archive, open the [hosted graph explorer](https://juliancrespi.github.io/coherence-engine/#relate).

## Explore the casebook

Open the [Flint Pier story](https://juliancrespi.github.io/coherence-engine/#story). Follow Jules through five dated chapters, from a delayed temperature reading to the team responsible for the next escalation.

Each chapter opens on the source and the person taking the next action. Expand **Inspect the records and graph** to read additional app records and trace their links. The last chapter distinguishes temporary coverage, agreed ownership, and work awaiting publication.

### Open the full graph in Neo4j Browser

1. Open the [Relate showcase](https://juliancrespi.github.io/coherence-engine/#relate). Select **Trace it in Neo4j Browser**, then **Run**.
2. Select **Graph** to see four nodes and three relationships. Each Slack report points to a Jira ticket. ENG-124 points back to ENG-110.
3. Select **Table** to see both ticket IDs and the vector index score of 0.9867. The query ranks passages before it checks the Jira link.

Compare the two 256-dimensional vectors and follow Imani’s Slack message to its source. Inspect [node properties](https://juliancrespi.github.io/coherence-engine/#relate/properties), [relationships](https://juliancrespi.github.io/coherence-engine/#relate/incident), [Leiden communities](https://juliancrespi.github.io/coherence-engine/#relate/topics) or [vector search](https://juliancrespi.github.io/coherence-engine/#relate/neighbors) in Cypher.

The [GraphRAG example](https://juliancrespi.github.io/coherence-engine/#relate/graphrag) asks whether the team fixed the problem.
The [last Jira comment](https://juliancrespi.github.io/coherence-engine/#relate/local) reports a passing local test. Deployment remains unconfirmed.
The [community query](https://juliancrespi.github.io/coherence-engine/#relate/global) returns 20 of 21 matching passages. One Datadog alert has no group.
The example uses a prepared answer. Run the queries to inspect the evidence.

Open the star in the left sidebar and choose **Favorites → Aster Harbor questions** for all twelve queries. Select a question to load its Cypher in the editor. Drag a node to place it, double-click to expand its neighbors, or switch to Table to read individual records.

On GitHub Pages, Relate runs read-only on your device. Add `LIMIT` or aggregate a result that exceeds 1,000 rows.

To query the archive over local Bolt, install Relate CLI 1.5.0 and use the Neo4j Browser 2025.8.0 JAR pinned in the Pages build instructions. The walkthrough serves Browser from that JAR. [Relate CLI installation](https://relatedb.ai/docs/get-started/install/) · [Pinned Browser files](#build-the-github-pages-export)

```sh
.venv/bin/python -B judge_replay.py --serve --relate-cli relate --browser-jar /path/to/neo4j-browser.jar
```

Choose **Neo4j Relate** in the header, select a starter query, and open the official Browser. Select **Run** to draw the result. If prompted, choose **No authentication** with the prefilled Bolt address. The loopback Bolt listener serves the full synthetic archive in read-only mode. The Browser can also run other Cypher queries against that archive. It shuts down with the walkthrough server.

### Browse the workday archive

Choose **Workday archive** in the header to browse logged events across 20 simulated workdays. It opens on **November 24, Day 17**, with an attributed source. Expand **Explore this day’s activity** for the timeline and original app records.

The timeline groups records by their original timestamp, including events recorded after the assigned date. App files can be dated on the selected day or referenced by its events. Historical Jira, Git, and Salesforce records carry a final-export label. The featured record shows an employee-agent assignment from the packaged Relate startup graph.

### Build the GitHub Pages export

Run `.venv/bin/python -B -m coherence_engine.build_pages /path/to/empty-directory` after installing the local dependencies.
The exporter copies the walkthrough, app records, replay snapshots and captioned [demo film](viewer/video/coherence-engine.mp4) from `main`.
GitHub Pages serves the export from the root of `gh-pages`. The player requests the film only when you select **Watch the demo**.

To include the full Browser, prepare a directory containing these pinned upstream files.

- `neo4j-browser-ce-2025.8.0.jar` from [Neo4j Community 2025.08.0 archive](https://dist.neo4j.org/neo4j-community-2025.08.0-unix.tar.gz). The JAR is in the archive’s `lib/` directory.
- `neo4j-browser-source.tar.gz` from the [matching Neo4j Browser source tag](https://codeload.github.com/neo4j/neo4j-browser/tar.gz/refs/tags/neo4j-2025.08.0).
- `relate-relate-wasm-1.5.0.tgz` from [Relate WASM 1.5.0](https://www.npmjs.com/package/@relate/relate-wasm/v/1.5.0). Run `npm pack @relate/relate-wasm@1.5.0` in the asset directory.
- `relate-license.txt` from the [Relate 1.5.0 license](https://raw.githubusercontent.com/relatedb/relate/v1.5.0/LICENSE).

```sh
.venv/bin/python -B -m coherence_engine.build_pages /path/to/empty-directory \
  --browser-assets /path/to/upstream-files --relate-cli /path/to/relate
```

The builder checks the upstream hashes and requires Relate CLI 1.5.0 to clone the reviewed archive. The resulting Browser distribution includes the upstream notices and corresponding Neo4j Browser source. [Implementation and release checks](docs/BUILD.md#github-pages-graph-exploration)

### Rebuild the North graph

To rebuild the North graph in a separate file, run the following commands.

```sh
.venv/bin/python -B -m coherence_engine.north_memory data/north-rebuilt.rl
.venv/bin/python -B -m coherence_engine.north_ask --store data/north-rebuilt.rl
```

## Try Ask Both as Maya

Ask Both is a separate, optional research comparison. The contest entry uses the key-free North walkthrough and the hosted archive.

Run `.venv/bin/python -B -m coherence_engine.north_ask` and open the [North viewer](http://127.0.0.1:8773/). On Day 13, Maya sees the 48-hour rule. On Day 14, the simulated Commercial Ops watch surfaces the signed 24-hour amendment. Open the observation to see its Day 10 effective date and Day 14 recording date.

For live answers, install the Codex CLI and sign in to your own ChatGPT account with `codex login`. The comparison uses OpenAI GPT-6.2 Sol with low reasoning effort and takes no API key. Both calls receive the same role, question, cutoff, and permitted sources. The Relate answer also receives the applicable rule, evidence path, and watch activity. Each answer shows its citations and token use.

## Verify the demo

```sh
.venv/bin/python -B -m unittest -q
.venv/bin/python -B docs/hackathon-review/verify_north_decision.py
.venv/bin/python -B judge_replay.py
```

The tests check permissions, temporal cutoffs, watch retries, replay, and simulated effects. They also compare the included graph with a fresh fixture at both Maya cutoffs.

## Maintain the prototype

Run the judge walkthrough and terminal demo from the root. Launch the optional Ask Both comparison with `python -m coherence_engine.north_ask`. The implementation modules live in [coherence_engine](coherence_engine/), the browser assets in [viewer](viewer/), and the demo tests in [tests](tests/). The [documentation index](docs/README.md#repository-layout) maps the archive, research evidence, and historical records.

See [AGENTS.md](AGENTS.md) for source boundaries, verification commands, and how to record changes to the demo.

## Core capabilities

The prototype and studies explore five parts of a [knowledge factory](research/RELATE-MEMORY.md#ontology-and-knowledge-factory).

| Capability | Purpose |
| --- | --- |
| Capture | Preserve work records with their source, author, and date. |
| Connect | Link records to people, decisions, and later changes. |
| Remember | Recover which evidence was available to a role at a point in time. |
| Discover | Find related evidence across tools and teams. |
| Learn | Use decisions and independently observed outcomes to inform later work. |

## Technology and AI use

- **Relate 1.2.0** stores the graph and runs parameterized Cypher queries through its embedded Python binding.
- **Relate 1.5.0 and Neo4j Browser 2025.8.0** run the archive explorer. GitHub Pages uses WebAssembly and the local explorer uses Bolt.
- **Jina Embeddings v3** produced the stored 256-dimensional vectors. Relate's vector index ranks the passages, and Cypher follows their source and Jira links. The archive also includes stored Leiden community memberships.
- **Python and SQLite** run the agent gateway, viewers, simulated scheduler, and independent inbox.
- **Qwen3 1.7B** produced the recorded model requests used in the judge replay.
- **OpenAI Codex** wrote code, tests, and documentation under Julián Crespi's direction. Maya’s Home illustration is AI-generated.
- **ElevenLabs** generated the narration for the [90-second film](docs/DEMO.md#judge-walkthrough-and-film). The music adapts Bach’s Prelude in C major, BWV 846.
- **GPT-6.2 Sol Low** powers the optional live North comparison through the signed-in Codex CLI.

## Prior work

Julián Crespi started Coherence Engine for the Relate by Neo4j Hackathon. His earlier work on personal AI memory in Daydreamer inspired the project.
The November 23 proposal and November 25 first public commit document the start of the build. [Project proposal](docs/APPLICATION.md#original-proposal-and-rehearsal-plan) · [First commit](https://github.com/JulianCrespi/coherence-engine/commit/447de5f812534931e8354150d70a45a13b54f484)

The contest entry covers the North decision, its reproducible controls, and the Relate archive walkthrough. The simulation adapts MIT-licensed OrgForge components. [OrgForge provenance](research/pilots/orgforge-native/README.md) · [OrgForge license](research/pilots/orgforge-native/LICENSE-ORGFORGE)

## Research background and status

See the [design contract](viewer/DESIGN.md), the [historical November 29 judge review](docs/hackathon-review/README.md), and the [project checkpoint](HANDOFF.md). The [research workspace](research/README.md) contains the paired evaluator, synthetic studies, and evidence. The [archive viewer](research/archive/README.md) runs locally from the bundled four-week simulation.

The North receipt verifies one simulated delivery. It leaves open whether a shared graph improves decisions across a company.

In a [separate paired study](research/RESULTS.md), record search verified 5 of 6 effects on time.
Relate plus the Coherence Pass verified 4 of 6. Three outcomes across the two runs remain unassessed.
The [research record](research/README.md#observed-results) preserves the original grades and describes the follow-up tests.

## Project direction and implementation

Start in [the repository map](docs/README.md#repository-layout) to find application code, build commands, fixtures, and study evidence.

**Julián Crespi** conceived and directed Coherence Engine. He set the research questions, made the product and design decisions, and reviewed the results.

**OpenAI Codex** wrote code, tests, and documentation under Julián’s direction.

## License and intellectual property

Copyright © 2026 Julián Crespi. All rights reserved.

**Coherence Engine is proprietary software.**

The [license](LICENSE) describes the permissions for hackathon organizers and judges.
