# Coherence Engine hackathon judge review

**Historical assessment of the November 29 build.** For the December 11 submission, see the [application record](../APPLICATION.md#devpost-project-record), [submitted film](../DEMO.md#judge-walkthrough-and-film), and [current reproduction instructions](#reproduce-the-north-experiment).

## Reproduce the North experiment

[Open the North experiment](https://juliancrespi.github.io/coherence-engine/#respond) for verified scenario snapshots. Use the local walkthrough to rerun the experiment. [Full Relate graph in Neo4j Browser](https://juliancrespi.github.io/coherence-engine/#relate)

Use the [judge setup](../../README.md#run-the-judge-walkthrough) to start the loopback server without an API key. If the default port is busy, add `--port 0` and open the printed URL.
Read both source passages before selecting **Disconnect rename**.

| Run | `REVISED_BY` | Targets | Proposals | Effects | Receipts | North | Handoff |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Initial, restored, or reset | Present | 1 | 1 | 0 | 0 | 48h | Open |
| Disconnect rename | Absent | 0 | 0 | 0 | 0 | 48h | Open |
| Simulated Operations approves | Present | 1 | 1 | 1 | 1 | 24h | Verified |

In every run, Delivery can read the same two passages. South stays at 48 hours. Both monthly jobs stay at 720 hours.
Under **Verifier**, inspect the persisted scheduler and independent inbox. The approved run delivers `notify-8` to `north-customer-inbox` after 24 hours.
**Discover** becomes available after you inspect that receipt. It shows the historical Product replay.

In the local walkthrough, each control creates a fresh Relate and SQLite store. Approval reruns the deterministic fixture and produces the verified readback in that same execution.
Reset starts another run with approval withheld. Browser tabs on one server share the current experiment. A stale action requires the judge to reload its current state.

Run `.venv/bin/python -B docs/hackathon-review/verify_north_decision.py` to reproduce the three scripted cases outside the browser.
The experiment tests dependence on one relationship in this fixture. Comparative retrieval benefit and unaided first-time usability require separate evidence.

The submitted 90-second film follows the archive and North cases. An unaided first-time walkthrough and second-machine setup remain open. [Build evidence](../BUILD.md#north-judge-controls-mvp) · [Current submission status](../APPLICATION.md#devpost-project-record)

## Historical verdict and priorities

**Provisional verdict: 76/100, conditional on eligibility.** DutyPath, PaidOnce, and CueWeave would place ahead of Coherence Engine in the 12-entry sample. A target of **91/100** is credible if a first-time judge can make Maya’s decision, break its evidence, and verify the result. This is an independent assessment of the November 29 build. Neo4j determines eligibility and scores.

1. **Give the judge the relationship control.** Keep both documents visible. Disconnect the scheduler rename in Relate. Show the proposal disappear. Restore it and recover one North proposal.
2. **Finish one job for one user.** Maya takes over Delivery after her predecessor leaves. Let her trace one changed promise to one job, request approval, and close the handoff on the recipient’s receipt.
3. **Make the entry easy to judge.** Put the key-free run, its expected result, and a short film first. Verify the path with an unfamiliar Delivery or Operations practitioner. Licensing is **on hold** at the project owner’s direction.

## 1. Eligibility and judge access

| Review finding | Consequence for the entry |
| --- | --- |
| **Public repository and mode confirmed.** The repository had the required `relate` topic and the recommended `relate-neo4j-hackathon` topic. The saved Devpost draft identified the correct repository, **Single file**, and `data/north.rl`. | Keep the repository public and tagged through the December 17 winner announcement. The judges can reopen the packaged graph without a database server. [Repository](https://github.com/JulianCrespi/coherence-engine) · [Official rules §§3–4](https://relate.devpost.com/rules) |
| **Submission incomplete at review.** On November 29, the entrant form showed **Draft · 3/5 steps done**. The project story existed and the video field was empty. | Section 4 accepts a working demo link or a video up to two minutes. The form marked its YouTube/Vimeo field required. A captioned film playable without sign-in or payment satisfies both. The deadline is **December 11, 2026, 6 p.m. PST / 11 p.m. Santiago**. [Official rules §§1, 4](https://relate.devpost.com/rules) |
| **A public rehearsal film exists.** Its MP4 returned HTTP 200 without credentials. Inspection confirmed audio, captions, the older *Coherence Machine* name, and about 47 seconds of Product footage. It lasts 117.02 seconds. | The root README leads to a loopback address after local setup. Publish the entry’s final film near that setup and in Devpost. The old film is evidence of a rehearsal. [Rehearsal and film](../../research/evidence/demo-rehearsal/rehearsal-receipt.md) · [Reviewed README](https://github.com/JulianCrespi/coherence-engine/blob/e8fde4c46b6dc488f479794b295fcd2cc21683d6/README.md) |
| **License eligibility ON HOLD as of November 30.** Section 3 encourages open-source licensing. Section 8 describes code as governed by an entrant-chosen open-source license. The project’s proprietary license permits judges to download, install, run, and evaluate it. | Testing permission is clear. Eligibility under both sections remains unresolved. No organizer contact or license change is authorized under this hold. Section 8 separately grants promotional rights over submission materials. Keep the scoring forecast conditional. [License](../../LICENSE) · [Official rules §§3, 8](https://relate.devpost.com/rules) |
| **Contest-period origin supported; disclosure needs completion.** The overview welcomes extensions. The controlling rules require a new project begun during the contest and allow disclosed reuse. The contest opened November 11 at 6 p.m. PST. The proposal dates to November 23. The root public commit dates to November 25 in Santiago. | State what preceded the contest, what the entrant built during it, and which components came from others. Identify earlier Daydreamer research, the reused OrgForge components and notice, Relate, Qwen3 1.7B, and significant Codex assistance. Commit dates alone cannot establish every imported file’s provenance. [Overview](https://relate.devpost.com/) · [Rules §3](https://relate.devpost.com/rules) · [First commit](https://github.com/JulianCrespi/coherence-engine/commit/447de5f812534931e8354150d70a45a13b54f484) · [Application](../APPLICATION.md) · [OrgForge attribution](../../research/pilots/orgforge-native) · [Organizer’s reuse clarification](https://relate.devpost.com/forum_topics/45954-eligibility-question-new-project-that-reads-data-from-an-earlier-personal-project) |
| **Judge access differs between replay and Ask Both.** The core replay works without a model account, model weights, or key. Live Ask Both uses OpenAI GPT-6.2 Sol Low through a signed-in Codex CLI and removes API-key environment variables. | Exclude live Ask Both from the judged feature set. For any paid feature entered for judging, §4 requires the provider, model and key-entry instructions. Judges supply their own keys. Show the feature working in the demo. [Ask Both implementation](../../coherence_engine/north_ask.py) · [Official rules §4](https://relate.devpost.com/rules) · [Organizer’s access clarification](https://relate.devpost.com/forum_topics/46003-how-should-we-give-judges-private-access-to-a-live-demo) |

The review could not certify each entrant’s age, location, affiliations, household restrictions, team eligibility, or third-party and employer rights. The entrant must check these declarations and rights to film assets. Final submission and organizer acceptance were unverified. [Official rules §§2–4, 8](https://relate.devpost.com/rules)

## 2. What a judge can use

The hands-on audit used a clean public checkout of [revision `e8fde4c46b6dc488f479794b295fcd2cc21683d6`](https://github.com/JulianCrespi/coherence-engine/tree/e8fde4c46b6dc488f479794b295fcd2cc21683d6).

**Ran.** Python 3.14.4 on macOS arm64 installed pinned Relate 1.2.0. All 27 demo tests passed. The replay reproduced 12 recorded model tool requests against fresh Relate and simulator state. Port 8765 was occupied on the review machine. Adding `--serve --port 0` printed a working loopback address. The packaged and rebuilt North graph snapshots agreed at both cutoffs. Maya saw 48 hours on Day 13, then 24 hours on Day 14, when the Day 10 amendment became known. The extracted archive reader verified 20/20 daily checkpoints. The reviewer did not run the live model comparison or regenerate the historical study. [Setup](../../README.md) · [Replay](../../judge_replay.py) · [North graph](../../coherence_engine/north_memory.py) · [Archive](../../research/archive/README.md)

**Used in the browser.** The walkthrough opened on Maya’s agent and session identity. Respond exposed Ari’s note, the later rename, Stan’s approval, and a separate inbox receipt. Selecting the rename replaced Ari’s passage, although the storyboard called for both passages together. The primary **Next · Discover** button bypassed Verifier. A judge could finish the walkthrough without seeing delivery. The Product view did distinguish the verified handoff from Noor’s pending trial. [Projection](../../coherence_engine/judge_view.py) · [Scene controls](../../viewer/viewer.js) · [Original storyboard](../DEMO.md)

**The decision.** Can Maya propose changing North’s `notify-8` to 24 hours? The signed amendment gives the obligation. Ari’s note identifies component `north-critical`. The later Operations record names its current job. Relate follows these relationships using Maya’s permissions and cutoff. Stan owns approval. A separate simulated recipient inbox establishes whether delivery happened. [Gateway and simulator](../../demo_store.py)

### One relationship changes the result

The reviewer ran three cases with a deterministic tool driver. Each opened a fresh, disposable Relate store and SQLite simulator. Both evidence records and their text remained present in all three cases. [Runnable check](verify_north_decision.py)

| Input changed | Proposals | Scheduler and independent inbox |
| --- | ---: | --- |
| Complete path and exact simulated Operations approval | 1 | One effect. North’s `notify-8` changed to 24 hours. Its inbox received one notice at 24 hours. |
| Only the component-to-rename `REVISED_BY` relationship omitted | 0 | Target unresolved. Zero effects and receipts. Both critical jobs kept 48 hours. |
| Complete path with Operations approval withheld | 1 pending | Zero effects and receipts. Both critical jobs kept 48 hours. |

South kept 48 hours and both monthly jobs kept 720 hours in every case. Existing tests also withhold each source separately. The relationship-only case isolates what this implementation needs to propose a repair. A competent search system could also reason from the same records. Testing comparative advantage requires a separate experiment. [Source controls and retry checks](../../tests/test_demo.py)

To reproduce the three cases, install the pinned project dependency, then run this command from the repository root:

```sh
.venv/bin/python -B docs/hackathon-review/verify_north_decision.py
```

**Inspected.** The replay checks recorded requests, applies the recorded synthetic Operations approval, and compares newly executed effects with the trace. The viewer renders role-scoped projections from that run. A reviewer can inspect observed states. Interactive withholding, approval, and rerunning a disconnected graph are proposed product changes. [Replay](../../judge_replay.py) · [Viewer](../../coherence_engine/judge_view.py)

## 3. Position in the reviewed field

The November 29 gallery sweep covered all five pages and 113 distinct listings. The reviewer examined 12 entries in depth, including all five requested competitors. Devpost pages, repositories and linked demo or film surfaces were inspected where available. Several video players could not be played. The field notes identify which results were executed, inspected, or reported by each entrant. [Gallery](https://relate.devpost.com/project-gallery) · [All 12 project reviews, creators and sources](FIELD.md)

Three entries ranked higher within this sample. **DutyPath** let a judge change one material and see the rule and duty change in three markets. **PaidOnce** made the consequence of ignoring a bank reversal explicit: the refund due fell to zero. **CueWeave** changed the selected cover when a backstage duty moved. Each made the input, decision, and consequence easy to see. [Field comparisons](FIELD.md)

Coherence Engine’s distinction is the chain of responsibility. Maya inherits enough evidence to identify one job. Stan retains the authority to change it. The recipient supplies separate evidence of delivery. That distinction survives a missing relationship, a withheld approval, and an unaffected-site check.

## 4. Score and path to 91

The official rubric has five criteria. This forecast assumes the entry qualifies and is submitted. The score is a reviewer judgment. The ranges describe an improved candidate and do not predict a field-wide placement. [Official rubric §5](https://relate.devpost.com/rules) · [Organizer’s scoring clarification](https://relate.devpost.com/forum_topics/45915-a-few-clarifications-on-judging-stores-and-running-entries)

| Criterion | Reviewed | Target | Credible range | Deduction and evidence required to earn the target |
| --- | ---: | ---: | ---: | --- |
| Relate and connected context | 23/30 | 28 | 27–29 | The traversal controls the decision, but the viewer hides its decisive link. With both passages visible, a judge disconnects the rename and gets zero proposals. Restoring it yields exactly one North proposal. [Runnable check](verify_north_decision.py) |
| Functionality and completeness | 20/25 | 23 | 22–23 | The replay works, but navigation skips verification. The judge must be able to withhold, inspect, approve, and verify. Withholding leaves zero effects. Approval produces one effect and one receipt. Repeating the action produces no duplicate. [Simulator](../../demo_store.py) |
| Usefulness | 14/20 | 17 | 16–17 | The problem is concrete. Human use remains unverified. Three unfamiliar people, including a Delivery or Operations practitioner, must handle an unseen handoff unaided. Record correct action or hold, approver, closure evidence, time, wrong actions and help. Ask the practitioner when this would matter. [Checkpoint](../../HANDOFF.md) |
| Documentation and reproducibility | 11/15 | 14 | 14–15 | The README worked on one clean checkout. Vision precedes setup, the film is buried, and the fallback port is missing. A novice on a second clean machine must reach the receipt within five minutes. Ask which requests were recorded, which operations reran, and which system supplied the receipt. [Setup](../../README.md) |
| Creativity | 8/10 | 9 | 8–9 | Changed deadlines and organizational memory have close competitors. The distinctive idea is that inherited knowledge and approval rights can pass to different people. In an unfamiliar case, the viewer must explain a justified hold and what would establish delivery. [Storyboard](../DEMO.md) · [Field](FIELD.md) |
| **Total** | **76/100** | **91** | **87–93** | The lower end assumes clean setup, a visible relationship test, a readable receipt, and a complete entry. The upper end also requires unaided practitioner use and a concrete account of its value. |

## 5. Ranked build plan

Design for an incoming service-delivery lead inheriting a changed customer commitment. The finished workflow starts with the signed term and ends when the separate recipient inbox confirms the authorized repair.

| Rank and effort | Artifact and change | Acceptance test | Criteria affected |
| --- | --- | --- | --- |
| 1 · First 30 minutes | Narrow the proposed entry in the application record to the key-free North workflow. Mark licensing on hold in release notes. | The story identifies the user, one decision, and the closure evidence. The release exposes the unresolved eligibility status. [Application](../APPLICATION.md) | Eligibility, usefulness |
| 2 · Next 2½ hours | Add **Disconnect rename / Restore rename** to Respond. Reuse the native gateway, disposable fixtures and independent verifier. | Both source records stay visible. Disconnecting the edge yields zero targets, proposals, effects and receipts. Restoring it yields one proposal. Withheld approval yields zero effects. Reset reproduces all three cases. | Relate, functionality |
| 3 · Last hour of the first four | Pin both passages with the shared component in view. Replace the primary jump to Discover with **Inspect repair → Verify delivery**. | From the opening screen, primary actions reach the separate receipt. A judge can read both passages and identify the South 48-hour control without searching viewpoints. | Relate, usefulness, documentation |
| 4 · Next day, 2 hours | Give Operations a simulated approval control. Show pending, withheld, approved, and verified separately. | Delivery cannot self-approve. The exact North revision, job and window bind approval. The independent receipt gates closure. Retries create no second effect or receipt. | Functionality, usefulness |
| 5 · 1½ hours | Rewrite the README opening and Devpost story. Put the decision, film, Python 3.14 command, expected receipt, port fallback, and disclosure first. | Record OS, elapsed time and any assistance on a second clean machine. The reviewer reaches the receipt within five minutes and identifies the boundary between replay and fresh execution. | Documentation, Relate |
| 6 · 1½ hours | Rehearse with three unfamiliar people, including one Delivery or Operations practitioner. Vary the job names in the task. Ask, “What would you change, and when would you close this?” | All three identify the right job or justified hold, the approver, and the closure evidence. At least one operates the missing-link case unaided. Preserve first answers, time, errors and help. Fix a recurring miss and retest with a fresh viewer. | Usefulness, functionality, creativity |
| 7 · 3 hours | Film the candidate build, add captions, and prepare the final Devpost fields and preview. | A signed-out viewer can watch the full film in under two minutes. A clean local run reproduces the final frame. The entrant owns final submission. | Documentation, usefulness, eligibility |
| 8 · Only with remaining time | Add a no-install North demo if setup caused a rehearsal miss. Otherwise add a second reusable fixture for the same decision. | Hosted and local runs agree on intact, disconnected, and withheld cases. Label hosted snapshots. An unseen case must work with renamed jobs and support a justified hold. | Relate, functionality, creativity |

**Product** belongs behind a supporting link. Two independent events and a forwarded copy support a proposal owned by Noor. Its trial and connector check remain open. **Live Ask Both** belongs in later work outside the judged release. **The four-week archive** supports inspection. **The receiver study** belongs in the research appendix. Defer further trials until a fresh protocol is ready. Give the next available hour to an unfamiliar Delivery lead using the product. [Project checkpoint](../../HANDOFF.md) · [Research results](../../research/RESULTS.md)

## 6. Film the decision in 110 seconds

Keep a readable label on screen for recorded model calls and simulated business systems. Capture the actual candidate build. The ten-second margin allows for export and end cards. [Official video requirements](https://relate.devpost.com/rules)

| Time | Screen and narration |
| --- | --- |
| 0–10 s | Show **North due in 24h · South due in 48h** beside two scheduler jobs set to 48h. “Maya takes over today. Which job can she safely ask Operations to change?” |
| 10–24 s | Open the signed North amendment and Maya’s fresh Delivery session. Show her permission to read Ari’s unfinished handoff. Keep the decision visible. |
| 24–43 s | Put Ari’s note and the Operations rename side by side. Highlight `north-critical` in both passages, then `notify-8`. Show the North proposal. |
| 43–61 s | **The graph proof.** Disconnect only the rename relationship. Keep both records visible. Rerun the decision and show **Target unresolved · 0 proposals · 0 changes**. Restore the edge. One proposal returns. |
| 61–78 s | Show the pending proposal and zero scheduler effects. Switch to simulated Operations. Stan approves that revision, job, site and window. Apply one change. |
| 78–99 s | Open the separate simulated North inbox. Show recipient, `notify-8`, and **24 hours elapsed** together. Show South at 48 hours. Mark North verified after the receipt arrives. |
| 99–110 s | Hold on the receipt. “Maya found the right job. Stan authorized the change. The customer inbox confirms delivery.” End with the repository and key-free replay command. |

**Recording gate.** Run the intact and missing-edge paths from the user interface. Check both evidence panes, refusal of self-approval, exactly one approved effect, the independent receipt, and primary navigation. Rehearse the final sequence without narration coaching. After one viewing, ask the viewer why the amendment alone was insufficient, why Maya chose that job, who could approve it, and what proved delivery.

## Research evidence and next measurements

**Repository-reported result.** In the separate 20-business-day synthetic pair, ordinary record search verified five of six on-time effects. Relate plus the Coherence Pass verified four of six. Operations verified 2/2 and Product 1/1 in both arms. Commercial verified 2/2 versus 1/2. Engineering verified 0/1 versus 0/1. HarborQueue remained unassessed in both arms and Whitecap in the Relate arm. The possible treatment-minus-search difference ranges from −33.3 to +16.7 percentage points. Neither arm verified a late recovery. Comparative benefit, reviewer time savings, and longitudinal learning remain unproven. [Sealed paired readout](../../research/pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md)

**Later evidence.** In the three-case receiver replay, both HarborQueue receivers read the exact record. The search receiver requested an independent rerun. The Relate receiver accepted the replay and kept field recovery open. Whitecap’s receiver accepted the destination wording and kept signed terms open. The original grades stand. In the separate clock-label smoke test, only one of four receivers opened the exact record. Neither labeled view was opened. The film rehearsal assessed a model reading six captioned frames. It leaves unaided human recall open. [Results](../../research/RESULTS.md) · [Checkpoint](../../HANDOFF.md) · [Rehearsal](../../research/evidence/demo-rehearsal/rehearsal-receipt.md)

1. **Measure evidence delivery first.** Check the normal handoff. If it already supplies the exact authorized readback, record that finding. Otherwise compare its separate lookup with including the same readback in the handoff. Freeze record version, role, cutoff, response budget, clock labels and decision gate. Count exposure only when the successful response returns the exact evidence. Count required actions by role and total review minutes. Preserve missing, restricted and too-late controls. Record justified refusals. [Receiver protocol](../../research/VALIDATION_ROADMAP.md#receiver-evidence-delivery)
2. **Track coverage, decisions and effects separately.** A newly assessable case improves coverage. Independently verified, authorized action before the deadline improves on-time performance. Record wrong actions, rework, recurrence and reviewer effort. The original six-effect readout left ambiguity, trace coherence, harm and effort unassessed. Preserve denominators and original grades. [Readout](../../research/pilots/orgforge-paired/LIVE-SIX-EFFECTS-02.md) · [Scorecard](../../research/pilots/aster-harbor-paired-evaluator/README.md)
3. **Test comparative benefit on fresh cases.** Give competent record search with ordinary joins and Relate the same facts, roles, access, deadlines, and evidence display. Hold the Coherence Pass fixed. Measure verified on-time actions and incorrect actions. Check whether equal outcomes took less reviewer time. Evaluate the pass separately with retrieval fixed. An increase in acceptance alone can include unsafe acceptances. After both arms deliver exact evidence, test clock labels with matched and reversed clock ordering. [Measures, denominators and acceptance evidence](../../research/VALIDATION_ROADMAP.md#measure-improvements-in-a-fresh-pair)

## Submission checklist

See the [application record](../APPLICATION.md#devpost-project-record) for the December 10 draft state and [recording plan](../DEMO.md#judge-walkthrough-and-film) for the final film.

- [ ] Record the owner’s eventual licensing disposition. Eligibility remains **on hold**. Confirm entrant, employer and asset-rights declarations before submission.
- [ ] Put the title, intended user, decision, synthetic systems, earlier research, contest-period work, third-party components and significant AI use in Devpost.
- [ ] Verify the public repository, required `relate` topic, **Single file** mode, `data/north.rl`, and final revision. Keep access through December 17.
- [ ] Run a second clean setup. Include the key-free command, expected receipt, port fallback and reproducible relationship control.
- [ ] Attach the final captioned film. Verify signed-out playback from the Devpost preview. Use authorized imagery and unmodified Neo4j marks if included.
- [ ] Check that a judge can use every advertised feature under the documented setup. Keep live Ask Both outside the judged feature set.
- [ ] When the owner decides to enter, submit by December 11 at 11 p.m. Santiago. Verify submitted status and the public links.

**End the judged workflow at the North inbox.** The receipt gives the judge one observable outcome that required Maya’s recovered evidence, Stan’s authority, and the customer’s independent confirmation.
