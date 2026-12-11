"""Keep the dated judge assessment distinguishable from the submitted version."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class HackathonDocsTests(unittest.TestCase):
    def test_review_labels_its_date_and_links_the_submitted_version(self):
        review = (ROOT / "docs/hackathon-review/README.md").read_text(encoding="utf-8")
        body = review.split("\n\n", 2)
        self.assertGreaterEqual(len(body), 3)
        notice = body[1]
        self.assertTrue(notice.startswith("**Historical assessment of the November 29 build.**"))
        self.assertIn("../APPLICATION.md#devpost-project-record", notice)
        self.assertIn("#reproduce-the-north-experiment", notice)

        before_history, marker, history = review.partition("## Historical verdict and priorities")
        self.assertTrue(marker)
        self.assertIn("## Reproduce the North experiment", before_history)
        self.assertNotIn("76/100", before_history)
        self.assertIn("76/100", history)
