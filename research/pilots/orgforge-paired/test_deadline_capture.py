"""Exercise matched handoffs through real Mongo writes and scoped fixture sessions."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from uuid import uuid4

from pymongo import MongoClient

from case_sessions import CaseOperations, CaseSessions, FlatCaseJournal, RelateCaseJournal
from deadline_capture import DeadlineCapture, FIELD, effect_pin, verify_effect_proof
from native_world import _canonical_bson
from paired_journal import PairedJournal
from relate_arm import RelateArm, TreatmentDenied
from study import ARMS
from test_relate_arm import fixture_roster, source


WORK = "AH-WORK-03"
GRANT_DAY = "2026-11-03T09:00:00-03:00"
ACTION = "2026-11-03T11:00:00-03:00"
DUE = "2026-11-03T16:30:00-03:00"
ATLAS = "mongodb://127.0.0.1:27031/?directConnection=true&serverSelectionTimeoutMS=4000"


def package(db):
    return {name: {str(row["_id"]): {"record": json.loads(_canonical_bson(row))}
                   for row in db[name].find()} for name in ("jira_tickets", "events", "artifacts")}


@unittest.skipUnless(os.getenv("ASTER_DEADLINE_ATLAS") == "1", "The scoped Atlas fixture requires opt-in")
class NativeDeadlineCaptureTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.client = MongoClient(ATLAS)
        self.client.admin.command("ping")
        self.addCleanup(self.client.close)
        self.roster = fixture_roster()
        self.owners = {WORK: "Jules"}
        self.grants = {WORK: {name: ["field"] for name in ("Jules", "Talia", "Teo")}}
        dates = self.roster["calendar"]
        self.schedule = {"dates": dates, "cutoffs": [date + "T18:30:00-03:00" for date in dates],
                         "work_owners": self.owners,
                         "disruptions": [{"case_id": WORK, "audience": list(self.grants[WORK])}]}
        self.rule = {"work": WORK, "ticket": "FIELD-7", "asset": "probe-a", "previous": "Ava",
                     "authority": "Jules", "executor": "Jules", "receiver": "Talia",
                     "calibration": "field-cal-7", "effective_at": GRANT_DAY, "recorded_at": GRANT_DAY}

    def setup_arm(self, arm):
        name = f"orgforge_aster_paired_fx_{uuid4().hex[:8]}_{arm}"
        db = self.client[name]
        self.assertFalse(db.list_collection_names())
        self.addCleanup(self.client.drop_database, name)
        db.jira_tickets.insert_one({"_id": "field", "id": "FIELD-7", "assignee": "Ava", "status": "To Do"})
        db.artifacts.insert_one({"_id": "field-cal-7", "type": "field_calibration", "timestamp": GRANT_DAY,
            "metadata": {"asset": "probe-a", "work": WORK, "result": "passed", "operator": "Fixture Sensor",
                         "occurred_at": "2026-11-03T08:45:00-03:00"}})
        grant = self.root / f"{arm}-grant.json"
        grant.write_text(json.dumps({"scope": "native field handoff", "common_inputs_sha256": "a"*64,
            "genesis_snapshot_sha256": "b"*64, "grant": self.rule}))
        bound = effect_pin(grant, "a"*64, "b"*64)
        manifest = {"database": name, "common_inputs_sha256": "a"*64, "genesis_snapshot_sha256": "b"*64, **bound}
        capture = DeadlineCapture(db, manifest, self.schedule)
        row = source("field", "Record the dated calibration and accepted custody.",
                     audience=list(self.grants[WORK]))
        if arm == "baseline":
            backend = FlatCaseJournal(self.root / "flat.sqlite", self.roster, self.owners, self.grants)
            backend.initialize()
            backend.ingest([row])
        else:
            graph = RelateArm(self.root / "relate.rl", self.roster, case_owners=self.owners)
            graph.initialize()
            graph.ingest([row])
            journal = PairedJournal(graph, self.grants)
            journal.initialize()
            backend = RelateCaseJournal(journal)
        return db, capture, backend

    def test_both_arms_publish_only_native_assignment_and_separate_receipt(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                db, capture, journal = self.setup_arm(arm)
                finish = DUE if arm == "baseline" else "2026-11-03T16:31:00-03:00"

                def invoke(**request):
                    bridge = request["scoped_tools"]
                    session = request["session_id"]
                    events = []

                    def call(name, args):
                        item = {"id": str(len(events)), "type": "mcp_tool_call", "server": bridge.server_name,
                                "tool": name, "arguments": args}
                        answer = bridge._handle({"method": "tools/call", "params": {"name": name, "arguments": args}})
                        self.assertFalse(answer["isError"], answer)
                        events.extend([{"type": "item.started", "item": item},
                            {"type": "item.completed", "item": {**item, "status": "completed", "result": answer}}])
                        return json.loads(answer["content"][0]["text"])

                    state = call("case_handoff", {})
                    if session == "action":
                        approved = call("case_authorize_handoff", {})["receipt"]["id"]
                        self.assertEqual(call("case_apply_handoff", {"receipt_id": approved})["status"], "created")
                        self.assertEqual(call("case_apply_handoff", {"receipt_id": approved})["status"], "existing")
                    else:
                        self.assertEqual(state["assigned_to"], "Talia")
                        call("case_accept_handoff", {"receipt_id": state["applied"]})
                    bridge.filter_events(events)
                    return {"output_text": "Offline fixture", "response_id": f"fixture-{session}",
                            "model": request["model"], "reasoning_effort": request["reasoning_effort"]}

                controller = CaseSessions(journal, mode=arm, invoke=invoke, receipt_dir=self.root / arm,
                                          max_recipient_sessions=0, capture=capture)
                controller.run("Jules", WORK, ACTION, session_id="action", task="Review the field handoff.")
                self.assertEqual(db.jira_tickets.find_one({"_id": "field"})["assignee"], "Talia")
                self.assertEqual(capture.pending_receiver(ACTION), None)
                self.assertEqual(capture.pending_receiver(finish), "Talia")
                controller.run("Talia", WORK, finish, session_id="readback", task="Review accepted field custody.")
                capture.verify_sessions(controller.receipt_dir)
                for _ in range(2):
                    self.assertEqual(capture.publish()["published"], {"applied": 1, "accepted": 1})
                self.assertEqual(db.events.count_documents({}), 2)
                evidence = package(db)
                events = [row["record"] for row in evidence["events"].values()]
                for receipt in events:
                    verify_effect_proof(evidence, receipt, approved_actors=["Jules"], database=db.name)
                applied = next(row for row in events if row["type"] == "paired_authorized_action")
                accepted = next(row for row in events if row["type"] == "paired_independent_effect")
                self.assertEqual(accepted["facts"]["action_id"], applied["facts"]["action_id"])
                from measured_kpi import qualifying_effects
                witnesses = [{"kind": "authorized_action" if row is applied else "independent_effect",
                              "actor": row["actors"][0], **row["facts"]} for row in events]
                effects = qualifying_effects(witnesses, {"effect": "accepted_field_handoff",
                                                       "authorized_actors": ["Jules"]})
                self.assertEqual(len(effects), 1)
                self.assertEqual(effects[0].isoformat() <= DUE, arm == "baseline")
                with self.assertRaises(TreatmentDenied):
                    verify_effect_proof(evidence, accepted, approved_actors=["Jules"], database="other-arm")
                path = self.root / arm / "jira"
                path.mkdir()
                (path / "FIELD-7.json").write_text('{"id":"FIELD-7","assignee":"Ava"}')
                capture.export_ticket(path.parent)
                self.assertEqual(json.loads((path / "FIELD-7.json").read_text())["assignee"], "Talia")
                accepted["actors"] = ["Jules"]
                with self.assertRaises(TreatmentDenied):
                    verify_effect_proof(evidence, accepted, approved_actors=["Jules"])

    def test_denials_leave_matching_native_state(self):
        db, capture, journal = self.setup_arm("baseline")
        actor = journal.bind("Jules", ACTION, WORK, session_id="owner")
        unauthorized = journal.bind("Teo", ACTION, WORK, session_id="wrong")
        other = CaseOperations(journal, unauthorized, allow_request=False, capture=capture)
        self.assertFalse(any("handoff" in tool["name"] for tool in other.tools()))
        with self.assertRaises(TreatmentDenied):
            other.call("case_authorize_handoff", {})
        future = journal.bind("Jules", "2026-11-02T17:00:00-03:00", WORK, session_id="future")
        self.assertEqual(capture.roles(future), ())
        with self.assertRaises(TreatmentDenied):
            capture.transition(actor, "executor", "missing")
        db.artifacts.update_one({"_id": "field-cal-7"}, {"$set": {"timestamp": DUE}})
        with self.assertRaises(TreatmentDenied):
            capture.transition(actor, "authority")
        db.artifacts.update_one({"_id": "field-cal-7"}, {"$set": {"timestamp": GRANT_DAY}})
        approved = capture.transition(actor, "authority")["receipt"]["id"]
        db.jira_tickets.update_one({"_id": "field"}, {"$set": {"status": "In Progress"}})
        with self.assertRaises(TreatmentDenied):
            capture.transition(actor, "executor", approved)
        self.assertEqual(db.jira_tickets.find_one({})["assignee"], "Ava")
        db.jira_tickets.update_one({"_id": "field"}, {"$set": {"status": "To Do"}})
        applied = capture.transition(actor, "executor", approved)["receipt"]["id"]
        for clock, session in ((ACTION, "different"), (DUE, "owner")):
            observer = journal.bind("Talia", clock, WORK, session_id=session)
            with self.assertRaises(TreatmentDenied):
                capture.transition(observer, "receiver", applied)
        fake = SimpleNamespace(work="other-case", principal="Talia", cutoff=DUE)
        self.assertEqual(capture.roles(fake), ())
        marked = db.jira_tickets.find_one({})[FIELD]
        self.assertNotIn("accepted", marked)
        self.assertEqual(db.events.count_documents({}), 0)
