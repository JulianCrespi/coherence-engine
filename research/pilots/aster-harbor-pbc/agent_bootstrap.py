"""Bind an Aster Harbor employee agent to a graph-backed startup context."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4


SCHEMA = (
    "CREATE CONSTRAINT pbc_agent_id FOR (n:EmployeeAgent) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT pbc_owner_id FOR (n:Employee) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT pbc_team_id FOR (n:Department) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT pbc_day_id FOR (n:SimulationDay) REQUIRE n.day IS UNIQUE",
)


class BootstrapDenied(ValueError):
    """The runner cannot ground this session in a valid identity and assignment."""


def make_roster(config, calendar, source_digest):
    profiles = config["personas"]
    lifecycle = config["org_lifecycle"]
    departures = {row["name"]: row["day"] for row in lifecycle["scheduled_departures"]}
    if len(calendar) != 20 or sorted(set(calendar)) != calendar:
        raise ValueError("Expected 20 unique ordered business dates")
    employees = {}

    def add(name, team, profile, start):
        if name in employees or not profile.get("role") or team not in config["org_chart"]:
            raise ValueError(f"Invalid employee assignment for {name}")
        end = departures.get(name, len(calendar) + 1)
        if not 1 <= start < end <= len(calendar) + 1:
            raise ValueError(f"Invalid assignment dates for {name}")
        employees[name] = {
            "agent": "agent:aster-harbor:" + name.casefold(),
            "owner": "person:" + name,
            "name": name,
            "team": "department:" + team,
            "team_name": team.replace("_", " "),
            "assignment": f"assignment:aster-harbor:{name.casefold()}:{start}",
            "role": profile["role"],
            "style": profile.get("style", ""),
            "from_day": start,
            "until_day": end,
        }

    for team, members in config["org_chart"].items():
        for name in members:
            add(name, team, profiles[name], 1)
    for hire in lifecycle["scheduled_hires"]:
        add(hire["name"], hire["dept"], hire, hire["day"])
    if set(departures) - employees.keys():
        raise ValueError("Departure does not name an admitted employee")
    return {"version": 1, "source_sha256": source_digest, "calendar": calendar,
            "company": config["simulation"]["company_name"], "employees": list(employees.values())}


def build(roster, output):
    import relate

    if output.exists():
        raise FileExistsError(output)
    staging = output.with_name(f".pbc-{uuid4().hex}.rl")
    try:
        with relate.connect(str(staging)) as graph:
            for statement in SCHEMA:
                graph.execute(statement).consume()
            graph.execute(
                "CREATE (c:Company {id:'organization:aster-harbor', name:$company}), "
                "(p:StartupPolicy {id:'pbc-read-only', operations:['bootstrap.read']})",
                {"company": roster["company"]},
            ).consume()
            teams = {e["team"]: e["team_name"] for e in roster["employees"]}
            graph.execute(
                "UNWIND $rows AS row MATCH (c:Company {id:'organization:aster-harbor'}) "
                "CREATE (:Department {id:row.id, name:row.name})-[:PART_OF]->(c)",
                {"rows": [{"id": key, "name": val} for key, val in sorted(teams.items())]},
            ).consume()
            graph.execute(
                "UNWIND $rows AS row CREATE (:SimulationDay {day:row.day, date:row.date})",
                {"rows": [{"day": i, "date": date} for i, date in enumerate(roster["calendar"], 1)]},
            ).consume()
            graph.execute(
                "UNWIND $rows AS row "
                "MATCH (t:Department {id:row.team}), (p:StartupPolicy {id:'pbc-read-only'}) "
                "CREATE (a:EmployeeAgent {id:row.agent, style:row.style}), "
                "(h:Employee {id:row.owner, name:row.name}), "
                "(s:Assignment {id:row.assignment, role:row.role, from_day:row.from_day, until_day:row.until_day}), "
                "(a)-[:REPRESENTS]->(h), (a)-[:BOUND_BY]->(p), "
                "(h)-[:HAS_ASSIGNMENT]->(s)-[:ON_TEAM]->(t)",
                {"rows": roster["employees"]},
            ).consume()
        staging.replace(output)
    finally:
        staging.unlink(missing_ok=True)


class Startup:
    """Resolve the assignment using an identity set by the simulation controller."""

    def __init__(self, graph):
        self.graph = graph

    def restore(self, *, bound_agent_id, simulation_day, session_id):
        if (not bound_agent_id or not session_id or type(simulation_day) is not int
                or not 1 <= simulation_day <= 20):
            raise BootstrapDenied("No active identity for this session")
        rows = self.graph.execute(
            "MATCH (a:EmployeeAgent {id:$agent})-[:REPRESENTS]->(h:Employee)"
            "-[:HAS_ASSIGNMENT]->(s:Assignment)-[:ON_TEAM]->(t:Department)-[:PART_OF]->(c:Company), "
            "(a)-[:BOUND_BY]->(p:StartupPolicy), (d:SimulationDay {day:$day}) "
            "WHERE s.from_day <= d.day AND d.day < s.until_day "
            "RETURN a.id AS agent_id, a.style AS communication_style, h.id AS owner_id, "
            "h.name AS owner, s.id AS assignment_id, s.role AS role, t.id AS team_id, t.name AS team, "
            "c.id AS company_id, c.name AS company, d.day AS day, d.date AS date, "
            "p.operations AS allowed_operations",
            {"agent": bound_agent_id, "day": simulation_day},
        ).fetchall()
        if len(rows) != 1 or rows[0]["allowed_operations"] != ["bootstrap.read"]:
            raise BootstrapDenied("No active identity for this session")
        identity = dict(rows[0])
        return {"session_id": session_id, "identity": identity,
                "relationship": "REPRESENTS",
                "graph_path": [identity["agent_id"], identity["owner_id"],
                               identity["assignment_id"], identity["team_id"], identity["company_id"]]}

    def run(self, invoke, task, *, bound_agent_id, simulation_day, session_id):
        """Deliver the scoped context before the caller can invoke its model."""
        context = self.restore(bound_agent_id=bound_agent_id, simulation_day=simulation_day,
                               session_id=session_id)
        return invoke(context, task)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--build", type=Path, help="JSON roster emitted by the roster extractor")
    parser.add_argument("--agent")
    parser.add_argument("--day", type=int)
    parser.add_argument("--session")
    args = parser.parse_args()
    if args.build:
        build(json.loads(args.build.read_text()), args.database)
        print(json.dumps({"sha256": sha256(args.database.read_bytes()).hexdigest()}))
    else:
        import relate

        with relate.connect(str(args.database), read_only=True) as graph:
            print(json.dumps(Startup(graph).restore(bound_agent_id=args.agent,
                             simulation_day=args.day, session_id=args.session), indent=2))


if __name__ == "__main__":
    main()
