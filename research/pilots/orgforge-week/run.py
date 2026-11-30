"""Run a controlled week using OrgForge lifecycle and the Relate demo."""

import argparse
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import mongomock
import networkx as nx
import relate

FIRST_DAY, DEPARTURE_DAY, LAST_DAY = 9, 10, 15
INCIDENT, BACKLOG = "NORTH-104", "NORTH-105"


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def simulate_week(source, evidence):
    def excluded(*args, **kwargs):
        raise RuntimeError("The pilot only runs scheduled departures and ticket routing")

    sys.path.insert(0, str(source / "src"))
    for name, hooks in {"agent_factory": ["make_agent"], "genesis": ["_domain_key", "_build_system_tags"]}.items():
        module = ModuleType(name)
        for hook in hooks:
            setattr(module, hook, excluded)
        sys.modules[name] = module
    from graph_dynamics import GraphDynamics
    from memory import Memory
    from org_lifecycle import OrgLifecycleManager

    chart = {"Delivery": ["Ari", "Maya"], "Product": ["Noor"]}
    leads = {"Delivery": "Maya", "Product": "Noor"}
    people = ["Ari", "Maya", "Noor"]
    personas = {name: {"expertise": [], "stress": 30} for name in people}
    config = {
        "simulation": {"start_date": "2026-11-01"},
        "org_chart": chart,
        "leads": leads,
        "personas": personas,
        "org_lifecycle": {
            "scheduled_departures": [{"name": "Ari", "day": DEPARTURE_DAY, "role": "Delivery engineer"}],
            "backfill": {"trigger_reasons": []},
        },
    }
    social = nx.Graph()
    for team, members in chart.items():
        for name in members:
            social.add_node(name, dept=team, is_lead=name == leads[team], external=False)
    social.add_edge("Ari", "Maya", weight=5.0)
    social.add_edge("Maya", "Noor", weight=3.0)
    (evidence / "jira").mkdir(parents=True)
    (evidence / "before").mkdir()
    with (
        patch.object(mongomock.Collection, "list_search_indexes", lambda self: [], create=True),
        patch.object(mongomock.Collection, "create_search_index", lambda self, *a, **k: None, create=True),
    ):
        memory = Memory(mongo_client=mongomock.MongoClient())
    for ticket, title in [(INCIDENT, "North acknowledgment incident"), (BACKLOG, "Review North handoff checklist")]:
        record = {"id": ticket, "title": title, "status": "In Progress", "assignee": "Ari", "linked_prs": []}
        memory.upsert_ticket(record)
        write(evidence / "before" / f"{ticket}.json", record)
    state = SimpleNamespace(active_incidents=[SimpleNamespace(ticket_id=INCIDENT, stage="investigating")])
    lifecycle = OrgLifecycleManager(
        config, GraphDynamics(social, config, memory), memory,
        chart, personas, people, leads, base_export_dir=str(evidence),
    )
    calendar = []
    for day in range(FIRST_DAY, LAST_DAY + 1):
        when = date(2026, 11, 1) + timedelta(days=day - 1)
        clock = SimpleNamespace(schedule_meeting=lambda *a, **k: datetime.combine(when, time(9)))
        departures = lifecycle.process_departures(day, when.isoformat(), state, clock)
        calendar.append({"day": day, "date": when.isoformat(), "departures": [d.name for d in departures]})
    oracle = list(memory._events.find())
    event_types = sorted(event["type"] for event in oracle)
    if event_types != ["employee_departed", "escalation_chain", "ticket_progress"] or "Ari" in people:
        raise RuntimeError(f"Unexpected lifecycle outcome: {event_types}")
    return calendar, oracle


def verify_tickets(store, evidence, oracle):
    with relate.connect(str(store)) as graph:
        for day, folder in ((FIRST_DAY, "before"), (DEPARTURE_DAY, "jira")):
            for ticket in (INCIDENT, BACKLOG):
                path = evidence / folder / f"{ticket}.json"
                row = read(path)
                graph.execute(
                    "MATCH (p:Person {name:$owner}) MERGE (t:OrgForgeTicket {id:$id}) "
                    "CREATE (v:OrgForgeTicketVersion {day:$day, status:$status, source:$source}) "
                    "CREATE (t)-[:HAS_VERSION]->(v)-[:ASSIGNED_TO]->(p)",
                    {"owner": row["assignee"], "id": row["id"], "day": day,
                     "status": row["status"], "source": f"evidence/orgforge/{folder}/{path.name}"},
                )
    with relate.connect(str(store), read_only=True) as graph:
        history = graph.execute(
            "MATCH (t:OrgForgeTicket)-[:HAS_VERSION]->(v:OrgForgeTicketVersion)-[:ASSIGNED_TO]->(p:Person) "
            "RETURN t.id AS id, p.name AS owner, v.day AS day, v.status AS status, v.source AS source "
            "ORDER BY t.id, v.day",
        ).data()
    events = {event["type"]: event["facts"] for event in oracle}
    expected = {
        (INCIDENT, FIRST_DAY): ("Ari", "In Progress"),
        (BACKLOG, FIRST_DAY): ("Ari", "In Progress"),
        (INCIDENT, DEPARTURE_DAY): (events["escalation_chain"]["new_owner"], "In Progress"),
        (BACKLOG, DEPARTURE_DAY): (events["ticket_progress"]["new_assignee"], "To Do"),
    }
    actual = {(row["id"], row["day"]): (row["owner"], row["status"]) for row in history}
    if len(history) != len(expected) or actual != expected:
        raise RuntimeError(f"Relate ticket readback does not match OrgForge: {actual}")
    return history


def run(source, output):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import demo_store
    from demo import ScriptedModel, Trace, run_demo, run_discovery

    output.mkdir(parents=True)
    evidence = output / "evidence"
    authored = evidence / "authored"
    authored.mkdir(parents=True)
    native = evidence / "orgforge"
    calendar, oracle = simulate_week(source, native)
    write(output / "orgforge-oracle.json", oracle)
    sources = {}
    for key, original in demo_store.SOURCES.items():
        path = authored / f"{key}.json"
        write(path, {"id": key, **asdict(original)})
        row = read(path)
        sources[key] = demo_store.Source(
            row["author"], row["recorded"], tuple(row["audience"]), row["passage"],
            f"evidence/authored/{path.name}#{row['anchor']}",
        )
    scenarios = {
        "complete": ((), False, ("verified", "discovery_proposed")),
        "scheduler-record-withheld": (("scheduler-change",), False, ("unresolved", None)),
        "independent-ticket-withheld": ((), True, ("verified", "discovery_unresolved")),
    }
    result = {"days": calendar, "runs": {}}
    with patch.object(demo_store, "SOURCES", sources):
        for scenario, (withheld, copied_only, expected) in scenarios.items():
            work = output / scenario
            work.mkdir()
            trace = Trace("orgforge-week-scripted")
            model = ScriptedModel()
            quiet = lambda message: None
            handoff = run_demo(work, model, trace, demo_store.approval_token, quiet, withheld)
            discovery = run_discovery(work, model, trace, quiet, copied_only) if handoff == "verified" else None
            if (handoff, discovery) != expected:
                raise RuntimeError(f"Unexpected {scenario} outcome: {(handoff, discovery)}")
            events = {event["event"]: event for event in trace.record["events"]}
            if scenario == "complete":
                result["complete"] = {
                    "inbox": events["verified_notice"]["receipt"],
                    "handoff": events["discovery_retained"]["handoff"],
                    "trial": events["discovery_retained"]["trial"],
                }
            if copied_only:
                blocked = events["discovery_unresolved"]
                if (blocked["independent_origins"], blocked["proposals"]) != (1, 0):
                    raise RuntimeError("The forwarded copy gained independent weight")
            trace.record.update(handoff_status=handoff, status=discovery or handoff)
            write(work / "trace.json", trace.record)
            result["runs"][scenario] = {"respond": handoff, "discover": discovery}
    result["orgforge_ticket_history"] = verify_tickets(output / "complete" / "handoff.rl", native, oracle)
    write(output / "week.json", result)
    print(json.dumps(result["runs"], indent=2))
    print(f"Evidence and run receipts: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Path to the OrgForge source tree")
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    run(args.source.resolve(), args.output.resolve())
