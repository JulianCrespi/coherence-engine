"""Exercise evaluator time gating without a scored arm."""

from datetime import datetime
import unittest

from measured_kpi import freeze_contract
from review_inputs import native_case_rows
import test_measured_kpi as fixture


class ReviewPackets(unittest.TestCase):
    def test_future_records_stay_out_and_unqualified_actions_remain_visible(self):
        context = fixture.MeasuredKPI()
        context.setUp()
        self.addCleanup(context.doCleanups)
        plan, _, _, employees, _ = freeze_contract(context.plan_path)
        live = fixture.read(context.packages["baseline"] / "native-corpus.json")
        cutoff = datetime.fromisoformat(plan["daily_cutoffs"][4])
        people = {item["name"]: item for item in employees}
        rows = native_case_rows(live["collections"], plan["cases"][0], 5, cutoff, plan["dates"], people)
        self.assertIn("sent_email", [row["record"].get("type") for row in rows])
        self.assertNotIn("future_comment", [row["record"].get("type") for row in rows])
        denied = [row for row in rows if row["record"].get("type") == "paired_authorized_action"
                  and row["record"]["actors"] == ["Mina"]]
        self.assertEqual(len(denied), 1)
        self.assertIn("outside frozen authority", denied[0]["witness_refusal"])
        self.assertNotIn("witness", denied[0])
