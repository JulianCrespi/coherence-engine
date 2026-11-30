"""Exercise the actor and evaluator input freeze without a model."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import yaml

from study import (ARCHIVE, HERE, InvalidStudy, actor_contract, allowed_tree, arm_drafts, calendar,
                   encode, evaluator_contract, file_sha, freeze, get, sha, verify_frozen_inputs)


class InputContracts(unittest.TestCase):
    def setUp(self):
        self.scenario = yaml.safe_load((ARCHIVE / "scenario.yaml").read_bytes())
        self.actors = get(HERE / "actor-scenario.json")
        self.evaluator = get(HERE / "evaluation-design.json")
        self.schedule = actor_contract(self.actors, self.scenario)

    def test_exact_schedule_and_common_clock(self):
        self.assertEqual(len(calendar(self.scenario)), 20)
        self.assertEqual(len(self.schedule["staffing"]), 4)
        self.assertEqual(len(self.schedule["disruptions"]), 8)
        self.assertTrue(all(stamp.endswith("T18:30:00-03:00") for stamp in self.schedule["cutoffs"]))
        plan = evaluator_contract(self.evaluator, self.schedule, self.scenario, "a" * 64, "paired_fixture")
        self.assertEqual(len(plan["cases"]), 6)
        self.assertEqual(plan["daily_cutoffs"], self.schedule["cutoffs"])
        drafts = list(arm_drafts("a" * 64, sha(encode(plan)), "paired_fixture", self.schedule))
        self.assertEqual({row["status"] for row in drafts}, {"INPUT_DRAFT"})
        self.assertEqual(len({row["database"] for row in drafts}), 2)
        self.assertEqual(len({row["output"] for row in drafts}), 2)
        for key in ("model", "reasoning_effort", "max_sessions", "common_inputs_sha256"):
            self.assertEqual(drafts[0][key], drafts[1][key])

    def test_actor_cannot_receive_evaluator_fields(self):
        self.actors["disruptions"][0]["rubric"] = "private scoring criterion"
        with self.assertRaisesRegex(InvalidStudy, "evaluator-only"):
            actor_contract(self.actors, self.scenario)

    def test_missing_and_future_disruptions_are_refused(self):
        missing = deepcopy(self.actors)
        missing["disruptions"].pop()
        with self.assertRaisesRegex(InvalidStudy, "population changed"):
            actor_contract(missing, self.scenario)
        self.actors["disruptions"][1]["recorded_local_time"] = "19:30:00"
        with self.assertRaisesRegex(InvalidStudy, "after the shared cutoff"):
            actor_contract(self.actors, self.scenario)

    def test_departed_and_future_hire_are_refused(self):
        self.actors["disruptions"][2]["audience"].append("Bram")
        with self.assertRaisesRegex(InvalidStudy, "ineligible identity"):
            actor_contract(self.actors, self.scenario)
        self.actors["disruptions"][2]["audience"][-1] = "Talia"
        with self.assertRaisesRegex(InvalidStudy, "ineligible identity"):
            actor_contract(self.actors, self.scenario)

    def test_no_model_substitution(self):
        self.scenario["model_presets"]["sol_low"]["worker"] = "qwen"
        with self.assertRaisesRegex(InvalidStudy, "require signed-in GPT"):
            actor_contract(self.actors, self.scenario)

    def test_evaluator_cannot_change_opening_deadline_or_authority(self):
        malformed = deepcopy(self.evaluator)
        malformed["cases"][0]["opens_day"] += 1
        with self.assertRaisesRegex(InvalidStudy, "opening does not match"):
            evaluator_contract(malformed, self.schedule, self.scenario, "a" * 64, "paired_fixture")
        malformed = deepcopy(self.evaluator)
        malformed["due_local_time"] = "18:31:00"
        with self.assertRaisesRegex(InvalidStudy, "after the frozen"):
            evaluator_contract(malformed, self.schedule, self.scenario, "a" * 64, "paired_fixture")
        self.evaluator["cases"][1]["authorized_actors"] = ["Bram"]
        with self.assertRaisesRegex(InvalidStudy, "ineligible actor"):
            evaluator_contract(self.evaluator, self.schedule, self.scenario, "a" * 64, "paired_fixture")

    def test_source_census_and_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            program = source / "flow.py"
            program.write_text("pass\n")
            pins = {"flow.py": file_sha(program)}
            self.assertEqual(allowed_tree(source, pins), pins)
            program.write_text("pass # changed\n")
            with self.assertRaisesRegex(InvalidStudy, "source bytes differ"):
                allowed_tree(source, pins)
            program.write_text("pass\n")
            (source / "extra.py").touch()
            with self.assertRaisesRegex(InvalidStudy, "audited census"):
                allowed_tree(source, pins)

    def test_freeze_refuses_occupied_destination_and_evaluator_in_actor_path(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            comparator = root / "compare.py"
            comparator.write_text("pass\n")
            target = root / "prepared"
            with patch("study.allowed_tree", return_value={"flow.py": "a" * 64}), \
                    patch("study.COMPARATOR_SHA", file_sha(comparator)):
                report = freeze(target, root, "paired_fixture", comparator)
                self.assertEqual(report["scoreable_runs"], 0)
                self.assertEqual(verify_frozen_inputs(target), report)
                with self.assertRaisesRegex(InvalidStudy, "replace a freeze"):
                    freeze(target, root, "paired_fixture", comparator)
                (target / "actor" / "rubric.json").touch()
                with self.assertRaisesRegex(InvalidStudy, "evaluator-only file"):
                    verify_frozen_inputs(target)
                (target / "actor" / "rubric.json").unlink()
                arm = target / "baseline-input-draft.json"
                altered = json.loads(arm.read_bytes()) | {"status": "CLEAR"}
                arm.write_bytes(encode(altered))
                with self.assertRaisesRegex(InvalidStudy, "attempts to grant launch"):
                    verify_frozen_inputs(target)


if __name__ == "__main__":
    unittest.main(verbosity=2)
