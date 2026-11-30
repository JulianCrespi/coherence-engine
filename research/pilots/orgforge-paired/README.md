# Paired Aster Harbor study

Use this pilot to prepare a fresh native OrgForge comparison. The shared
inputs define 20 business days, four staffing changes, eight external
disruptions, and six evaluator cases across four business layers. Both arms
use the same model, clock, employee grants, and session cap. Each gets
its own native database and output. The evaluator and its grades stay
outside the actor tools.

The first completed matched trial has a [live readout](LIVE08-RESULTS.md)
and a [daily KPI export](results/live08-daily-kpis-by-layer.csv).

The six-effect follow-up sealed all 40 live checkpoints and independently
reconciled both exports. [Six-effect live readout](LIVE-SIX-EFFECTS-02.md)

## Qualify the receiver clock labels

Use the project interpreter with PyMongo and the local Aster Harbor
fixture. Use fresh directories for the manifest and the output.

```sh
python -B clock_label_study.py freeze /tmp/clock-label-frozen
python -B clock_label_study.py qualify /tmp/clock-label-frozen /tmp/clock-label-output \
  --audited-sha256 "$ADR194_AUDITED_MANIFEST_SHA"
```

Set `ADR194_AUDITED_MANIFEST_SHA` to the reviewed manifest hash returned by
the freeze. The runner verifies its sources and evaluator before opening
localhost. It writes two pairs of exact tool receipts and distinct native
decisions. The scripted runner makes zero provider calls.
[Audit](qualification/ADR-194-CLOCK-LABEL-AUDIT.md) ·
[Qualification receipt](results/adr-194-clock-label-qualification.json)

## Verify the offline admission

1. Run `study.py freeze` with a fresh destination, the audited native
   `src` tree, and the original comparator. Pass `--pair-id` for a new pair.
2. Run `native_stage.py` with that freeze, the same source, and a fresh
   scratch directory. It composes and compiles the native overlays. Its
   empty renderer catalog verifies the refusal before inference.
3. Run `scope_check.py` with the same freeze and a fresh scratch directory.
   It compares every employee-day over the authored disruptions. It also
   records scripted, repeat-safe no-change slots in native Relate.
4. Test the scoped journal and native search independently. Use the exact
   source receipt and retain failures.

Use the pinned OrgForge Python environment for native and Atlas checks.
Use the Relate environment for graph checks. For a combined check, expose
only the installed Relate package through an isolated import directory.
Set CrewAI storage to a disposable directory and disable telemetry.

[Preflight](PREFLIGHT.md) · [Native world](NATIVE-WORLD.md) ·
[Actor admission](NATIVE-ACTOR.md) · [Relate pass](RELATE-ARM.md) ·
[Scoped journal](PAIRED-JOURNAL.md) · [Planner fixtures](PLANNER-RENDERERS.md)

## Prepare shared native genesis

Use `shared_genesis.py freeze INPUTS STAGE SRC` to hash one starting-state
run. Run `verify` with the resulting digest before requesting normal launch
clearance. That review covers only shared genesis. Run `verify_genesis_copy.py`
once per arm with a common verification tag and separate output directories.
It restores the snapshot in a dedicated verification namespace. It keeps
native bootstrap logs outside the restored export tree.

The paired native config suppresses unscheduled AWS and Snyk alerts, and the
flow overlay suppresses planner-dependent incidents and pre-standup vendor
draws. The fixed disruptions are still stored at their scheduled native
day. Employee choices, CRM responses, and document creation remain part of
native simulation. The archived configuration and evidence stay read-only.

[Genesis audit](GENESIS-AUDIT.md) · [Run evidence](run-evidence.json) ·
[Paired launch gates](../../PAIRED-READINESS.md)

## Qualify native day planning

The first-day planner qualification used the shared native snapshot and a
fresh Atlas verification database. Its offline recorder exercised the CEO,
all seven department planners, and the coordinator. The separately cleared
qualification completed nine signed-in Sol Low sessions on those routes.
Both stopped at the planning boundary before a business day closed.

[Planning audit](PLANNER-REHEARSAL-AUDIT.md) ·
[Planning receipts](planner-qualification-evidence.json) ·
[Scheduler runtime](SCHEDULER-RUNTIME.md) · [Account runtime](ACCOUNT-AUDIT.md)

The cleared native sprint qualification completed 18 signed-in Sol Low
sessions across native planning and sprint paths. It verified 21 Jira
tickets and 22 native events after Engineering ratified Product's proposal.
The isolated rehearsal stopped before the first business-day checkpoint.
[Sprint runtime](SPRINT-RUNTIME.md) · [Sprint receipts](planner-qualification-evidence.json)

The model-driven night runner and measured KPI adapter have offline tests.
The night runner needs treatment-native hooks, role records, and a scoped
next-session read. The scorecard needs both complete native tapes and
independent judgments at the frozen cutoffs.

[Nightly review](LIVE-NIGHT.md) · [Measured scorecards](KPI.md)

## Run the complete native loop

Use `paired_rehearsal.py` to freeze and execute each arm with recorded
replies. The rehearsal exercises 20 days against isolated Atlas databases
and requires native checkpoint readback. The treatment also needs all 20
night receipts and their fresh readers. The rehearsal makes zero live model calls.
To test the live clock failure, freeze the rehearsal with
`--replay-prefix` and the stopped attempt. The flag binds its 18 completed
planning and sprint replies. It is available only to the offline rehearsal.

Use `paired_live.py` to verify the matched rehearsal and freeze each live
manifest. It also verifies a successful scoped case probe on the same bridge.
Request normal host review before launching an exact live manifest.
Read the native, model, and case receipts before invoking the KPI adapter.
[Rehearsal audit](FULL-REHEARSAL-AUDIT.md) · [Live arm audit](LIVE-ARM-AUDIT.md) ·
[Case probe](CASE-PROBE-AUDIT.md) · [Full-loop evidence](full-loop-evidence.json)

After an arm completes, run `verify_exports.py FROZEN ARM VERIFICATION.json`
against its isolated simulator database. The verifier checks all 20 closes,
staffing, the sealed file inventory, and source records against their native
representations. It records differences without changing the corpus. Use
`--fixture` to verify an offline rehearsal.

Use `--operating-references` with the same reviewed artifact for both arms
when the study admits the four shared Confluence pages. To verify this scope
directly, set `ASTER_OPERATING_REF_ADMISSION`, `ASTER_OPERATING_REF_PREPARED`,
and `ASTER_OPERATING_REF_SNAPSHOT` to the exact artifacts and run
`python3 -m unittest test_operating_refs`. Set a fresh `ASTER_OPERATING_REF_MONGO_TAG`
starting with `oprefs` for the isolated database check.

## Qualify all six native effects

Use the [qualification protocol](qualification/PROTOCOL.md) and the same
[operational source template](operational-source-template.json) for both arms.
The fixture test accepts pinned prepared inputs and shared genesis through
`ASTER_SIX_EFFECT_PREPARED` and `ASTER_SIX_EFFECT_GENESIS`. Opt in to disposable
Atlas controls with `ASTER_SIX_EFFECT_ATLAS=1`. To retain the native proof,
set `ASTER_SIX_EFFECT_OUTPUT` to a new directory.

Pass the resulting `operational-sources.json` as `--deadline-capture` to each
full-loop rehearsal. Reconcile each rehearsal with `verify_exports.py`
and write its receipt to `export-verification.json` in the rehearsal
directory. For a six-effect live freeze, pass the qualification directory as
`--case-proof`. The live freeze verifies both rehearsal exports and all case
proofs before the normal host review.

[Evidence and case scope](DEADLINE-EFFECTS.md#next-scored-trial) ·
[Live admission](LIVE-ARM-AUDIT.md#fresh-clearance-for-the-six-effect-study)

## Replay receiver readback

Use the [bounded receiver replay](RECEIVER-READBACK.md) to inspect the
three unresolved cases from the full pair. Its audit and receipts record
the original cutoffs, isolated writes, and launch scope. The readout
records evidence exposure and decisions separately from deadline grades.
