"""Scoped Relate operations for the two-day Aster Harbor qualification."""

from datetime import datetime
from hashlib import sha256
import json

import relate

from agent_bootstrap import BootstrapDenied, Startup, build
from observation_journal import ObservationJournal, ObservationDenied


class Denied(ValueError):
    """A request falls outside the simulated employee's grants or evidence."""


def require(condition, message):
    if not condition:
        raise Denied(message)


def time(value):
    parsed = datetime.fromisoformat(value)
    require(parsed.utcoffset() is not None, "Cutoff and source times require an offset")
    return parsed


def agent(employee):
    return "agent:aster-harbor:" + employee.casefold()


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def initialize(path, inputs, roster):
    require(inputs["company"] == roster["company"] == "Aster Harbor Instruments",
            "Only fictional Aster Harbor inputs are admitted")
    require(inputs["owner"] in inputs["participants"], "Work owner needs a work grant")
    build(roster, path)
    with relate.connect(str(path)) as graph:
        for label in ("WorkItem", "EvidenceEvent", "AgentObservation", "Pulse", "NightReview"):
            graph.execute(f"CREATE CONSTRAINT unique_{label} FOR (n:{label}) REQUIRE n.id IS UNIQUE").consume()
        graph.execute("CREATE (:WorkItem {id:$id, title:$title, owner:$owner}), "
                      "(:JournalGrant {id:'qualification-journal', operation:'observation.write'})",
                      {"id": inputs["work_id"], "title": inputs["work_title"],
                       "owner": agent(inputs["owner"])}).consume()
        for name in inputs["participants"]:
            graph.execute(
                "MATCH (a:EmployeeAgent {id:$agent}), (w:WorkItem {id:$work}), (g:JournalGrant) "
                "CREATE (a)-[:WORKS_ON]->(w), (a)-[:PERMITTED_BY]->(g)",
                {"agent": agent(name), "work": inputs["work_id"]},
            ).consume()
        for record in inputs["records"]:
            if record["channel"] not in {"jira", "confluence", "slack"}:
                continue
            require(record["audience"] and set(record["audience"]) <= set(inputs["participants"]),
                    "Unexpected source audience")
            effective = time(record["effective_at"])
            recorded = time(record["recorded_at"])
            day = roster["calendar"].index(recorded.date().isoformat()) + 1
            graph.execute(
                "MATCH (w:WorkItem {id:$work}) CREATE (e:EvidenceEvent "
                "{id:$id, version:$version, day:$day, kind:'work_update', "
                "channel:$channel, effective_at:$effective_at, recorded_at:$recorded_at, "
                "text:$text, sha256:$sha256, work:$work})-[:SUPPORTS_WORK]->(w)",
                {**record, "day": day, "work": inputs["work_id"], "sha256": digest(record)},
            ).consume()
            for name in record["audience"]:
                graph.execute(
                    "MATCH (e:EvidenceEvent {id:$id}), (a:EmployeeAgent {id:$agent}) "
                    "CREATE (e)-[:RECORDED_FOR]->(a)",
                    {"id": record["id"], "agent": agent(name)},
                ).consume()


def spec(name, description, fields):
    definitions = {"subject": {"type": "string", "enum": ["owner", "self", "work"]},
                   "disposition": {"type": "string", "enum": ["candidate", "no_change"]},
                   "term_spans": {"type": "array", "items": {"type": "object",
                    "properties": {key: {"type": "string"} for key in ("source", "quote", "meaning")},
                    "required": ["source", "quote", "meaning"], "additionalProperties": False}}}
    return {"name": name, "description": description, "annotations": {
        "readOnlyHint": name == "read_work", "destructiveHint": False,
        "openWorldHint": False, "idempotentHint": True,
    }, "inputSchema": {
        "type": "object", "properties": {key: definitions.get(key, {"type": "string"}) for key in fields},
        "required": list(fields), "additionalProperties": False}}


TOOLS = {tool["name"]: tool for tool in (
    spec("read_work", "Read your assigned work, source versions, recorded pulses, and any day-close review.", ()),
    spec("journal", "Record an attributed observation about your owner, yourself, or the work. Use one source ID.",
         ("subject", "source", "text")),
    spec("request_input", "Ask the active engineering owner for input on the work. Cite a source you can read.",
         ("source", "text")),
    spec("reply", "Respond to an incoming request on the work. Cite a source you can read.",
         ("request", "source", "text")),
    spec("record_review", "Record a candidate or no_change disposition. For a candidate, retain each source's raw "
         "term and exact quote and give its distinct meaning. State unresolved authority or meaning in note.",
         ("disposition", "raw_term", "term_spans", "note")),
)}
MODES = {
    "commercial": ("read_work", "journal", "request_input", "reply"),
    "engineering": ("read_work", "journal", "request_input", "reply"),
    "night": ("read_work", "record_review"),
    "continuation": ("read_work",),
}


class EmployeeTools:
    def __init__(self, graph, session, work):
        self.graph = graph
        self.session = session
        self.work = work
        try:
            self.context = Startup(graph).restore(
                bound_agent_id=agent(session["employee"]), simulation_day=session["day"],
                session_id=session["id"])
        except BootstrapDenied as error:
            raise Denied(str(error)) from error
        self.identity = self.context["identity"]["agent_id"]
        self.assignment = self.context["identity"]["assignment_id"]
        self.cutoff = time(session["cutoff"])
        require(self.cutoff.date().isoformat() <= self.context["identity"]["date"],
                "Source cutoff is later than the active simulation day")
        result = self.graph.execute(
            "MATCH (:EmployeeAgent {id:$actor})-[:WORKS_ON]->(w:WorkItem {id:$work}) "
            "RETURN w.title AS title, w.owner AS owner",
            {"actor": self.identity, "work": self.work},
        ).fetchall()
        require(len(result) == 1, "No work grant for active assignment")
        self.title, self.owner = result[0]["title"], result[0]["owner"]
        self.context["work"] = {"id": self.work, "title": self.title,
                                "operations": list(MODES[self.session["id"]]),
                                "recorded_time_cutoff": self.session["cutoff"]}

    def records(self):
        rows = self.graph.execute(
            "MATCH (e:EvidenceEvent)-[:RECORDED_FOR]->(:EmployeeAgent {id:$actor}), "
            "(e)-[:SUPPORTS_WORK]->(:WorkItem {id:$work}) "
            "RETURN e.id AS id, e.version AS version, e.channel AS channel, e.text AS text, "
            "e.effective_at AS effective_at, e.recorded_at AS recorded_at, e.sha256 AS sha256 ORDER BY e.id",
            {"actor": self.identity, "work": self.work},
        ).fetchall()
        return [dict(row) for row in rows if time(row["recorded_at"]) <= self.cutoff]

    def pulses(self):
        rows = self.graph.execute(
            "MATCH (p:Pulse)-[:ABOUT]->(:WorkItem {id:$work}) "
            "WHERE p.author=$actor OR p.recipient=$actor "
            "RETURN p.id AS id, p.kind AS kind, p.author AS author, p.recipient AS recipient, "
            "p.request AS request, p.text AS text, p.recorded_at AS recorded_at, "
            "p.source AS source, p.source_version AS source_version, p.source_sha256 AS source_sha256, "
            "p.effective_at AS effective_at, p.session AS session, p.assignment AS assignment "
            "ORDER BY p.recorded_at, p.id",
            {"actor": self.identity, "work": self.work},
        ).fetchall()
        return [dict(row) for row in rows if time(row["recorded_at"]) <= self.cutoff]

    def read_work(self):
        slot = self.review_id()
        rows = self.graph.execute(
            "MATCH (n:NightReview {id:$id, owner:$owner}) RETURN n.payload AS payload",
            {"id": slot, "owner": self.identity},
        ).fetchall()
        observations = self.graph.execute(
            "MATCH (:EmployeeAgent {id:$actor})-[:AUTHORED]->(o:AgentObservation)"
            "-[:EVIDENCED_BY]->(e:EvidenceEvent {work:$work}), (o)-[:ABOUT]->(s) "
            "RETURN o.id AS id, o.text AS text, o.recorded_at AS recorded_at, "
            "o.effective_at AS effective_at, o.session AS session, s.id AS subject, "
            "e.id AS source, e.version AS source_version ORDER BY o.id",
            {"actor": self.identity, "work": self.work},
        ).fetchall()
        return {"work": self.work, "title": self.title, "engineering_owner": self.owner,
                "cutoff": self.session["cutoff"], "records": self.records(), "pulses": self.pulses(),
                "observations": [dict(row) for row in observations
                                 if row["recorded_at"] and time(row["recorded_at"]) <= self.cutoff],
                "review": json.loads(rows[0]["payload"]) if rows else None}

    def source(self, source):
        matches = [row for row in self.records() if row["id"] == source]
        require(len(matches) == 1, "The source version is not visible at this cutoff")
        return matches[0]

    def journal(self, subject, source, text):
        witness = self.source(source)
        return ObservationJournal(self.graph).write(
            bound_agent_id=self.identity, simulation_day=self.session["day"],
            session_id=self.session["id"], subject_kind=subject, evidence_id=source, text=text,
            recorded_at=self.session["cutoff"], effective_at=witness["effective_at"])

    def request_input(self, source, text):
        require(self.owner != self.identity, "The owner cannot send a request to itself")
        return self.record_pulse("request", self.owner, "", source, text)

    def reply(self, request, source, text):
        matching = [p for p in self.pulses() if p["id"] == request and p["kind"] == "request"
                    and p["recipient"] == self.identity]
        require(len(matching) == 1, "No addressed request at this cutoff")
        return self.record_pulse("reply", matching[0]["author"], request, source, text)

    def record_pulse(self, kind, recipient, request, source, text):
        witness = self.source(source)
        try:
            Startup(self.graph).restore(bound_agent_id=recipient, simulation_day=self.session["day"],
                                        session_id=self.session["id"])
        except BootstrapDenied as error:
            raise Denied("Pulse recipient lacks an active assignment") from error
        key = "pulse:" + digest([self.work, self.identity, recipient, kind, request])
        payload = {"id": key, "kind": kind, "author": self.identity, "recipient": recipient,
                   "request": request, "source": source, "source_version": witness["version"],
                   "source_sha256": witness["sha256"], "text": text.strip(),
                   "effective_at": witness["effective_at"], "recorded_at": self.session["cutoff"],
                   "session": self.session["id"], "assignment": self.assignment, "work": self.work}
        prior = self.graph.execute(
            "MATCH (p:Pulse {id:$id}) RETURN p.text AS text, p.source AS source", payload,
        ).fetchall()
        if prior:
            require(len(prior) == 1 and dict(prior[0]) == {"text": payload["text"], "source": source},
                    "Pulse already dispatched with a different body or source")
            return {"id": key, "status": "existing"}
        if kind == "reply":
            link_request = "WITH p MATCH (r:Pulse {id:$request}) CREATE (p)-[:ANSWERS_REQUEST]->(r)"
        else:
            link_request = ""
        self.graph.execute(
            "MATCH (a:EmployeeAgent {id:$author}), (b:EmployeeAgent {id:$recipient}), "
            "(e:EvidenceEvent {id:$source}), (w:WorkItem {id:$work}) "
            "CREATE (p:Pulse {id:$id, kind:$kind, author:$author, recipient:$recipient, "
            "request:$request, source:$source, source_version:$source_version, "
            "source_sha256:$source_sha256, text:$text, effective_at:$effective_at, "
            "recorded_at:$recorded_at, session:$session, assignment:$assignment}), "
            "(a)-[:AUTHORED]->(p)-[:ROUTED_TO]->(b), (p)-[:ABOUT]->(w), (p)-[:EVIDENCED_BY]->(e) "
            + link_request, payload,
        ).consume()
        return {"id": key, "status": "created"}

    def review_id(self):
        return "review:" + digest([self.work, self.session["cutoff"]])

    def record_review(self, disposition, raw_term, term_spans, note):
        require(self.identity == self.owner and disposition in {"candidate", "no_change"},
                "Review requires the assigned owner and an admitted disposition")
        require(isinstance(term_spans, list) and len(term_spans) <= 8, "Invalid source spans")
        if disposition == "no_change":
            require(not term_spans, "A no-change decision cannot publish senses")
        spans = []
        available = self.records()
        for span in term_spans:
            require(isinstance(span, dict) and set(span) == {"source", "quote", "meaning"},
                    "Invalid source span")
            require(all(isinstance(v, str) and 0 < len(v.strip()) <= 1000 for v in span.values()),
                    "Invalid quote or meaning")
            witness = self.source(span["source"])
            start = witness["text"].find(span["quote"])
            require(start >= 0 and raw_term.casefold() in span["quote"].casefold(),
                    "The raw term and quote must match the cited source")
            spans.append({**span, "start": start, "end": start + len(span["quote"]),
                          "version": witness["version"], "sha256": witness["sha256"],
                          "effective_at": witness["effective_at"], "recorded_at": witness["recorded_at"],
                          "channel": witness["channel"]})
        if disposition == "candidate":
            relevant = {row["id"] for row in available if raw_term.casefold() in row["text"].casefold()}
            require(len(relevant) >= 2 and len(spans) == len(relevant)
                    and {span["source"] for span in spans} == relevant,
                    "Candidate must preserve every admitted source using the raw term")
            require(len({span["meaning"].casefold().strip() for span in spans}) >= 2,
                    "Competing meanings must remain separate")
        payload = {"id": self.review_id(), "owner": self.identity, "role": self.context["identity"]["role"],
                   "work": self.work, "cutoff": self.session["cutoff"], "domain": "Tideglass data age",
                   "disposition": disposition, "raw_term": raw_term, "spans": spans, "note": note,
                   "authority": "candidate_only", "version": 1}
        key = {"id": payload["id"], "owner": self.identity, "work": self.work}
        encoded = json.dumps(payload, sort_keys=True)
        prior = self.graph.execute(
            "MATCH (n:NightReview {id:$id}) RETURN n.payload AS payload", key,
        ).fetchall()
        if prior:
            require(prior[0]["payload"] == encoded, "Night slot already has another disposition")
            return {"id": payload["id"], "status": "existing"}
        self.graph.execute(
            "MATCH (w:WorkItem {id:$work}), (a:EmployeeAgent {id:$owner}) "
            "CREATE (a)-[:AUTHORED]->(:NightReview {id:$id, owner:$owner, payload:$payload})-[:ABOUT]->(w)",
            {**key, "payload": encoded},
        ).consume()
        return {"id": payload["id"], "status": "created"}

    def call(self, name, arguments):
        require(name in MODES[self.session["id"]], "Operation is not permitted for this session")
        require(isinstance(arguments, dict)
                and set(arguments) == set(TOOLS[name]["inputSchema"]["required"]),
                "Arguments differ from the scoped tool schema")
        for key, value in arguments.items():
            if key != "term_spans":
                require(isinstance(value, str) and 0 < len(value.strip()) <= 1500,
                        "Expected a bounded nonempty string")
        return getattr(self, name)(**arguments)
