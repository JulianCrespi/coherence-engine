"""Compare work-scoped source paths and the treatment candidate read."""

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from live_night import LiveNight
from native_actor import AdmissionDenied, Principal
from native_case_records import NativeCaseRecords
from native_world import DISRUPTIONS, _native_record
from relate_arm import RelateArm
from test_live_night import Recorder, choose
from test_native_world import Database
from test_relate_arm import WORK, fixture_roster


class NativeCaseSearch(unittest.TestCase):
    def test_source_parity_failure_guard_and_prior_candidate(self):
        roster = fixture_roster()
        by_name = {row["name"]: row for row in roster["employees"]}
        dates = roster["calendar"]
        owners = {WORK: "Jules"}
        cutoffs = [f"{day}T18:30:00-03:00" for day in dates]
        sources = [
            {"id": key, "case_id": WORK, "channel": "jira", "title": title, "text": text,
             "day": 2, "recorded_at": f"{dates[1]}T13:00:00-03:00", "audience": ["Jules"]}
            for key, title, text in (("badge", "Badge records", "Current tracks receipt order."),
                                     ("dispatch", "Dispatch notes", "Current tracks device sample age."))
        ]
        schedule = {"dates": dates, "cutoffs": cutoffs, "work_owners": owners, "disruptions": sources}
        baseline, treatment = Database("baseline"), Database("relate_pass")

        def principal(name, day, work=WORK):
            row = by_name[name]
            return Principal("fixture", "employee", name, row["agent"], row["owner"], row["assignment"],
                             row["team"], work, day, "simulation", datetime.fromisoformat(cutoffs[day - 1]),
                             f"fixture:{name}:{day}")

        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            graph = RelateArm(root / "work.rl", roster, case_owners=owners)
            graph.initialize()
            provider = Recorder(choose)
            night = LiveNight(graph, schedule, provider, receipt_dir=root / "nights", mode="fixture")
            ordinary = NativeCaseRecords("baseline", roster, schedule, database_name=baseline.name)
            enhanced = NativeCaseRecords("relate_pass", roster, schedule, database_name=treatment.name, night=night)
            for day in (1, 2, 3):
                simulated = SimpleNamespace(state=SimpleNamespace(day=day))
                night.before_day(simulated, day, dates[day - 1])
                if day == 2:
                    for row in sources:
                        baseline[DISRUPTIONS].insert_one(_native_record(row))
                        night.after_disruption(simulated, row)
                    future = replace(principal("Jules", 2), cutoff=datetime.fromisoformat(f"{dates[1]}T09:00:00-03:00"))
                    self.assertEqual(ordinary.search(baseline, future), [])
                    self.assertEqual(enhanced.search(treatment, future), [])
                if day <= 2:
                    night.after_close(simulated, day, cutoffs[day - 1])
            actor = principal("Jules", 3)
            self.assertEqual(ordinary.search(baseline, actor, query="badge"),
                             enhanced.search(treatment, actor, query="badge"))
            self.assertEqual([row["id"] for row in enhanced.search(treatment, actor)], ["badge", "dispatch"])
            self.assertEqual(ordinary.prior_reviews(actor), [])
            self.assertEqual(len(enhanced.prior_reviews(actor)), 1)
            self.assertEqual(enhanced.bind_journal(actor).assignment, actor.assignment)
            with self.assertRaisesRegex(AdmissionDenied, "No work grant"):
                enhanced.search(treatment, principal("Teo", 3))
            with self.assertRaisesRegex(AdmissionDenied, "database"):
                ordinary.search(treatment, actor)
            next(row for row in baseline[DISRUPTIONS].rows if row["_id"] == "badge")["text"] = "Changed after publication."
            with self.assertRaisesRegex(AdmissionDenied, "permissions differ"):
                ordinary.search(baseline, actor)
