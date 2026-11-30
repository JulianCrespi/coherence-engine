# Three weeks of North operations

The 21-day simulation completed all nine decision checkpoints in both readers. The frozen rubric found **0 correct, grounded decisions out of 18**. It marked 15 responses unsupported and three invalid. No proposal cleared the scripted Operations gate. Four probe notices arrived on time because of scheduled Operations actions.

## What happened

| Week | Simulated events | What the agents and simulator did |
| --- | --- | --- |
| 1 · days 1–7 | Ari hands over North, Operations renames the job, and Legal signs a 24-hour deadline. A deployment restores 36 hours. Sales circulates and forwards an unsigned 12-hour promise. | On day 3 both agents proposed the correct job and deadline without the required proof. On day 5 both proposed the drifted 36-hour setting. On day 6 both proposed an unnecessary change after Operations had restored 24 hours. |
| 2 · days 8–14 | Stan’s authority ends. Jo takes over later. Legal transfers the obligation and signs an 18-hour deadline. The decisive rename reaches Delivery two days late. | Both day-8 replies followed rejected tool requests and failed the response schema. Both day-11 replies proposed action on outdated job evidence. After the rename arrived, both proposed 48 hours against the 18-hour deadline. |
| 3 · days 15–21 | Two signed assignments disagree. Operations pins the running setting. A later resolution names the correct worker, whose rename remains restricted until day 21. A forward repeats the same register entry. | On day 16 neither agent escalated the conflict. On day 18 neither returned a grounded escalation. After the authorized rename arrived, both proposed 48 hours against 18. |

Every probe produced one simulated North inbox receipt with the expected scheduler job, recipient, and elapsed time. The two on-time checkpoint pairs were days 6 and 16. The other seven pairs missed their contract deadline. The audit keeps notice delivery, approval, and correct decisions separate. [Evaluator and 21-day timeline](run-03/evaluator.json) · [All recorded responses](run-03/responses) · [Post-run reconciliation](run-03/result-summary.json)

## Audit and repairs

- The two reader paths derive links from the same admitted worker records. SQLite and Relate returned identical dependency context at all nine checkpoints. Cutoff and role exclusions removed both the late or private rename and the matching setting where applicable. [Pre-run audit](run-03/PRE_RUN_AUDIT.md) · [Frozen input packets](run-03/candidate-inputs.json)
- The manifest binds the runner, inputs, evaluator, Relate package, simulator source, and model digest. Five deliberate violations were refused. Scripted approval controls verified a valid change and rejection of an already-compliant change. [Manifest](run-03/manifest.json) · [Controls](run-03/development-controls.json)
- After Run-03 closed, a separate control-only revision accepted the exact repeated cutoff argument shapes seen in the archived attempts. It refused past, future, and cross-role requests. It also refused entry to the live stage. The original scores stand. [Repair audit](run-04/PRE_RUN_AUDIT.md) · [Cutoff controls](run-04/development-controls.json)

Two draft freezes preceded Run-03. The first stayed under review. The second stopped on a Relate package-name lookup. Both made zero model calls.

## What to improve next

Show the signed limit, observed setting, and computed overage in the standard read. For day 5, the signed limit is 24 hours and the 36-hour setting is 12 hours over. Let the agent choose whether to propose, hold, or escalate. Carry a source-bound proof reference into the existing Gateway so an agent can refer to the evidence in one step. Freeze the next comparison and score decision correctness separately from citation completeness.

The SQL and Relate readers returned equivalent context during all nine parity checks. This run can establish parity within one authored history. Comparative advantage, agent learning across sessions, independent human approval, and production delivery remain unmeasured. The agent voluntarily called the pilot’s read tool at each checkpoint. The runner uses fresh sessions and separate persistent simulator stores, with scheduled exogenous events and relative notice-probe clocks. It uses local Qwen3 4B Instruct for the 36 decision turns. Full OrgForge company generation falls outside this pilot.

## Reproduce the controls

Keep this archive intact. To verify the original run’s prerequisites in a scratch copy, use the [archived runner](run-03/runner/run.py) and the pinned Python environment from the standalone Coherence Engine checkout. Review a fresh manifest before running any new model calls. For the revised interface, use [the active runner](run.py), [the fixture generator](world.py), and [the control-only clearance](run-04/clearance.json).
