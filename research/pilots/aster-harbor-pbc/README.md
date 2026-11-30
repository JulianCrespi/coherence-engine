# Aster Harbor employee startup and observation journal

PBC restores a stable employee-agent identity at each fresh start.
The simulation controller supplies the agent ID, session ID, and business day.
Relate resolves the human owner, the agent's relationship to that owner,
the active role and department, the date, and the permitted startup operation.
The graph returns a path from agent to owner, assignment, team and company.

The adapter stops before invoking the model if the binding has no active
assignment. A new session gets a new session ID and retains the agent ID.
The prototype projects all 14 employee identities from the completed run.
It checks eligibility against all 20 archived rosters. The original run and
the post-run viewer remain archival evidence.

## Give each agent a record of its contributions

An agent can add a dated, attributed observation about itself, its owner,
or its assigned work. Admission requires a separate write grant and a
permitted evidence event. A recorded request produces a typed link to
the peer. A reply points to the specific request on the same work item.
The writer rejects generic peer links and preserves the original on retries.
A written observation carries the agent's account of the work. Verification
of the text's substantive claim requires additional evidence.

In the test fixture, Teo requests evidence from Jules on a freshness review.
Jules records the reply. Both observations point to the same work item and
retain separate witnesses. All other connections in the fixture derive from
what the test actually admitted.

## Use these primitives in the live workflow

Bind each graph tool to the identity established at startup. An agent can
record a specific request or reply during work. The next runner must verify
delivery to the recipient's separate model session and scoped access to the
reply's evidence. Keep an observation, accepted lesson, and resulting action
as separate records. The proposed dreaming pass can propose a reusable
lesson from admitted observations at day close.
[Workflow](../../../docs/PROJECT_SPEC.md#employee-agent-workflow-for-the-next-aster-harbor-study) ·
[Validation](../../../docs/history/VALIDATION_ROADMAP.md#test-the-employee-agent-workflow) ·
[Completed run and proposed tests](../orgforge-four-weeks/IMPROVEMENTS.md)

## Run the checks

Use a Python environment with PyYAML to project the roster. Use the Relate
1.2.0 Python environment for the native store and the two independent checks.

```sh
python extract_roster.py "$ARCHIVE" > "$OUTPUT/pbc-roster.json"
python agent_bootstrap.py "$OUTPUT/aster-harbor-pbc.rl" --build "$OUTPUT/pbc-roster.json"
python verify_bootstrap.py "$OUTPUT/aster-harbor-pbc.rl" "$OUTPUT/pbc-roster.json" \
  "$ARCHIVE/evaluator/checkpoints.json"
python verify_journal.py "$OUTPUT/aster-harbor-pbc.rl" "$OUTPUT/aster-harbor-journal.rl" \
  "$OUTPUT/pbc-roster.json"
```

Verified startup produced 236 admitted and 44 refused employee-day pairs.
The write fixture accepted 44 observations. It rejected eight invalid writes
and reopened the file to verify the typed request and reply.

The next live simulation can call `Startup.run` before each model session.
Give the model only the scoped startup context and narrow journal methods.
Verify actual model calls, source binding, and cross-agent receipt independently.
The fixture performs no model calls or external sends. [Preflight](PREFLIGHT.md)

## Bounded live qualification

The separate [deadline receiver replay](../orgforge-paired/RECEIVER-READBACK.md)
shows how the same role binding supports a fresh read of saved native
evidence. Its witnesses use the original cutoffs and disposable storage.

Four independent signed-in sessions pinned GPT-6.2 Sol Low for one fictional
Tideglass assignment. Teo recorded a commercial observation and addressed
a request to Jules. Jules retrieved the request and recorded a reply tied to
the same work, the original request, and the engineering source version.
The tool receipts show ten successful calls and one scoped refusal.

The simulated night review published a candidate that distinguished packet
receipt order from device sample age. It retained exact spans from Jira,
Confluence, and Slack. A fresh Jules session retrieved the same records,
role, cutoff, and added candidate. The source review and reopened Relate file
verified the exchange and the night change. The candidate remains open.
Jules owns the next check and needs an implementation reference or a
timestamped replay trace.

[Launch and attempt ledger](live-qualification-evidence.json) ·
[Offline audit](QUALIFICATION-AUDIT.md) ·
[Independent verification](../../evidence/paired-development/aster-harbor-qualification/attempt-05/runtime/independent-verification.json) ·
[Night before](../../evidence/paired-development/aster-harbor-qualification/attempt-05/runtime/night-before.json) ·
[Night after](../../evidence/paired-development/aster-harbor-qualification/attempt-05/runtime/night-after.json)

The qualification runner reads three fictional source versions from its
frozen input file. It uses its own Relate store. The result covers neither
native OrgForge day-close integration nor an approved action and effect.
The signed-in client records the configured model and reasoning setting.
It exposes no independent attestation of the serving build.
[Paired launch readiness](../../PAIRED-READINESS.md)
