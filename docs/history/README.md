> Historical snapshot. Start from the [public checkpoint](../../HANDOFF.md).

# Coherence Engine

Follow a fictional company as persistent agents restore a handoff, respond to a changed notice deadline, and discover a Product trial.

Use the [standalone hackathon repository](https://github.com/JulianCrespi/coherence-engine) for application code and judge setup. The local checkout is `/Users/coherence-engine`. The standalone app uses single-file mode and includes `data/north.rl`. Start in the [private handoff](../../HANDOFF.md) for the next action, decision boundaries, and evidence.

See the [project changelog](../../CHANGELOG.md) for changes since the first prototype.

## Explore Aster Harbor

[Improvements and verification](../../research/pilots/orgforge-four-weeks/IMPROVEMENTS.md)
connects the completed run, evidence replay, scheduled repairs, and next trials.

The [four-week OrgForge baseline](../../research/pilots/orgforge-four-weeks/README.md) and
[Relate evidence replay](../../research/RELATE-MEMORY.md) cover the same fictional company.
Open the [Knowledge graph](http://127.0.0.1:8768/#relate) to follow a decision,
handoff or open question across the calendar. Start with SALES-108 for a
handoff with a recorded email.

The [employee-agent workflow](../PROJECT_SPEC.md#employee-agent-workflow-for-the-next-aster-harbor-study)
defines a separate live research path. The
[startup and journal pilot](../../research/pilots/aster-harbor-pbc/README.md) tested the
local pieces. The [validation roadmap](VALIDATION_ROADMAP.md#test-the-employee-agent-workflow)
covers live coordination and nightly dreaming.

The [six-effect live follow-up](../../research/pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md)
completed 20 business days per arm. Record search verified five of six
on-time effects. Relate plus the Coherence Pass verified four of six.
Three outcomes remain unassessed in the full-pair scorecard, and the bound
crosses zero. All three selected receivers opened the repaired native
evidence in a [separate replay](../../research/pilots/orgforge-paired/RECEIVER-READBACK.md).
Two accepted.

The [CEO reader](../../research/pilots/aster-harbor-ceo/README.md)
runs on the separate CEO branch against the published archive. In a blind
Day 1 and Day 20 rerun, the Day 20 reader surfaced the reported local
regression pass on its first overview. It kept release sign-off open.
Both briefs centered on Tideglass, leaving broader discovery unverified.
[Original tool receipts](../../research/evidence/receiver-and-ceo-replay/ceo-broad-rerun-receipts.json)

## Try Ask Both as Maya

For the original development copy, [install the dependencies](#install-the-local-dependencies). Run `.venv/bin/python -B north_ask.py` from this directory with the Codex command-line client signed in to ChatGPT. Open [North Ask Both](http://127.0.0.1:8773/).

On Day 13, Maya knows the 48-hour rule. On Day 14, the Commercial Ops watch surfaces the signed 24-hour amendment. Expand the Relate observations to see the effective date, recording date, and source passages.

**Ask Both** runs two live GPT-6.2 Sol Low calls with Maya's role, question, cutoff, and permitted source records. The Relate answer also receives the temporal rule, dependency path, and watch activity. Each answer shows citations and token usage.

The server creates a fresh Relate store and runs the watch for both simulated days. The page offers a read-only comparison. [Build evidence](../BUILD.md#live-north-slice)

## Install the local dependencies

Use Python 3.14 from this directory. The package requires Relate 1.2.0.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Run the judge replay

```sh
.venv/bin/python -B judge_replay.py --serve
```

Open [the judge viewer](http://127.0.0.1:8765). Select a scene, choose a viewpoint, and click a graph node to inspect its evidence. Use the Verifier view in Respond to see the approved change, independent inbox receipt, and unaffected jobs.

To verify in the terminal, omit `--serve`. If the port is occupied, add `--port` followed by an available local port.

## What the replay executes

The judge walkthrough uses recorded model tool calls and a recorded synthetic Operations approval. The program opens a new Relate store, reruns the gateway and simulator operations, and compares their results with the recording. The server opens only after those checks pass. The browser presents verified replay projections for the selected role.

Every record is fictional. The North notice appears in a simulated inbox. The Product trial awaits review. The verified recording includes calls from a local Qwen3 1.7B run. Replay requires neither Qwen nor a model key. [Recorded walkthrough](../../fixtures/live-walkthrough.json)

See the [storyboard](../DEMO.md), [project specification](../PROJECT_SPEC.md), [handoff](../../HANDOFF.md), and [OrgForge runbook](../../research/ORGFORGE.md) for the demonstration, implementation, and simulation evidence.
