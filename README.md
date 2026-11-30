# Coherence Engine

**Turning organizational memory into proactive collective intelligence.**

*Relate by Neo4j Hackathon 2026 · Research prototype · Proprietary software*

Aster Harbor Instruments is the fictional company featured in the public demo and research. North and South are its two customer sites in the demo. See the
[project checkpoint](HANDOFF.md) for ongoing work. The [documentation index](docs/README.md) covers the design, decisions, and research evidence.

## Project status

The [judge review and implementation plan](docs/hackathon-review/README.md)
records the November 29 clean run, the three North decision checks, and a
comparison with [12 other entries](docs/hackathon-review/FIELD.md).

The recorded walkthrough is ready to run locally. It shows a new Delivery
lead recovering a handoff, Operations approving a scheduler repair, and a
simulated inbox independently verifying delivery. The public research
workspace includes the paired evaluator, its receipts, and a runnable
four-week archive.

The 20-day synthetic pair verified 5 of 6 on-time effects with record
search and 4 of 6 with Relate plus the Coherence Pass. Three outcomes
remain unassessed. The study leaves comparative benefit open.
[Study results](research/RESULTS.md)

The demo track's next priority is to expose the missing-relationship and
withheld-approval cases, then rehearse the North decision with first-time users. For
research, first test whether receivers reach the exact source record,
then test clock labels and cross-team discovery with matched inputs.
[Priorities and next actions](HANDOFF.md#next-work)

## Vision

What if an organization could learn from its own experience?

Every organization generates knowledge through conversations, decisions, customer interactions, and operational challenges. Much of that knowledge remains fragmented across teams, applications, and people's memories.

Coherence Engine explores an organizational intelligence layer that preserves experience, connects knowledge, and helps teams act on what they collectively know. The hackathon prototype follows a contract change and cross-team discovery at Aster Harbor Instruments.

## Run the judge walkthrough

Use Python 3.14. The replay runs without a model account or model weights.

```sh
git clone https://github.com/JulianCrespi/coherence-engine.git
cd coherence-engine
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B judge_replay.py --serve
```

Open the [judge viewer](http://127.0.0.1:8765/). Choose a scene and select nodes to see the evidence.

| Scene | What to look for |
| --- | --- |
| **Remember** | Maya's Delivery agent starts a fresh session and recovers Ari's unfinished handoff under an institutional grant. |
| **Respond** | A signed amendment cuts North's deadline from 48 to 24 hours. South keeps its 48-hour deadline. Ari's note identifies the component, and the scheduler log identifies its renamed job, `notify-8`. Open **Verifier** to see Stan's approval and the separate simulated inbox receipt. |
| **Discover** | Noor's Product agent connects two independent observations with an alert pilot and recognizes a forwarded copy. A fresh Product session reads back the verified North handoff and pending trial as separate records. The trial shows its owner and the open connector question. |

The walkthrough replays recorded model requests and a fictional Operations approval. It reruns Relate reads and writes, the scheduler update, and the independent inbox check. Every person, record, and operational outcome in the demo is synthetic.

## How it uses Relate

**Mode** Single file

**Saved graph** [`data/north.rl`](data/north.rl)

Relate runs inside the Python process. The saved North graph is a portable file that judges can reopen without running a separate database server. It contains agent assignments, temporal observations, versioned evidence, and the Commercial Ops notification.

The North viewer reads the included graph in read-only mode. It queries the applicable deadline at Maya's cutoff and follows the source links to the renamed job. The judge replay creates its own single-file store while it reruns the three scenes.

To rebuild the North graph in a separate file:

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
.venv/bin/python -B judge_replay.py
```

The tests check permissions, temporal cutoffs, watch retries, replay, and simulated effects. They also compare the included graph with a fresh fixture at both Maya cutoffs.

## Maintain the prototype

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
- **OpenAI Codex** assisted design, implementation, verification, and documentation. The optional live North comparison uses account-based GPT-6.2 Sol Low.

## Research background and status

Coherence Engine builds on Julián Crespi's independent Daydreamer research into persistent AI memory, knowledge graphs, and human-agent collaboration. The hackathon implementation applies those ideas to organizational learning. The public [research workspace](research/README.md) contains the paired evaluator, synthetic studies, and evidence. The [archive viewer](research/archive/README.md) runs locally from the bundled four-week simulation.

Coherence Engine is an experimental research prototype for the 2026 Relate by Neo4j Hackathon. The fictional demonstration establishes the behavior of the implemented scenarios. Longitudinal organizational learning remains an open research question.

The Aster Harbor studies use the same fictional company in separate
scenarios. The paired evaluator shows where a decision lost its evidence
and preserves the original grades. See the
[study results](research/README.md#observed-results).

## Author

**Julián Crespi**

Creator, project architect, and developer.

Coherence Engine is an independent research and development project created with the assistance of AI development tools.

## License and intellectual property

Copyright © 2026 Julián Crespi. All rights reserved.

**Coherence Engine is proprietary software.**

The [license](LICENSE) describes the permissions for hackathon organizers and judges.

## Commercial inquiries

For licensing, research collaboration, partnerships, or commercial inquiries, please contact [Julián Crespi through GitHub](https://github.com/JulianCrespi).
