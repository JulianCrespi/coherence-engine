"""Test sealed native KPI custody, deadline clocks, and reports without model calls."""

import csv
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from measured_kpi import CORPUS_COLLECTIONS, ROOT, check_run_ledger, comparison_envelopes, score, seal_arm
from native_world import CLOSES, DISRUPTIONS, NativeSchedule, _native_record
from study import ARMS, encode, freeze, sha
from test_native_world import Event, Memory


COMPARATOR = ROOT.parent / "aster-harbor-paired-evaluator" / "compare.py"


def read(path):
    return json.loads(path.read_bytes())


class MeasuredKPI(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.prepared = self.root / "frozen"
        with patch("study.allowed_tree", return_value={"flow.py": "a" * 64}):
            freeze(self.prepared, self.root, "paired_fixture", COMPARATOR)
        self.plan_path = self.prepared / "evaluator" / "plan.json"
        self.plan = read(self.plan_path)
        self.schedule = read(self.prepared / "actor" / "schedule.json")
        self.memories = {}
        self.packages = {}
        self.judgments = {}
        self.case = self.plan["cases"][0]
        for arm in ARMS:
            self.memories[arm] = self.simulator(arm)
            self.packages[arm] = self.root / arm
            self.judgments[arm] = self.root / f"judgments-{arm}.json"
            self.seal(arm)

    def simulator(self, arm):
        memory = Memory(arm, "paired_fixture")
        schedule = {key: self.schedule[key] for key in ("dates", "cutoffs", "disruptions", "staffing")}
        world = NativeSchedule(SimpleNamespace(SimEvent=Event), schedule, None, None, None, None, None)
        for day, date in enumerate(schedule["dates"], 1):
            for item in schedule["disruptions"]:
                if item["day"] == day:
                    record = _native_record(item)
                    memory._db[DISRUPTIONS].insert_one(record)
                    stamp = datetime.fromisoformat(item["recorded_at"]).replace(tzinfo=None).isoformat()
                    memory.log_event(Event("paired_disruption", day, date, stamp, [], {},
                                           {"id": item["id"], "version": record["version"]},
                                           "Native fixture disruption", []))
            for item in schedule["staffing"]:
                if item["day"] == day:
                    memory.log_event(Event(item["kind"], day, date, date + "T09:01:00", [], {},
                                           {"name": item["name"]}, "Native fixture staffing", []))
            memory.log_event(Event("day_summary", day, date, date + "T17:30:00", [], {}, {}, "Close", []))
            memory.save_checkpoint(day, {"date": date})
            world.close(SimpleNamespace(state=SimpleNamespace(day=day), _mem=memory))
        self.event(memory, "paired_authorized_action", "Teo", "16:00:00")
        self.event(memory, "paired_independent_effect", "Mina", "16:20:00" if arm == "relate_pass" else "17:10:00")
        self.event(memory, "sent_email", "Mina", "17:00:00")
        self.event(memory, "future_comment", "Mina", "18:31:00")
        self.event(memory, "paired_independent_effect", "Teo", "16:24:00")
        self.event(memory, "paired_authorized_action", "Mina", "16:03:00")
        self.event(memory, "future_assignment", "Talia", "16:09:00")
        return memory

    def event(self, memory, kind, actor, local_time, case=None, day=5):
        case = self.case if case is None else case
        date = self.plan["dates"][day - 1]
        facts = {"case_id": case["id"], "action_id": "send-approved-wording",
                 "effect": case["effect"], "recorded_at": f"{date}T{local_time}-03:00"}
        event = Event(kind, day, date, f"{date}T{local_time}", [actor], {}, facts, "Native evidence", [])
        memory.log_event(event)

    def seal(self, arm):
        return seal_arm(self.memories[arm]._db, self.schedule, self.plan_path,
                        self.packages[arm], run_id=f"independent-{arm}", origin="fixture")

    def cite(self, arm, *, kind=None, actor=None, collection="events", record_id=None, day=None):
        corpus = read(self.packages[arm] / "native-corpus.json")
        for key, item in corpus["collections"][collection].items():
            body = item["record"]
            if record_id is not None and record_id != key:
                continue
            if kind is not None and body.get("type") != kind:
                continue
            if actor is not None and body.get("actors") != [actor]:
                continue
            if day is not None and body.get("day") != {"$numberInt": str(day)}:
                continue
            return {"collection": collection, "id": key, "version": item["version"]}
        self.fail(f"Fixture has no matching native record in {collection}")

    def judgment(self, arm, rows):
        receipt_bytes = (self.packages[arm] / "native-receipt.json").read_bytes()
        receipt = json.loads(receipt_bytes)
        row = {key: receipt[key] for key in ("arm", "run_id", "plan_sha256", "corpus_sha256")}
        row.update(native_receipt_sha256=sha(receipt_bytes), reviewer="fixture-independent-evaluator",
                   judgments=rows)
        self.judgments[arm].write_bytes(encode(row))

    def day_grade(self, arm, **overrides):
        row = {"day": 5, "case_id": self.case["id"], "cutoff": self.plan["daily_cutoffs"][4],
               "certainty": "resolved", "trace": True, "action": "verified",
               "reason": "The independent receiving record corroborates the authorized wording.",
               "evidence": [self.cite(arm, kind="paired_authorized_action", actor="Teo"),
                            self.cite(arm, kind="paired_independent_effect", actor="Mina")]}
        return row | overrides

    def complete_deadline_coverage(self, arm):
        close = self.cite(arm, collection=CLOSES, record_id="5")
        return {"through": self.case["deadline"], "close_id": close["id"], "close_version": close["version"],
                "capture_streams": ["authorized_action", "independent_effect"],
                "reason": "Reviewed the closed native action and effect records over the whole due window."}

    def export(self, name="output"):
        out = self.root / name
        return score(self.plan_path, COMPARATOR, self.packages, self.judgments, out)

    def test_cli_exports_all_days_weekly_checkpoints_and_late_recovery(self):
        self.judgment("baseline", [self.day_grade("baseline", deadline_action="missed",
                                                  deadline_coverage=self.complete_deadline_coverage("baseline"))])
        self.judgment("relate_pass", [self.day_grade("relate_pass")])
        out = self.root / "scored"
        completed = subprocess.run([sys.executable, "-B", str(ROOT / "measured_kpi.py"), str(self.plan_path),
                                    str(COMPARATOR), *(str(self.packages[a]) for a in ARMS),
                                    *(str(self.judgments[a]) for a in ARMS), str(out)],
                                   text=True, capture_output=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = read(out / "daily-kpis.json")
        self.assertEqual(result["origin"], "fixture")
        self.assertEqual(len(result["daily"]), 20)
        diagnoses = read(out / "case-diagnosis.json")
        self.assertEqual(diagnoses["format"], "aster-harbor-case-diagnosis-v1")
        for case_arm in ARMS:
            rows = diagnoses["arms"][case_arm]["cases"]
            self.assertEqual(len(rows), sum(21 - case["opens_day"] for case in self.plan["cases"]))
            self.assertTrue(all(row["earliest_dependency"]["status"] == "unknown" for row in rows))
            due = next(row for row in rows if row["case_id"] == self.case["id"] and row["day"] == 5)
            self.assertEqual(due["grade"]["deadline_action"], "missed" if case_arm == "baseline" else "verified")
        cutoff = result["daily"][4]["overall"]
        self.assertEqual(cutoff["baseline"]["verified_action"]["count"], 1)
        self.assertEqual(cutoff["baseline"]["verified_by_deadline"]["missed"], 1)
        self.assertEqual(cutoff["relate_pass"]["verified_by_deadline"]["count"], 1)
        self.assertEqual(result["daily"][-1]["overall"]["relate_pass"]["verified_by_deadline"]["unassessed"], 5)
        with (out / "daily-kpis.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 20)
        self.assertEqual(rows[4]["baseline_verified_by_deadline_missed"], "1")
        weekly = read(out / "weekly-checkpoints.json")
        self.assertEqual([row["day"] for row in weekly], [5, 10, 15, 20])
        self.assertEqual(len(weekly[0]["case_changes"]["relate_pass"][0]["witnesses"]), 2)

    def test_shared_live_label_preserves_distinct_execution_identity(self):
        def envelope(arm, database, response):
            catalog = encode({"arm": arm, "run_id": "shared-label"})
            grade = encode({"arm": arm, "run_id": "shared-label", "catalog_sha256": sha(catalog)})
            return grade, catalog, {}, "j", {"origin": "independent_simulation", "run_id": "shared-label",
                                             "database": database, "responses": {response}}

        baseline = envelope("baseline", "native-baseline", "response-b")
        treatment = envelope("relate_pass", "native-treatment", "response-t")
        inputs = dict(zip(ARMS, (baseline, treatment), strict=True))
        grades, catalogs = comparison_envelopes(inputs)
        for arm, grade_bytes, catalog_bytes in zip(ARMS, grades, catalogs, strict=True):
            grade, catalog = json.loads(grade_bytes), json.loads(catalog_bytes)
            self.assertEqual(grade["run_id"], inputs[arm][4]["database"])
            self.assertEqual(catalog["run_id"], grade["run_id"])
            self.assertEqual(grade["catalog_sha256"], sha(catalog_bytes))
        for database, response in (("native-baseline", "response-t"), ("native-treatment", "response-b")):
            inputs["relate_pass"] = envelope("relate_pass", database, response)
            with self.assertRaisesRegex(ValueError, "distinct databases and provider responses"):
                comparison_envelopes(inputs)

    def test_absence_of_captured_effect_keeps_deadline_unassessed(self):
        self.judgment("baseline", [])
        self.judgment("relate_pass", [])
        daily = self.export()["daily"]
        self.assertEqual(daily[0]["overall"]["baseline"]["verified_by_deadline"]["n"], 0)
        due = daily[-1]["overall"]["baseline"]["verified_by_deadline"]
        self.assertEqual(due["unassessed"], 6)
        self.assertEqual(due["missed"], 0)

    def test_rejects_future_and_unversioned_evidence(self):
        self.judgment("relate_pass", [])
        ref = self.cite("baseline", kind="future_comment")
        self.judgment("baseline", [self.day_grade("baseline", evidence=[ref])])
        with self.assertRaisesRegex(ValueError, "after the exact checkpoint"):
            self.export("future")
        ref["version"] = "0" * 64
        self.judgment("baseline", [self.day_grade("baseline", evidence=[ref])])
        with self.assertRaisesRegex(ValueError, "missing or changed native version"):
            self.export("wrong-version")

    def test_rejects_generic_sends_and_self_witnesses(self):
        self.judgment("relate_pass", [])
        action = self.cite("baseline", kind="paired_authorized_action", actor="Teo")
        for suffix, reference in (("send", self.cite("baseline", kind="sent_email")),
                                  ("self", self.cite("baseline", kind="paired_independent_effect", actor="Teo"))):
            self.judgment("baseline", [self.day_grade("baseline", evidence=[action, reference])])
            with self.assertRaisesRegex(ValueError, "independent effect and authority"):
                self.export(suffix)

    def test_rejects_unauthorized_actor_and_cross_case_citation(self):
        self.judgment("relate_pass", [])
        self.judgment("baseline", [self.day_grade("baseline", evidence=[
            self.cite("baseline", kind="paired_authorized_action", actor="Mina")])])
        with self.assertRaisesRegex(ValueError, "outside frozen authority"):
            self.export("foreign")
        self.judgment("baseline", [self.day_grade("baseline", evidence=[
            self.cite("baseline", collection=DISRUPTIONS, record_id="AH-EXT-02")])])
        with self.assertRaisesRegex(ValueError, "different frozen case"):
            self.export("cross-case")

    def test_rejects_unsourced_miss_and_native_on_time_counterexample(self):
        self.judgment("relate_pass", [])
        self.judgment("baseline", [self.day_grade("baseline", deadline_action="missed")])
        with self.assertRaisesRegex(ValueError, "independent capture coverage"):
            self.export("unknown-miss")
        self.judgment("baseline", [])
        self.judgment("relate_pass", [self.day_grade("relate_pass", deadline_action="missed",
                                                    action="unassessed",
                                                    deadline_coverage=self.complete_deadline_coverage("relate_pass"),
                                                    evidence=[self.cite("relate_pass", collection=DISRUPTIONS,
                                                                        record_id="AH-EXT-01")])])
        with self.assertRaisesRegex(ValueError, "on-time effect contradicts"):
            self.export("contradicted-miss")

    def test_native_receipt_rejects_partial_and_different_database(self):
        memory = self.memories["baseline"]
        self.assertEqual(read(self.packages["baseline"] / "native-corpus.json")["collections"].keys(),
                         set(CORPUS_COLLECTIONS))
        memory._db.name = "orgforge_aster_paired_other_baseline"
        with self.assertRaisesRegex(ValueError, "different arm database"):
            seal_arm(memory._db, self.schedule, self.plan_path, self.root / "foreign",
                     run_id="foreign", origin="fixture")
        memory._db.name = "orgforge_aster_paired_paired_fixture_baseline"
        memory._db.collections[CLOSES] = type(memory._db[CLOSES])(memory._db, CLOSES)
        with self.assertRaisesRegex(ValueError, "are incomplete"):
            seal_arm(memory._db, self.schedule, self.plan_path, self.root / "partial",
                     run_id="partial", origin="fixture")

    def test_rejects_corpus_mutation_against_evaluator_binding(self):
        self.judgment("baseline", [])
        self.judgment("relate_pass", [])
        with (self.packages["baseline"] / "native-corpus.json").open("ab") as handle:
            handle.write(b" ")
        with self.assertRaisesRegex(ValueError, "digest or origin differs"):
            self.export("tampered")

    def test_rejects_relinked_native_close_even_with_recomputed_digests(self):
        arm = self.packages["baseline"]
        corpus_path, receipt_path = arm / "native-corpus.json", arm / "native-receipt.json"
        corpus, receipt = read(corpus_path), read(receipt_path)
        closes = corpus["collections"][CLOSES]
        row = closes["5"]["record"]
        row["native_checkpoint_id"] = closes["4"]["record"]["native_checkpoint_id"]
        closes["5"]["version"] = sha(encode(row))
        corpus_path.write_bytes(encode(corpus))
        receipt["corpus_sha256"] = sha(corpus_path.read_bytes())
        receipt_path.write_bytes(encode(receipt))
        self.judgment("baseline", [])
        self.judgment("relate_pass", [])
        with self.assertRaisesRegex(ValueError, "checkpoint linkage differs on Day 5"):
            self.export("relinked")

    def test_preserves_a_verified_early_effect_at_the_due_checkpoint(self):
        arm = "baseline"
        self.packages[arm] = self.root / "early"
        self.event(self.memories[arm], "paired_authorized_action", "Teo", "15:50:00", day=4)
        self.event(self.memories[arm], "paired_independent_effect", "Mina", "16:01:00", day=4)
        self.seal(arm)
        self.judgment(arm, [self.day_grade(
            arm, day=4, cutoff=self.plan["daily_cutoffs"][3],
            evidence=[self.cite(arm, kind="paired_authorized_action", actor="Teo", day=4),
                      self.cite(arm, kind="paired_independent_effect", actor="Mina", day=4)])])
        self.judgment("relate_pass", [])
        result = self.export("early-output")
        due = result["daily"][4]["overall"][arm]["verified_by_deadline"]
        self.assertEqual((due["count"], due["missed"], due["unassessed"]), (1, 0, 0))

    def test_live_ledger_demands_full_pinned_model_simulation_days(self):
        payload = {"arm": "baseline", "run_id": "native-baseline", "status": "completed",
                   "input_sha256": "a" * 64, "model": "gpt-6.2-sol", "reasoning_effort": "low",
                   "route": "signed-in ChatGPT", "calls": [
                       {"day": day, "session_id": f"s{day}", "response_id": f"r{day}", "phase": "simulation",
                        "model": "gpt-6.2-sol", "reasoning_effort": "low", "status": "completed"}
                       for day in range(1, 21)]}
        self.assertEqual(check_run_ledger(payload, "baseline", "native-baseline", "a" * 64)["model_calls"], 20)
        with self.assertRaisesRegex(ValueError, "exceeds its frozen session cap"):
            check_run_ledger(payload, "baseline", "native-baseline", "a" * 64, session_cap=19)
        payload["calls"][-1]["phase"] = "night"
        with self.assertRaisesRegex(ValueError, "completed pinned model call on every day"):
            check_run_ledger(payload, "baseline", "native-baseline", "a" * 64)
        payload["calls"][-1]["model"] = "gpt-6.1"
        with self.assertRaisesRegex(ValueError, "Invalid model provenance"):
            check_run_ledger(payload, "baseline", "native-baseline", "a" * 64)


if __name__ == "__main__":
    unittest.main(verbosity=2)
