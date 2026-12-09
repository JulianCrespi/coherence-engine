"""Run the North judge controls in a fresh Relate and SQLite fixture."""

from pathlib import Path
from tempfile import TemporaryDirectory

import relate

from demo import ScriptedModel, Trace, run_demo
from demo_store import Denied, Gateway, SEED, approval_token, inspect_simulator


APPROVED = "intact_and_approved"
DISCONNECTED = "only_rename_edge_missing"
PENDING = "approval_withheld"
STATUSES = {APPROVED: "verified", DISCONNECTED: "unresolved", PENDING: "approval_pending"}
RENAME_EDGE = "       (component)-[:REVISED_BY {scope:'delivery'}]->(change),\n"
SOURCE_IDS = ("handoff-note", "scheduler-change")
REPAIR_FIELDS = ("id", "job", "site", "revision", "hours")
NORTH_REPAIR = ("repair:notice:north-v2", "notify-8", "north", "north-v2", 24)


def project_north_preview(connected, disconnected):
    """Expose the observed Home control without opening or changing a judge run."""
    if (
        connected["status"] != STATUSES[PENDING]
        or disconnected["status"] != STATUSES[DISCONNECTED]
        or not connected["rename_connected"]
        or disconnected["rename_connected"]
        or connected["sources"] != disconnected["sources"]
        or connected["component"] != disconnected["component"]
        or not connected["target"]
        or disconnected["target"] is not None
    ):
        raise Denied("The North preview does not isolate the rename link")
    return {
        "component": connected["component"],
        "connected_target": connected["target"],
        "disconnected_target": disconnected["target"],
    }


def scenario_seed(scenario):
    if scenario not in STATUSES:
        raise ValueError("Unknown North scenario")
    if SEED.count(RENAME_EDGE) != 1:
        raise Denied("North fixture must have exactly one targeted rename edge")
    return SEED.replace(RENAME_EDGE, "", 1) if scenario == DISCONNECTED else SEED


def run_north_scenario(scenario, *, expected_proposal=None):
    """Read the decision, scheduler, and inbox before discarding the store."""
    seed = scenario_seed(scenario)
    trace = Trace("judge-scripted-control")

    def approve(proposal):
        if scenario != APPROVED:
            return ""
        repair = tuple(proposal[field] for field in REPAIR_FIELDS)
        if repair != NORTH_REPAIR or (expected_proposal is not None and any(
            proposal[field] != expected_proposal.get(field) for field in REPAIR_FIELDS
        )):
            raise Denied("The North repair does not match the proposal under review")
        return approval_token(proposal)

    with TemporaryDirectory(prefix="coherence-north-") as root:
        work = Path(root).resolve()
        status = run_demo(work, ScriptedModel(), trace, approve, lambda _: None, seed=seed)
        with relate.connect(str(work / "handoff.rl"), read_only=True) as graph:
            gateway = Gateway(graph)
            delivery = gateway.bind("delivery")
            operations = gateway.bind("operations")
            sources = [gateway.source(delivery, key) for key in SOURCE_IDS]
            component = graph.execute("""
                MATCH (:Evidence {id:'handoff-note', scope:'delivery'})
                      -[:IDENTIFIES {scope:'delivery'}]->(c:Component {scope:'delivery'})
                RETURN c.id AS id
            """).single()["id"]
            rename_count = graph.execute("""
                MATCH (:Component {id:$component, scope:'delivery'})
                      -[r:REVISED_BY {scope:'delivery'}]->
                      (:Evidence {id:'scheduler-change', scope:'delivery'})
                RETURN count(r) AS n
            """, {"component": component}).single()["n"]
            pulse = gateway.pulse(delivery)
            path = gateway.job_path(delivery, pulse["event"])
            proposals = graph.execute("""
                MATCH (p:Proposal)
                RETURN p.id AS id, p.job AS job, p.site AS site, p.revision AS revision,
                       p.hours AS hours, p.state AS state
            """).data()
            effects = graph.execute("""
                MATCH (p:Proposal)-[:SCHEDULES]->(e:Effect)
                RETURN e.id AS id, p.job AS job, p.site AS site, p.revision AS revision,
                       p.hours AS hours, e.state AS state, e.approver AS approver
            """).data()
            handoff = gateway.context(delivery)["work"][0]
        simulator = inspect_simulator(work / "scheduler.sqlite")

    if status != STATUSES[scenario] or rename_count != int(scenario != DISCONNECTED):
        raise Denied("The observed North decision does not match the selected fixture")
    events = trace.record["events"]
    verified = next((event for event in events if event["event"] == "verified_notice"), None)
    clocks = next(event for event in events if event["event"] == "amendment_clocks")
    return {
        "prior_window_hours": clocks["known_on_effective_day"]["hours"],
        "scenario": scenario,
        "status": status,
        "component": component,
        "rename_connected": rename_count == 1,
        "sources": sources,
        "pulse": pulse,
        "target": path["job"] if path["status"] == "resolved" else None,
        "proposals": proposals,
        "effects": effects,
        "handoff": handoff,
        "operations": operations.principal,
        "delivery_approval_denied": any(e["event"] == "delivery_approval_denied" for e in events),
        "simulator": simulator,
        "before": verified["before"] if verified else simulator,
    }
