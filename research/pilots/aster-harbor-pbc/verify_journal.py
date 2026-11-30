"""Verify graph-backed journal writes and an evidence-linked peer handoff."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

import relate

from observation_journal import ObservationDenied, ObservationJournal, digest


def agent(name):
    return "agent:aster-harbor:" + name.casefold()


def seed(graph, roster):
    graph.execute("CREATE CONSTRAINT journal_observation_id FOR (n:AgentObservation) REQUIRE n.id IS UNIQUE").consume()
    graph.execute("CREATE CONSTRAINT journal_event_id FOR (n:EvidenceEvent) REQUIRE n.id IS UNIQUE").consume()
    graph.execute(
        "CREATE (:WorkItem {id:'pilot:freshness-evidence', title:'Verify what freshness evidence supports'}), "
        "(:JournalGrant {id:'fixture:observation-write', operation:'observation.write'})"
    ).consume()
    rows = []
    for employee in roster["employees"]:
        author = employee["agent"]
        graph.execute(
            "MATCH (a:EmployeeAgent {id:$author}), (w:WorkItem {id:'pilot:freshness-evidence'}), "
            "(g:JournalGrant {id:'fixture:observation-write'}) "
            "CREATE (a)-[:WORKS_ON]->(w), (a)-[:PERMITTED_BY]->(g)", {"author": author}
        ).consume()
        rows.append({"id": f"fixture:work:{employee['name']}", "author": author,
                     "day": employee["from_day"], "kind": "work_update"})
    rows.extend([
        {"id": "fixture:request", "author": agent("Teo"), "peer": agent("Jules"), "day": 15,
         "kind": "peer_request"},
        {"id": "fixture:reply", "author": agent("Jules"), "peer": agent("Teo"), "day": 16,
         "kind": "peer_reply", "reply_to": "fixture:request"},
        {"id": "fixture:inactive-peer", "author": agent("Teo"), "peer": agent("Ava"), "day": 15,
         "kind": "peer_request"},
        {"id": "fixture:orphan-reply", "author": agent("Jules"), "peer": agent("Teo"), "day": 16,
         "kind": "peer_reply", "reply_to": "fixture:missing"},
    ])
    for row in rows:
        source = {**row, "work": "pilot:freshness-evidence"}
        graph.execute(
            "MATCH (a:EmployeeAgent {id:$author}) CREATE "
            "(e:EvidenceEvent {id:$id, day:$day, kind:$kind, work:$work, peer:$peer, "
            "reply_to:$reply_to, sha256:$sha256})-[:RECORDED_FOR]->(a)",
            {"peer": None, "reply_to": None, **source, "sha256": digest(source)},
        ).consume()


def verify(bootstrap, output, roster):
    if output.exists():
        raise FileExistsError(output)
    shutil.copyfile(bootstrap, output)
    checks = []
    with relate.connect(str(output)) as graph:
        seed(graph, roster)
        journal = ObservationJournal(graph)

        def write(name, day, subject_kind, evidence_id, text, session="fixture-journal"):
            return journal.write(bound_agent_id=agent(name), simulation_day=day,
                                 session_id=session, subject_kind=subject_kind, evidence_id=evidence_id, text=text)

        for employee in roster["employees"]:
            name = employee["name"]
            for subject_kind, text in {
                "owner": "My owner is preparing a review of freshness evidence.",
                "self": "I collected the inputs for the review.",
                "work": "The review still needs the governing source.",
            }.items():
                out = write(name, employee["from_day"], subject_kind, f"fixture:work:{name}", text)
                assert out["status"] == "created"
        checks.append("All 14 employees wrote separately attributed owner, self, and work observations")
        request = write("Teo", 15, "work", "fixture:request", "I asked Jules to check the source.")
        response = write("Jules", 16, "work", "fixture:reply", "I replied with the clock evidence.")
        duplicate = write("Teo", 16, "work", "fixture:request", "I asked Jules to check the source.", "fresh")
        assert duplicate == {"id": request["id"], "status": "existing"}
        checks.append("A fresh session's identical retry preserved the existing observation")
        for case in [
            ("Teo", 15, "work", "fixture:request", "A different request"),
            ("Teo", 15, "work", "fixture:reply", "Someone else's evidence"),
            ("Jules", 15, "work", "fixture:reply", "Source exists tomorrow"),
            ("Teo", 15, "peer", "fixture:request", "Talk is enough for a generic link"),
            ("Teo", 15, "work", "fixture:inactive-peer", "Ask departed colleague"),
            ("Jules", 16, "work", "fixture:orphan-reply", "Reply to missing request"),
            ("Teo", 15, "work", "fixture:missing", "An unsupported claim"),
        ]:
            try:
                write(*case)
            except ObservationDenied:
                continue
            raise AssertionError(f"Unsafe observation accepted for {case[:4]}")
        graph.execute("MATCH (:EmployeeAgent {id:$id})-[r:PERMITTED_BY]->(:JournalGrant) DELETE r",
                      {"id": agent("Teo")}).consume()
        try:
            write("Teo", 16, "work", "fixture:request", "I asked Jules to check the source.")
        except ObservationDenied:
            pass
        else:
            raise AssertionError("A revoked grant allowed an observation retry")
        checks.append("Eight invalid writes were refused, including a retry after grant revocation")
    with relate.connect(str(output), read_only=True) as graph:
        count = graph.execute(
            "MATCH (a:EmployeeAgent)-[:AUTHORED]->(o:AgentObservation)-[:ABOUT]->(x), "
            "(o)-[:EVIDENCED_BY]->(e:EvidenceEvent) WHERE e.sha256 IS NOT NULL "
            "RETURN count(o) AS count"
        ).single()["count"]
        assert count == 44
        cases = graph.execute(
            "MATCH (jules:EmployeeAgent)-[:AUTHORED]->(reply:AgentObservation)"
            "-[:ANSWERS_REQUEST]->(request:AgentObservation)"
            "-[:REQUESTED_INPUT_FROM]->(jules), "
            "(teo:EmployeeAgent)-[:AUTHORED]->(request), (reply)-[:RESPONDED_TO_AGENT]->(teo), "
            "(request)-[:ABOUT]->(work:WorkItem)<-[:ABOUT]-(reply), "
            "(reply)-[:EVIDENCED_BY]->(e:EvidenceEvent) "
            "RETURN teo.id AS requester, jules.id AS respondent, work.id AS work, "
            "request.id AS request, reply.id AS reply, e.id AS witness"
        ).fetchall()
        assert len(cases) == 1 and cases[0]["request"] == request["id"] and cases[0]["reply"] == response["id"]
        checks.append("Reopen verified the work → request → peer reply path, pinned to source evidence")
    return {"status": "PASS", "scope": "Separate synthetic write fixture",
            "model_calls": 0, "checks": checks, "observations": count,
            "verified_exchange": dict(cases[0]), "database_sha256": sha256(output.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bootstrap", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("roster", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.bootstrap, args.output, json.loads(args.roster.read_text())), indent=2))


if __name__ == "__main__":
    main()
