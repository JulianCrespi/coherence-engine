"""Check the scripted North controls against the real fixture and its readbacks."""

import unittest

from demo_store import Denied, SEED
from coherence_engine.judge_view import build_north_view
from coherence_engine.north_judge_controls import (
    APPROVED, DISCONNECTED, PENDING, RENAME_EDGE, run_north_scenario, scenario_seed,
)


class NorthJudgeControlsTest(unittest.TestCase):
    def test_only_the_exact_rename_edge_differs(self):
        left, right = SEED.split(RENAME_EDGE)
        self.assertEqual(scenario_seed(DISCONNECTED), left + right)
        self.assertEqual(scenario_seed(APPROVED), SEED)
        self.assertEqual(scenario_seed(PENDING), SEED)
        with self.assertRaisesRegex(ValueError, "Unknown North scenario"):
            scenario_seed("anything_else")

    def test_scenarios_read_the_same_authorized_passages_and_distinct_outcomes(self):
        missing, pending, approved = (run_north_scenario(case)
                                      for case in (DISCONNECTED, PENDING, APPROVED))
        self.assertEqual(missing["sources"], pending["sources"])
        self.assertEqual(pending["sources"], approved["sources"])
        self.assertEqual([record["source"] for record in missing["sources"]],
                         ["handoff-note", "scheduler-change"])
        self.assertTrue(all("north-critical" in record["passage"] for record in missing["sources"]))

        original = {"monthly-north": 720, "monthly-south": 720, "notify-8": 48, "notify-9": 48}
        for result, connected, target, proposals, effects, state in (
            (missing, False, None, 0, 0, "open"),
            (pending, True, "notify-8", 1, 0, "open"),
            (approved, True, "notify-8", 1, 1, "verified"),
        ):
            with self.subTest(scenario=result["scenario"]):
                self.assertEqual(result["rename_connected"], connected)
                self.assertEqual(result["target"], target)
                self.assertEqual(len(result["proposals"]), proposals)
                self.assertEqual(result["handoff"]["state"], state)
                simulator = result["simulator"]
                self.assertEqual(len(result["effects"]), effects)
                self.assertEqual(simulator["effect_count"], effects)
                self.assertEqual(len(simulator["receipts"]), effects)
                self.assertEqual({job["id"]: job["hours"] for job in simulator["jobs"]},
                                 {**original, "notify-8": 24 if effects else 48})
                delivery = build_north_view(result, "delivery")
                self.assertEqual(delivery["sources"], result["sources"])
                self.assertEqual(any(link["label"] == "REVISED_BY" for link in delivery["view"]["edges"]),
                                 connected)
                self.assertEqual(any(node["id"] == "job" for node in delivery["view"]["nodes"]),
                                 target is not None)

        self.assertTrue(pending["delivery_approval_denied"])
        self.assertTrue(approved["delivery_approval_denied"])
        self.assertEqual(pending["proposals"][0]["state"], "proposed")
        self.assertEqual(approved["proposals"][0]["state"], "approved")
        effect = approved["effects"][0]
        self.assertEqual(tuple(effect[key] for key in ("job", "site", "revision", "hours", "state", "approver")),
                         ("notify-8", "north", "north-v2", 24, "verified", "Stan"))
        receipt = approved["simulator"]["receipts"][0]
        self.assertEqual((receipt["recipient"], receipt["job"], receipt["elapsed"]),
                         ("north-customer-inbox", "notify-8", 24))

    def test_approval_rejects_a_different_reviewed_proposal(self):
        pending = run_north_scenario(PENDING)["proposals"][0]
        for field, wrong in (("job", "notify-9"), ("site", "south"), ("revision", "base"),
                             ("hours", 48), ("id", "another-proposal")):
            with self.subTest(field=field), self.assertRaises(Denied):
                run_north_scenario(APPROVED, expected_proposal={**pending, field: wrong})


if __name__ == "__main__":
    unittest.main()
