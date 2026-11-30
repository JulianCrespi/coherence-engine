"""An attributed observation writer for a separate fictional employee-agent pilot."""

from hashlib import sha256
import json

from agent_bootstrap import BootstrapDenied, Startup

SUBJECT_LABELS = {"owner": "Employee", "self": "EmployeeAgent", "work": "WorkItem"}
PEER_LINKS = {"peer_request": "REQUESTED_INPUT_FROM", "peer_reply": "RESPONDED_TO_AGENT"}


class ObservationDenied(ValueError):
    """The source, subject, active assignment, or grant cannot support this write."""


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class ObservationJournal:
    def __init__(self, graph):
        self.graph = graph
        self.startup = Startup(graph)

    def write(self, *, bound_agent_id, simulation_day, session_id, subject_kind, evidence_id, text,
              recorded_at=None, effective_at=None):
        if (subject_kind not in SUBJECT_LABELS or not isinstance(text, str)
                or not text.strip() or len(text) > 1500):
            raise ObservationDenied("Invalid observation subject or text")
        boot = self.startup.restore(bound_agent_id=bound_agent_id, simulation_day=simulation_day,
                                    session_id=session_id)["identity"]
        params = {"author": boot["agent_id"], "evidence": evidence_id, "day": boot["day"]}
        witnesses = self.graph.execute(
            "MATCH (author:EmployeeAgent {id:$author})-[:PERMITTED_BY]->"
            "(:JournalGrant {operation:'observation.write'}), "
            "(e:EvidenceEvent {id:$evidence})-[:RECORDED_FOR]->(author) "
            "WHERE e.day <= $day "
            "RETURN e.id AS id, e.day AS observed_day, e.kind AS kind, "
            "e.sha256 AS sha256, e.work AS work, e.peer AS peer, e.reply_to AS reply_to",
            params,
        ).fetchall()
        if len(witnesses) != 1:
            raise ObservationDenied("No authorized source witness")
        witness = dict(witnesses[0])
        if witness["kind"] not in {"work_update", *PEER_LINKS}:
            raise ObservationDenied("Unsupported evidence kind")

        subject = {"owner": boot["owner_id"], "self": boot["agent_id"],
                   "work": witness["work"]}[subject_kind]
        if not subject:
            raise ObservationDenied("No admitted subject")
        record_id = "observation:" + digest([boot["agent_id"], subject, evidence_id])
        existing = self.graph.execute(
            "MATCH (o:AgentObservation {id:$id}) RETURN o.text AS text, o.session AS session",
            {"id": record_id},
        ).fetchall()
        if existing:
            if len(existing) != 1 or existing[0]["text"] != text.strip():
                raise ObservationDenied("Observation already recorded with different content")
            return {"id": record_id, "status": "existing"}

        work = witness["work"]
        assignments = self.graph.execute(
            "MATCH (:EmployeeAgent {id:$author})-[:WORKS_ON]->(w:WorkItem {id:$work}) "
            "RETURN w.id AS id",
            {**params, "work": work},
        ).fetchall()
        if len(assignments) != 1:
            raise ObservationDenied("Agent lacks an admitted work assignment")

        relation = PEER_LINKS.get(witness["kind"]) if subject_kind == "work" else None
        peer = witness["peer"]
        prior_id = None
        if relation:
            if peer == boot["agent_id"]:
                raise ObservationDenied("A peer must differ from the author")
            try:
                self.startup.restore(bound_agent_id=peer, simulation_day=witness["observed_day"],
                                     session_id=session_id)
                self.startup.restore(bound_agent_id=peer, simulation_day=boot["day"],
                                     session_id=session_id)
            except BootstrapDenied as error:
                raise ObservationDenied("Peer has no active assignment") from error
            if witness["kind"] == "peer_reply":
                requests = self.graph.execute(
                    "MATCH (:EmployeeAgent {id:$peer})-[:AUTHORED]->(request:AgentObservation)"
                    "-[:REQUESTED_INPUT_FROM]->(:EmployeeAgent {id:$author}), "
                    "(request)-[:EVIDENCED_BY]->(:EvidenceEvent {id:$request}), "
                    "(request)-[:ABOUT]->(:WorkItem {id:$work}) "
                    "WHERE request.day <= $observed_day RETURN request.id AS id",
                    {"peer": peer, "author": boot["agent_id"], "request": witness["reply_to"],
                     "work": work, "observed_day": witness["observed_day"]},
                ).fetchall()
                if len(requests) != 1:
                    raise ObservationDenied("No matching earlier request")
                prior_id = requests[0]["id"]

        params.update({"id": record_id, "subject": subject, "work": work, "peer": peer,
                       "reply_to": prior_id, "text": text.strip(), "session": session_id,
                       "recorded_at": recorded_at, "effective_at": effective_at})
        previous_autocommit = self.graph.autocommit
        self.graph.autocommit = False
        try:
            self.graph.execute(
                "MATCH (a:EmployeeAgent {id:$author}), (e:EvidenceEvent {id:$evidence}), "
                f"(s:{SUBJECT_LABELS[subject_kind]} {{id:$subject}}) "
                "CREATE (o:AgentObservation {id:$id, text:$text, day:$day, "
                "session:$session, recorded_at:$recorded_at, effective_at:$effective_at, "
                "status:'attributed_observation'}), "
                "(a)-[:AUTHORED]->(o)-[:ABOUT]->(s), (o)-[:EVIDENCED_BY]->(e)",
                params,
            ).consume()
            if relation:
                self.graph.execute(
                    f"MATCH (o:AgentObservation {{id:$id}}),(p:EmployeeAgent {{id:$peer}}) "
                    f"CREATE (o)-[:{relation}]->(p)",
                    params,
                ).consume()
            if prior_id:
                self.graph.execute(
                    "MATCH (o:AgentObservation {id:$id}),(r:AgentObservation {id:$reply_to}) "
                    "CREATE (o)-[:ANSWERS_REQUEST]->(r)",
                    params,
                ).consume()
            self.graph.commit()
        except Exception:
            self.graph.rollback()
            raise
        finally:
            self.graph.autocommit = previous_autocommit
        return {"id": record_id, "status": "created"}
