# Coherence Engine

**Can people and their AI agents keep a shared view of a company as work changes across tools and teams?**

Coherence Engine is a knowledge factory prototype built on Neo4j Relate. People and agents read and contribute across tools such as Gmail, Jira, and Slack. The goal is to connect dated, attributed records so teams can see what changed and find authorized evidence from another department or a former colleague.

[Project site](https://juliancrespi.github.io/coherence-engine/) · [Explore 20 simulated workdays](https://juliancrespi.github.io/coherence-engine/#daybook) · [Try the North experiment](https://juliancrespi.github.io/coherence-engine/#respond) · [Run locally](#run-the-judge-walkthrough)

Julián Crespi started Coherence Engine for the Relate by Neo4j Hackathon. It grew out of Daydreamer, his earlier work on personal AI memory. [Project direction and implementation](#project-direction-and-implementation)

![Coherence Engine illustration showing how Neo4j Relate connects records for reuse across teams.](docs/assets/coherence-engine-hero.png)

## Use case

### Explore 20 simulated workdays

OrgForge simulated 20 workdays at Aster Harbor Instruments, a fictional sensor maker. Fourteen employees and their agents generated records across ten simulated apps, including email, Jira, and Slack. In the archive, you can follow the work day by day. In the Relate showcase, follow two Slack reports to Jira tickets about the same recurring sensor problem. [Workday archive](https://juliancrespi.github.io/coherence-engine/#daybook) · [Relate showcase](https://juliancrespi.github.io/coherence-engine/#relate)

### Verify one decision at North

In a separate controlled case, North is one of the company’s customer sites. A signed amendment cuts its deadline to send a critical notice from 48 to 24 hours. Maya, the incoming Delivery lead, combines an earlier handoff with a later scheduler rename to find the right job. Remove the rename link to see the proposal disappear. Withhold approval to see the simulated inbox stay empty. After Operations approves the repair, the independent inbox confirms delivery at 24 hours. South stays at 48 hours. [North experiment](https://juliancrespi.github.io/coherence-engine/#respond)

## How it uses Relate

- **Mode** · Single file.
- **Why** · Judges can reopen the [packaged graph](data/north.rl) locally without a separate database server.
- **Graph** · North's signed amendment establishes the deadline. The handoff identifies the `north-critical` component. A `REVISED_BY` edge connects the component to the scheduler record that names `notify-8`. Removing the edge keeps both source records visible and prevents the repair proposal.

The hosted North demo opens verified snapshots. The local walkthrough reruns each case in fresh embedded Relate and SQLite stores. The hosted graph explorer runs read-only Cypher in a Relate WebAssembly worker against the separate workday archive.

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
2. Select **Restore rename**, then **Review as Operations**. Select **Withhold approval** to check the empty simulated inbox and North's unchanged 48-hour schedule.
3. Select **Return to decision**, then **Approve notify-8 at 24h**.
4. Select **Inspect North receipt**. The independent simulated inbox confirms `notify-8` arrived at `north-customer-inbox` after 24 hours. South stays at 48 hours.

**Restart experiment** restores the pending proposal and original schedule. The local approval run includes independent scheduler and inbox readback. The **Verifier** displays those results.

**Remember** and **Discover** rerun the effects of the recorded model requests. **Respond** uses scripted tool calls for the North experiment. All people, records, and business systems in the demo are fictional.

## Where the data lives

The [saved North graph](data/north.rl) contains the temporal observations, versioned evidence, and Commercial Ops notification behind the handoff. To inspect the packaged graph locally, open the [read-only North comparison](#try-ask-both-as-maya). To query the separate workday archive, open the [hosted graph explorer](https://juliancrespi.github.io/coherence-engine/#relate).

## Explore the casebook

Open the [Flint Pier story](https://juliancrespi.github.io/coherence-engine/#story). Follow Jules through five dated chapters, from a delayed temperature reading to the team responsible for the next escalation.

Each chapter opens on the source and the person taking the next action. Expand **Inspect the records and graph** to read additional app records and trace their links. The last chapter distinguishes temporary coverage, agreed ownership, and work awaiting publication.

### Open the full graph in Neo4j Browser

Open the [Relate showcase](https://juliancrespi.github.io/coherence-engine/#relate), select **Trace it in Neo4j Browser**, then **Run**. Relate finds the closest passage to Imani’s November 9 report before checking whether Jira records a recurrence. Graph shows four nodes and three relationships. Table shows ENG-110, ENG-124 and the vector index score of 0.9867.

Compare the two 256-dimensional vectors and follow Imani’s Slack message to its source. Inspect [node properties](https://juliancrespi.github.io/coherence-engine/#relate/properties), [relationships](https://juliancrespi.github.io/coherence-engine/#relate/incident), [Leiden communities](https://juliancrespi.github.io/coherence-engine/#relate/topics) or [vector search](https://juliancrespi.github.io/coherence-engine/#relate/neighbors) in Cypher.

The [GraphRAG example](https://juliancrespi.github.io/coherence-engine/#relate/graphrag) compares vector, local and global search. See why 21 local text matches for ENG-124 become 20 grouped passages. Follow the [latest Jira comment](https://juliancrespi.github.io/coherence-engine/#relate/local) and [community matches](https://juliancrespi.github.io/coherence-engine/#relate/global) in Cypher. The worked answer is prewritten.

Open the star in the left sidebar and choose **Favorites → Aster Harbor questions** for all twelve queries. Select a question to load its Cypher in the editor. Drag a node to place it, double-click to expand its neighbors, or switch to Table to read individual records.

On GitHub Pages, Relate runs read-only on your device. Add `LIMIT` or aggregate a result that exceeds 1,000 rows.

To query the archive over local Bolt, install Relate CLI 1.5.0 and use the Neo4j Browser 2025.8.0 JAR pinned in the Pages build instructions. The walkthrough serves Browser from that JAR. [Relate CLI installation](https://relatedb.ai/docs/get-started/install/) · [Pinned Browser files](#build-the-github-pages-export)

```sh
.venv/bin/python -B judge_replay.py --serve --relate-cli relate --browser-jar /path/to/neo4j-browser.jar
```

Choose **Neo4j Browser** in the header, select a starter query, and open the official Browser. Select **Run** to draw the result. If prompted, choose **No authentication** with the prefilled Bolt address. The loopback Bolt listener serves the full synthetic archive in read-only mode. The Browser can also run other Cypher queries against that archive. It shuts down with the walkthrough server.

### Browse the workday archive

Choose **Workday archive** in the header to browse logged events across 20 simulated workdays. It opens on **November 24, Day 17**, with an attributed source. Expand **Explore this day’s activity** for the timeline and original app records.

The timeline groups records by their original timestamp, including events recorded after the assigned date. App files can be dated on the selected day or referenced by its events. Historical Jira, Git, and Salesforce records carry a final-export label. The featured record shows an employee-agent assignment from the packaged Relate startup graph.

### Build the GitHub Pages export

After installing the local dependencies, run `.venv/bin/python -B build_pages.py /path/to/empty-directory` to export the walkthrough, app records, and replay snapshots. The source lives on `main`. GitHub Pages serves the generated files from the root of `gh-pages`.

To include the full Browser, prepare a directory containing these pinned upstream files.

- `neo4j-browser-ce-2025.8.0.jar` from [Neo4j Community 2025.08.0 archive](https://dist.neo4j.org/neo4j-community-2025.08.0-unix.tar.gz). The JAR is in the archive’s `lib/` directory.
- `neo4j-browser-source.tar.gz` from the [matching Neo4j Browser source tag](https://codeload.github.com/neo4j/neo4j-browser/tar.gz/refs/tags/neo4j-2025.08.0).
- `relate-relate-wasm-1.5.0.tgz` from [Relate WASM 1.5.0](https://www.npmjs.com/package/@relate/relate-wasm/v/1.5.0). Run `npm pack @relate/relate-wasm@1.5.0` in the asset directory.
- `relate-license.txt` from the [Relate 1.5.0 license](https://raw.githubusercontent.com/relatedb/relate/v1.5.0/LICENSE).

```sh
.venv/bin/python -B build_pages.py /path/to/empty-directory \
  --browser-assets /path/to/upstream-files --relate-cli /path/to/relate
```

The builder checks the upstream hashes and requires Relate CLI 1.5.0 to clone the reviewed archive. The resulting Browser distribution includes the upstream notices and corresponding Neo4j Browser source. [Implementation and release checks](docs/BUILD.md#github-pages-graph-exploration)

### Rebuild the North graph

To rebuild the North graph in a separate file, run the following commands.

```sh
.venv/bin/python -B north_memory.py data/north-rebuilt.rl
.venv/bin/python -B north_ask.py --store data/north-rebuilt.rl
```

## Try Ask Both as Maya

Ask Both is a separate, optional research comparison. The contest entry uses the key-free North walkthrough and the hosted archive.

Run `.venv/bin/python -B north_ask.py` and open the [North viewer](http://127.0.0.1:8773/). On Day 13, Maya sees the 48-hour rule. On Day 14, the simulated Commercial Ops watch surfaces the signed 24-hour amendment. Open the observation to see its Day 10 effective date and Day 14 recording date.

For live answers, install the Codex CLI and sign in to your own ChatGPT account with `codex login`. The comparison uses OpenAI GPT-6.2 Sol with low reasoning effort and takes no API key. Both calls receive the same role, question, cutoff, and permitted sources. The Relate answer also receives the applicable rule, evidence path, and watch activity. Each answer shows its citations and token use.

## Verify the demo

```sh
.venv/bin/python -B -m unittest -q
.venv/bin/python -B docs/hackathon-review/verify_north_decision.py
.venv/bin/python -B judge_replay.py
```

The tests check permissions, temporal cutoffs, watch retries, replay, and simulated effects. They also compare the included graph with a fresh fixture at both Maya cutoffs.

## Maintain the prototype

The root contains the demo commands. The implementation modules live in [coherence_engine](coherence_engine/), the browser assets in [viewer](viewer/), and the demo tests in [tests](tests/). The [documentation index](docs/README.md#repository-layout) maps the archive, research evidence, and historical records.

See [AGENTS.md](AGENTS.md) for source boundaries, verification commands, and how to record changes to the demo.

## Core capabilities

The prototype and accompanying studies explore five ways to carry evidence from daily work into future decisions.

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
- **ElevenLabs** generated the narration for the 85-second demo film.
- **GPT-6.2 Sol Low** powers the optional live North comparison through the signed-in Codex CLI.

## Prior work

The November 23 proposal and November 25 first public repository commit document the start of Coherence Engine during the contest. The entry covers the North decision, its reproducible controls, and the Relate archive walkthrough built during the contest. [Project proposal](docs/APPLICATION.md#original-proposal-and-rehearsal-plan) · [First commit](https://github.com/JulianCrespi/coherence-engine/commit/447de5f812534931e8354150d70a45a13b54f484)

Daydreamer informed the design of persistent memory, knowledge graphs, and human-agent collaboration. The supporting simulation adapts MIT-licensed OrgForge components. [OrgForge provenance](research/pilots/orgforge-native/README.md) · [OrgForge license](research/pilots/orgforge-native/LICENSE-ORGFORGE)

## Research background and status

See the [design contract](viewer/DESIGN.md), the [judge review](docs/hackathon-review/README.md), and the [project checkpoint](HANDOFF.md). The [research workspace](research/README.md) contains the paired evaluator, synthetic studies, and evidence. The [archive viewer](research/archive/README.md) runs locally from the bundled four-week simulation.

The fictional demonstration establishes the behavior of the implemented scenarios. Comparative benefit across the company and organizational learning over time remain open research questions.

The Aster Harbor studies use the same fictional company in separate
scenarios. The paired evaluator shows where a decision lost its evidence
and preserves the original grades. See the
[study results](research/README.md#observed-results).

## Project direction and implementation

**Julián Crespi** conceived and directed Coherence Engine. He set the research questions, made the product and design decisions, and reviewed the results.

**OpenAI Codex** wrote code, tests, and documentation under Julián’s direction.

## License and intellectual property

Copyright © 2026 Julián Crespi. All rights reserved.

**Coherence Engine is proprietary software.**

The [license](LICENSE) describes the permissions for hackathon organizers and judges.
