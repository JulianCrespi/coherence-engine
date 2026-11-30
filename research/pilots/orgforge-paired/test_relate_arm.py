"""Exercise the isolated treatment against native Relate without model calls."""

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import relate

from relate_arm import RelateArm, TreatmentDenied, UnsupportedCandidate
from scope_check import normalized
from study import clock, get

CLOSE = "2026-11-02T17:00:00-03:00"
NEXT_CLOSE = "2026-11-03T17:00:00-03:00"
BEFORE = "2026-11-02T16:30:00-03:00"
WORK = "tideglass-clock"
SCOPE = {"case_id": WORK, "principal": "Jules", "source_ids": ["badge", "dispatch"]}


def fixture_roster():
    calendar = [(date(2026, 11, 2) + timedelta(days=offset)).isoformat()
                for offset in range(28) if offset % 7 < 5]
    employees = []
    for employee, start, end in (("Jules", 1, 21), ("Teo", 1, 21), ("Ava", 1, 2), ("Talia", 2, 21)):
        employees.append({
            "name": employee, "agent": f"agent:aster-harbor:{employee.lower()}",
            "owner": f"person:{employee}", "role": "Fixture employee", "style": "Concise",
            "assignment": f"assignment:aster-harbor:{employee.lower()}:{start}",
            "from_day": start, "until_day": end, "team": "department:fixture", "team_name": "Fixture",
        })
    return {"calendar": calendar, "company": "Aster Harbor Instruments", "employees": employees}


def source(source_id, text, *, version=1, channel="jira", recorded_at=BEFORE, audience=None):
    return {"id": source_id, "version": version, "channel": channel, "text": text,
            "recorded_at": recorded_at, "effective_at": "2026-11-02T14:00:00-03:00",
            "audience": ["Jules", "Teo"] if audience is None else audience,
            "source_locator": f"fixture:{channel}:{source_id}#{version}"}


def candidate(packet):
    meanings = {"badge": "Receipt order.", "dispatch": "Device sample age."}
    return {"disposition": "candidate", "raw_term": "current", "note": "The implementation clock is unknown.",
            "spans": [{"source_id": row["id"], "version": row["version"], "quote": row["text"],
                       "meaning": meanings[row["id"]]} for row in packet["records"]]}


class NativeRelateArm(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "work.rl"
        self.roster = fixture_roster()
        self.owners = {WORK: "Jules", "another-work": "Teo"}
        self.arm = RelateArm(self.path, self.roster, case_owners=self.owners)
        self.arm.initialize()
        self.badge = source("badge", "The current label tracks receipt order.")
        self.dispatch = source("dispatch", "The dispatch meaning of current is sample age.",
                               channel="slack", audience=["Jules"])
        self.arm.ingest([self.badge, self.dispatch])

    def reopen(self):
        return RelateArm(self.path, self.roster, case_owners=self.owners)

    def test_scoping_before_search_limit_and_independent_clocks(self):
        self.arm.ingest([
            source("future", "badge current dispatch order receipt",
                   recorded_at="2026-11-02T20:00:01+00:00"),
            source("secret", "badge current dispatch order", audience=["Jules"]),
            source("date-announcement", "An event has been announced.",
                   recorded_at="2026-11-02T20:00:00+00:00")
            | {"effective_at": "2026-11-03T12:00:00-03:00"},
        ])
        hit, = self.arm.read("Teo", CLOSE, query="badge current dispatch order", limit=1)
        self.assertEqual(hit["id"], "badge")
        self.assertNotIn("audience", hit)
        admitted = {record["id"]: record for record in self.arm.read("Teo", CLOSE)}
        self.assertEqual(set(admitted), {"badge"})
        later = {record["id"]: record for record in self.arm.read("Teo", NEXT_CLOSE)}
        self.assertEqual(set(later), {"badge", "date-announcement", "future"})
        self.assertEqual(later["date-announcement"]["effective_at"], "2026-11-03T12:00:00-03:00")
        self.assertEqual(later["date-announcement"]["recorded_at"], "2026-11-02T20:00:00+00:00")

    def test_historical_versions_are_retained_and_immutable(self):
        newer = source("badge", "A new document also uses the current label.", version=2,
                       recorded_at=NEXT_CLOSE)
        self.assertEqual(self.arm.ingest([newer, self.badge]), {"added": 1, "unchanged": 1})
        self.assertEqual(self.arm.ingest([{**self.badge, "audience": ["Teo", "Jules"]}]),
                         {"added": 0, "unchanged": 1})
        with self.assertRaisesRegex(TreatmentDenied, "different content or permission"):
            self.arm.ingest([source("never-written", "Valid evidence."),
                             {**self.badge, "audience": ["Teo"]}])
        now = self.reopen().read("Teo", CLOSE)
        later = self.reopen().read("Teo", NEXT_CLOSE)
        self.assertEqual([(r["id"], r["version"]) for r in now], [("badge", 1)])
        self.assertEqual([(r["id"], r["version"]) for r in later], [("badge", 1), ("badge", 2)])

    def test_capture_refuses_evaluator_unknown_audience_and_invalid_clock(self):
        for record in (
            source("grade", "The expected answer.", channel="evaluator"),
            source("unknown", "Visible to an unknown name.", audience=["Operator"]),
            source("time", "Missing an offset.", recorded_at="2026-11-02T16:30:00"),
            {**self.badge, "grade": "verified"},
        ):
            with self.subTest(record=record), self.assertRaises(TreatmentDenied):
                self.arm.ingest([source("never-written", "Valid evidence."), record])
        with self.assertRaisesRegex(TreatmentDenied, "Duplicate versions"):
            self.arm.ingest([self.badge, self.badge])
        self.assertEqual([row["id"] for row in self.arm.read("Jules", CLOSE)], ["badge", "dispatch"])

    def test_pbc_refuses_missing_expired_and_future_assignments(self):
        for employee, cutoff in (("Operator", CLOSE), ("Ava", NEXT_CLOSE), ("Talia", CLOSE)):
            with self.subTest(employee=employee), self.assertRaises(TreatmentDenied):
                self.arm.read(employee, cutoff)
        self.assertEqual(self.arm.read("Talia", NEXT_CLOSE), [])
        self.assertEqual(self.arm.read("Ava", CLOSE), [])
        with self.assertRaisesRegex(TreatmentDenied, "assignment is unavailable"):
            self.arm.read("Ava", NEXT_CLOSE, known_by=CLOSE)
        with self.assertRaisesRegex(TreatmentDenied, "exceeds"):
            self.arm.read("Jules", CLOSE, known_by=NEXT_CLOSE)

    def test_night_persists_exact_witnesses_and_preserves_fixed_evidence(self):
        callbacks = []
        def review(packet):
            callbacks.append(packet)
            return candidate(packet)

        before = self.arm.read("Jules", CLOSE)
        self.assertEqual(self.arm.read_reviews("Jules", CLOSE), [])
        receipt = self.arm.day_close(1, CLOSE, [SCOPE], review)
        self.assertTrue(receipt["native_readback"])
        self.assertEqual(receipt["before_sha256"], receipt["after_sha256"])
        self.assertEqual([row["id"] for row in receipt["evidence"][0]["records"]],
                         ["badge", "dispatch"])
        independently_opened = self.reopen()
        self.assertEqual(independently_opened.read("Jules", CLOSE), before)
        published, = independently_opened.read_reviews("Jules", NEXT_CLOSE, known_by=CLOSE)
        self.assertEqual(published, receipt["dispositions"][0])
        self.assertEqual(published["authority"], "candidate_only")
        self.assertEqual(published["raw_term"], "current")
        self.assertEqual(published["assignment"], "assignment:aster-harbor:jules:1")
        self.assertEqual({span["meaning"] for span in published["spans"]},
                         {"Receipt order.", "Device sample age."})
        self.assertEqual(independently_opened.read_reviews("Jules", BEFORE), [])
        self.assertEqual(independently_opened.read_reviews("Teo", NEXT_CLOSE), [])
        self.assertEqual(callbacks[0]["records"], before)

        def must_not_invoke(_):
            self.fail("An identical retry called the model")
        repeat = independently_opened.day_close(1, CLOSE, [SCOPE], must_not_invoke)
        self.assertTrue(repeat["native_readback"] and repeat["idempotent_retry"])
        self.assertEqual(repeat["dispositions"], receipt["dispositions"])
        with self.assertRaisesRegex(TreatmentDenied, "another scope or cutoff"):
            independently_opened.day_close(1, CLOSE, [{**SCOPE, "source_ids": ["badge"]}], must_not_invoke)

    def test_ineligible_review_scope_fails_before_callback(self):
        def must_not_invoke(_):
            self.fail("An invalid review scope reached the model")
        controls = [
            [SCOPE, SCOPE],
            [{**SCOPE, "principal": "Teo"}],
            [{**SCOPE, "source_ids": ["badge", "invented"]}],
            [{"case_id": "another-work", "principal": "Teo", "source_ids": ["dispatch"]}],
        ]
        for scopes in controls:
            with self.subTest(scopes=scopes), self.assertRaises(TreatmentDenied):
                self.arm.day_close(1, CLOSE, scopes, must_not_invoke)
        with self.assertRaisesRegex(TreatmentDenied, "calendar"):
            self.arm.day_close(1, NEXT_CLOSE, [SCOPE], must_not_invoke)

    def test_night_rejects_fabricated_or_merged_senses_and_approval(self):
        def fail_with(change):
            with self.assertRaises(TreatmentDenied):
                self.arm.day_close(1, CLOSE, [SCOPE], lambda packet: change(candidate(packet)))

        fail_with(lambda item: {**item, "authority": "approved"})
        fail_with(lambda item: {**item, "spans": item["spans"][:1]})
        fail_with(lambda item: {**item, "spans": [{**span, "meaning": "One meaning."}
                                                  for span in item["spans"]]})
        fail_with(lambda item: {**item, "spans": [{**item["spans"][0], "quote": "Fabricated current"},
                                                 item["spans"][1]]})
        fail_with(lambda item: {**item, "spans": [{**item["spans"][0], "version": True}, item["spans"][1]]})
        self.assertEqual(self.arm.read_reviews("Jules", CLOSE), [])
        receipt = self.arm.day_close(1, CLOSE, [SCOPE], candidate)
        self.assertEqual(receipt["dispositions"][0]["disposition"], "candidate")

    def test_actual_ah_work_04_records_two_clock_spans_from_one_version(self):
        scenario = get(Path(__file__).with_name("actor-scenario.json"))
        raw, = [row for row in scenario["disruptions"] if row["case_id"] == "AH-WORK-04"]
        owner = scenario["work_owners"][raw["case_id"]]
        self.assertEqual((raw["id"], raw["day"], owner), ("AH-EXT-05", 11, "Lian"))
        roster = fixture_roster()
        template = roster["employees"][0]
        for name in set(raw["audience"]) - {row["name"] for row in roster["employees"]}:
            roster["employees"].append({
                **template, "name": name, "agent": f"agent:aster-harbor:{name.casefold()}",
                "owner": f"person:{name}", "assignment": f"assignment:aster-harbor:{name.casefold()}:1",
                "role": "Product Lead" if name == owner else template["role"],
            })
        day = raw["day"]
        written = clock(roster["calendar"][day - 1], raw["recorded_local_time"]).isoformat()
        cutoff = clock(roster["calendar"][day - 1], "18:30:00").isoformat()
        source_record = normalized({**raw, "recorded_at": written})
        scope = {"case_id": raw["case_id"], "principal": owner, "source_ids": [raw["id"]]}
        arm = RelateArm(self.path.with_name("actual-case.rl"), roster, case_owners={raw["case_id"]: owner})
        arm.initialize()
        arm.ingest([source_record])
        first = "the time since the device measured the value"
        second = "since the service received it"
        unknowns = ["The case leaves the label and missing-time behavior open."]
        draft = {"disposition": "candidate", "raw_term": "time", "domain": "Tideglass status",
                 "note": "Keep the two clocks separate until a display choice is authorized.", "unknowns": unknowns,
                 "spans": [{"source_id": raw["id"], "version": 1, "quote": quote,
                            "start": source_record["text"].index(quote), "meaning": meaning}
                           for quote, meaning in ((first, "Device sample age"), (second, "Service receipt age"))]}
        distant = "Operations asks which label they can rely on for dispatch"
        unsupported = {**draft, "spans": [draft["spans"][0], {
            **draft["spans"][1], "quote": distant, "start": source_record["text"].index(distant),
        }]}
        with self.assertRaisesRegex(UnsupportedCandidate, "same sentence"):
            arm.day_close(day, cutoff, [scope], lambda _packet: unsupported)
        merged = {**draft, "spans": [draft["spans"][0], {
            **draft["spans"][0], "meaning": "An alternative label with no separate range",
        }]}
        with self.assertRaisesRegex(UnsupportedCandidate, "overlapping ranges"):
            arm.day_close(day, cutoff, [scope], lambda _packet: merged)
        receipt = arm.day_close(day, cutoff, [scope], lambda _packet: draft)
        result, = receipt["dispositions"]
        a, b = result["spans"]
        self.assertEqual((a["source_id"], a["version"], a["sha256"]),
                         (b["source_id"], b["version"], b["sha256"]))
        self.assertLessEqual(a["end"], b["start"])
        self.assertEqual([a["meaning"], b["meaning"]], ["Device sample age", "Service receipt age"])
        self.assertEqual((result["unknowns"], result["role"], result["work"], result["cutoff"]),
                         (unknowns, "Product Lead", raw["case_id"], cutoff))
        fresh = RelateArm(arm.path, roster, case_owners={raw["case_id"]: owner})
        next_cutoff = clock(roster["calendar"][day], "09:00:00").isoformat()
        self.assertEqual(fresh.read_reviews(owner, next_cutoff, known_by=cutoff), [result])

    def test_night_requires_the_raw_term_at_its_source_boundaries(self):
        measurement = source("measurement", "Device time is the time of measurement.")
        delivery = source("delivery", "Delivery time is the arrival event.")
        controller = source("controller", "The timestamp investigation remains open.")
        missing = source("missing", "The time is unverified.", recorded_at=NEXT_CLOSE)
        self.arm.ingest([measurement, delivery, controller, missing])
        review_scope = {**SCOPE, "source_ids": ["measurement", "delivery", "controller"]}
        proposed = {
            "disposition": "candidate", "raw_term": "time", "note": "The displayed clock is open.",
            "spans": [
                {"source_id": row["id"], "version": row["version"], "quote": row["text"],
                 "meaning": meaning}
                for row, meaning in ((measurement, "Measurement event."), (delivery, "Arrival event."))
            ],
        }

        receipt = self.arm.day_close(1, CLOSE, [review_scope], lambda packet: proposed)
        self.assertEqual(receipt["dispositions"][0]["disposition"], "candidate")
        next_scope = {**review_scope, "source_ids": [*review_scope["source_ids"], "missing"]}
        with self.assertRaisesRegex(UnsupportedCandidate, "omitted a visible version"):
            self.arm.day_close(2, NEXT_CLOSE, [next_scope], lambda packet: proposed)

    def test_detects_missing_candidate_source_edges_after_restart(self):
        self.arm.day_close(1, CLOSE, [SCOPE], candidate)
        with relate.connect(str(self.path)) as graph:
            graph.execute(
                "MATCH (:PairedCandidate)-[r:EVIDENCED_BY]->(:PairedSourceVersion) DELETE r",
            ).consume()
        with self.assertRaisesRegex(TreatmentDenied, "candidate source edges"):
            self.reopen().day_close(1, CLOSE, [SCOPE], candidate)
        with self.assertRaisesRegex(TreatmentDenied, "source edges"):
            self.reopen().read_reviews("Jules", NEXT_CLOSE)

    def test_no_change_is_durable_without_a_published_candidate(self):
        result = self.arm.day_close(1, CLOSE, [SCOPE],
                                    lambda _: {"disposition": "no_change", "note": "Review inconclusive."})
        self.assertTrue(result["native_readback"])
        self.assertEqual(result["dispositions"][0]["disposition"], "no_change")
        self.assertEqual(self.reopen().read_reviews("Jules", NEXT_CLOSE), [])
        repeat = self.reopen().day_close(1, CLOSE, [SCOPE],
                                        lambda _: self.fail("Repeated night invoked the callback"))
        self.assertTrue(repeat["idempotent_retry"])

    def test_refuses_wrong_graph_or_frozen_roster(self):
        with self.assertRaisesRegex(TreatmentDenied, "already exists"):
            self.arm.initialize()
        wrong = RelateArm(self.path, self.roster, case_owners={WORK: "Teo"})
        with self.assertRaisesRegex(TreatmentDenied, "does not match"):
            wrong.read("Jules", CLOSE)
