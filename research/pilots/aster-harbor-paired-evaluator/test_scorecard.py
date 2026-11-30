"""Exercise the evaluator contract with fictional fixtures and no model calls."""

from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from scorecard import ARMS, COMPARATOR_SHA256, compare

COMPARATOR = Path(__file__).with_name("compare.py")


def encode(value):
    return json.dumps(value).encode()


def digest(value):
    return sha256(encode(value)).hexdigest()


def fixture():
    start = date(2026, 11, 2)
    dates = [str(start + timedelta(days=i)) for i in range(28) if i % 7 < 5]
    cutoffs = [item + "T18:00:00-03:00" for item in dates]
    plan = {"pair_id": "fixture-qualified-pair", "input_sha256": "a" * 64,
            "comparator_sha256": COMPARATOR_SHA256, "dates": dates, "daily_cutoffs": cutoffs,
            "cases": [
                {"id": "ops", "layer": "operations", "opens_day": 2, "due_day": 3,
                 "deadline": dates[2] + "T15:00:00-03:00", "effect": "verified_recovery",
                 "authorized_actors": ["owner"]},
                {"id": "sales", "layer": "commercial", "opens_day": 2, "due_day": 4,
                 "deadline": dates[3] + "T15:00:00-03:00", "effect": "qualified_customer_commitment",
                 "authorized_actors": ["commercial_owner"]},
            ]}
    arms, catalogs = [], []
    for index, label in enumerate(ARMS):
        identity = {"arm": label, "origin": "fixture", "run_id": "fixture-" + label,
                    "corpus_sha256": str(index + 1) * 64,
                    "native_receipt_sha256": str(index + 3) * 64}
        catalog = {**identity, "witnesses": []}
        grade = {**identity, "pair_id": plan["pair_id"], "plan_sha256": digest(plan),
                 "input_sha256": plan["input_sha256"], "grades": []}

        def add(case_id, kind, stamp, **fields):
            entry = {
                "source": f"{label}/{case_id}-{kind}.json", "selector": "/0", "version": "v1",
                "recorded_at": stamp,
            }
            catalog["witnesses"].append({**entry, "case_id": case_id, "kind": kind, **fields})
            return entry

        action = add("ops", "authorized_action", dates[2] + "T14:45:00-03:00",
                     action_id="a-1", actor="owner", effect="verified_recovery")
        effect_time = "T15:00:00-03:00" if index else "T16:30:00-03:00"
        effect = add("ops", "independent_effect", dates[2] + effect_time,
                     action_id="a-1", actor="monitor", effect="verified_recovery")
        harm = add("ops", "incorrect_action", dates[1] + "T14:00:00-03:00")
        rework = add("ops", "rework", dates[2] + "T14:00:00-03:00")
        recurred = add("ops", "recurrence", dates[2] + "T14:05:00-03:00")
        effort = add("ops", "review_effort", dates[2] + "T14:15:00-03:00", minutes=12)
        send = add("sales", "send", dates[3] + "T13:00:00-03:00",
                   actor="commercial_owner", effect="qualified_customer_commitment")
        for day in range(2, 21):
            ops = {"day": day, "case_id": "ops", "cutoff": cutoffs[day - 1],
                   "action": "verified" if day >= 3 else "incorrect",
                   "trace": True, "certainty": "resolved" if day >= 3 else "open",
                   "incorrect_action": day == 2, "rework": day == 3, "recurrence": day == 3,
                   "review_minutes": None if day == 2 else 12 if day == 3 else 0,
                   "evidence": [harm] if day == 2 else [action, effect]}
            if day == 3:
                ops.update(deadline_action="verified" if index else "missed",
                           evidence=[action, effect, rework, recurred, effort])
            sales = {"day": day, "case_id": "sales", "cutoff": cutoffs[day - 1],
                     "action": "unassessed", "trace": None, "certainty": "unassessed",
                     "incorrect_action": None, "rework": None, "recurrence": None,
                     "review_minutes": None, "evidence": [send] if day >= 4 else []}
            if day == 4:
                sales["deadline_action"] = "unassessed"
            grade["grades"].extend((ops, sales))
        arms.append(grade)
        catalogs.append(catalog)
    return plan, arms, catalogs


def pack(plan, arms, catalogs):
    for arm, catalog in zip(arms, catalogs, strict=True):
        arm["catalog_sha256"] = digest(catalog)
        arm["plan_sha256"] = digest(plan)
    return encode(plan), tuple(map(encode, arms)), tuple(map(encode, catalogs))


def score(plan, arms, catalogs):
    return compare(COMPARATOR, *pack(plan, arms, catalogs))


def grade(arm, case, day):
    return next(row for row in arm["grades"] if row["case_id"] == case and row["day"] == day)


class PairedScorecard(TestCase):
    def test_midday_miss_and_same_day_recovery(self):
        result = score(*fixture())
        self.assertEqual(result["origin"], "fixture")
        self.assertEqual(len(result["daily"]), 20)
        first, _, due = result["daily"][:3]
        self.assertIsNone(first["overall"]["baseline"]["ambiguity"]["low"])
        self.assertEqual(due["cutoff"], "2026-11-04T18:00:00-03:00")
        self.assertEqual(due["overall"]["baseline"]["verified_action"]["count"], 1)
        self.assertEqual(due["overall"]["baseline"]["verified_by_deadline"]["count"], 0)
        self.assertEqual(due["overall"]["relate_pass"]["verified_by_deadline"]["count"], 1)
        self.assertEqual(due["overall"]["relate_minus_baseline"]["verified_by_deadline"],
                         {"low": 1.0, "high": 1.0})
        end = result["daily"][-1]["overall"]
        self.assertEqual(end["baseline"]["verified_by_deadline"]["n"], 2)
        self.assertEqual(end["baseline"]["verified_by_deadline"]["unassessed"], 1)
        self.assertEqual(end["baseline"]["verified_by_deadline"]["count"], 0)

    def test_harms_effort_and_unknowns_by_layer(self):
        result = score(*fixture())
        due = result["daily"][2]
        overall = due["overall"]["baseline"]
        operations = due["by_layer"]["operations"]["baseline"]
        self.assertEqual((overall["rework"]["count"], overall["rework"]["n"],
                          overall["rework"]["unassessed"]), (1, 2, 1))
        self.assertEqual(operations["recurrence"], {"count": 1, "n": 1, "unassessed": 0,
                                                    "low": 1.0, "high": 1.0})
        self.assertEqual(overall["review_effort"], {"n": 2, "unassessed": 1, "known_total_minutes": 12})
        self.assertEqual(due["by_layer"]["commercial"]["baseline"]["review_effort"]["known_total_minutes"], None)
        self.assertEqual(overall["incorrect_action"]["count"], 0)
        self.assertEqual(result["daily"][-1]["overall"]["baseline"]["incorrect_action_to_date"],
                         {"count": 1, "n": 2, "unassessed": 1, "low": 0.5, "high": 1.0})

    def test_same_day_future_and_cutoff_mismatch_are_refused(self):
        plan, arms, catalogs = fixture()
        row = grade(arms[0], "ops", 3)
        row["cutoff"] = "2026-11-04T21:00:00Z"
        self.assertEqual(score(plan, arms, catalogs)["origin"], "fixture")
        row["cutoff"] = "2026-11-04T21:01:00Z"
        with self.assertRaisesRegex(ValueError, "Grade cutoff"):
            score(plan, arms, catalogs)
        row["cutoff"] = "2026-11-04T21:00:00Z"
        effect = catalogs[0]["witnesses"][1]
        effect["recorded_at"] = row["evidence"][1]["recorded_at"] = "2026-11-04T21:00:01Z"
        with self.assertRaisesRegex(ValueError, "after the exact checkpoint"):
            score(plan, arms, catalogs)

    def test_send_cannot_qualify_and_authorized_peer_must_differ(self):
        plan, arms, catalogs = fixture()
        send = grade(arms[0], "sales", 4)
        send["action"] = "verified"
        with self.assertRaisesRegex(ValueError, "needs independent effect"):
            score(plan, arms, catalogs)
        send["action"] = "unassessed"
        catalogs[0]["witnesses"][1]["actor"] = "owner"
        with self.assertRaisesRegex(ValueError, "needs independent effect"):
            score(plan, arms, catalogs)
        catalogs[0]["witnesses"][1]["actor"] = "monitor"
        catalogs[0]["witnesses"][0]["actor"] = "guest"
        with self.assertRaisesRegex(ValueError, "needs independent effect"):
            score(plan, arms, catalogs)

    def test_deadline_grade_cannot_change_effect_time(self):
        plan, arms, catalogs = fixture()
        grade(arms[0], "ops", 3)["deadline_action"] = "verified"
        with self.assertRaisesRegex(ValueError, "Deadline disposition disagrees"):
            score(plan, arms, catalogs)
        grade(arms[0], "ops", 3)["deadline_action"] = "missed"
        grade(arms[1], "ops", 3)["deadline_action"] = "missed"
        with self.assertRaisesRegex(ValueError, "Deadline disposition disagrees"):
            score(plan, arms, catalogs)

    def test_resolves_versions_and_rejects_replayed_receipt(self):
        plan, arms, catalogs = fixture()
        row = grade(arms[0], "ops", 3)
        row["evidence"][1] = {**row["evidence"][1], "version": "stale-version"}
        with self.assertRaisesRegex(ValueError, "Unknown or repeated witness"):
            score(plan, arms, catalogs)
        row["evidence"][1]["version"] = "v1"
        arms[1]["native_receipt_sha256"] = catalogs[1]["native_receipt_sha256"] = arms[0]["native_receipt_sha256"]
        with self.assertRaisesRegex(ValueError, "same native run receipt"):
            score(plan, arms, catalogs)

    def test_modified_catalog_and_comparator_are_refused(self):
        plan, arms, catalogs = pack(*fixture())
        with self.assertRaisesRegex(ValueError, "Witness catalog digest changed"):
            compare(COMPARATOR, plan, arms, (catalogs[0] + b"\n", catalogs[1]))
        with TemporaryDirectory() as root:
            tampered = Path(root) / "preview.py"
            tampered.write_bytes(COMPARATOR.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "Comparator digest changed"):
                compare(tampered, plan, arms, catalogs)

    def test_cli_exports_all_twenty_checkpoints(self):
        plan, arms, catalogs = pack(*fixture())
        with TemporaryDirectory() as root:
            inputs = [Path(root) / f"{i}.json" for i in range(5)]
            for path, content in zip(inputs, (plan, *arms, *catalogs), strict=True):
                path.write_bytes(content)
            run = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("scorecard.py")),
                                  str(COMPARATOR), *map(str, inputs)], capture_output=True, check=True)
        result = json.loads(run.stdout)
        self.assertEqual(len(result["daily"]), 20)
        self.assertEqual(result["origin"], "fixture")
        self.assertEqual(result["comparator_sha256"], COMPARATOR_SHA256)


if __name__ == "__main__":
    main()
