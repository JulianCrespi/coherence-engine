"""Test the exact native proof required before freeze of a live arm."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from paired_live import RUNTIME_MODULES, main, reviewed_fixture
from measured_kpi import matches_native_database
from native_world import live_database
from study import HERE, InvalidStudy, file_sha, write


class LiveFixtureAdmission(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.common = "a" * 64
        self.genesis = "b" * 64
        self.cutoffs = [f"2026-11-{day:02d}T18:30:00-03:00" for day in range(1, 21)]
        self.manifest = {"arm": "relate_pass", "execution_mode": "fixture", "common_inputs_sha256": self.common,
                         "genesis_snapshot_sha256": self.genesis,
                         "output": str(self.root), "database": "fictional_relate_pass",
                         "files": {name: file_sha(HERE / name) for name in RUNTIME_MODULES}}
        self.receipt = {"arm": "relate_pass", "mode": "fixture", "actual_provider_calls": 0,
                        "native": {"database": "fictional_relate_pass", "closed_cutoffs": self.cutoffs,
                                   "days": list(range(1, 21)), "staffing": 4, "disruptions": 8},
                        "initial": {"snapshot_sha256": self.genesis},
                        "nights": {"night_slots": 20, "mode": "fixture"}}
        (self.root / "runtime").mkdir()
        write(self.root / "manifest.json", self.manifest)
        write(self.root / "native-run-receipt.json", self.receipt)
        phases = {phase: {"missing_sites": [], "reachable_sites": list(range(count)),
                          "reviewed_plans_by_site": {str(site): [] for site in range(count)}}
                  for phase, count in {"simulation": 41, "post_export": 2}.items()}
        write(self.root / "runtime" / "route-coverage.json",
              {"phases": phases, "staged_sources": {str(index): "d" * 64 for index in range(22)}})

    def check(self):
        return reviewed_fixture(self.root, "relate_pass", self.common, self.genesis, self.cutoffs)

    def overwrite(self, name, row):
        (self.root / name).write_text(json.dumps(row))

    def test_verified_scope_proves_but_does_not_authorize_exact_arm(self):
        proof = self.check()
        self.assertEqual(proof["receipt_sha256"], file_sha(self.root / "native-run-receipt.json"))
        write(self.root / "stopped.json", {"reason": "interrupted"})
        with self.assertRaisesRegex(InvalidStudy, "interrupted"):
            self.check()

    def test_launch_uses_frozen_inputs_without_a_second_operator_artifact(self):
        manifest = {"arm": "baseline", "run_id": "fictional-run", "original": str(self.root / "native")}
        launch = self.root / "launch"
        launch.mkdir()
        manifest_path = launch / "manifest.json"
        write(manifest_path, manifest)
        command = ["paired_live.py", "launch", str(self.root / "prepared"), str(self.root / "genesis"),
                   str(launch), file_sha(manifest_path), "--baseline-rehearsal", str(self.root / "baseline"),
                   "--treatment-rehearsal", str(self.root / "relate"), "--case-proof", str(self.root / "probe")]
        result = dict.fromkeys(("arm", "native", "model_receipt_sha256",
                                "case_tool_receipt_sha256", "native_evaluator_receipt_sha256"))
        with (patch.object(sys, "argv", command),
              patch("paired_live.frozen_manifest", return_value=manifest),
              patch("paired_live.execute", return_value=result) as execute,
              patch("builtins.print")):
            main()
        execute.assert_called_once()
        self.assertEqual(execute.call_args.args[4], manifest)
        self.assertFalse((launch / "operator-authorization.json").exists())

    def test_degraded_native_or_night_proof_refuses_arm(self):
        self.receipt["native"]["closed_cutoffs"] = self.cutoffs[:-1]
        self.overwrite("native-run-receipt.json", self.receipt)
        with self.assertRaisesRegex(InvalidStudy, "all native day"):
            self.check()
        self.receipt["native"]["closed_cutoffs"] = self.cutoffs
        self.receipt["nights"]["night_slots"] = 19
        self.overwrite("native-run-receipt.json", self.receipt)
        with self.assertRaisesRegex(InvalidStudy, "all-night"):
            self.check()

    def test_changed_runner_or_missing_route_refuses_arm(self):
        path = "paired_arm_runtime.py"
        original = self.manifest["files"][path]
        self.manifest["files"][path] = "c" * 64
        self.overwrite("manifest.json", self.manifest)
        with self.assertRaisesRegex(InvalidStudy, "runner files differ"):
            self.check()
        self.manifest["files"][path] = original
        self.overwrite("manifest.json", self.manifest)
        self.overwrite("runtime/route-coverage.json", {"phases": {"simulation": {"missing_sites": ["known"]}}})
        with self.assertRaisesRegex(InvalidStudy, "without an admitted plan"):
            self.check()

    def test_deadline_capture_requires_matching_native_rehearsal(self):
        capture = {"path": "/private/tmp/field-grant.json", "sha256": "e" * 64}
        args = (self.root, "relate_pass", self.common, self.genesis, self.cutoffs)
        with self.assertRaisesRegex(InvalidStudy, "differs from the rehearsed grant"):
            reviewed_fixture(*args, capture=capture)
        self.manifest["deadline_capture"] = capture
        self.overwrite("manifest.json", self.manifest)
        row = {"work": "AH-WORK-03", "grant_sha256": capture["sha256"],
               "published": {"applied": 0, "accepted": 0}}
        self.receipt["deadline_capture"] = row
        self.overwrite("native-run-receipt.json", self.receipt)
        self.overwrite("runtime/deadline-capture.json", row)
        reviewed_fixture(*args, capture=capture)
        self.overwrite("runtime/deadline-capture.json", {**row, "grant_sha256": "f" * 64})
        with self.assertRaisesRegex(InvalidStudy, "read back"):
            reviewed_fixture(*args, capture=capture)

    def test_live_names_are_bound_to_the_exact_attempt_and_arm(self):
        baseline = "orgforge_aster_paired_trial_baseline"
        treatment = "orgforge_aster_paired_trial_relate_pass"
        first = live_database(baseline, "arm-baseline-01")
        second = live_database(baseline, "arm-baseline-02")
        self.assertNotEqual(first, second)
        self.assertTrue(matches_native_database(second, baseline, "arm-baseline-02"))
        self.assertFalse(matches_native_database(first, baseline, "arm-baseline-02"))
        self.assertFalse(matches_native_database(second, treatment, "arm-baseline-02"))
