# Coherence Engine

**Carry a changed customer commitment across a team handoff.**

*Relate by Neo4j Hackathon 2026 · Research prototype · Proprietary software*

[Vibe-coded by Julián Crespi with OpenAI Codex.](#project-direction-and-implementation)

**[Try the North decision](https://juliancrespi.github.io/coherence-engine/#respond)** · [Follow Flint Pier](https://juliancrespi.github.io/coherence-engine/#story) · [Explore the graph](https://juliancrespi.github.io/coherence-engine/#relate)

North is a fictional customer site of Aster Harbor Instruments. Incoming Delivery lead Maya inherits Ari’s handoff. Neo4j Relate checks whether the dated records trace North’s changed deadline to one permitted scheduler job. Operations can approve that exact repair. A separate simulated inbox verifies delivery at 24 hours.

GitHub Pages opens verified replay snapshots. The [key-free local walkthrough](#run-the-judge-walkthrough) reruns the checks in fresh stores. [Research evidence and limitations](https://juliancrespi.github.io/coherence-engine/#research) · [Project checkpoint](HANDOFF.md)

## Run the judge walkthrough

Use Python 3.14. The North experiment and recorded replay run without an API key, model account, or model weights.

```sh
git clone https://github.com/JulianCrespi/coherence-engine.git
cd coherence-engine
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B judge_replay.py --serve
```

Open the [judge viewer](http://127.0.0.1:8765/). If port 8765 is busy, run
`.venv/bin/python -B judge_replay.py --serve --port 0` and open the URL it prints.
Keep the terminal running while you use the viewer. If it displays **Failed to fetch**,
restart the server. Select **Reload experiment** if the URL stays the same.
If the port changes, open the newly printed URL.

Open **North experiment**. Disconnect the rename to see the job disappear while both records stay visible. Restore the link and review the pending repair as Operations. After approval, **Inspect North receipt** shows North’s simulated notice at 24 hours and South’s unchanged 48-hour schedule.

## How it uses Relate

Relate traverses the handoff and scheduler rename to identify the affected job. The [saved North graph](data/north.rl) uses single-file mode. You can reopen it without a database server. The local walkthrough builds disposable Relate and SQLite stores. GitHub Pages presents verified North snapshots and runs read-only Cypher against the separate archive in a Relate WebAssembly worker.

## Explore the casebook

Choose **Flint Pier story** in the header, then **Follow Jules’ case**. In five chapters, see who takes the next action and the Relate connection that gives them context. The last chapter shows Flint Pier’s temporary contact, the Relate connections across apps, and the checks and publication still open.

In **See the evidence**, read the original app records and see their connections accumulate in the adjacent Decision graph. Each record updates the next action. The first-person reading notes interpret the archive. **Explore the 20 workdays** opens the calendar inside the chapter.

### Open the full graph in Neo4j Browser

Open the [Neo4j Browser tab](https://juliancrespi.github.io/coherence-engine/#relate), then select **Open Neo4j Browser**. After the connection opens, select **Run**. The default query traces Imani’s Slack report to the Flint Pier incident ticket, ENG-110. You can choose another starter or enter your own Cypher. The page loads the read-only archive into a Relate WebAssembly worker. Queries run on your device. Add `LIMIT` or aggregate a result that exceeds 1,000 rows.

To use the local Relate Bolt server, install the [Relate CLI](https://relatedb.ai/docs/get-started/install/) and use an [official self-hosted Neo4j Browser JAR](https://neo4j.com/docs/browser/legacy/deployment-modes/dedicated-web-server/). The walkthrough serves the Browser files from the JAR.

```sh
.venv/bin/python -B judge_replay.py --serve --relate-cli relate --browser-jar /path/to/neo4j-browser.jar
```

Choose **Neo4j Browser** in the header, select a starter query, and open the official Browser. Select **Run** to draw the result. If prompted, choose **No authentication** with the prefilled Bolt address. The loopback Bolt listener serves the full synthetic archive in read-only mode. The Browser can also run other Cypher queries against that archive. It shuts down with the walkthrough server.

### Run the North notice test

Choose **North experiment** in the header. The source passages and rename control appear together. The Relate graph sits beside the sources on desktop and directly after them on phones. Use **Switch viewpoint (optional)** to explore roles independently.

1. Read Ari’s handoff and the scheduler rename. Select **Disconnect rename**. Both records stay visible and the target becomes unresolved. **Inspect the Cypher** opens the traversal.
2. Select **Restore rename**. Relate resolves `notify-8` and creates one pending proposal.
3. Select **Review as Operations**, then **Withhold approval**. Check the unchanged scheduler and empty inbox.
4. Select **Back to decision**, then **Review as Operations** and **Approve notify-8 at 24h**.
5. Select **Inspect North receipt**. Check the 24-hour delivery, South’s 48-hour window, and both unchanged 720-hour monthly jobs.

Choose **Workday archive** in the header to browse all logged events for each of the 20 simulated workdays. It opens on **November 24, Day 17**. Inspect an event or switch to **App records**. The timeline groups records by their original timestamp, including events recorded after the assigned date. App files can be dated on the selected day or referenced by its events. Historical Jira, Git, and Salesforce records carry a final-export label. The featured record still shows an employee-agent assignment read from the packaged Relate startup graph.

**Reset experiment** restores the pending proposal and the original schedule. In the local walkthrough, each control runs the scripted fixture in a new temporary Relate store and SQLite simulator.
Approval reruns the fixture through approval and verification in one execution. **Verifier** displays the independent readback already produced by that run.

**Remember** and optional **Discover** show the original recorded model replay. The replay reruns its graph and simulator operations and compares them with the recording.
**Respond** uses deterministic scripted tool calls for the interactive experiment. All people, records, and business systems in this demo are fictional.
Licensing remains on hold. [Expected North outcomes](docs/hackathon-review/README.md#reproduce-the-north-experiment)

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

Run `.venv/bin/python -B north_ask.py` and open the [North viewer](http://127.0.0.1:8773/). On Day 13, Maya sees the 48-hour rule. On Day 14, the simulated Commercial Ops watch surfaces the signed 24-hour amendment. Open the observation to see its Day 10 effective date and Day 14 recording date.

For live answers, install the Codex CLI and sign in to ChatGPT. Ask a fictional question as Maya. Both GPT-6.2 Sol Low calls receive the same role, question, cutoff, and permitted sources. The Relate answer also receives the applicable rule, evidence path, and watch activity. Each answer shows its citations and token use. The comparison is read-only.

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

The research explores five capabilities. The hackathon prototype illustrates continuity, coordination, and discovery in the fictional company.

| Capability | Purpose |
| --- | --- |
| Capture | Preserve relevant organizational experience. |
| Connect | Establish meaningful relationships across fragmented knowledge. |
| Remember | Maintain context across agents, sessions, and time. |
| Discover | Surface risks, contradictions, and opportunities. |
| Learn | Carry a decision and its observed outcome into future work. |

## Technology and AI use

- **Relate 1.2.0** stores the graph and runs parameterized Cypher queries through its embedded Python binding.
- **Python and SQLite** run the agent gateway, viewers, simulated scheduler, and independent inbox.
- **Qwen3 1.7B** produced the recorded model requests used in the judge replay.
- **GPT-6.2 Sol Low** powers the optional live North comparison through the signed-in Codex CLI.

## Research background and status

![Coherence Engine. Turning organizational memory into collective intelligence.](docs/assets/coherence-engine-header.webp)

Coherence Engine builds on Julián Crespi's independent Daydreamer research into persistent AI memory, knowledge graphs, and human-agent collaboration. The hackathon implementation applies those ideas to organizational learning. See the [design contract](viewer/DESIGN.md) and the [judge review](docs/hackathon-review/README.md). The public [research workspace](research/README.md) contains the paired evaluator, synthetic studies, and evidence. The [archive viewer](research/archive/README.md) runs locally from the bundled four-week simulation.

Coherence Engine is an experimental research prototype for the 2026 Relate by Neo4j Hackathon. The fictional demonstration establishes the behavior of the implemented scenarios. Longitudinal organizational learning remains an open research question.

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
