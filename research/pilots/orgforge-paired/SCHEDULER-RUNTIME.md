# Native planner scheduler binding

## Audit before execution

The staged OrgForge planner uses a thread pool after the serial engineering
plan. Python context variables require an explicit copy at each submission.
The native fan-out handler catches ordinary exceptions and can publish a
fallback plan after an admission failure unless the scheduling boundary
stops the day.

The adapter binds the employee assignment, work, and clock at the planner
methods. It copies the active day into each submission. The provider receives
typed facts and exact record versions admitted by the source broker. The
admission receipt carries the digest of the discarded native prompt.

When an admission or planner call fails, the scheduler preserves its reason
and stops queued work from dispatching. If the native department parser reaches
its invalid-output fallback, the scheduler stops before native persistence.
For valid responses, OrgForge retains its parser, event validator, and event
order.

The publication callback runs after the CEO theme and each department plan
return. Each event carries its origin, stamp, admitted prompt digest, and
canonical output. Department publications exclude cross-department raw
signals. The source broker grants each later reader and rechecks the exact
version against its own cutoff.

## Offline verification

Run `python -B -m unittest -q test_scheduler_runtime` from this directory in
the pinned CrewAI environment. If the native source is elsewhere, set
`ASTER_HARBOR_ORGFORGE_SOURCE` to its unmodified `src` directory. The test
copies it to scratch before applying the reviewed actor overlay.

The positive control uses the native day planner, seven departments, and the
serial coordinator. The recorder collects admitted inputs and returns fixture
responses. The test verifies that the coordinator can read each publication
through its grant and that the opaque CRM sentinel stays out of every dispatched
packet. Denied controls supply a foreign record, a future record, and a
malformed model response. They test where dispatch, persistence, and publication
stop. The fixture makes zero provider calls and covers the planning stage.
