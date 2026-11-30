# Aster Harbor Instruments OrgForge simulation

The four-week scenario completed under GPT-6.2 Sol Low for planning and
generation. Normal review cleared the final signed-in launch under the
account's ordinary terms for this fictional run. The archive verifies 20
checkpoints, 948 model calls, four in-run staffing changes, and 396 files.
[Launch receipt](../../evidence/archive-and-preview/orgforge-launch-receipt.md) · [Run verification](../../evidence/archive-and-preview/aster-harbor-four-weeks/verification.json) ·
[Archived corpus](../../evidence/archive-and-preview/aster-harbor-four-weeks/corpus)

[The scenario](scenario.yaml) covers 20 business days, eight departments, 12 initial personas, two arrivals, and two departures. Teams disagree about how old a sensor reading can be before they stop calling it current. Former staff left gaps in replay and field-validation knowledge. The native planner and writers decide how the company responds.

## Adversarial preflight

The [pre-run audit](PRE_RUN_AUDIT.md) records the review of scenario steering, model isolation, roster changes, native pipeline coverage, and evidence collection. The [manifest](manifest.json) identifies the exact inputs and runtime. The original [blocked clearance](clearance.json) binds the refusal to that manifest. It records the pre-launch state. The launch receipt covers the separate approved attempt. The launcher's model check rejects other presets before creating output.

The native Jira, Slack, and telemetry compatibility checks passed before execution. The [collector](collect.py) checks the complete calendar, staffing events, and persisted artifacts before it exports a corpus. Findings about misalignment or drift require generated records.

## Use the run as evidence

The native simulator used relationship weights and selected context for
its personas. The Relate graph was built from the completed records.
The scenarios, blocked receipts, and launch evidence remain the record of
what ran. Startup, journal writes and agent-to-agent coordination belong to
a separate [research workflow](../../../docs/PROJECT_SPEC.md#employee-agent-workflow-for-the-next-aster-harbor-study).
[Relate replay](../../RELATE-MEMORY.md) ·
[Improvements and verification](IMPROVEMENTS.md) ·
[Bounded receiver replay](../orgforge-paired/RECEIVER-READBACK.md) ·
[Run findings and export differences](../../evidence/archive-and-preview/aster-harbor-four-weeks/FINDINGS.md)

## Partial local attempt

A separately audited Qwen attempt stopped after company setup. It wrote zero business-day summaries and zero business-day checkpoints. Its inputs and partial records are preserved under `local-artifact/orgforge-aster-harbor-local-20261127`. Qwen is disallowed for OrgForge.
