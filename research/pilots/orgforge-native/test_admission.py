"""Checks for the corpus and evidence gates used by the native pilot."""

from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from collect_week import audit_exports
from evidence import INTERPOLATION, projected_health, slack_as_of


class EvidenceAdmissionTest(unittest.TestCase):
    def test_simulator_day_cannot_admit_a_future_message(self):
        messages = [
            {"date": "2026-11-13", "ts": "2026-11-13T17:30:00"},
            {"date": "2026-11-13", "ts": "2026-11-16T09:00:00"},
        ]
        self.assertEqual(slack_as_of(messages, datetime(2026, 11, 13, 17, 30)), messages[:1])

    def test_telemetry_provenance_controls_admission(self):
        row = {"metric": "system.health", "value": 16, "provenance": INTERPOLATION}
        self.assertEqual(projected_health(row)["sample"], row)
        self.assertFalse(projected_health(row)["recovery_receipt"])
        self.assertRaises(ValueError, projected_health, {"metric": "system.health", "value": 16})
        self.assertRaises(ValueError, projected_health, {**row, "provenance": "observed"}, archived=True)


class CorpusAdmissionTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.ticket = {"id": "ENG-1", "status": "To Do"}
        self.jira_path = self.write("jira/ENG-1.json", self.ticket)
        self.designs = [{"_id": "CONF-1"}]
        self.events = [{"type": "confluence_created", "facts": {"type": "design_doc"},
                        "artifact_ids": {"confluence": "CONF-1", "spawned_tickets": ["ENG-1"]}}]
        message = {"text": "Evidence", "ts": "2026-11-13T12:00:00"}
        slack_path = self.write("slack/channels/project/2026-11-13.json", [message])
        self.slack = [{**message, "file_path": str(slack_path), "channel": "project"}]
        self.metrics = self.write("datadog/metrics.jsonl", {"provenance": INTERPOLATION})

    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value) + "\n")
        return path

    def verify(self):
        return audit_exports(self.root, [self.ticket], self.designs, self.events, self.slack)

    def test_corresponding_records_pass(self):
        self.assertEqual(self.verify(), {"jira_records": 1, "design_events": 1, "spawned_jira": 1,
                                        "slack_messages": 1, "derived_telemetry_rows": 1})

    def test_missing_or_stale_jira_fails(self):
        self.write("jira/ENG-1.json", {**self.ticket, "status": "Done"})
        self.assertRaisesRegex(RuntimeError, "disagrees", self.verify)
        self.jira_path.unlink()
        self.assertRaisesRegex(RuntimeError, "DB-only", self.verify)

    def test_missing_design_event_fails(self):
        self.events.clear()
        self.assertRaisesRegex(RuntimeError, "Design trace differs", self.verify)

    def test_empty_slack_population_fails(self):
        Path(self.slack[0]["file_path"]).unlink()
        self.slack.clear()
        self.assertRaisesRegex(RuntimeError, "Slack export differs", self.verify)

    def test_unlabeled_telemetry_fails(self):
        self.metrics.write_text('{"value":16}\n')
        self.assertRaisesRegex(RuntimeError, "provenance", self.verify)


if __name__ == "__main__":
    unittest.main()
