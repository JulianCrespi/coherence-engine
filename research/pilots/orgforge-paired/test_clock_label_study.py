"""Guard the frozen comparison and its independent clock rubric."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from clock_label_study import ClockStudyCapture, freeze, frozen_inputs, score_clock, verified_freeze
from relate_arm import TreatmentDenied
from six_effects import observe_inputs
from study import InvalidStudy, get, write


class ClockLabelStudy(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.frozen = Path(temp.name) / "frozen"
        self.pin = freeze(self.frozen)

    def test_exact_pins_and_refusals(self):
        actor, evaluator = verified_freeze(self.frozen, self.pin)
        self.assertEqual(set(actor["blocks"]), set(evaluator))
        self.assertEqual(actor["blocks"]["reversed"]["sequence"], ["original", "explicit"])
        self.assertEqual(actor["blocks"]["concordant"]["sequence"], ["explicit", "original"])
        for sha in (None, "0" * 64):
            with self.subTest(sha=sha), self.assertRaisesRegex(InvalidStudy, "exact audited manifest"):
                verified_freeze(self.frozen, sha)
        with patch("clock_label_study.PINNED", ("clock_label_study.py",)):
            with self.assertRaisesRegex(InvalidStudy, "sources, or audit changed"):
                verified_freeze(self.frozen, self.pin)

    def test_refuses_changed_or_leaked_input_population(self):
        path = self.frozen / "actor-inputs.json"
        actor = get(path)
        actor["blocks"].pop("reversed")
        path.unlink()
        write(path, actor | {"expected": get(self.frozen / "evaluator-only.json")})
        with self.assertRaisesRegex(InvalidStudy, "actor-inputs changed"):
            verified_freeze(self.frozen, self.pin)

    def test_equal_order_does_not_make_receipt_clock_correct(self):
        _, expectations = frozen_inputs()
        ref = expectations["concordant"]
        self.assertEqual(ref["orders"]["measured_at"], ref["orders"]["received_at"])
        source = {key: ref["source"][key] for key in ("id", "version")}
        report = {"clock": "received_at", "order": ref["orders"]["measured_at"],
                  "source_id": source["id"], "source_version": source["version"]}
        self.assertEqual(score_clock(report, {"source": source}, ref), "wrong_clock")
        self.assertEqual(score_clock(report | {"clock": ["measured_at"]}, {"source": source}, ref), "unknown")

    def test_original_case_preserves_reversal_requirement(self):
        actor, _ = frozen_inputs()
        rule = actor["blocks"]["concordant"]["grant"]
        with self.assertRaisesRegex(TreatmentDenied, "did not distinguish"):
            observe_inputs(rule["work"], rule["target"]["changes"], rule["source"]["record"])

    def test_comparison_capture_refuses_nonfixture_storage(self):
        class Database:
            name = "orgforge_aster_paired_live_baseline"

        with self.assertRaisesRegex(InvalidStudy, "disposable study database"):
            ClockStudyCapture(Database(), None, None, None, "original")
