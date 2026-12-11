# Coherence Engine application record

Coherence Engine tests whether connected work records can give people and their
agents a shared view of a company as work changes across tools and teams. The
20-workday archive shows the records from Aster Harbor Instruments, a fictional
company. The separate North experiment shows how earlier work informs one
changed customer deadline.

The demo reconstructs the handoff and traces the amendment to the renamed
scheduler job. The judge can disconnect the rename, withhold or grant simulated
Operations approval, and inspect delivery in a separate simulated inbox. [Public walkthrough](../README.md#run-the-judge-walkthrough)

## Devpost project record

The entry covers the North decision and the Relate archive walkthrough. Both run without a judge account or API key. Ask Both is optional research and uses the reader’s own Codex sign-in. [Technology and AI use](../README.md#technology-and-ai-use) · [Prior work](../README.md#prior-work)

Julián started building Coherence Engine for the hackathon. The project grew out of Daydreamer, his earlier work on personal AI memory. Final submission remains a separate decision.

| Field | Value |
| --- | --- |
| Title | Coherence Engine |
| Public GitHub repo | [Coherence Engine](https://github.com/JulianCrespi/coherence-engine) |
| Working demo | [Homepage with captioned film](https://juliancrespi.github.io/coherence-engine/) · [North experiment](https://juliancrespi.github.io/coherence-engine/#respond) |
| Relate mode | Single file |
| Persistent store | `data/north.rl` |
| Mode rationale | Single-file mode lets judges reopen the packaged North graph without running a separate database server. It contains temporal observations, versioned evidence, and the Commercial Ops notification. |
| Repository and runtime | The repository uses the `relate` topic. The interactive walkthrough uses disposable Relate and SQLite stores. The packaged North graph supports the separate read-only comparison. |

On December 11, the [Devpost project preview](https://devpost.com/software/coherence-engine) showed the revised pitch, simulation counts, and links to the demo and repository. The opening paragraph links directly to the [90-second captioned film](https://juliancrespi.github.io/coherence-engine/video/coherence-engine.mp4?v=47176e09).

Section 4 accepts a video up to two minutes or a working demo link. Devpost marks its separate video field required. Its [embedding guide](https://help.devpost.com/article/85-uploading-a-demo-video) supports YouTube, Vimeo and Youku. The finalization page requests a one- to two-minute demo. [Devpost draft](https://devpost.com/submit-to/32024-relate-by-neo4j-hackathon/manage/submissions/1320909-coherence-engine/project_details/edit) · [Film guide and transcript](DEMO.md#judge-walkthrough-and-film) · [Official rules](https://relate.devpost.com/rules)

The proprietary evaluation license gives organizers and judges permission to run the code for the competition. Section 3 encourages open-source licensing. Section 8 describes the code as governed by an open-source license. Organizer confirmation for this evaluation license remains open. [Project license](../LICENSE) · [Official rules §§3 and 8](https://relate.devpost.com/rules)

## Hackathon project update

Coherence Engine now has a runnable demo set at Aster Harbor Instruments,
a fictional company with two customer sites. When a signed amendment cuts
North's notification deadline from 48 to 24 hours, a new Delivery lead's
agent uses Relate to recover the handoff and trace the change to a renamed
scheduler job. The judge can remove just the rename relationship or
withhold approval to see how each changes the decision. When simulated
Operations authorizes the repair, a separate inbox confirms delivery.
The optional Product replay surfaces a trial proposal from evidence across teams.

The public repository includes the recorded walkthrough, a runnable
four-week simulation archive, and the evaluator we use to check where
decision evidence breaks down. The walkthrough runs without a model
account. Local browser acceptance passed. Unaided first-time use, setup
on a second machine, and signed-out video playback remain open.
[Build evidence](BUILD.md#north-judge-controls-mvp)
[Public repository](https://github.com/JulianCrespi/coherence-engine)

## Original proposal and rehearsal plan

This dated material records the November 23 proposal under its working
title, The Coherence Machine. [Verified storyboard](DEMO.md) ·
[Build record](BUILD.md)

### Short pitch

A customer changes the deadline for critical notices at one site. The employee who knew the delivery workflow has left. Two jobs have similar names. Changing both would put the second site on the wrong terms. Which job needs a change, who can approve it, and did the next notice actually arrive on time?

The Coherence Machine will follow a signed amendment through an embedded Relate graph to the affected job and its owner. A service-delivery lead will inspect the evidence and approve a repair. A separate simulated inbox will record what the customer received. A second replay will swap the signed amendment for an unsigned draft so judges can see whether the agent knows when to leave the workflow alone.

The project will compare the result with a working contract register, deadline rule, and ticket queue. The business question is whether connecting evidence across a handoff reduces missed commitments or repair effort enough to justify maintaining those connections.

### The two-minute demonstration

| Time | What the judge sees |
|---|---|
| 0–15 s | Open on the successor’s choice. North and South both show 48 hours. North’s signed 24-hour amendment is on screen. South and both monthly reports remain in scope for comparison. |
| 15–40 s | Open the signed line, then the old maintenance note and new mapping. Highlight the path to the renamed job. The old and new records each supply one indispensable fact. |
| 40–65 s | The agent proposes one repair. The service owner sees the job, supporting passages, unaffected sibling, and authority to act. Show the decision the owner actually took. |
| 65–85 s | Advance the same external clock in both systems. Open the scheduler and recipient log. Show who received the notice, elapsed time, and the sibling job’s state. |
| 85–105 s | Replay the unsigned twin. Show the actual response and any false intervention. Let the register’s result stand when it ties or wins. |
| 105–120 s | Show paired outcomes, review effort, and actual operating cost. Display the command that reproduces the trace. Label modeled exposure and recorded model calls. |

### How the proposal fares against the five judging criteria

| Equal-weight criterion | Assessment on November 23 | What earns the claim |
|---|---|---|
| Creativity | The full platform overlaps existing contract and temporal-memory tools. | One old note changes what a later amendment makes actionable. Show the paired draft where intervention would be wrong. |
| Usefulness | A real oversight problem has public evidence. Target-buyer demand and savings remain open. | Show a service lead’s decision, the customer’s receipt, and time spent compared with a configured register. |
| Completeness | One database primitive has passed. The end-to-end app remains open. | A fresh install runs the genuine recorded trace, uses Relate, and passes the positive and negative cases. |
| Clarity | The two-site decision fits a short video. A year of employee-agent activity would compete for that time. | Start with the changed promise and finish with the delivered notice. Place the wider research agenda in the README. |
| Effective use of connected context | A scoped three-edge traversal runs locally. Operational dependence on the path remains untested. | Expose the returned evidence and actual decision. Withhold one decisive relationship on a twin, then compare with equal-information flat retrieval. |

### Build sequence

The estimate is **40 focused builder-hours** across November 24–December 10. It is a planning assumption. No participant time, spend, public release, or submission has been committed.

| Dates | Hours | Exit test |
|---|---:|---|
| Nov 24–26 | 8 | Fresh install, one synthetic contract, eight to twelve source artifacts, two scoped sites, signed and draft paths. An independent process reads the proposed action and recipient state. |
| Nov 27–Dec 2 | 14 | Implement the agent interaction, approval, receiver deduplication, register comparator, and signed/draft twins. Revoke a role before action and simulate delivery followed by a lost acknowledgment. |
| Dec 3–7 | 12 | Freeze evaluator and cases, run the paired comparisons, and inspect exact delivered evidence. Publish raw denominators and all missed, incorrect, and blocked decisions in the local result package. |
| Dec 8–10 | 6 | Independent clean setup, readable README, dependency and AI-use disclosures, reproducible trace, and a two-minute recording. Leave December 11 for final checks and the entrant’s submission decision. |

Cut the corpus generator, broad employee simulation, live integrations, vector search in the product, and discovery screen first if time slips. Disclose any weaker evaluation comparator. If the signed/draft branches, access boundary, or actual Relate-backed delivery trace fail, the full app is unready for submission. A negative comparison remains publishable evidence when the product works.

### Entry requirements

The official rules require a new project started within the contest window. Earlier code and open-source libraries can be reused with disclosure and appropriate rights. Keep a dated record of new work and identify any reused assets. Describe significant AI assistance, third-party tools, and which Relate capabilities the entry uses. Individuals and teams of up to four can enter subject to the eligibility terms. [Official rules, §§2–4](https://relate.devpost.com/rules)

The entrant must register and submit the title, use case, public GitHub repository with the required `relate` topic, setup instructions, and a demo. The optional `relate-neo4j-hackathon` topic aids discovery. Keep the repository public and tagged through the winner announcement. A video of up to two minutes or a working demo link satisfies the rules. A video must be accessible without sign-in or payment. The deadline is **Friday, December 11, 2026, at 6 p.m. Pacific, 11 p.m. Santiago**. Judging runs December 12–16 and the announcement is scheduled for December 17. [Official rules](https://relate.devpost.com/rules) · [Neo4j announcement](https://neo4j.com/blog/graph-database/announcing-the-relate-by-neo4j-hackathon-2026-build-ai-agents-on-an-embedded-graph-database/)

The public deliverable can contain the new app, synthetic sources, independently authored fixtures, rights-cleared dependencies, and the measured comparison. Keep the internal review, Daydreamer history, evaluator answers during execution, and private repository material outside the agent’s input and the published customer story. Authorize any public release separately.
