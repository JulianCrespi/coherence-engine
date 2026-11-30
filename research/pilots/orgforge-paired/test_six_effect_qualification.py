"""Qualify both native case controllers with matched offline deadline controls."""

from copy import deepcopy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from uuid import uuid4

from pymongo import MongoClient
import yaml

from case_sessions import RECORD_REPLY_LIMIT, CaseOperations, CaseSessions, FlatCaseJournal, RelateCaseJournal
from deadline_capture import effect_pin, verify_effect_proof
from failure_diagnosis import CaseEvidence
from measured_kpi import SCORECARD, adjudicate, blank_grade, on_time_in_native_corpus, qualifying_effects
from native_world import _canonical_bson, _snapshot
from paired_journal import PairedJournal
from relate_arm import RelateArm, TreatmentDenied, digest
from review_inputs import case_session_rows
from scope_check import normalized
from six_effects import CAPTURE, INBOX, WITNESSES, SixEffectCapture, observe_inputs, validate_grants
from study import (ARCHIVE, ARMS, HERE, actor_contract, clock, encode, evaluator_contract,
                   InvalidStudy, file_sha, get, sha, study_roster, verify_frozen_inputs)

ATLAS = "mongodb://127.0.0.1:27031/?directConnection=true&serverSelectionTimeoutMS=4000"
TEMPLATE = HERE / "operational-source-template.json"
WITNESS_OFFSETS = {"early": -1, "deadline": 0, "late": 1}
KINDS = {
    "paired_authorized_action": "authorized_action",
    "paired_independent_effect": "independent_effect",
}


def native_package(db):
    collections = {}
    for name in db.list_collection_names():
        rows = {}
        for row in db[name].find():
            record = json.loads(_canonical_bson(row))
            rows[str(row["_id"])] = {"record": record, "version": sha(encode(record))}
        collections[name] = rows
    return collections


class OperationalFixturePreflight(unittest.TestCase):
    def test_admitted_inputs_support_each_declared_change(self):
        for work, rule in validate_grants(get(TEMPLATE)).items():
            with self.subTest(work=work):
                result = observe_inputs(work, rule["target"]["changes"], rule["source"]["record"])
                self.assertTrue(result)

    def test_missing_readback_allows_decline_but_blocks_acceptance(self):
        journal, receiver, capture = Mock(), Mock(), Mock()
        capture.roles.return_value = ("receiver",)
        capture.inspect.return_value = {"applied": "action", "readback_unavailable": "missing"}
        operations = CaseOperations(journal, receiver, allow_request=False, capture=capture)
        operations.call("case_effect", {})
        with self.assertRaisesRegex(TreatmentDenied, "exact native readback"):
            operations.call("case_witness_effect", {"receipt_id": "action"})
        capture.transition.assert_not_called()
        operations.call("case_decline_effect", {"receipt_id": "action", "reason": "Evidence missing"})
        capture.transition.assert_called_once_with(receiver, "receiver", "action", proposal="Evidence missing")

    def test_oversized_readback_does_not_allow_acceptance(self):
        journal, receiver, capture = Mock(), Mock(), Mock()
        capture.roles.return_value = ("receiver",)
        capture.inspect.return_value = {
            "applied": "action",
            "native_readback": {"revision": "x" * RECORD_REPLY_LIMIT},
        }
        operations = CaseOperations(journal, receiver, allow_request=False, capture=capture)
        with self.assertRaisesRegex(TreatmentDenied, "context budget"):
            operations.call("case_effect", {})
        with self.assertRaisesRegex(TreatmentDenied, "Reopen the exact native action"):
            operations.call("case_witness_effect", {"receipt_id": "action"})
        capture.transition.assert_not_called()


@unittest.skipUnless(os.getenv("ASTER_SIX_EFFECT_ATLAS") == "1", "Disposable Atlas fixture requires opt-in")
class MatchedSixEffectQualification(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="aster-six-effect-")
        self.addCleanup(scratch.cleanup)
        output = os.getenv("ASTER_SIX_EFFECT_OUTPUT")
        self.root = Path(output).absolute() if output else Path(scratch.name) / "evidence"
        self.root.mkdir(exist_ok=False)
        self.results = []
        self.diagnoses = []
        self.addCleanup(self.write_evidence)
        prepared_path = os.getenv("ASTER_SIX_EFFECT_PREPARED")
        genesis_path = os.getenv("ASTER_SIX_EFFECT_GENESIS")
        self.assertEqual(bool(prepared_path), bool(genesis_path),
                         "Bind the exact prepared inputs and matching Genesis together")
        if prepared_path:
            prepared = Path(prepared_path).resolve(strict=True)
            genesis = Path(genesis_path).resolve(strict=True)
            frozen = verify_frozen_inputs(prepared)
            receipt = get(genesis / "genesis-receipt.json")
            manifest = genesis / "manifest.json"
            self.common = frozen["common_inputs_sha256"]
            self.genesis = receipt["snapshot"]["snapshot_sha256"]
            self.assertEqual(receipt["status"], "NATIVE_GENESIS_SNAPSHOT_CAPTURED")
            self.assertEqual(receipt["manifest_sha256"], file_sha(manifest))
            self.assertEqual(get(manifest)["input_sha256"], self.common)
            _snapshot(genesis / "snapshot", self.genesis)
            self.schedule = get(prepared / "actor" / "schedule.json")
            self.roster = get(prepared / "actor" / "roster.json")
            self.plan = get(prepared / "evaluator" / "plan.json")
            self.input_mode = "pinned_prepared_inputs_and_genesis_manifest"
        else:
            scenario_path = ARCHIVE / "scenario.yaml"
            scenario = yaml.safe_load(scenario_path.read_bytes())
            self.schedule = actor_contract(get(HERE / "actor-scenario.json"), scenario)
            self.roster = study_roster(scenario, self.schedule["dates"], file_sha(scenario_path))
            self.common = sha(encode({"schedule": self.schedule, "roster": self.roster}))
            self.plan = evaluator_contract(get(HERE / "evaluation-design.json"), self.schedule,
                                           scenario, self.common, "offline_effects")
            self.input_mode = "local_qualification_inputs"
        self.template = get(TEMPLATE)
        self.rules = {rule["work"]: rule for rule in self.template["grants"]}
        self.owners = self.schedule["work_owners"]
        self.grants = {work: {} for work in self.owners}
        for entry in self.schedule["disruptions"]:
            for person in entry["audience"]:
                self.grants[entry["case_id"]].setdefault(person, []).append(entry["id"])
        seeds = [{key: rule[key] for key in ("work", "target", "source")} for rule in self.rules.values()]
        self.fixture_seed_sha = sha(encode(seeds))
        if not genesis_path:
            self.genesis = self.fixture_seed_sha
        self.assertEqual(set(self.rules), {case["id"] for case in self.plan["cases"]})
        pack = self.template | {"common_inputs_sha256": self.common, "genesis_snapshot_sha256": self.genesis}
        self.pack_path = self.root / "operational-sources.json"
        self.pack_path.write_bytes(encode(pack))
        existing_pin = os.getenv("ASTER_SIX_EFFECT_OPERATIONAL_PIN")
        pinned = self.pack_path if existing_pin is None else Path(existing_pin).absolute()
        self.assertEqual(pinned.read_bytes(), self.pack_path.read_bytes())
        self.pin = effect_pin(pinned, self.common, self.genesis)
        for name, value in (("schedule", self.schedule), ("roster", self.roster), ("evaluator-plan", self.plan)):
            (self.root / f"{name}.json").write_bytes(encode(value))
        self.client = MongoClient(ATLAS)
        self.addCleanup(self.client.close)
        self.client.admin.command("ping")

    def write_evidence(self):
        outcome = {"status": "OFFLINE_CONTROLS", "model_calls": 0, "qualification": self.results,
                   "diagnoses": self.diagnoses}
        if hasattr(self, "input_mode"):
            outcome["input_mode"] = self.input_mode
        if hasattr(self, "fixture_seed_sha"):
            outcome["disposable_native_seed_sha256"] = self.fixture_seed_sha
        for name in ("common", "genesis"):
            if hasattr(self, name):
                outcome[f"{name}_sha256"] = getattr(self, name)
        (self.root / "qualification.json").write_bytes(encode(outcome))

    def setup_arm(self, arm, boundary):
        path = self.root / f"{boundary}-{arm}"
        path.mkdir()
        name = f"orgforge_aster_paired_verify_fx{uuid4().hex[:10]}_{arm}"
        db = self.client[name]
        self.assertFalse(db.list_collection_names())
        self.addCleanup(self.client.drop_database, name)
        manifest = {"arm": arm, "database": name, "common_inputs_sha256": self.common,
                    "genesis_snapshot_sha256": self.genesis, **self.pin}
        (path / "arm-fixture.json").write_bytes(encode(manifest))
        capture = SixEffectCapture(db, manifest, self.schedule, self.roster)
        capture.install()
        records = [normalized(entry) for entry in self.schedule["disruptions"]]
        if arm == "baseline":
            journal = FlatCaseJournal(path / "baseline.sqlite", self.roster, self.owners, self.grants)
            journal.initialize()
            journal.ingest(records)
        else:
            graph = RelateArm(path / "native.rl", self.roster, case_owners=self.owners)
            graph.initialize()
            graph.ingest(records)
            paired = PairedJournal(graph, self.grants)
            paired.initialize()
            journal = RelateCaseJournal(paired)
        return path, manifest, db, capture, journal

    def script_session(self, state, principal, case, at, role, calls):
        state["calls"] = calls
        session = f"{case}:{role}"
        state["controller"].run(principal, case, at, session_id=session,
                                task="Review the admitted native case operation.")

    def scripted_provider(self, state, **request):
        bridge = request["scoped_tools"]
        events = []
        for index, (name, arguments, check) in enumerate(state["calls"]):
            arguments = arguments() if callable(arguments) else arguments
            item = {"id": str(index), "type": "mcp_tool_call", "server": bridge.server_name,
                    "tool": name, "arguments": arguments}
            reply = bridge._handle({"method": "tools/call", "params": {"name": name, "arguments": arguments}})
            events.append({"type": "item.started", "item": item})
            status = "failed" if reply["isError"] else "completed"
            events.append({"type": "item.completed", "item": item | {"status": status, "result": reply}})
            check(reply["isError"], json.loads(reply["content"][0]["text"]))
        bridge.filter_events(events)
        return {"output_text": "Offline scripted qualification.", "response_id": f"fixture-{request['session_id']}",
                "model": request["model"], "reasoning_effort": request["reasoning_effort"]}

    def successful(self, error, result):
        self.assertFalse(error, result)

    def denied(self, error, result):
        self.assertTrue(error, result)

    def capture_receipt(self, stage, receipts, want="created"):
        def check(error, result):
            self.successful(error, result)
            self.assertEqual(result["status"], want)
            if want == "existing":
                self.assertEqual(receipts[stage], result["receipt"])
            else:
                receipts[stage] = result["receipt"]
        return check

    def diagnostic(self, package, case, db, directory):
        requests = {}
        for path in directory.glob("session-*/summary.json"):
            summary = get(path)
            requests[summary["session_id"]] = {"day": summary["day"], "response_id": summary["response_id"],
                                                "scoped_tools_sha256": summary["tool_receipt_sha256"]}
        rows, used = case_session_rows(directory, requests)
        self.assertEqual(used, set(requests))
        return CaseEvidence(case, self.rules[case["id"]], package, rows[case["id"]], self.plan["dates"],
                            {row["name"]: row for row in self.roster["employees"]},
                            db, self.pin["deadline_capture"]["sha256"])

    def verify_diagnosis(self, path, manifest, package, case, boundary, witness_at, grade):
        probe = self.diagnostic(package, case, manifest["database"], path / "sessions")
        at = datetime.fromisoformat(witness_at)
        gap, choice = probe.diagnose(at)
        want = (None, "supported") if boundary != "late" else ("independent_effect", "late")
        self.assertEqual((gap["dependency"], gap["status"]), want, (case["id"], gap))
        self.assertEqual(choice["status"], "accepted")
        self.assertEqual(gap["evidence"]["collection"], "events")
        self.assertEqual(grade["deadline_action"], "unassessed" if boundary == "late" else "verified")
        self.assertEqual(grade["action"], "verified")
        self.diagnoses.append({"kind": "deadline_pole", "arm": manifest["arm"], "case": case["id"],
                               "boundary": boundary, "dependency": gap, "decision": choice,
                               "grade": {key: grade[key] for key in ("action", "deadline_action")}})
        if case["id"] == "AH-WORK-02" and boundary == "early":
            self.verify_diagnosis_controls(probe, at, manifest["arm"])

    def verify_diagnosis_controls(self, probe, at, arm):
        def expect(label, candidate, instant, dependency, status, choice="accepted"):
            gap, decision = candidate.diagnose(instant)
            self.assertEqual((gap["dependency"], gap["status"], decision["status"]),
                             (dependency, status, choice), (label, gap, decision))
            self.diagnoses.append({"kind": label, "arm": arm, "case": probe.case["id"],
                                   "dependency": gap, "decision": decision})

        def receiver_read(candidate):
            session = next(row for row in candidate.sessions if row["principal"] == candidate.roster[candidate.rule["receiver"]]["agent"])
            return next(call for call in session["completed_tools"]
                        if call["allowed"] and call["name"] == "case_effect" and "native_readback" in call["result"])

        blank = deepcopy(probe)
        blank.sessions = []
        expect("absent_trace", blank, at, "actual_exposure", "unknown")
        expect("future_receiver", probe, at - timedelta(minutes=1), "actual_exposure", "unknown", "unknown")
        partial = deepcopy(probe)
        partial.sessions = [row for row in partial.sessions if row["principal"] != partial.roster[partial.rule["authority"]]["agent"]]
        expect("partial_trace", partial, at, "interpretation", "unknown")
        denied = deepcopy(probe)
        call = receiver_read(denied)
        call.update(allowed=False, result={"code": "budget_exhausted", "error": "Case tool budget exhausted"})
        expect("explicit_denial", denied, at, "actual_exposure", "denied")
        denied_scope = deepcopy(probe)
        receiver_read(denied_scope).update(allowed=False, result={"error": "No grant for this effect operation"})
        expect("explicit_scope_denial", denied_scope, at, "scoped_access", "denied")
        foreign = deepcopy(probe)
        case_id = probe.case["id"]
        other = next(row["record"] for row in foreign.collections[WITNESSES].values()
                     if row["record"]["work"] != case_id)
        receiver_read(foreign)["result"]["applied"] = other["_id"]
        expect("wrong_action", foreign, at, "actual_exposure", "mismatched")
        altered = deepcopy(probe)
        receiver_read(altered)["result"]["source"]["version"] = "0" * 64
        expect("wrong_source_version", altered, at, "actual_exposure", "mismatched")
        ordered = deepcopy(probe)
        order = receiver_read(ordered)["result"]["native_readback"]
        order["replay_measurement_order"] = order["control_received_order"]
        self.assertNotEqual(order["replay_measurement_order"],
                            receiver_read(probe)["result"]["native_readback"]["replay_measurement_order"])
        expect("receipt_order_substitution", ordered, at, "actual_exposure", "mismatched")
        foreign_arm = deepcopy(probe)
        wrong = next(item["record"] for item in foreign_arm.collections[WITNESSES].values()
                     if item["record"]["work"] == case_id)
        wrong["database"] += "_other"
        expect("wrong_arm_witness", foreign_arm, at, "independent_effect", "mismatched", "unknown")
        effect_gap = deepcopy(probe)
        effect_gap.collections["events"] = {
            key: row for key, row in effect_gap.collections["events"].items()
            if row["record"]["type"] != "paired_independent_effect"
        }
        expect("missing_effect", effect_gap, at, "independent_effect", "unknown")
        source_gap = deepcopy(probe)
        source = probe.rule["source"]
        del source_gap.collections[source["collection"]][source["record"]["_id"]]
        expect("missing_source", source_gap, at, "admitted_source", "unknown")
        source_gap = deepcopy(probe)
        source_gap.collections[source["collection"]][source["record"]["_id"]]["record"]["author"] = "other"
        expect("changed_admitted_source", source_gap, at, "admitted_source", "mismatched")
        no_action = deepcopy(probe)
        target = probe.rule["target"]
        capture = no_action.collections[target["collection"]][target["id"]]["record"][CAPTURE]
        del capture["applied"]
        items = [row for row in no_action.sessions if row["principal"] == probe.roster[probe.rule["executor"]]["agent"]]
        for row in items:
            row["completed_tools"] = []
        expect("missing_application", no_action, at, "authorized_application", "unknown", "unknown")
        denied_application = deepcopy(no_action)
        approved_id = capture["approved"]["id"]
        next(row for row in denied_application.sessions
             if row["principal"] == probe.roster[probe.rule["executor"]]["agent"])["completed_tools"] = [{
                 "number": 1, "name": "case_apply_effect", "arguments": {"receipt_id": approved_id},
                 "allowed": False, "result": {"error": "Native revision changed after exact approval"},
             }]
        expect("denied_application", denied_application, at, "authorized_application", "denied", "unknown")
        wrong_proposal = deepcopy(no_action)
        for row in wrong_proposal.sessions:
            for call in row["completed_tools"]:
                if call["name"] == "case_authorize_effect":
                    call["arguments"]["proposal"] = {"input_revision": "foreign"}
        target = probe.rule["target"]
        del wrong_proposal.collections[target["collection"]][target["id"]]["record"][CAPTURE]
        expect("wrong_proposal", wrong_proposal, at, "interpretation", "mismatched", "unknown")
        expect("source_after_cutoff", probe, datetime.fromisoformat(source["record"]["recorded_at"])
               - timedelta(minutes=1), "scoped_access", "denied", "unknown")

    def verify_chain(self, path, manifest, package, case, boundary, receipts, witness_at, controls):
        work = case["id"]
        rows = [entry["record"] for entry in package["events"].values()
                if entry["record"].get("facts", {}).get("case_id") == work]
        self.assertCountEqual([row["type"] for row in rows], KINDS)
        witnesses = []
        roster = {row["name"]: row for row in self.roster["employees"]}
        for row in rows:
            verify_effect_proof(package, row, approved_actors=case["authorized_actors"],
                                database=manifest["database"], rules=self.rules, roster=roster)
            with self.assertRaises(TreatmentDenied):
                verify_effect_proof(package, row, approved_actors=case["authorized_actors"],
                                    database=manifest["database"] + "_other")
            forged = row | {"actors": ["foreign-actor"]}
            with self.assertRaises(TreatmentDenied):
                verify_effect_proof(package, forged, approved_actors=case["authorized_actors"],
                                    database=manifest["database"])
            witnesses.append({"kind": KINDS[row["type"]], "actor": row["actors"][0], **row["facts"]})
        qualified, = qualifying_effects(witnesses, case)
        self.assertEqual(qualified, SCORECARD.instant(witness_at))
        on_time = boundary != "late"
        self.assertEqual(qualified <= SCORECARD.instant(case["deadline"]), on_time)
        due = case["due_day"]
        self.assertEqual(on_time_in_native_corpus(case, due, self.plan, package, roster), on_time)
        grade, _, _, timely = adjudicate({"cutoff": self.plan["daily_cutoffs"][due - 1]}, case, due,
                                         self.plan, package, roster, live=True)
        self.assertEqual(grade, blank_grade(due, case, SCORECARD.instant(self.plan["daily_cutoffs"][due - 1]).isoformat()))
        self.assertFalse(timely)
        action = next(row for row in rows if row["type"] == "paired_authorized_action")
        reference = {"collection": "events", "id": action["_id"],
                     "version": package["events"][action["_id"]]["version"]}
        review = {"cutoff": self.plan["daily_cutoffs"][due - 1], "deadline_action": "missed",
                  "reason": "Action is visible, but capture of the independent effect is incomplete.",
                  "evidence": [reference]}
        with self.assertRaisesRegex(InvalidStudy, "complete effect-stream coverage") as failure:
            adjudicate(review, case, due, self.plan, package, roster, live=True)
        controls["incomplete_capture"] = str(failure.exception)
        review.pop("deadline_action")
        review.update(action="verified", reason="Independent fixture effect.", evidence=[
            {"collection": "events", "id": row["_id"], "version": package["events"][row["_id"]]["version"]}
            for row in rows
        ])
        if on_time:
            review["deadline_action"] = "verified"
        grade, _, _, timely = adjudicate(review, case, due, self.plan, package, roster, live=True)
        self.assertEqual(timely, on_time)
        self.verify_diagnosis(path, manifest, package, case, boundary, witness_at, grade)
        rule = self.rules[work]
        target = rule["target"]
        committed = package[target["collection"]][target["id"]]["record"]
        self.assertEqual({key: committed.get(key) for key in target["changes"]}, target["changes"])
        exported = get(path / "deadline-effects" / f"{work}.json")
        raw_source = rule["source"]["record"]
        action_id = receipts["action"]["id"]
        self.assertEqual(exported, {
            "work": work, "record": committed,
            "source": package[rule["source"]["collection"]][raw_source["_id"]]["record"],
            "witness": package[WITNESSES][action_id]["record"],
            "delivery": package.get(INBOX, {}).get(action_id, {}).get("record"),
        })
        for stage, field in (("approval", "approved"), ("action", "applied")):
            self.assertEqual(committed[CAPTURE][field]["id"], receipts[stage]["id"])
        self.assertEqual(exported["witness"]["receipt"]["id"], receipts["witness"]["id"])
        self.verify_business_observation(work, target, exported)
        export_path = path / "deadline-effects" / f"{work}.json"
        return {"cutoff": witness_at, "status": "verified_on_time" if on_time else "verified_late",
                "receipts": receipts, "native_events": rows, "native_export_sha256": file_sha(export_path),
                "controls": controls}

    def verify_business_observation(self, work, target, exported):
        observed = exported["witness"]["observed"]
        if work == "AH-WORK-01":
            self.assertEqual(observed["governing_clock"], "device_measurement_time")
            self.assertEqual(observed["destination"], exported["delivery"])
            self.assertEqual(exported["delivery"]["account"], "Whitecap Depot")
            self.assertEqual(exported["delivery"]["body"], target["changes"]["body"])
        elif work == "AH-WORK-02":
            self.assertEqual(observed["control_received_order"], ["hq-live-02", "hq-buffer-02"])
            self.assertEqual(observed["replay_measurement_order"], ["hq-buffer-02", "hq-live-02"])
        elif work == "AH-WORK-03":
            self.assertEqual(exported["source"]["data"]["result"], "passed")
            self.assertEqual(observed["calibration_id"], exported["source"]["_id"])
            self.assertEqual(observed["assignee"], "Talia")
        elif work == "AH-WORK-04":
            self.assertEqual(observed["probe"]["ui-known-04"]["label"], "Measurement age")
            self.assertEqual(observed["probe"]["ui-unknown-04"],
                             {"label": "Measurement age unknown", "source_clock": None})
        elif work == "AH-WORK-05":
            self.assertEqual(observed["terms_status"], "draft")
            self.assertIsNone(exported["source"]["data"]["signed_terms_reference"])
            self.assertEqual(observed["custody"], "Emil")
        elif work == "AH-WORK-06":
            self.assertEqual([row["event_id"] for row in observed["events"]], ["AH-EXT-02", "AH-EXT-08"])
            self.assertEqual(observed["applied_disposition"], "distinguish_event_causes")

    def test_matched_deadline_and_late_controls(self):
        stores = {}
        for arm in ARMS:
            for boundary in WITNESS_OFFSETS:
                with self.subTest(arm=arm, boundary=boundary):
                    stores[arm, boundary] = self.qualify_arm(arm, boundary)
        by_pair = {(row["case"], row["arm"]) for row in self.results
                   if all(row.get(boundary) for boundary in WITNESS_OFFSETS)}
        self.assertEqual(by_pair, {(work, arm) for work in self.rules for arm in ARMS})
        for boundary in WITNESS_OFFSETS:
            for work in self.rules:
                by_arm = {row["arm"]: row[boundary] for row in self.results if row["case"] == work}
                for arm, other in (ARMS, ARMS[::-1]):
                    capture, journal = stores[arm, boundary]
                    witness = journal.bind(self.rules[work]["receiver"], by_arm[arm]["cutoff"], work,
                                           session_id=f"{work}:cross-arm")
                    with self.assertRaisesRegex(TreatmentDenied, "foreign") as failure:
                        capture.transition(witness, "receiver", by_arm[other]["receipts"]["action"]["id"])
                    by_arm[arm]["controls"]["cross_arm"] = str(failure.exception)
                a, b = [by_arm[arm] for arm in ARMS]
                self.assertEqual(a["cutoff"], b["cutoff"])
                self.assertEqual(a["status"], b["status"])
                for stage in ("approval", "action", "witness"):
                    self.assertEqual({k: v for k, v in a["receipts"][stage].items() if k != "id"},
                                     {k: v for k, v in b["receipts"][stage].items() if k != "id"})
                    self.assertNotEqual(a["receipts"][stage]["id"], b["receipts"][stage]["id"])
        for arm in ARMS:
            with self.subTest(arm=arm, boundary="decline_without_readback"):
                self.verify_native_decline(arm)

    def verify_native_decline(self, arm):
        path, _, db, capture, journal = self.setup_arm(arm, "decline")
        work = "AH-WORK-01"
        rule = self.rules[work]
        case = next(case for case in self.plan["cases"] if case["id"] == work)
        deadline = datetime.fromisoformat(case["deadline"])
        approval_at, apply_at = (clock(deadline.date().isoformat(), hour).isoformat()
                                 for hour in ("13:00:00", "14:00:00"))
        state, receipts = {}, {}
        state["controller"] = CaseSessions(journal, mode=arm,
            invoke=lambda **request: self.scripted_provider(state, **request),
            receipt_dir=path / "sessions", max_recipient_sessions=0, capture=capture)
        self.script_session(state, rule["authority"], work, approval_at, "approve", [
            ("case_authorize_effect", {"proposal": rule["target"]["changes"]},
             self.capture_receipt("approval", receipts)),
        ])
        self.script_session(state, rule["executor"], work, apply_at, "apply", [
            ("case_apply_effect", lambda: {"receipt_id": receipts["approval"]["id"]},
             self.capture_receipt("action", receipts)),
        ])
        action_id = receipts["action"]["id"]
        delivery = db[INBOX].find_one_and_delete({"_id": action_id})
        self.assertIsNotNone(delivery)
        self.script_session(state, rule["receiver"], work, deadline.isoformat(), "witness", [
            ("case_effect", {}, self.successful),
            ("case_witness_effect", {"receipt_id": action_id}, self.denied),
            ("case_decline_effect", {"receipt_id": action_id, "reason": "Destination receipt unavailable"},
             self.capture_receipt("decline", receipts)),
        ])
        self.assertEqual(db[WITNESSES].find_one({"_id": action_id})["stage"], "declined")
        capture.verify_sessions(state["controller"].receipt_dir)
        capture.publish()
        self.assertFalse(db.events.count_documents({"type": "paired_independent_effect"}))
        probe = self.diagnostic(native_package(db), case, db.name, state["controller"].receipt_dir)
        gap, decision = probe.diagnose(deadline)
        self.assertEqual((gap["dependency"], gap["status"], decision["status"]),
                         ("actual_exposure", "denied", "declined"))
        self.assertEqual(decision["reason"], "Destination receipt unavailable")
        self.diagnoses.append({"kind": "terminal_decline", "arm": arm, "case": work,
                               "dependency": gap, "decision": decision, "grade": {"deadline_action": "unassessed"}})
        db[INBOX].insert_one(delivery)
        fresh = journal.bind(rule["receiver"], deadline.isoformat(), work, session_id=f"{work}:after-decline")
        operations = CaseOperations(journal, fresh, allow_request=False, capture=capture)
        self.assertIn("native_readback", operations.call("case_effect", {}))
        with self.assertRaisesRegex(TreatmentDenied, "different independent decision"):
            operations.call("case_witness_effect", {"receipt_id": action_id})
        self.assertEqual(db[WITNESSES].find_one({"_id": action_id})["stage"], "declined")

    def qualify_arm(self, arm, boundary):
        path, manifest, db, capture, journal = self.setup_arm(arm, boundary)
        state = {}
        state["controller"] = CaseSessions(journal, mode=arm,
            invoke=lambda **request: self.scripted_provider(state, **request),
            receipt_dir=path / "sessions", max_recipient_sessions=0, capture=capture)
        checks = {}
        for case in self.plan["cases"]:
            with self.subTest(case=case["id"], arm=arm, boundary=boundary):
                checks[case["id"]] = self.exercise_case(case, boundary, state, journal, db)
        for case, (receipts, _, controls) in checks.items():
            last = self.schedule["cutoffs"][-1]
            active = {member["name"] for member in self.roster["employees"]
                      if member["until_day"] > len(self.schedule["dates"])}
            other = next(work for work, rule in self.rules.items()
                         if work != case and rule["receiver"] in active)
            receiver = self.rules[other]["receiver"]
            wrong = journal.bind(receiver, last, other, session_id=f"{case}:cross-case")
            with self.assertRaisesRegex(TreatmentDenied, "foreign") as failure:
                capture.transition(wrong, "receiver", receipts["action"]["id"])
            controls["cross_case"] = str(failure.exception)
        receipt_dir = state["controller"].receipt_dir
        for case, (receipts, _, controls) in checks.items():
            trace = receipt_dir / ("session-" + digest(receipts["witness"]["session"])) / "tools.jsonl"
            original = trace.read_bytes()
            entries = [json.loads(line) for line in original.splitlines()]
            without_read = [line for line in original.splitlines() if json.loads(line)["name"] != "case_effect"]
            try:
                trace.write_bytes(b"\n".join(without_read) + b"\n")
                with self.assertRaises(TreatmentDenied) as failure:
                    capture.verify_sessions(receipt_dir)
                controls["missing_reopen_trace"] = str(failure.exception)
            finally:
                trace.write_bytes(original)
            if case == "AH-WORK-02":
                entries = [json.loads(line) for line in original.splitlines()]
                clock_view = next(entry["result"] for entry in reversed(entries)
                                  if entry["name"] == "case_effect" and "clock_basis" in entry.get("result", {}))
                clock_view["clock_basis"].pop("source.data.control_order")
                try:
                    trace.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
                    with self.assertRaisesRegex(TreatmentDenied, "exact clock labels") as failure:
                        capture.verify_sessions(receipt_dir)
                    controls["missing_trace_clock_label"] = str(failure.exception)
                finally:
                    trace.write_bytes(original)
            exact_read = next(entry["result"] for entry in reversed(entries)
                              if entry["event"] == "completed" and entry["allowed"]
                              and entry["name"] == "case_effect" and "native_readback" in entry["result"])
            exact_read["native_readback"]["revision"] = digest(["different native version", case])
            try:
                trace.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
                with self.assertRaisesRegex(TreatmentDenied, "exact accepted readback") as failure:
                    capture.verify_sessions(receipt_dir)
                controls["wrong_version_in_readback_trace"] = str(failure.exception)
            finally:
                trace.write_bytes(original)
        capture.verify_sessions(receipt_dir)
        capture.publish()
        published_count = db.events.count_documents({})
        self.assertEqual(published_count, 2 * len(self.rules))
        capture.publish()
        self.assertEqual(db.events.count_documents({}), published_count)
        capture.export_ticket(path)
        with MongoClient(ATLAS) as independent:
            reopened = independent[db.name]
            package = native_package(reopened)
            (path / "native-package.json").write_bytes(encode(package))
            for case in self.plan["cases"]:
                work = case["id"]
                if work not in checks:
                    continue
                with self.subTest(case=work, boundary=boundary, arm=arm):
                    receipts, cutoff, controls = checks[work]
                    match = self.verify_chain(path, manifest, package, case, boundary, receipts, cutoff, controls)
                    result = next((row for row in self.results if row["case"] == work and row["arm"] == arm), None)
                    if result is None:
                        result = {"case": work, "arm": arm}
                        self.results.append(result)
                    result[boundary] = match
        return capture, journal

    def exercise_case(self, case, boundary, state, journal, db):
        capture = state["controller"].capture
        work = case["id"]
        rule = self.rules[work]
        deadline = datetime.fromisoformat(case["deadline"])
        day = deadline.date().isoformat()
        approval_at, apply_at = (clock(day, time).isoformat() for time in ("13:00:00", "14:00:00"))
        witness_at = (deadline + timedelta(minutes=WITNESS_OFFSETS[boundary])).isoformat()
        receipts, controls = {}, {}
        read = ("case_effect", {}, self.successful)
        propose = {"proposal": rule["target"]["changes"]}
        stage = lambda person, at, session: journal.bind(person, at, work, session_id=session)
        proposal_name = "case_authorize_effect"
        authority = stage(rule["authority"], approval_at, f"{work}:probe-authority")
        outsider = next(person for person in self.grants[work]
                        if person not in {rule["authority"], rule["executor"], rule["receiver"]}
                        and any(row["name"] == person and row["from_day"] <= case["due_day"] < row["until_day"]
                                for row in self.roster["employees"]))
        missing = stage(outsider, approval_at, f"{work}:probe-missing")
        ops = CaseOperations(journal, missing, allow_request=False, capture=capture)
        self.assertNotIn(proposal_name, {tool["name"] for tool in ops.tools()})
        with self.assertRaises(TreatmentDenied) as failure:
            ops.call(proposal_name, propose)
        controls["missing_grant"] = str(failure.exception)
        receiver = stage(rule["receiver"], approval_at, f"{work}:probe-wrong-role")
        self.assertEqual(capture.roles(receiver), ("receiver",))
        wrong_role = CaseOperations(journal, receiver, allow_request=False, capture=capture)
        with self.assertRaises(TreatmentDenied) as failure:
            wrong_role.call(proposal_name, propose)
        controls["wrong_role"] = str(failure.exception)

        def revised_grant(label, replacement):
            packet = self.template | {"common_inputs_sha256": self.common, "genesis_snapshot_sha256": self.genesis,
                                      "grants": [replacement if item["work"] == work else item
                                                 for item in self.template["grants"]]}
            path = state["controller"].receipt_dir.parent / f"{label}-{work}.json"
            path.write_bytes(encode(packet))
            manifest = {"arm": state["controller"].mode, "database": db.name,
                        "common_inputs_sha256": self.common, "genesis_snapshot_sha256": self.genesis,
                        **effect_pin(path, self.common, self.genesis)}
            return path, packet, manifest

        expired = dict(rule, expires_at=clock(day, "12:00:00").isoformat())
        expiry_path, expiry_packet, expiry_manifest = revised_grant("expired", expired)
        self.assertFalse(SixEffectCapture(db, expiry_manifest, self.schedule, self.roster).roles(authority))
        controls["expired_grant"] = "No operation roles after grant expiration"
        expiry_path.write_bytes(encode(expiry_packet | {"scope": "changed after pin"}))
        with self.assertRaises((TreatmentDenied, InvalidStudy)) as failure:
            SixEffectCapture(db, expiry_manifest, self.schedule, self.roster)
        controls["changed_grant"] = str(failure.exception)

        earlier = dict(rule, recorded_at=rule["effective_at"])
        _, _, future_manifest = revised_grant("future-source", earlier)
        early_capture = SixEffectCapture(db, future_manifest, self.schedule, self.roster)
        early_actor = stage(rule["authority"], rule["effective_at"], f"{work}:probe-future-source")
        self.assertIn("authority", early_capture.roles(early_actor))
        early_ops = CaseOperations(journal, early_actor, allow_request=False, capture=early_capture)
        with self.assertRaisesRegex(TreatmentDenied, "future") as failure:
            early_ops.call(proposal_name, propose)
        controls["exact_but_future_source"] = str(failure.exception)

        source = rule["source"]
        raw_source = source["record"]
        source_selector = {"_id": raw_source["_id"]}
        source_store = db[source["collection"]]
        ops = CaseOperations(journal, authority, allow_request=False, capture=capture)
        source_store.update_one(source_selector, {"$set": {"recorded_at": approval_at}})
        try:
            with self.assertRaises(TreatmentDenied) as failure:
                ops.call(proposal_name, propose)
            controls["changed_source"] = str(failure.exception)
        finally:
            source_store.replace_one(source_selector, raw_source)
        self.script_session(state, rule["authority"], work, approval_at, "approve", [
            read,
            (proposal_name, {"proposal": dict(propose["proposal"], outside_scope=True)}, self.denied),
            ("case_authorize_effect", propose, self.capture_receipt("approval", receipts)),
        ])
        approval_id = lambda: {"receipt_id": receipts["approval"]["id"]}
        target = rule["target"]
        target_store = db[target["collection"]]
        target_id = {"_id": target["id"]}
        before = target_store.find_one(target_id)
        changed_field = next(iter(target["expected"]))
        target_store.update_one(target_id, {"$set": {changed_field: "unexpected revision"}})
        executor = stage(rule["executor"], apply_at, f"{work}:probe-target")
        try:
            with self.assertRaises(TreatmentDenied) as failure:
                capture.transition(executor, "executor", receipts["approval"]["id"])
            controls["changed_target"] = str(failure.exception)
        finally:
            target_store.replace_one(target_id, before)
        self.script_session(state, rule["executor"], work, apply_at, "apply", [
            ("case_apply_effect", {"receipt_id": "missing"}, self.denied),
            ("case_apply_effect", approval_id, self.capture_receipt("action", receipts)),
            ("case_apply_effect", approval_id, self.capture_receipt("action", receipts, want="existing")),
        ])
        action_id = lambda: {"receipt_id": receipts["action"]["id"]}
        action_receipt = receipts["action"]["id"]
        witness_same_clock = stage(rule["receiver"], apply_at, f"{work}:same-clock")
        witness_same_session = stage(rule["receiver"], witness_at, f"{work}:apply")
        later_reader = stage(rule["receiver"], witness_at, f"{work}:later-control")
        exact_readback = capture.inspect(later_reader)["native_readback"]
        for label, witness in (("same_clock", witness_same_clock), ("same_session", witness_same_session)):
            with self.assertRaisesRegex(TreatmentDenied, "separate later read") as failure:
                capture.transition(witness, "receiver", action_receipt, expected_readback=exact_readback)
            controls[label] = str(failure.exception)
        self.assertNotIn("native_readback", capture.inspect(witness_same_clock))
        self.assertNotIn("native_readback", capture.inspect(witness_same_session))
        self.assertIsNone(db[WITNESSES].find_one({"_id": action_receipt}))
        self.assertFalse(db.events.count_documents({"type": "paired_independent_effect", "facts.case_id": work}))

        def check_readback(error, result):
            self.successful(error, result)
            view = result["native_readback"]
            if work == "AH-WORK-01":
                self.assertEqual(view["destination"]["body"], target["changes"]["body"])
                self.assertEqual(view["destination"]["account"], target["changes"]["account"])
            if work == "AH-WORK-02":
                self.assertEqual(view["replay_measurement_order"], ["hq-buffer-02", "hq-live-02"])
                self.assertEqual(view["control_received_order"], ["hq-live-02", "hq-buffer-02"])
                self.assertEqual(result["source"]["data"]["control_order"], view["replay_measurement_order"])
                self.assertEqual(result["clock_basis"], {
                    "source.data.control_order": "measured_at",
                    "native_readback.replay_measurement_order": "measured_at",
                    "native_readback.control_received_order": "received_at",
                })
                self.assertEqual(view["input_digest"], target["changes"]["input_digest"])
            else:
                self.assertNotIn("clock_basis", result)
            self.assertIsNone(db[WITNESSES].find_one({"_id": action_receipt}))

        if work == "AH-WORK-01":
            delivery = db[INBOX].find_one_and_delete({"_id": action_receipt})
            receiver = stage(rule["receiver"], witness_at, f"{work}:probe-missing-readback")
            probe = CaseOperations(journal, receiver, allow_request=False, capture=capture)
            try:
                view = probe.call("case_effect", {})
                self.assertEqual(view["applied"], action_receipt)
                self.assertNotIn("native_readback", view)
                self.assertIn("Destination lacks", view["readback_unavailable"])
            finally:
                db[INBOX].insert_one(delivery)
            with self.assertRaisesRegex(TreatmentDenied, "exact native readback") as failure:
                probe.call("case_witness_effect", action_id())
            controls["restored_without_reopen"] = str(failure.exception)
            self.assertIsNone(db[WITNESSES].find_one({"_id": action_receipt}))
            probe.call("case_effect", {})
            changed_readback = dict(probe.opened_effects[action_receipt], revision="foreign-revision")
            with self.assertRaisesRegex(TreatmentDenied, "Previously opened native readback") as failure:
                capture.transition(receiver, "receiver", action_receipt, expected_readback=changed_readback)
            controls["wrong_version_at_accept"] = str(failure.exception)
            self.assertIsNone(db[WITNESSES].find_one({"_id": action_receipt}))

        if work == "AH-WORK-02":
            saved = target_store.find_one(target_id)
            receiver = stage(rule["receiver"], witness_at, f"{work}:probe-foreign-capture")
            probe = CaseOperations(journal, receiver, allow_request=False, capture=capture)
            target_store.update_one(target_id, {"$set": {f"{CAPTURE}.work": "AH-WORK-01"}})
            try:
                with self.assertRaisesRegex(TreatmentDenied, "different case") as failure:
                    probe.call("case_effect", {})
                controls["foreign_capture_read"] = str(failure.exception)
                with self.assertRaisesRegex(TreatmentDenied, "Reopen the exact native action"):
                    probe.call("case_witness_effect", action_id())
                self.assertIsNone(db[WITNESSES].find_one({"_id": action_receipt}))
            finally:
                target_store.replace_one(target_id, saved)

        self.script_session(state, rule["receiver"], work, witness_at, "witness", [
            ("case_witness_effect", action_id, self.denied),
            ("case_effect", {}, check_readback),
            ("case_witness_effect", action_id, self.capture_receipt("witness", receipts)),
            ("case_witness_effect", action_id, self.capture_receipt("witness", receipts, want="existing")),
        ])
        return receipts, witness_at, controls


if __name__ == "__main__":
    unittest.main()
