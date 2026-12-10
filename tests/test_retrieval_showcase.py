"""Check the public search examples against the pinned archive and native vector index."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from coherence_engine.project_summary import RECURRENCE_REPORTS


class RetrievalShowcaseTest(unittest.TestCase):
    def test_rebuild_matches_the_published_evidence(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-B", "-m", "coherence_engine.retrieval_showcase", "--check"],
            cwd=root, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        export = json.loads((root / "fixtures/relate-retrieval.json").read_text())
        self.assertEqual(export["query"], "ENG-124")
        self.assertEqual(export["local"]["day6"]["results"], 0)
        self.assertEqual(export["global"]["day6"]["status"], "unavailable")

        local = export["local"]["day20"]
        self.assertEqual(local["exact"]["witness"], "source:corpus/jira/ENG-124.json#/description")
        comment = local["latest_comment"]
        self.assertEqual((comment["day"], comment["author"], comment["selector"]), (20, "Jules", "/comments/2"))
        self.assertIn("The local replay passed", comment["text"])
        self.assertEqual([row["witness"] for row in local["ungrouped"]], ["source:corpus/datadog/alerts.jsonl#L3"])

        discovery = export["global"]["day20"]
        self.assertEqual((local["lexical_matches"], discovery["matches"], discovery["groups_searched"]), (21, 20, 8))
        self.assertEqual([(group["name"], group["matches"]) for group in discovery["communities"]],
                         [("HarborQueue", 18), ("Project Tideglass", 2)])
        vector = export["vector"]
        self.assertEqual([vector["seed"]["id"], vector["neighbors"][0]["id"]], RECURRENCE_REPORTS)
        self.assertEqual([hit["score"] for hit in vector["neighbors"]], [0.9867, 0.9861, 0.9838])
        public = [group["example"] for group in discovery["communities"]]
        morning = public[1]
        self.assertEqual((morning["author"], morning["recorded_at"]), ("Jules", "2026-11-27T09:30:00"))
        self.assertIn("still blocked pending test results", morning["text"])
        self.assertTrue(comment["recorded_at"].startswith("2026-11-27T14:39:"))
        for row in [vector["seed"], *vector["neighbors"], *public]:
            self.assertTrue(row["source"].startswith(("slack/channels/incidents/", "slack/channels/standup/")))
            self.assertEqual(row["witness"], f"source:corpus/{row['source']}#{row['selector']}")
