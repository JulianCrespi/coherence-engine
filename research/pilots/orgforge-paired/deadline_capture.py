"""Bind native work changes to approval and independent effect receipts."""

import json
import os
import re
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo
from pathlib import Path

from pymongo import ReturnDocument

from relate_arm import digest, require, stamp
from study import file_sha, get

FIELD = "paired_deadline_capture"
TICKETS = "jira_tickets"
EVENTS = {
    "applied": "paired_authorized_action",
    "accepted": "paired_independent_effect",
}
EFFECT = "accepted_field_handoff"
LOCAL = ZoneInfo("America/Santiago")
RULE_KEYS = {"work", "ticket", "asset", "previous", "authority", "executor", "receiver",
             "calibration", "effective_at", "recorded_at"}


def effect_pin(path, common, genesis):
    if path is None:
        return {}
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink(),
            "Deadline capture requires one reviewed local grant")
    packet = get(path)
    if packet.get("scope") == "native six deadline effects":
        from six_effects import validate_grants

        validate_grants(packet)
        require(packet["common_inputs_sha256"] == common and packet["genesis_snapshot_sha256"] == genesis,
                "Deadline effect grants differ from the reviewed pair")
        return {"deadline_capture": {"path": str(path), "sha256": file_sha(path)}}
    require(set(packet) == {"scope", "common_inputs_sha256", "genesis_snapshot_sha256", "grant"}
            and packet["scope"] == "native field handoff"
            and packet["common_inputs_sha256"] == common and packet["genesis_snapshot_sha256"] == genesis
            and set(packet["grant"]) == RULE_KEYS and all(
                isinstance(value, str) and value.strip() for value in packet["grant"].values()),
            "Deadline capture grant differs from the reviewed common inputs")
    return {"deadline_capture": {"path": str(path), "sha256": file_sha(path)}}


def event_for(capture, stage):
    record = capture[stage]
    applied = capture["applied"]
    action_id = applied["id"]
    return {"_id": f"paired-effect:{action_id}:{stage}", "type": EVENTS[stage],
            "actors": [record["actor"]], "day": record["day"], "date": record["date"],
            "timestamp": record["recorded_at"], "summary": "Native field handoff receipt",
            "facts": {"case_id": capture["work"], "effect": EFFECT, "action_id": action_id,
                      "recorded_at": record["recorded_at"], "ticket": capture["ticket"],
                      "calibration": capture["calibration"], "approval_id": capture["approved"]["id"],
                      "database": capture["database"],
                      "session": record["session"], "assignment": record["assignment"],
                      "protocol": "native-field-handoff-v1"}}


def target_state(ticket):
    return {field: ticket.get(field) for field in ("id", "assignee", "status", "timestamp", "updated_at")}


def verify_effect_proof(collections, event, *, approved_actors, database=None, rules=None, roster=None):
    """Reconcile a typed witness against the sealed native change and evidence."""
    facts = event.get("facts", {})
    if facts.get("protocol") == "native-six-effects-v1":
        from six_effects import verify_proof

        return verify_proof(collections, event, approved_actors=approved_actors, database=database,
                            rules=rules, roster=roster)
    require(facts.get("protocol") == "native-field-handoff-v1", "Typed native outcome has no admitted capture path")
    rows = [row["record"] for row in collections[TICKETS].values()
            if row["record"].get("id") == facts.get("ticket")]
    require(len(rows) == 1 and FIELD in rows[0], "Outcome has no unique native Jira receipt")
    capture = rows[0][FIELD]
    stage = {name: key for key, name in EVENTS.items()}[event["type"]]
    require((database is None or capture.get("database") == database)
            and stage in capture and "approved" in capture and "applied" in capture
            and event == event_for(capture, stage), "Typed outcome differs from its native capture receipt")
    before, after = capture["before"], capture["after"]
    require(capture["approved"]["actor"] in approved_actors
            and capture["applied"]["actor"] in approved_actors
            and capture["approved"]["recorded_at"] and
            stamp(capture["approved"]["recorded_at"]) <= stamp(capture["applied"]["recorded_at"])
            and target_state(rows[0]) == after
            and before["assignee"] == capture["from_assignee"]
            and after == (before | {"assignee": capture["to_assignee"]}),
            "Native action disagrees with its authority, target or time")
    require(all(item.get("assignment") and item.get("session") for item in (capture["approved"], capture["applied"])),
            "Authorized action lacks bound actor sessions")
    calibration = capture["calibration"]
    require(calibration["operator"] not in {capture["approved"]["actor"], capture["applied"]["actor"],
                                            after["assignee"]}, "Calibration author is part of the action chain")
    source = collections["artifacts"].get(calibration["id"], {}).get("record")
    require(source is not None and digest(source) == calibration["sha256"]
            and stamp(calibration["occurred_at"]) <= stamp(calibration["recorded_at"])
            <= stamp(capture["approved"]["recorded_at"]),
            "Native action lacks the exact independent calibration version")
    if stage == "accepted":
        receiver = capture[stage]
        require(receiver["actor"] == after["assignee"]
                and receiver["actor"] not in {capture["approved"]["actor"], capture["applied"]["actor"]}
                and receiver["session"] not in {capture["approved"]["session"], capture["applied"]["session"]}
                and stamp(receiver["recorded_at"]) > stamp(capture["applied"]["recorded_at"]),
                "Native effect lacks a separate receiving session and clock")


class DeadlineCapture:
    """Commit a field handoff and its receipts to one native Jira document."""

    def __init__(self, database, manifest, schedule):
        pin = manifest["deadline_capture"]
        path = Path(pin["path"])
        require(effect_pin(path, manifest["common_inputs_sha256"], manifest["genesis_snapshot_sha256"])
                == {"deadline_capture": pin}, "Deadline capture grant changed after freeze")
        rule = get(path)["grant"]
        self.schedule = schedule
        actors = {actor for row in schedule["disruptions"] if row["case_id"] == rule["work"]
                  for actor in row["audience"]}
        require(database.name == manifest["database"] and rule["work"] in schedule["work_owners"]
                and re.fullmatch(r"[A-Z]+-[0-9]+", rule["ticket"])
                and actors.issuperset(rule[key] for key in ("authority", "executor", "receiver"))
                and rule["receiver"] not in {rule["authority"], rule["executor"], rule["previous"]},
                "Field handoff grant has a different native arm or lacks distinct admitted roles")
        require(stamp(rule["effective_at"]) <= stamp(schedule["cutoffs"][-1])
                and stamp(rule["recorded_at"]) <= stamp(schedule["cutoffs"][-1]),
                "Field handoff grant lies beyond the simulation")
        self.database, self.rule, self.pin = database, rule, pin["sha256"]

    def roles(self, bound):
        r = self.rule
        if bound.work != r["work"] or max(stamp(r["effective_at"]), stamp(r["recorded_at"])) > stamp(bound.cutoff):
            return ()
        return tuple(key for key in ("authority", "executor", "receiver") if bound.principal == r[key])

    def ticket(self):
        rows = list(self.database[TICKETS].find({"id": self.rule["ticket"]}).limit(2))
        require(len(rows) == 1, "Scoped native Jira ticket is missing or ambiguous")
        return rows[0]

    def calibration(self, cutoff, *, exclude):
        r = self.rule
        row = self.database["artifacts"].find_one({"_id": r["calibration"]})
        require(row is not None and row.get("type") == "field_calibration"
                and row.get("metadata", {}).get("asset") == r["asset"]
                and row["metadata"].get("work") == r["work"]
                and row["metadata"].get("result") == "passed"
                and isinstance(row["metadata"].get("operator"), str)
                and row["metadata"]["operator"].strip() and row["metadata"]["operator"] not in exclude,
                "An independently recorded passing calibration for this work and asset is required")
        recorded, occurred = stamp(row["timestamp"]), stamp(row["metadata"]["occurred_at"])
        require(occurred <= recorded <= cutoff, "Calibration has a future or inconsistent clock")
        from native_world import _canonical_bson

        return {"id": r["calibration"], "sha256": digest(json.loads(_canonical_bson(row))),
                "recorded_at": recorded.isoformat(), "occurred_at": occurred.isoformat(),
                "operator": row["metadata"]["operator"]}

    def inspect(self, bound):
        require(self.roles(bound), "No field handoff grant for this session")
        ticket = self.ticket()
        capture = ticket.get(FIELD) or {}
        future_apply = "applied" in capture and stamp(capture["applied"]["recorded_at"]) > stamp(bound.cutoff)
        assignee = capture["from_assignee"] if future_apply else ticket.get("assignee")
        return {"ticket": self.rule["ticket"], "asset": self.rule["asset"],
                "assigned_to": assignee, "receiver": self.rule["receiver"],
                "roles": list(self.roles(bound)),
                **{key: row["id"] for key, row in capture.items()
                   if key in {"approved", "applied", "accepted"} and stamp(row["recorded_at"]) <= stamp(bound.cutoff)}}

    def transition(self, bound, role, preceding_id=None):
        require(role in self.roles(bound), "Active assignment lacks this field handoff grant")
        cutoff = stamp(bound.cutoff)
        day = self.schedule["dates"].index(cutoff.astimezone(LOCAL).date().isoformat()) + 1
        require(cutoff <= stamp(self.schedule["cutoffs"][day - 1]), "Handoff exceeds the native cutoff")
        r = self.rule
        ticket = self.ticket()
        capture = ticket.get(FIELD)
        stage = {"authority": "approved", "executor": "applied", "receiver": "accepted"}[role]
        prior_stage = {"applied": "approved", "accepted": "applied"}.get(stage)
        who = {"actor": bound.principal, "assignment": bound.assignment, "session": bound.session_id,
               "day": day, "date": self.schedule["dates"][day - 1], "recorded_at": cutoff.isoformat()}
        receipt = {**who, "id": digest([self.database.name, self.pin, r["work"], stage, who, preceding_id])}
        if capture is not None:
            require(capture["grant"] == self.pin, "Ticket has a different immutable capture grant")
            if stage in capture:
                require(capture[stage] == receipt, "Handoff transition already has a different receipt")
                return {"status": "existing", "receipt": receipt}
        if prior_stage:
            prior = (capture or {}).get(prior_stage)
            require(prior is not None and prior["id"] == preceding_id
                    and stamp(prior["recorded_at"]) <= cutoff, "Prior handoff receipt is missing, stale or future")
        calibration = self.calibration(cutoff, exclude={r["authority"], r["executor"], r["receiver"]})
        predicate = {"_id": ticket["_id"], FIELD: {"$exists": False}} if capture is None else {
            "_id": ticket["_id"], FIELD: capture}
        expected = r["receiver"] if role == "receiver" else r["previous"]
        require(ticket.get("assignee") == expected and ticket.get("status") != "Done",
                "Native ticket assignment or status changed before the handoff")
        snapshot = target_state(ticket)
        predicate.update({name: value for name, value in snapshot.items()})
        # Approval pins the complete action target and original calibration version.
        if role == "authority":
            capture = {"grant": self.pin, "work": r["work"], "ticket": r["ticket"], "asset": r["asset"],
                       "database": self.database.name,
                       "from_assignee": expected, "to_assignee": r["receiver"], "calibration": calibration,
                       "before": snapshot}
        else:
            require(calibration == capture["calibration"], "Calibration changed after approval")
        updates = {FIELD: {**capture, stage: receipt}}
        if role == "executor":
            require(snapshot == capture["before"], "Native Jira revision changed after approval")
            updates[FIELD]["after"] = snapshot | {"assignee": r["receiver"]}
            updates["assignee"] = r["receiver"]
        if role == "receiver":
            require(snapshot == capture["after"], "Native Jira revision changed after application")
            require(bound.session_id not in {capture["approved"]["session"], prior["session"]}
                    and cutoff > stamp(prior["recorded_at"]),
                    "Effect needs a separately invoked receiver at a later cutoff")
        saved = self.database[TICKETS].find_one_and_update(predicate, {"$set": updates},
                                                          return_document=ReturnDocument.AFTER)
        require(saved is not None and saved.get(FIELD) == updates[FIELD],
                "Native Jira compare-and-set failed")
        return {"status": "created", "receipt": receipt}

    def pending_receiver(self, cutoff):
        r = self.rule
        ticket = self.database[TICKETS].find_one({"id": r["ticket"]})
        capture = (ticket or {}).get(FIELD) or {}
        if "applied" in capture and "accepted" not in capture and stamp(capture["applied"]["recorded_at"]) < stamp(cutoff):
            return r["receiver"]
        return None

    def export_ticket(self, exports):
        ticket = self.database[TICKETS].find_one({"id": self.rule["ticket"]})
        if not ticket or "applied" not in ticket.get(FIELD, {}):
            return
        path = Path(exports) / "jira" / (ticket["id"] + ".json")
        require(path.is_file() and not path.is_symlink(), "Handoff target lacks an original Jira export")
        require(get(path).get("id") == ticket["id"], "Handoff export points to an unexpected ticket")
        with NamedTemporaryFile(mode="w", dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
            pending = Path(stream.name)
            try:
                json.dump({key: value for key, value in ticket.items() if key != "_id"}, stream,
                          ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)

    def verify_sessions(self, receipt_dir):
        """Match each durable receipt to the provider-bound case tool transcript."""
        ticket = self.database[TICKETS].find_one({"id": self.rule["ticket"]})
        capture = (ticket or {}).get(FIELD)
        if not capture:
            return
        names = {"approved": "case_authorize_handoff", "applied": "case_apply_handoff",
                 "accepted": "case_accept_handoff"}
        for stage in names.keys() & capture.keys():
            record = capture[stage]
            directory = Path(receipt_dir) / ("session-" + digest(record["session"]))
            summary = get(directory / "summary.json")
            trace = [json.loads(line) for line in (directory / "tools.jsonl").read_bytes().splitlines()]
            require(summary["session_id"] == record["session"] and summary["assignment"] == record["assignment"]
                    and summary["work"] == capture["work"] and stamp(summary["cutoff"]) == stamp(record["recorded_at"])
                    and sum(entry["event"] == "completed" and entry["allowed"] and entry["name"] == names[stage]
                            and entry["result"] == {"status": "created", "receipt": record} for entry in trace) == 1,
                    "Native effect receipt has no exact provider-bound tool result")

    def publish(self):
        """Reconcile append-only KPI events from committed native state."""
        counts = {stage: 0 for stage in EVENTS}
        for ticket in self.database[TICKETS].find({FIELD: {"$exists": True}}):
            capture = ticket[FIELD]
            require(capture["ticket"] == ticket["id"] and capture["grant"] == self.pin
                    and capture["database"] == self.database.name,
                    "Unexpected native handoff receipt outside the frozen grant")
            for stage in EVENTS.keys() & capture.keys():
                event = event_for(capture, stage)
                self.database["events"].update_one({"_id": event["_id"]}, {"$setOnInsert": event}, upsert=True)
                require(self.database["events"].find_one({"_id": event["_id"]}) == event,
                        "Native effect event conflicts with its durable receipt")
                counts[stage] += 1
        return {"grant_sha256": self.pin, "work": self.rule["work"], "published": counts}
