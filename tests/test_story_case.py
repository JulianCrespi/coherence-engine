"""Verify dated app evidence, native graph relationships, and the decision boundary."""

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import relate

from coherence_engine.story_case import CORPUS, Startup, StoryCase, UnknownStoryChapter, read_passage


class FlintPierStoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = StoryCase(Path(__file__).resolve().parents[1])
        cls.addClassCleanup(cls.story.close)

    def test_all_chapters_reopen_their_witnesses(self):
        chapters = [self.story.read(i) for i in range(1, 6)]
        self.assertEqual([row["day"] for row in chapters], [1, 6, 14, 19, 20])
        for chapter in chapters:
            people = {row["name"]: row for row in chapter["people"]}
            nodes = {row["id"] for row in chapter["graph"]["nodes"]}
            connected = {edge["id"] for edge in chapter["graph"]["edges"]}
            for record in chapter["evidence"]:
                self.assertEqual(record["stamp"][:10], chapter["date"])
                self.assertIn(record["author"], people)
                self.assertIn(record["connection_id"], connected)
                self.assertTrue(record["jules_focus"])
                self.assertTrue(record["handoff"]["person"])
                self.assertTrue(record["handoff"]["action"])
            self.assertEqual(len(chapter["evidence"]), len({r["connection_id"] for r in chapter["evidence"]}))
            for edge in chapter["graph"]["edges"]:
                self.assertTrue({edge["start"], edge["end"]} <= nodes)
                self.assertLessEqual(edge["day"], chapter["day"])
                self.assertTrue(edge["id"])
        self.assertEqual(chapters[0]["evidence"][0]["author"], "Jules")
        accepted = chapters[3]["evidence"][0]
        self.assertEqual(accepted["author"], "Jules")
        self.assertIn("I'll own it", accepted["excerpt"])
        self.assertIn("agent:aster-harbor:jules", [p["agent"] for p in chapters[3]["people"]])
        task = chapters[4]["evidence"][1]
        self.assertEqual((task["attribution"], task["author"]), ("Assignee", "Lian"))
        self.assertIn("To Do", task["title"])

    def test_shared_topics_are_native_and_available_when_record_opens(self):
        chapters = [self.story.read(chapter) for chapter in range(1, 6)]
        self.assertEqual(sum(len(chapter["evidence"]) for chapter in chapters), 9)
        topic_counts = {}
        for chapter in chapters:
            self.assertEqual(chapter["record_count"], 9)
            edges = {edge["id"]: edge for edge in chapter["graph"]["edges"]}
            for record in chapter["evidence"]:
                self.assertTrue(record["topic_links"])
                for link in record["topic_links"]:
                    topic = edges[link]
                    self.assertEqual(topic["label"], "MENTIONS_CONCEPT")
                    self.assertLessEqual(topic["day"], chapter["day"])
                    self.assertTrue(topic["end"].startswith("concept:"))
                    topic_counts[topic["end"]] = topic_counts.get(topic["end"], 0) + 1
        self.assertEqual(topic_counts, {"concept:Operator freshness": 5, "concept:Buffered replay": 2,
                                       "concept:Escalation ownership": 4})

    def test_directory_matches_staff_presence_and_agent_assignments(self):
        self.story.read(1)
        directory = json.loads((self.story.root / "viewer/company.json").read_text())
        profiles = {person["name"]: person for person in directory["people"]}
        self.assertEqual(len(profiles), len(directory["people"]))
        with relate.connect(str(Path(self.story.temp.name) / "startup.rl"), read_only=True) as graph:
            startup = Startup(graph)
            for day, (_, roster) in self.story.rosters.items():
                employees = {name for name, row in roster.items() if not row["external"]}
                active = {name for name, p in profiles.items() if p["firstDay"] <= day <= p["lastDay"]}
                self.assertEqual(active, employees)
                for name in active:
                    p = profiles[name]
                    identity = startup.restore(bound_agent_id=p["agent"], simulation_day=day,
                                               session_id="directory-check")["identity"]
                    self.assertEqual((identity["owner"], identity["role"], identity["assignment_id"],
                                      identity["team_id"]), (name, p["role"], p["assignment"], p["departmentId"]))

    def test_app_previews_match_their_native_source_text(self):
        self.story.read(1)
        directory = json.loads((self.story.root / "viewer/company.json").read_text())
        sources = {e["node"]: e for chapter in self.story.chapters for e in chapter["evidence"]}
        for preview in directory["apps"]:
            e = sources[preview["sourceId"]]
            self.assertEqual((e["path"], e["app"]), (preview["sourcePath"], preview["app"]))
            self.assertIn(e["author"], preview["attribution"])
            read_passage({**e, "quote": preview["excerpt"]}, self.story.sources[CORPUS + e["path"]])

    def test_chapter_selection_is_bounded(self):
        for value in (0, 6, True, "1", None):
            with self.subTest(value=value), self.assertRaises(UnknownStoryChapter):
                self.story.read(value)

    def test_early_chapter_withholds_later_native_witness(self):
        first = self.story.chapters[0]
        witness = deepcopy(self.story.chapters[-1]["evidence"][-1])
        with patch.dict(first, {"evidence": [witness]}), self.assertRaisesRegex(ValueError, "beyond the chapter cutoff"):
            self.story.read(1)

    def test_native_graph_rejects_an_authorship_edge_with_wrong_type(self):
        graph = deepcopy(self.story.chapters[0]["graph"])
        graph["edges"][0][1] = "SENT"
        with patch.dict(self.story.chapters[0], {"graph": graph}), self.assertRaisesRegex(ValueError, "native relationship"):
            self.story.read(1)

    def test_missing_connection_cannot_be_presented_as_a_handoff(self):
        source = self.story.chapters[0]["evidence"][0]
        with patch.dict(source, {"connection": ["person:Jules", "SENT", source["node"]]}):
            with self.assertRaisesRegex(ValueError, "connection is absent"):
                self.story.read(1)

    def test_missing_quote_cannot_be_presented_as_an_archived_decision(self):
        source = self.story.chapters[3]["evidence"][0]
        with patch.dict(source, {"quote": "The customer approved the revised threshold."}):
            with self.assertRaisesRegex(ValueError, "does not support the excerpt"):
                self.story.read(4)


if __name__ == "__main__":
    unittest.main()
