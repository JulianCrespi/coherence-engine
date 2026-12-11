# Aster Harbor research

Coherence Engine asks whether a knowledge factory can help people and
agents maintain a shared view of company work as it changes across tools
and teams. The four-week OrgForge archive lets you trace contributions from
people and agents across ten simulated apps, including email, Jira, and Slack.

Aster Harbor Instruments is the fictional company across these scenarios.
The North demo examines one dependency between earlier evidence, a decision,
and its verified effect. The paired research uses a separate scenario with
20 business days, six scored effects per arm, and four business layers.

The evaluator reports the first unsupported dependency. It checks the
admitted source and version, role and cutoff access, actual exposure,
interpretation, authorized application, and independent effect by the
original deadline. A missing trace gives an unknown result. A receiver's
acceptance or decline remains a separate decision record.

## Observed results

| Study | Observed outcome |
| --- | --- |
| 20-day paired follow-up | Record search verified 5 of 6 on-time effects. Relate plus the Coherence Pass verified 4 of 6. Three outcomes remain unassessed. The study leaves comparative benefit open. |
| Receiver replay of the three unassessed cases | All three receivers opened the repaired evidence at their original simulated cutoffs. Two accepted and one declined. These are replay outcomes. |
| Offline deadline diagnosis | 24 on-time and 12 late effects matched their independent grades. Two terminal declines and 32 negative inputs matched expectations. The historical projection covered 144 case checkpoints and reproduced three original KPI exports byte for byte. Model calls were zero. |
| HarborQueue clock-label smoke test | Four sessions produced one exact readback, one correct clock report, and one acceptance, all from the concordant original-view case. Neither labeled-view receiver opened the exact record. The effect of labeling remains unmeasured. |

The two HarborQueue receivers in the three-case replay saw the same
evidence. One used the order in which measurements occurred. The other
used the order in which the system received them. Future comparisons
need to measure readback and clock interpretation separately.
[Recorded results and source counts](RESULTS.md)

The [CEO archive reader](pilots/aster-harbor-ceo/README.md) can answer
questions at two cutoffs when supplied with the matching read-only archive.

Open the [four-week archive and viewer](archive/README.md) to inspect
Aster Harbor Instruments across its business areas. The
[artifact index](evidence/README.md) links to the full paired readouts
and portable source receipts.

## Verify locally

Use the same Python 3.14 environment as the demo. Install the research
dependencies from the repository root.

```sh
.venv/bin/python -m pip install -r research/requirements.txt
(cd research/pilots/aster-harbor-paired-evaluator && ../../../.venv/bin/python -B -m unittest -q)
(cd research/pilots/orgforge-paired && ../../../.venv/bin/python -B -m unittest -q)
```

The fixture suite runs without model calls. For the optional native
OrgForge source tests, set `ASTER_HARBOR_ORGFORGE_SOURCE` to the audited
`src` directory. The [source manifest](pilots/orgforge-four-weeks/manifest.json)
pins its revision and hashes. The package uses the separate OrgForge and
CrewAI environment for those checks. Set `CREWAI_STORAGE_DIR` to an
absolute temporary directory and `CREWAI_DISABLE_TELEMETRY=true`.

The native effect qualification also requires an isolated MongoDB Atlas
local instance at `127.0.0.1:27031`. From
`research/pilots/orgforge-paired`, run
`ASTER_SIX_EFFECT_ATLAS=1 ../../../.venv/bin/python -B -m unittest -v test_six_effect_qualification`.
The test uses disposable namespaces and a scripted provider.

The [scorecard adapter](pilots/aster-harbor-paired-evaluator/README.md)
documents the grade and witness formats. The
[native qualification protocol](pilots/orgforge-paired/qualification/PROTOCOL.md)
documents the controls. Use the [validation roadmap](VALIDATION_ROADMAP.md)
to design a new study.
