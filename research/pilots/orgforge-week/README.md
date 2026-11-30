# One week around Ari's departure

OrgForge handed Maya an active incident and a backlog item when Ari left. Relate retained both ticket versions, including the earlier ownership. The Coherence Machine replay then verified the North notice and recovered a separate Product trial that still needs review.

## Follow the week

| Simulation day | What happened | Evidence |
| --- | --- | --- |
| 9 | Ari left a note about the North component. Ari owned both tickets. | Handoff note and pre-departure ticket records |
| 10 | Ari departed. OrgForge routed the active incident to Maya and returned the checklist to **To Do** under Maya. | Two Jira exports and lifecycle events |
| 11 | Delivery reported that it could not confirm whether North acknowledged a notice. | Maya's shift note |
| 12 | Customer Success forwarded Maya's report. | Forward of the same observation |
| 13 | Operations recorded the scheduler rename. Product documented the acknowledgment pilot and its connector dependency. | Scheduler change log and pilot specification |
| 14 | Legal recorded the signed North rule. Delivery identified the job, and a scripted Operations approval triggered the simulated 24-hour delivery. | Signed amendment, approval trace, and simulated inbox receipt |
| 15 | A customer independently reported missing acknowledgment status. | Customer Success support ticket |

On day 16, a fresh Product session read the verified North handoff and Noor's pending one-site trial. The trial asks whether North's connector can emit an acknowledgment event.

## Verified results

- OrgForge emitted three lifecycle events and generated two Jira records. A reopened Relate store returned all four before-and-after ticket versions.
- With the scheduler change withheld, Delivery left the repair unresolved and the simulator recorded no change.
- With the independent support ticket withheld, Product had one independent observation and saved zero trials. The verified handoff remained available.

A second run reproduced all 14 evidence files and the seven-day outcomes. The existing demo passed 22 tests, and judge replay reproduced 12 recorded tool calls.

The runner calls OrgForge's lifecycle engine on seven calendar days. It uses a MongoDB test double and ten authored Coherence Machine records for the surrounding activity. Scripted calls exercise the existing Coherence Machine tools and synthetic approval. The full OrgForge planner and prose generator were outside this pilot. The Jira ownership readback is an additional check. The scripted repair and Product decisions use their existing evidence paths.

## Rerun

Use Python 3.13 or later and the [source revision](https://github.com/tenurehq/orgforge/tree/1da5e4b51e22f4a82db4b003becc9cb42cfec34b) exercised by this pilot. From the Coherence Machine directory, run:

```sh
python -m pip install -r requirements.txt mongomock pymongo networkx pyyaml python-dotenv
python -B pilots/orgforge-week/run.py --source /path/to/orgforge --output /path/to/new-run
```

Open the run's **week.json** for the seven-day timeline, ticket history, simulator receipt, and trial. The **evidence** folder contains the inputs and Jira exports. Keep **orgforge-oracle.json** in the evaluator workspace. The Relate import reads Jira evidence files and uses the event log to check its readback.

## Longer simulation

For the later one-year run with 100 variations, first select which decision to improve. Vary departures, documentation coverage, change timing, and copied evidence. Measure correct handoffs, justified escalation, blocked unsafe actions, and recoverable cross-team findings. Compare each improvement against the same held-out scenarios and retain failure reasons. Human review of this pilot is pending.
