# Aster Harbor PBC functional preflight

Freeze the two roster inputs, (the run configuration and business-day
calendar), and verify the result against the archived roster checkpoints.
The checker can read the evaluator roster. The startup graph and context can
only receive projected identity, assignment, and clock fields.

| Failure mode | Control |
| --- | --- |
| A person and their agent collapse into one identity | Resolve distinct agent and owner node IDs through an explicit relationship. |
| A previous assignment survives a staffing change | Check every admitted agent on each of the 20 days against the archived roster. Test both arrival days and both departure days. |
| A task prompt changes the session's agent or grants new authority | Supply a task that claims another identity and admin rights. Verify the trusted runner binding stays in effect and startup grants only its read operation. |
| A denied session reaches its model adapter | Use a recording adapter. Feed it inactive and unknown identities and confirm zero invocations. |
| Identity carries evaluator information | Freeze the startup output fields and inspect the actual native node labels. The database contains no corpus or evaluator records. |
| A shared method receives credit without an independent trial | A plain structured lookup could also resolve this roster. This test establishes startup behavior for the Relate adapter. It has no comparative or model-behavior endpoint. |

The party name and scope let the human assess the prototype. The next agent
run must provide trusted bindings from its scheduler and show model receipts.
An identity shown in generated text establishes neither of those properties.

## Observation write controls

Use new fictional work events in a separate journal. The trusted fixture
registers sources, grants, and work assignments before agent writes.
The model's input cannot supply these fields. Accept peer links only for a
specific, witnessed request or reply. Test missing and late sources, another
agent's evidence, an inactive peer, a reply without its request, and a repeat
with changed content. After closing the writer, reopen the native journal and
check that admitted observations retained their author, subject, date, witness,
and specific handoff. The evaluator and original Aster Harbor run stay outside
the startup and write path. More edges bring no credit in this check.
