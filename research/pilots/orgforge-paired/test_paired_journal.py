"""Exercise native paired journal and outbox controls with no model calls."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from paired_journal import PairedJournal
from relate_arm import RelateArm, TreatmentDenied
from test_relate_arm import BEFORE, CLOSE, NEXT_CLOSE, WORK, fixture_roster, source

SECOND_WORK = "field-review"
WITNESS = {"id": "badge", "version": 1}
FOLLOW_UP = {"id": "follow-up", "version": "note-1"}


class NativePairedJournal(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "paired.rl"
        self.roster = fixture_roster()
        self.owners = {WORK: "Jules", SECOND_WORK: "Teo", "expired-owner": "Ava"}
        self.grants = {
            WORK: {"Jules": ["badge", "secret", "follow-up", "future"],
                   "Teo": ["badge", "follow-up", "future"],
                   "Ava": ["badge"]},
            SECOND_WORK: {"Teo": ["field"], "Jules": ["field"]},
            "expired-owner": {"Ava": ["badge"], "Teo": ["badge"]},
        }
        self.arm = RelateArm(self.path, self.roster, case_owners=self.owners)
        self.arm.initialize()
        self.arm.ingest([
            source("badge", "The display shows the latest received packet.",
                   audience=["Jules", "Teo", "Ava"]),
            source("secret", "Separately scoped engineering evidence.", audience=["Jules"]),
            source("follow-up", "A dated trace confirms the behavior.", version="note-1",
                   channel="confluence", recorded_at=NEXT_CLOSE),
            source("future", "Later-effective evidence.",
                   recorded_at=CLOSE) | {"effective_at": NEXT_CLOSE},
            source("field", "An entirely different case."),
        ])
        self.journal = PairedJournal(self.arm, self.grants)
        self.journal.initialize()

    def bind(self, name, cutoff=CLOSE, work=WORK, session_id=None):
        return self.journal.bind(name, cutoff, work_id=work, session_id=session_id or f"{name}-s1")

    def reopen(self):
        arm = RelateArm(self.path, self.roster, case_owners=self.owners)
        return PairedJournal(arm, self.grants)

    def test_three_attributed_subjects_survive_independent_reopen(self):
        actor = self.bind("Teo")
        subjects = {"owner": "person:Teo", "self": "agent:aster-harbor:teo", "work": WORK}
        for subject, identifier in subjects.items():
            result = actor.observe(f"note-{subject}", subject, WITNESS, f"Observed {subject}.")
            self.assertEqual(result["status"], "created")
            row = result["record"]
            self.assertEqual(row["subject_id"], identifier)
            self.assertEqual(row["principal"], "Teo")
            self.assertEqual(row["recorded_at"], CLOSE)
            self.assertEqual(row["version"], 1)
            self.assertEqual(row["evidence"]["recorded_at"], BEFORE)
            self.assertEqual(row["authority"], "attributed_observation")
        fresh = self.reopen().bind("Teo", NEXT_CLOSE, WORK, session_id="Teo-s2")
        self.assertEqual({item["subject_kind"] for item in fresh.observations()}, set(subjects))
        self.assertEqual(self.bind("Jules").observations(), [])
        with self.arm.graph() as graph:
            rows = graph.execute(
                "MATCH (:EmployeeAgent)-[:AUTHORED]->(o:PairedObservation)"
                "-[:EVIDENCED_BY]->(:PairedSourceVersion) RETURN count(o) AS count",
            ).fetchall()
        self.assertEqual(rows[0]["count"], 3)

    def test_observation_retry_preserves_the_original_record(self):
        actor = self.bind("Teo")
        original = actor.observe("note", "work", WITNESS, "A witnessed observation.")
        fresh = self.bind("Teo", NEXT_CLOSE, session_id="fresh")
        result = fresh.observe("note", "work", WITNESS, "A witnessed observation.")
        self.assertEqual(result, {"status": "existing", "record": original["record"]})
        with self.assertRaisesRegex(TreatmentDenied, "different content"):
            fresh.observe("note", "work", WITNESS, "Changed body.")
        self.assertEqual(len(fresh.observations()), 1)

    def test_denies_generic_unrelated_missing_and_future_evidence(self):
        actor = self.bind("Teo")
        with self.assertRaisesRegex(TreatmentDenied, "observation subject"):
            actor.observe("peer", "peer", WITNESS, "Generic relationship claim.")
        for reference in (
            {"id": "field", "version": 1},
            {"id": "badge", "version": 99},
            {"id": "badge", "version": True},
            {"id": "future", "version": 1},
            {"id": "follow-up", "version": "note-1"},
            {"id": "evaluator-grade", "version": 1},
            {"id": "secret", "version": 1},
        ):
            with self.subTest(reference=reference), self.assertRaises(TreatmentDenied):
                actor.observe("denied", "work", reference, "Attempted write.")
        with self.assertRaisesRegex(TreatmentDenied, "outside"):
            self.arm.ingest([source("evaluator-grade", "Answer key.", channel="evaluator")])
        self.assertEqual(actor.observations(), [])
        self.assertEqual(self.bind("Teo", NEXT_CLOSE).observe(
            "later", "work", {"id": "future", "version": 1}, "Eligible later.",
        )["status"], "created")

    def test_assigned_scope_and_active_owner_before_any_route(self):
        for partner, work in (("Operator", WORK), ("Ava", SECOND_WORK), ("Jules", "unknown")):
            with self.subTest(partner=partner, work=work), self.assertRaises(TreatmentDenied):
                self.bind(partner, work=work)
        with self.assertRaisesRegex(TreatmentDenied, "assignment"):
            self.bind("Ava", NEXT_CLOSE)
        with self.assertRaisesRegex(TreatmentDenied, "assignment"):
            self.bind("Teo", NEXT_CLOSE, "expired-owner").request("expired", WITNESS, "Ask the owner.")
        with self.assertRaisesRegex(TreatmentDenied, "distinct owner"):
            self.bind("Jules").request("self", WITNESS, "Ask myself.")

    def test_request_retrieval_and_reply_have_separate_bound_receipts(self):
        sender = self.bind("Teo")
        original = sender.request("request-1", WITNESS, "Which clock applies?")["record"]
        denied_recipient = self.bind("Jules", session_id=sender.session_id)
        with self.assertRaisesRegex(TreatmentDenied, "separately bound"):
            denied_recipient.inbox()
        recipient = self.bind("Jules", NEXT_CLOSE)
        with self.assertRaisesRegex(TreatmentDenied, "read receipt"):
            recipient.reply(original["id"], "reply-1", FOLLOW_UP, "Here is the trace.")
        self.assertEqual(self.bind("Ava").inbox(), [])
        self.assertEqual(self.bind("Jules", BEFORE).inbox(), [])
        delivered, = recipient.inbox()
        self.assertEqual(delivered["message"], original)
        receipt = delivered["receipt"]
        self.assertEqual(receipt["session_id"], recipient.session_id)
        self.assertEqual(receipt["recorded_at"], NEXT_CLOSE)
        self.assertEqual(receipt["authority"], "recipient_read")
        reply = recipient.reply(original["id"], "reply-1", FOLLOW_UP, "Here is the trace.")["record"]
        self.assertEqual(reply["request"], original["id"])
        self.assertEqual(reply["delivery"], receipt["id"])
        returned, = self.reopen().bind("Teo", NEXT_CLOSE, WORK, session_id="Teo-s2").inbox()
        self.assertEqual(returned["message"], reply)
        self.assertNotEqual(returned["receipt"]["id"], receipt["id"])
        with self.arm.graph() as graph:
            rows = graph.execute(
                "MATCH (p:PairedPulse {id:$id})-[:ANSWERS_REQUEST]->(r:PairedPulse), "
                "(p)-[:AFTER_DELIVERY]->(d:PairedReceipt)-[:DELIVERS]->(r) RETURN count(p) AS count",
                {"id": reply["id"]},
            ).fetchall()
        self.assertEqual(rows[0]["count"], 1)

    def test_request_and_reply_retries_preserve_outbox_and_receipt(self):
        sender = self.bind("Teo")
        request = sender.request("request-1", WITNESS, "What did the trace show?")
        self.assertEqual(sender.request("request-1", WITNESS, "What did the trace show?"),
                         {"status": "existing", "record": request["record"]})
        with self.assertRaisesRegex(TreatmentDenied, "different content"):
            sender.request("request-1", WITNESS, "Changed question.")
        recipient = self.bind("Jules", NEXT_CLOSE)
        first = recipient.inbox()
        self.assertEqual(self.bind("Jules", NEXT_CLOSE, session_id="Jules-s2").inbox(), first)
        request_id = request["record"]["id"]
        reply = recipient.reply(request_id, "reply-1", FOLLOW_UP, "Here is the trace.")
        self.assertEqual(recipient.reply(request_id, "reply-1", FOLLOW_UP, "Here is the trace."),
                         {"status": "existing", "record": reply["record"]})
        with self.assertRaisesRegex(TreatmentDenied, "different content"):
            recipient.reply(request_id, "reply-2", FOLLOW_UP, "Another reply to the same request.")
        with self.arm.graph() as graph:
            counts = {label: graph.execute(
                f"MATCH (p:{label}) RETURN count(p) AS count",
            ).fetchall()[0]["count"] for label in ("PairedPulse", "PairedReceipt")}
        self.assertEqual(counts, {"PairedPulse": 2, "PairedReceipt": 1})

    def test_rejects_cross_case_forgery_and_unshared_evidence(self):
        request = self.bind("Teo").request("clock", WITNESS, "Check the clock.")["record"]
        owner = self.bind("Jules", NEXT_CLOSE)
        owner.inbox()
        for candidate_session, request_id in (
            (owner, "request:missing"),
            (self.bind("Ava"), request["id"]),
            (self.bind("Jules", NEXT_CLOSE, work=SECOND_WORK), request["id"]),
        ):
            with self.subTest(request_id=request_id), self.assertRaisesRegex(TreatmentDenied, "addressed request"):
                candidate_session.reply(request_id, "reply", WITNESS, "Attempted reply.")
        with self.assertRaisesRegex(TreatmentDenied, "outside the work evidence grant"):
            owner.reply(request["id"], "reply", {"id": "secret", "version": 1}, "Unshared evidence.")
        self.assertEqual(self.bind("Teo", NEXT_CLOSE).inbox(), [])

    def test_refuses_changed_grants_at_reopen(self):
        self.reopen().initialize()
        changed = {**self.grants, WORK: {**self.grants[WORK], "Teo": ["badge"]}}
        journal = PairedJournal(self.arm, changed)
        with self.assertRaisesRegex(TreatmentDenied, "frozen grant policy"):
            journal.bind("Teo", NEXT_CLOSE, WORK, session_id="forged-source-scope")

    def test_detects_missing_native_delivery_edge(self):
        request = self.bind("Teo").request("clock", WITNESS, "Check the clock.")["record"]
        self.bind("Jules").inbox()
        with self.arm.graph(read_only=False) as graph:
            graph.execute(
                "MATCH (:PairedReceipt)-[d:DELIVERS]->(:PairedPulse {id:$id}) DELETE d",
                {"id": request["id"]},
            ).consume()
        owner = self.reopen().bind("Jules", NEXT_CLOSE, WORK, session_id="review")
        with self.assertRaisesRegex(TreatmentDenied, "Native recipient receipt"):
            owner.inbox()
        with self.assertRaisesRegex(TreatmentDenied, "Native recipient receipt"):
            owner.reply(request["id"], "reply", FOLLOW_UP, "Here is the trace.")
