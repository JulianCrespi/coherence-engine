"""Bind attributable observations and case handoffs to isolated Relate work."""

from dataclasses import dataclass
import json

from relate_arm import changes, digest, encode, require, stamp, text_value

SUBJECTS = {"owner": ("owner_id", "ABOUT_OWNER"), "self": ("agent_id", "ABOUT_SELF"),
            "work": ("work", "ABOUT_WORK")}


def stored(graph, label, record_id):
    rows = graph.execute(
        f"MATCH (n:{label} {{id:$id}}) RETURN n.payload AS payload", {"id": record_id},
    ).fetchall()
    require(len(rows) <= 1, "Duplicate journal record")
    if not rows:
        return None
    record = json.loads(rows[0]["payload"])
    require(record["id"] == record_id and record["version"] == 1, "Malformed journal identity")
    return record


def exactly_one(graph, query, params):
    rows = graph.execute(query, params).fetchall()
    require(len(rows) == 1 and rows[0]["written"] == 1,
            "An authoritative node or relationship is missing or duplicated")


class PairedJournal:
    """Keep simulated work grants separate from identities and model arguments."""

    def __init__(self, arm, grants):
        self.arm = arm
        require(isinstance(grants, dict) and set(grants) == set(arm.case_owners),
                "Journal grants must cover the frozen work population")
        self.grants = {}
        for work, members in grants.items():
            require(isinstance(members, dict) and arm.case_owners[work] in members,
                    "Work owner requires an explicit journal grant")
            self.grants[work] = {}
            for name, ids in members.items():
                require(name in arm.agent_ids and isinstance(ids, list) and ids
                        and all(isinstance(key, str) and key.strip() for key in ids)
                        and len(set(ids)) == len(ids), "Invalid work or evidence grant")
                self.grants[work][name] = sorted(ids)
        self.contract = digest([arm.contract, self.grants])

    def initialize(self):
        with self.arm.writer(), self.arm.graph(read_only=False) as graph, changes(graph):
            markers = graph.execute("MATCH (p:PairedJournalPolicy) RETURN p.digest AS digest").fetchall()
            if markers:
                self._verify_policy(graph, markers)
                return
            for label in ("PairedJournalWork", "PairedObservation", "PairedPulse", "PairedReceipt"):
                graph.execute(
                    f"CREATE CONSTRAINT unique_{label} FOR (n:{label}) REQUIRE n.id IS UNIQUE"
                ).consume()
            graph.execute(
                "CREATE (:PairedJournalPolicy {digest:$digest})",
                {"digest": self.contract},
            ).consume()
            for work, owner in self.arm.case_owners.items():
                exactly_one(
                    graph,
                    "MATCH (p:PairedJournalPolicy {digest:$digest}), (e:Employee {name:$owner}) "
                    "CREATE (p)-[:SCOPES]->(w:PairedJournalWork {id:$work, grants:$grants})"
                    "-[:OWNED_BY]->(e) RETURN count(w) AS written",
                    {"digest": self.contract, "owner": owner, "work": work,
                     "grants": encode(self.grants[work])},
                )

    def _verify_policy(self, graph, markers=None):
        if markers is None:
            markers = graph.execute("MATCH (p:PairedJournalPolicy) RETURN p.digest AS digest").fetchall()
        require(len(markers) == 1 and markers[0]["digest"] == self.contract,
                "Journal does not match the frozen grant policy")

    def _identity(self, graph, name, cutoff, work):
        self._verify_policy(graph)
        require(isinstance(name, str) and isinstance(work, str)
                and name in self.grants.get(work, {}), "No grant for this employee and work")
        rows = graph.execute(
            "MATCH (:PairedJournalPolicy {digest:$digest})-[:SCOPES]->"
            "(w:PairedJournalWork {id:$work})-[:OWNED_BY]->(e:Employee) "
            "RETURN w.grants AS grants, e.name AS owner",
            {"digest": self.contract, "work": work},
        ).fetchall()
        require(len(rows) == 1 and rows[0]["grants"] == encode(self.grants[work])
                and rows[0]["owner"] == self.arm.case_owners[work],
                "Native journal work grant or owner changed")
        return self.arm._identity(graph, name, cutoff)

    def bind(self, principal, cutoff, work_id, *, session_id):
        """Bind a caller from controller state before offering any work tools."""
        text_value(session_id, "controller session", 200)
        with self.arm.graph() as graph:
            identity = self._identity(graph, principal, cutoff, work_id)
        return JournalSession(self, principal, cutoff, work_id, session_id, identity["assignment_id"])


@dataclass(frozen=True, slots=True)
class JournalSession:
    journal: PairedJournal
    principal: str
    cutoff: str
    work: str
    session_id: str
    assignment: str

    @property
    def arm(self):
        return self.journal.arm

    def _identity(self, graph, principal=None):
        name = self.principal if principal is None else principal
        identity = self.journal._identity(graph, name, self.cutoff, self.work)
        if name == self.principal:
            require(identity["assignment_id"] == self.assignment, "Bound employee assignment changed")
        return identity

    def _source(self, graph, evidence, *, principal=None):
        name = self.principal if principal is None else principal
        require(isinstance(evidence, dict) and set(evidence) == {"id", "version"},
                "Cite an exact admitted source ID and version")
        source_id = text_value(evidence["id"], "evidence ID", 200)
        require(type(evidence["version"]) in (int, str), "Invalid evidence version")
        require(source_id in self.journal.grants[self.work].get(name, []),
                "Source is outside the work evidence grant")
        records = self.arm._eligible(graph, name, self.cutoff, {source_id})
        matches = [row for row in records if row["version"] == evidence["version"]
                   and type(row["version"]) is type(evidence["version"])]
        require(len(matches) == 1, "Source version is not visible at the bound cutoff")
        row = matches[0]
        return {key: row[key] for key in ("id", "version", "channel", "source_locator",
                                          "recorded_at", "effective_at", "sha256")}

    def _retry(self, graph, label, record_id, body):
        prior = stored(graph, label, record_id)
        if prior:
            require(stamp(prior["recorded_at"]) <= stamp(self.cutoff),
                    "Existing action falls after the bound cutoff")
            require(all(prior.get(key) == value for key, value in body.items()),
                    "An existing journal action has different content, assignment, or evidence")
            return {"status": "existing", "record": prior}
        return None

    def _payload(self, record_id, body):
        return {"id": record_id, "version": 1, "work": self.work, "principal": self.principal,
                "assignment": self.assignment, "session_id": self.session_id,
                "recorded_at": self.cutoff, **body}

    def observe(self, action_id, subject, evidence, text):
        text_value(action_id, "action key", 150)
        text_value(text, "observation")
        require(isinstance(subject, str) and subject in SUBJECTS, "Invalid observation subject")
        record_id = "observation:" + digest([self.work, self.principal, action_id])
        with self.arm.writer(), self.arm.graph(read_only=False) as graph, changes(graph):
            identity = self._identity(graph)
            reference = self._source(graph, evidence)
            subject_key, relationship = SUBJECTS[subject]
            subject_id = self.work if subject == "work" else identity[subject_key]
            body = {"action_id": action_id, "subject_kind": subject, "subject_id": subject_id,
                    "text": text, "evidence": reference, "assignment": self.assignment,
                    "authority": "attributed_observation"}
            retry = self._retry(graph, "PairedObservation", record_id, body)
            if retry:
                return retry
            payload = self._payload(record_id, body)
            subject_node = {"owner": "e", "self": "a", "work": "w"}[subject]
            exactly_one(
                graph,
                "MATCH (a:EmployeeAgent {id:$actor})-[:REPRESENTS]->(e:Employee {name:$principal}), "
                "(w:PairedJournalWork {id:$work}), (v:PairedSourceVersion {id:$version}) "
                "CREATE (a)-[:AUTHORED]->(o:PairedObservation {id:$id, payload:$payload}), "
                "(o)-[:ABOUT]->(w), (o)-[:EVIDENCED_BY]->(v), "
                f"(o)-[:{relationship}]->({subject_node}) RETURN count(o) AS written",
                {"actor": identity["agent_id"], "principal": self.principal, "work": self.work,
                 "version": digest([reference["id"], reference["version"]]), "id": record_id,
                 "payload": encode(payload)},
            )
            return {"status": "created", "record": payload}

    def observations(self):
        """Read the bound actor's earlier observations for this work."""
        with self.arm.graph() as graph:
            identity = self._identity(graph)
            rows = graph.execute(
                "MATCH (:EmployeeAgent {id:$actor})-[:AUTHORED]->(o:PairedObservation)"
                "-[:ABOUT]->(:PairedJournalWork {id:$work}) "
                "OPTIONAL MATCH (o)-[:EVIDENCED_BY]->(v:PairedSourceVersion) "
                "RETURN o.payload AS payload, collect(v.digest) AS witnesses",
                {"actor": identity["agent_id"], "work": self.work},
            ).fetchall()
            visible = []
            for row in rows:
                record = json.loads(row["payload"])
                if stamp(record["recorded_at"]) <= stamp(self.cutoff):
                    self._verify_evidence(graph, record, row["witnesses"])
                    visible.append(record)
        return sorted(visible, key=lambda row: (stamp(row["recorded_at"]), row["id"]))

    def _verify_evidence(self, graph, item, digests):
        evidence = {key: item["evidence"][key] for key in ("id", "version")}
        require(self._source(graph, evidence) == item["evidence"]
                and digests == [item["evidence"]["sha256"]], "Native journal evidence no longer matches")

    def _verify_delivery(self, graph, actor_id, message_id, receipt_id):
        rows = graph.execute(
            "MATCH (a:EmployeeAgent {id:$actor})-[:RECORDED]->(d:PairedReceipt {id:$receipt})"
            "-[:DELIVERS]->(m:PairedPulse {id:$message})-[:ROUTES_TO]->(a) "
            "RETURN count(d) AS receipts",
            {"actor": actor_id, "receipt": receipt_id, "message": message_id},
        ).fetchall()
        require(len(rows) == 1 and rows[0]["receipts"] == 1,
                "Native recipient receipt is missing or duplicated")

    def request(self, action_id, evidence, text):
        owner = self.arm.case_owners[self.work]
        require(owner != self.principal, "A handoff requires a distinct owner")
        return self._send("request", action_id, evidence, text, recipient=owner)

    def reply(self, request_id, action_id, evidence, text):
        text_value(request_id, "request ID", 200)
        return self._send("reply", action_id, evidence, text, request_id=request_id)

    def _send(self, kind, action_id, evidence, text, *, recipient=None, request_id=None):
        text_value(action_id, "action key", 150)
        text_value(text, "handoff")
        if kind == "request":
            record_id = "request:" + digest([self.work, self.principal, action_id])
        else:
            record_id = "reply:" + digest([self.work, self.principal, request_id])
        with self.arm.writer(), self.arm.graph(read_only=False) as graph, changes(graph):
            identity = self._identity(graph)
            receipt_id = None
            if kind == "reply":
                request = stored(graph, "PairedPulse", request_id)
                require(request and request["kind"] == "request" and request["work"] == self.work
                        and request["recipient"] == self.principal
                        and self.arm.case_owners[self.work] == self.principal
                        and request["session_id"] != self.session_id
                        and stamp(request["recorded_at"]) <= stamp(self.cutoff),
                        "No eligible addressed request in this independently bound work session")
                recipient = request["principal"]
                receipt_id = "delivery:" + digest(request_id)
                receipt = stored(graph, "PairedReceipt", receipt_id)
                require(receipt and receipt["recipient"] == self.principal
                        and receipt["assignment"] == self.assignment
                        and receipt["message"] == request_id
                        and stamp(request["recorded_at"]) <= stamp(receipt["recorded_at"]) <= stamp(self.cutoff),
                        "An eligible recipient read receipt is required before replying")
                self._verify_delivery(graph, identity["agent_id"], request_id, receipt_id)
            target = self._identity(graph, recipient)
            reference = self._source(graph, evidence)
            require(self._source(graph, evidence, principal=recipient) == reference,
                    "Handoff evidence must be visible to both parties")
            body = {"action_id": action_id, "kind": kind, "recipient": recipient,
                    "recipient_assignment": target["assignment_id"], "request": request_id,
                    "delivery": receipt_id, "text": text, "evidence": reference,
                    "assignment": self.assignment, "authority": "simulated_handoff_record"}
            retry = self._retry(graph, "PairedPulse", record_id, body)
            if retry:
                return retry
            payload = self._payload(record_id, body)
            linked = ""
            if request_id is not None:
                linked = (
                    "WITH p MATCH (r:PairedPulse {id:$request}), (d:PairedReceipt {id:$delivery}) "
                    "CREATE (p)-[:ANSWERS_REQUEST]->(r), (p)-[:AFTER_DELIVERY]->(d) "
                )
            exactly_one(
                graph,
                "MATCH (a:EmployeeAgent {id:$actor}), (b:EmployeeAgent {id:$target}), "
                "(w:PairedJournalWork {id:$work}), (v:PairedSourceVersion {id:$version}) "
                "CREATE (a)-[:AUTHORED]->(p:PairedPulse {id:$id, payload:$payload})"
                "-[:ROUTES_TO]->(b), (p)-[:ABOUT]->(w), (p)-[:EVIDENCED_BY]->(v) "
                + linked + "RETURN count(p) AS written",
                {"actor": identity["agent_id"], "target": target["agent_id"], "work": self.work,
                 "version": digest([reference["id"], reference["version"]]), "id": record_id,
                 "payload": encode(payload), "request": request_id, "delivery": receipt_id},
            )
            return {"status": "created", "record": payload}

    def inbox(self):
        """Return addressed case messages and record the first recipient read."""
        with self.arm.writer(), self.arm.graph(read_only=False) as graph, changes(graph):
            identity = self._identity(graph)
            rows = graph.execute(
                "MATCH (m:PairedPulse)-[:ROUTES_TO]->(:EmployeeAgent {id:$actor}), "
                "(m)-[:ABOUT]->(:PairedJournalWork {id:$work}) "
                "OPTIONAL MATCH (m)-[:EVIDENCED_BY]->(v:PairedSourceVersion) "
                "RETURN m.payload AS payload, collect(v.digest) AS witnesses",
                {"actor": identity["agent_id"], "work": self.work},
            ).fetchall()
            messages = [(json.loads(row["payload"]), row["witnesses"]) for row in rows]
            messages.sort(key=lambda entry: (stamp(entry[0]["recorded_at"]), entry[0]["id"]))
            inbox = []
            for item, witnesses in messages:
                if stamp(item["recorded_at"]) > stamp(self.cutoff):
                    continue
                require(item["recipient"] == self.principal
                        and item["recipient_assignment"] == self.assignment
                        and item["work"] == self.work and item["session_id"] != self.session_id,
                        "An inbox read requires the recipient's separately bound session")
                self._verify_evidence(graph, item, witnesses)
                receipt_id = "delivery:" + digest(item["id"])
                prior = stored(graph, "PairedReceipt", receipt_id)
                if prior:
                    require(prior["recipient"] == self.principal
                            and prior["assignment"] == self.assignment
                            and prior["message"] == item["id"]
                            and stamp(item["recorded_at"]) <= stamp(prior["recorded_at"]) <= stamp(self.cutoff),
                            "Existing recipient receipt is outside this assignment or clock")
                    self._verify_delivery(graph, identity["agent_id"], item["id"], receipt_id)
                    receipt = prior
                else:
                    receipt = {"id": receipt_id, "version": 1, "message": item["id"], "work": self.work,
                               "recipient": self.principal, "assignment": self.assignment,
                               "session_id": self.session_id, "recorded_at": self.cutoff,
                               "authority": "recipient_read"}
                    exactly_one(
                        graph,
                        "MATCH (a:EmployeeAgent {id:$actor}), (m:PairedPulse {id:$message}) "
                        "CREATE (a)-[:RECORDED]->(d:PairedReceipt {id:$id, payload:$payload})"
                        "-[:DELIVERS]->(m) RETURN count(d) AS written",
                        {"actor": identity["agent_id"], "message": item["id"], "id": receipt_id,
                         "payload": encode(receipt)},
                    )
                inbox.append({"message": item, "receipt": receipt})
        return inbox
