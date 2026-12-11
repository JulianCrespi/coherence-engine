# Coherence Engine

**[Watch the demo · 1:30](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4)** · [Transcript](#transcript) · [Open the interactive site](https://juliancrespi.github.io/coherence-engine/)

## A knowledge factory powered by Relate

One team’s work becomes evidence for the next. A signed amendment tells Maya what changed at North.
Relate connects her predecessor’s handoff to a later rename so she can identify which scheduler job needs to change.

The film follows two separate examples at Aster Harbor Instruments, a fictional sensor maker.
The workday archive shows how an earlier diagnosis can help with a recurring problem. The North experiment tests one decision under different conditions.

## Judge walkthrough and film

Select **Watch the demo** on [Home](https://juliancrespi.github.io/coherence-engine/) or open the [captioned MP4](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4).
Select a time to jump to that part of the film.

| Start | What to look for |
| --- | --- |
| [00:00](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=0) | North’s signed amendment sets a 24-hour deadline. The scheduler still allows 48. |
| [00:12](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=12) | The knowledge factory connects work across tools so people and agents can see what changed. |
| [00:22.4](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=22.4) | The 20-workday archive holds 246 Slack threads, 92 Jira tickets and 71 emails. A read-only Cypher query finds a similar Slack report. |
| [00:28.5](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=28.5) | Jira links ENG-124 back to ENG-110. The earlier diagnosis explains why delayed sensor readings looked fresh. |
| [00:34.1](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=34.1) | Ari’s handoff names `north-critical`. A later scheduler record links it to `notify-8`. |
| [00:47](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=47) | Remove the rename link. Both records remain visible, but the workflow finds no target and proposes no repair. |
| [00:56.5](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=56.5) | Operations reviews the restored proposal. Stan withholds approval. North stays at 48 hours and the simulated inbox stays empty. |
| [01:07.6](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=67.6) | Operations approves the exact repair. The verifier checks the recipient’s inbox separately. |
| [01:12.1](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=72.1) | The receipt confirms delivery to North after 24 hours. South’s schedule remains at 48 hours. |
| [01:18.9](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4#t=78.9) | One team’s work becomes evidence for the next. The [20-workday archive](https://juliancrespi.github.io/coherence-engine/snapshots/project-summary.json) contains 40,369 nodes, 73,189 relationships and 8 communities. |

### Check the evidence yourself

1. [Open the Relate showcase](https://juliancrespi.github.io/coherence-engine/#relate). Compare Imani’s two Slack reports. Select **Trace it in Neo4j Browser**, then **Run**.
   The vector index finds a candidate. A separate Jira relationship identifies the later ticket as a recurrence of the first.
   Read [Imani’s diagnosis](../fixtures/relate-retrieval.json#L86-L106) to see why measuring age from delivery time hid the delay.
2. [Open the North experiment](https://juliancrespi.github.io/coherence-engine/#respond). Select **Disconnect rename**. Check that the two passages remain visible while the proposed repair disappears.
3. Select **Restore rename**, then **Review as Operations**. Select **Withhold approval** and inspect the empty inbox.
   Select **Return to decision**, **Approve notify-8 at 24h**, then **Inspect North receipt**. Compare North with South.

The [OrgForge archive](../research/archive/README.md) contains 983 Slack messages across 246 distinct thread IDs. Each Jira ticket counts once across updates. The 71 saved emails include 35 inbound and 36 outbound messages.

The archive runs live, read-only Cypher in Relate WebAssembly. The hosted North controls show verified scenario snapshots.
[Run the walkthrough locally](../README.md#run-the-judge-walkthrough) to repeat the North checks in fresh stores without an API key.

## Transcript

North is a customer site at fictional sensor maker Aster Harbor Instruments. A signed amendment cuts its critical sensor notice deadline to twenty-four hours. The scheduler still allows forty-eight.

Coherence Engine tests a knowledge factory built on Relate. Can people and agents connect work across tools so teams can see what changed and use earlier evidence?

In a separate archive, Relate’s vector index finds a similar Slack report. Jira links the two incidents. The team can start with the earlier diagnosis.

Back at North, Maya takes over Delivery. Her predecessor’s handoff names the notice component. Relate follows its rename link to the current scheduler job, notify-eight.

Remove the link. Both records stay visible. This workflow can no longer resolve the job or propose a repair.

Restore the link. Withhold Operations approval. The proposal remains, North’s schedule stays at forty-eight, and the simulated inbox stays empty.

Approve the exact repair. A separate inbox check confirms North received the simulated notice after twenty-four hours. South stays at forty-eight.

One team’s work becomes evidence for the next. That’s Coherence Engine, a knowledge factory for people and agents, built on Relate.

ElevenLabs generated the narration. The electronic arrangement of J. S. Bach’s Prelude in C major, BWV 846, follows the 1866 Bach-Gesellschaft edition.

## People and viewpoints

Legal records the amendment. Maya takes over Delivery from Ari. Her agent uses Ari’s handoff and the later scheduler rename to propose a repair.
Stan, the Operations owner, can approve only the specific change shown. Verifier checks the scheduler and the simulated inbox independently.

The longer replay also follows Noor in Product. Legal, Delivery, and Product each have an agent with its own identity and context.
They can share the same model. The simulated history includes the former lead, their agent, and Customer Success.

## Try the North decision as Maya

The optional [Ask Both comparison](../README.md#try-ask-both-as-maya) uses the packaged North graph. On Day 13, the Commercial Ops watch finds no new signed amendment. On Day 14, it records the finding in Relate and notifies Maya’s personal agent. Open the observation to see when the amendment took effect and when the watch recorded it.

Select **Ask Both** to compare two live Sol Low answers for the same Maya question, cutoff, and permitted sources. Open the citations to inspect the supporting passages. Use the judge walkthrough to exercise Stan’s simulated approval and inspect the receipt.

## What the audience can verify

- **Remember.** The agent’s session changes while its identity and relationship to Maya persist. Its current role comes from an active assignment. The former lead’s contribution survives under an institutional grant.
- **Respond.** The old note identifies the component behind the obligation. A later record identifies the component’s current job. Disconnect the rename and Delivery can still read both records, but the query finds no job. The inbox shows the actual recipient and elapsed time. South and the routine schedules keep their prior settings.
- **Discover.** One earlier Delivery observation becomes useful when joined with the later Customer Success observation and the Product capability. The Product agent can cite each source, explain what remains uncertain, and name the next owner. The card carries a proposal with review pending.

The local replay reruns database and tool effects from recorded model requests in **Remember** and **Discover**. **Respond** uses scripted tool calls.

<details>
<summary>Earlier rehearsal and original storyboard</summary>

The [rehearsal receipt](../research/evidence/demo-rehearsal/rehearsal-receipt.md) documents the earlier film.
The timing and editing notes here apply only to that version.

## Original two-minute storyboard

Start in Maya’s fresh Delivery session. Keep the replay label visible throughout. The times in this table are the cut budget.

| Time | What the judge sees | What makes it real |
| --- | --- | --- |
| 0–16 s · Remember | Show the fresh session, the still-open handoff, and the attribution to Maya’s predecessor, Ari. State the deadline change in one line. North moves from 48 to 24 hours. | The agent’s identity persists across sessions. Relate supplies the open work and an institutional grant to read Ari’s handoff. |
| 16–25 s · Respond | Show Legal’s signed North amendment and the pulse it routes to Delivery. | The responsibility map identifies the active Delivery assignment. |
| 25–48 s · Respond | Show Ari’s handoff note and the later scheduler rename side by side. Follow `north-critical` to `notify-8`. | The note identifies the component behind the obligation. The rename identifies its current scheduler job. Delivery proposes the repair. |
| 48–70 s · Respond | Open Verifier. Show Stan’s separate Operations approval, the simulated North inbox receipt at 24 hours, and South’s unchanged setting. | The gateway accepts the exact approved change. Separate scheduler and inbox reads verify the configuration and the simulated result. |
| 70–96 s · Product discovery | Show the Delivery shift note and Customer Success ticket beside the pilot acknowledgment alert. Keep the forwarded copy visible in the graph. | The shift note and ticket describe separate events. The forwarded note shares the original event. Both independent events point to the same workflow. |
| 96–117 s · Product readback | Show Noor’s trial card and the verified handoff status. Leave the connector compatibility question and pending review visible through the end. | A fresh authorized session reads back the proposal and verified handoff. Product still owns the trial decision. |

## Original cut order

Shorten the opening first. If the cut runs long, trim transitions and supporting exposition. Preserve Product discovery and readback, both Respond records, the separate Operations approval, and the simulated inbox receipt.

</details>
