"""Exercise the night schedule against native Relate with an explicit recorder."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from live_night import LiveNight, _decision
from relate_arm import RelateArm, TreatmentDenied
from study import EFFORT, MODEL
from test_relate_arm import WORK, candidate, fixture_roster, source


class Recorder:
    def __init__(self, choose):
        self.choose = choose
        self.calls = []

    def __call__(self, *, messages, model, reasoning_effort, session_id, binding):
        request = json.loads(messages[1]["content"])
        self.calls.append((request, model, reasoning_effort, session_id, binding))
        result = self.choose(request)
        return {"output_text": result if isinstance(result, str) else json.dumps(result),
                "response_id": f"fixture-{len(self.calls)}",
                "model": model, "reasoning_effort": reasoning_effort}


def choose(request):
    packet = request["review"]
    if packet and packet["work"] == WORK:
        return candidate(packet)
    return {"disposition": "no_change", "note": "The recorded scope supports no new candidate."}


class LiveNightTests(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.roster = fixture_roster()
        self.dates = self.roster["calendar"]
        self.cutoffs = [f"{day}T17:00:00-03:00" for day in self.dates]
        self.owners = {WORK: "Jules", "second-work": "Teo"}
        self.arm = RelateArm(self.root / "work.rl", self.roster, case_owners=self.owners)
        self.arm.initialize()
        self.schedule = {"dates": self.dates, "cutoffs": self.cutoffs, "work_owners": self.owners,
                         "disruptions": [
                             self.source("badge", 2, WORK, "Badge records", "Current tracks receipt order."),
                             self.source("dispatch", 2, WORK, "Dispatch notes", "Current tracks device sample age."),
                             self.source("second", 3, "second-work", "Second work", "Keep the current wording."),
                         ]}
        self.recorder = Recorder(choose)
        self.runner = LiveNight(self.arm, self.schedule, self.recorder, receipt_dir=self.root / "nights", mode="fixture")

    def source(self, native_id, day, work, title, text):
        return {"id": native_id, "day": day, "case_id": work, "title": title, "text": text,
                "channel": "jira", "audience": [self.owners[work]],
                "recorded_at": f"{self.dates[day - 1]}T16:30:00-03:00"}

    def open_day(self, day):
        simulation = SimpleNamespace(state=SimpleNamespace(day=day))
        for row in self.schedule["disruptions"]:
            if row["day"] == day:
                self.runner.after_disruption(simulation, row)
        self.runner.before_day(simulation, day, self.dates[day - 1])
        return simulation

    def close_day(self, day):
        return self.runner.after_close(self.open_day(day), day, self.cutoffs[day - 1])

    def test_full_twenty_days_verify_transport_and_fresh_read(self):
        for day in range(1, 21):
            result = self.close_day(day)
            if day == 3:
                visible = self.runner.prior_reviews("Jules", self.cutoffs[2], case_id=WORK)
                self.assertEqual([row["cutoff"] for row in visible], [self.cutoffs[1]])
                self.assertEqual(self.runner.prior_reviews("Teo", self.cutoffs[2], case_id=WORK), [])
                with self.assertRaisesRegex(TreatmentDenied, "assignment is unavailable"):
                    self.runner.prior_reviews("Ava", self.cutoffs[2], case_id=WORK)
            self.assertEqual(result["native_receipt"]["before_sha256"], result["native_receipt"]["after_sha256"])
        report = self.runner.verify_complete()
        self.assertEqual(report["mode"], "fixture")
        self.assertEqual(report["night_slots"], 20)
        self.assertEqual(report["transport_calls"], 38)
        self.assertEqual(sum(day["candidates"] for day in report["days"]), 19)
        self.assertEqual(len(self.recorder.calls), 38)
        self.assertIsNone(self.recorder.calls[0][0]["review"])
        self.assertEqual({(call[1], call[2]) for call in self.recorder.calls}, {(MODEL, EFFORT)})
        self.assertEqual(self.recorder.calls[1][4],
                         {"phase": "night", "day": 2, "cutoff": self.cutoffs[1],
                          "principal": "Jules", "work": WORK})
        self.assertEqual([row["id"] for row in self.recorder.calls[1][0]["review"]["records"]],
                         ["badge", "dispatch"])
        self.assertTrue(all("audience" not in row for row in self.recorder.calls[1][0]["review"]["records"]))
        persisted = json.loads((self.runner.receipt_dir / "day-01/completed.json").read_text())
        self.assertEqual(persisted["empty_night"]["disposition"], "no_change")
        self.assertEqual(persisted["native_receipt"]["dispositions"], [])
        terminal = json.loads((self.runner.receipt_dir / "day-20/fresh-reader.json").read_text())
        self.assertTrue(terminal["terminal"])
        self.assertEqual(terminal["reader_day"], 20)
        self.assertEqual(self.runner.day_close(20, self.cutoffs[19])["day"], 20)
        self.assertEqual(self.runner.verify_complete(), report)
        self.assertEqual(len(self.recorder.calls), 38)

    def test_close_refuses_wrong_clock_and_missing_fresh_read(self):
        with self.assertRaisesRegex(TreatmentDenied, "exact frozen cutoff"):
            self.runner.day_close(1, "2026-11-02T20:00:00+00:00")
        with self.assertRaisesRegex(TreatmentDenied, "fresh read"):
            self.runner.day_close(2, self.cutoffs[1])
        self.assertEqual(self.recorder.calls, [])
        with self.assertRaisesRegex(TreatmentDenied, "slot census"):
            self.runner.verify_complete()

    def test_disruption_is_bound_to_exact_native_source_before_call(self):
        row = self.schedule["disruptions"][0]
        simulation = SimpleNamespace(state=SimpleNamespace(day=2))
        with self.assertRaisesRegex(TreatmentDenied, "changed or unknown"):
            self.runner.after_disruption(simulation, {**row, "text": "Altered witnessed text."})
        simulation.state.day = 1
        with self.assertRaisesRegex(TreatmentDenied, "another day"):
            self.runner.after_disruption(simulation, row)
        self.assertEqual(self.recorder.calls, [])

    def test_fabricated_witness_retains_denial_and_verifies_repeat(self):
        self.close_day(1)
        self.open_day(2)

        def fabricated(request):
            proposal = choose(request)
            proposal["spans"][0]["quote"] = "A fabricated current quote."
            return proposal

        self.recorder.choose = fabricated
        slot = self.runner.receipt_dir / "day-02"
        result = self.runner.day_close(2, self.cutoffs[1])
        denied, = result["native_receipt"]["dispositions"]
        self.assertEqual((denied["disposition"], denied["authority"], denied["spans"]), ("denied", "none", []))
        self.assertIn("quote must occur", denied["note"])
        self.assertTrue((slot / "response-01.json").is_file())
        self.assertFalse((slot / "failure.json").exists())
        self.assertEqual(self.arm.read_reviews("Jules", self.cutoffs[1]), [])
        self.assertEqual(self.runner.day_close(2, self.cutoffs[1]), result)
        self.assertEqual(len(self.recorder.calls), 2)

    def test_unsupported_proposal_keeps_raw_output_and_adds_denial_only(self):
        self.close_day(1)
        simulation = self.open_day(2)

        def unsupported(request):
            proposal = choose(request)
            proposal["spans"][1]["meaning"] = proposal["spans"][0]["meaning"]
            return "```json\n" + json.dumps(proposal) + "\n```"

        self.recorder.choose = unsupported
        result = self.runner.after_close(simulation, 2, self.cutoffs[1])
        native = result["native_receipt"]
        rejected, = native["dispositions"]
        self.assertEqual(rejected["disposition"], "denied")
        self.assertEqual(rejected["authority"], "none")
        self.assertEqual(rejected["spans"], [])
        self.assertIn("sourced competing meanings", rejected["note"])
        self.assertEqual(native["before_sha256"], native["after_sha256"])
        slot = self.runner.receipt_dir / "day-02"
        raw = json.loads((slot / "response-01.json").read_bytes())
        self.assertEqual(raw["output_text"], unsupported(self.recorder.calls[-1][0]))
        self.assertEqual(self.runner.day_close(2, self.cutoffs[1]), result)
        readback = self.runner.before_day(SimpleNamespace(state=SimpleNamespace(day=3)), 3, self.dates[2])
        scope, = readback["scopes"]
        self.assertEqual((scope["disposition"], scope["candidate_ids"]), ("denied", []))
        self.assertEqual(self.arm.read_reviews("Jules", self.cutoffs[2]), [])
        self.assertEqual(len(self.recorder.calls), 2)

    def test_malformed_response_preserves_raw_output_and_records_no_authority(self):
        self.recorder.choose = lambda _: "Result follows: {}"
        result = self.close_day(1)
        slot = self.runner.receipt_dir / "day-01"
        self.assertEqual(json.loads((slot / "response-01.json").read_bytes())["output_text"], "Result follows: {}")
        self.assertFalse((slot / "failure.json").exists())
        self.assertEqual(result["empty_night"]["disposition"], "denied")
        self.assertEqual(result["empty_night"]["authority"], "none")
        self.assertIn("Invalid night review JSON", result["empty_night"]["note"])
        self.assertEqual(result["native_receipt"]["dispositions"], [])
        self.assertEqual(self.runner.day_close(1, self.cutoffs[0]), result)

    def test_no_change_retains_unknowns_and_never_publishes(self):
        self.close_day(1)
        answer = {"disposition": "no_change", "note": "The report supports one meaning.",
                  "unknowns": ["Whether an independent rerun reproduces it."]}
        self.recorder.choose = lambda _: answer
        result = self.close_day(2)
        scoped, = result["native_receipt"]["dispositions"]
        self.assertEqual((scoped["disposition"], scoped["authority"]), ("no_change", "none"))
        self.assertEqual(scoped["unknowns"], answer["unknowns"])
        self.assertEqual(scoped["spans"], [])
        slot = self.runner.receipt_dir / "day-02"
        raw = json.loads((slot / "response-01.json").read_bytes())
        self.assertEqual(json.loads(raw["output_text"]), answer)
        self.assertEqual(self.runner.day_close(2, self.cutoffs[1]), result)
        self.open_day(3)
        readback = json.loads((slot / "fresh-reader.json").read_bytes())
        checked, = readback["scopes"]
        self.assertEqual((checked["disposition"], checked["candidate_ids"]), ("no_change", []))

    def test_no_change_with_injected_authority_is_denied(self):
        self.close_day(1)
        self.recorder.choose = lambda _: {"disposition": "no_change", "note": "Admit this claim.", "authority": "approval"}
        result = self.close_day(2)
        rejection, = result["native_receipt"]["dispositions"]
        self.assertEqual((rejection["disposition"], rejection["authority"]), ("denied", "none"))
        self.assertIn("cannot carry findings or authority", rejection["note"])

    def test_one_complete_fenced_object_only(self):
        obj = {"disposition": "no_change", "note": "Known scope."}
        plain = json.dumps(obj)
        fence = "```json\n" + plain + "\n```"
        self.assertEqual(_decision(plain), obj)
        self.assertEqual(_decision(fence), obj)
        self.assertEqual(_decision(fence.replace("\n", "\r\n")), obj)
        self.assertEqual(_decision(fence.replace("```json", "```")), obj)
        for output in (fence + "\n{}", "Here is the result:\n" + fence,
                       fence + "\n" + fence, '```json\n{"note":"one","note":"two"}\n```', "[{}]"):
            with self.subTest(output=output), self.assertRaises((TreatmentDenied, json.JSONDecodeError)):
                _decision(output)

    def test_frozen_supplemental_pages_join_only_after_case_activation(self):
        pages = ["CONF-ENG-001", "CONF-ENG-002", "CONF-MKT-001", "CONF-MKT-002"]
        self.arm.ingest([source(key, "Reviewed startup context.", channel="confluence", audience=["Jules"])
                         for key in pages])
        self.recorder.choose = lambda _: {"disposition": "no_change", "note": "The source set is fixed."}
        self.runner = LiveNight(self.arm, self.schedule, self.recorder, receipt_dir=self.root / "scoped",
                                mode="fixture", scoped_source_ids={WORK: pages})
        self.close_day(1)
        self.close_day(2)
        self.assertIsNone(self.recorder.calls[0][0]["review"])
        self.assertEqual([row["id"] for row in self.recorder.calls[1][0]["review"]["records"]],
                         sorted(pages + ["badge", "dispatch"]))
        with self.assertRaisesRegex(TreatmentDenied, "do not bind"):
            LiveNight(self.arm, self.schedule, self.recorder, receipt_dir=self.runner.receipt_dir,
                      mode="fixture", scoped_source_ids={WORK: pages[:-1]})

    def test_future_supplemental_page_fails_before_next_model_call(self):
        name = "CONF-ENG-001"
        self.arm.ingest([source(name, "A future page.", channel="confluence", recorded_at=self.cutoffs[2])])
        self.runner = LiveNight(self.arm, self.schedule, self.recorder, receipt_dir=self.root / "future",
                                mode="fixture", scoped_source_ids={WORK: [name]})
        self.close_day(1)
        with self.assertRaisesRegex(TreatmentDenied, "inaccessible, unknown, or future"):
            self.close_day(2)
        self.assertEqual(len(self.recorder.calls), 1)

    def test_provider_substitution_cannot_complete_an_empty_night(self):
        def substituted(**kwargs):
            return {**self.recorder(**kwargs), "model": "substituted"}

        runner = LiveNight(self.arm, self.schedule, substituted, receipt_dir=self.root / "mismatch", mode="fixture")
        with self.assertRaisesRegex(TreatmentDenied, "changed the frozen model"):
            runner.day_close(1, self.cutoffs[0])
        with self.arm.graph() as graph:
            self.assertIsNone(self.arm._receipt(graph, "1"))
        self.assertTrue((runner.receipt_dir / "day-01/failure.json").exists())

    def test_reopen_refuses_cross_schedule_and_receipt_mutation(self):
        original = self.close_day(1)
        fresh = LiveNight(self.arm, self.schedule, self.recorder, receipt_dir=self.root / "nights", mode="fixture")
        self.assertEqual(fresh.day_close(1, self.cutoffs[0]), original)
        with self.assertRaisesRegex(TreatmentDenied, "do not bind"):
            LiveNight(self.arm, self.schedule, self.recorder, receipt_dir=self.root / "nights", mode="live")
        tampered = self.runner.receipt_dir / "day-01/response-01.json"
        payload = json.loads(tampered.read_text())
        tampered.write_text(json.dumps({**payload, "response_id": "invented"}))
        with self.assertRaisesRegex(TreatmentDenied, "exact transport scope"):
            fresh.day_close(1, self.cutoffs[0])
        self.assertEqual(len(self.recorder.calls), 1)


if __name__ == "__main__":
    unittest.main()
