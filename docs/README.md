# Coherence Engine documentation

Coherence Engine explores a knowledge factory for people and their agents.
Relate connects dated, attributed work from several tools so teams can
inspect what changed and bring authorized evidence into a decision.

The 20-workday archive follows Aster Harbor Instruments, a fictional company.
North is a separate controlled example of using earlier work to verify a later
decision. The paired studies use independent synthetic scenarios at the same
company.

| Topic | Documentation |
| --- | --- |
| Project entry | [Setup](../README.md), [checkpoint](../HANDOFF.md), and [changelog](../CHANGELOG.md) |
| Session work | [Session guide](SESSION_GUIDE.md) and [contributor instructions](../AGENTS.md) |
| Judge walkthrough | [Setup](../README.md#run-the-judge-walkthrough), [film and storyboard](DEMO.md), [North controls evidence](BUILD.md#north-judge-controls-mvp), [hosted graph build](BUILD.md#github-pages-graph-exploration), [specification](PROJECT_SPEC.md), and [application record](APPLICATION.md) |
| Hackathon review | [Independent judge review and ranked build plan](hackathon-review/README.md), [field comparisons and credited creators](hackathon-review/FIELD.md), and [runnable North decision check](hackathon-review/verify_north_decision.py) |
| Design | [Viewer design](DESIGN.md), [original contract handoff proposal](DESIGN-v0.2.md), and [cross-team discovery](LINK-LENS.md) |
| Decisions | [Project governance](decisions/ADR-192-coherence-engine-session-governance.md), [Relate memory parity](decisions/ADR-193-relate-organizational-memory-parity.md), and [evaluation at the decision boundary](decisions/ADR-194-coherence-engine-evidence-evaluation.md) |
| Research | [Study workspace](../research/README.md), [results](../research/RESULTS.md), [validation roadmap](../research/VALIDATION_ROADMAP.md), and [evidence index](../research/evidence/README.md) |
| Archive | [Four-week simulation and viewer](../research/archive/README.md) and [CEO reader](../research/pilots/aster-harbor-ceo/README.md) |

The [historical checkpoint](history/HANDOFF.md) and
[historical roadmap](history/VALIDATION_ROADMAP.md) preserve earlier
decisions and context.


## Repository layout

| Location | Contents |
| --- | --- |
| [Root](../) | Demo, replay, Ask Both, Pages export, and Relate probe commands, plus project setup and contributor instructions |
| [coherence_engine](../coherence_engine/) | Archive readers, the Flint Pier projection, North controls, and graph views |
| [viewer](../viewer/) | Judge and Ask Both interfaces, fonts, illustrations, and the design contract |
| [tests](../tests/) | Demo regression tests, discovered by `python -m unittest` from the root |
| [data](../data/) and [fixtures](../fixtures/) | Packaged North store, recorded tool calls, and Flint Pier story selections |
| [docs](./) and [docs/history](history/) | Project guides, decisions, reviews, and historical records |
| [research/pilots](../research/pilots/) | Study-specific runners, protocols, tests, and locked inputs |
| [research/evidence](../research/evidence/) | Study outputs, readbacks, and receipts |
| [research/archive](../research/archive/) | Published archive package, reader, and research viewer |

The archive and study receipts account for most repository storage. Some pinned inputs and receipts have identical bytes. Their paths identify distinct roles in the archive and study manifests. Keep those paths stable for reproduction. Keep future demo test outputs outside the source tree.
