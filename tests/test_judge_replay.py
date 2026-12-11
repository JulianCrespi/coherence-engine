"""Checks for key-free replay and scoped judge projections."""

import io
import json
import math
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from coherence_engine.archive_activity import EVENTS, WorkdayArchive
from coherence_engine.archive_roster import ArchiveRoster
from judge_replay import RECORDING, ReplayMismatch, create_server, replay
from coherence_engine.judge_view import build_views
from coherence_engine.north_judge_controls import DISCONNECTED, PENDING, run_north_scenario
from coherence_engine.story_case import StoryCase


class JudgeReplayTest(unittest.TestCase):
    def run_modified(self, change):
        recording = json.loads(RECORDING.read_text())
        change(recording["events"])
        with TemporaryDirectory() as temp:
            path = Path(temp) / "recording.json"
            path.write_text(json.dumps(recording))
            return replay(path, say=lambda _: None)

    def test_replay_rebuilds_scoped_views_from_verified_effects(self):
        result = replay(say=lambda _: None)
        self.assertEqual(result["mode"], "judge-replay")
        self.assertEqual(result["status"], "discovery_proposed")
        views = build_views(result)
        legal = json.dumps(views[("respond", "legal")])
        delivery = json.dumps(views[("respond", "delivery")])
        product = views[("discover", "product")]
        verifier = json.dumps(views[("respond", "verifier")])
        self.assertIn("clause-2", legal)
        self.assertNotIn("notify-8", legal)
        self.assertIn("scheduler-change", delivery)
        self.assertNotIn("north-customer-inbox", delivery)
        self.assertIn("north-customer-inbox", verifier)
        self.assertIn("notify-9", verifier)
        product_nodes = {node["id"]: node for node in product["nodes"]}
        readback = product_nodes[product["focus"]]["readback"]
        handoff, pending = readback
        retained = next(event for event in result["events"] if event["event"] == "discovery_retained")
        self.assertEqual(handoff["title"], "Verified North handoff")
        self.assertIn(retained["handoff"]["author"], handoff["detail"])
        self.assertEqual(pending["title"], "Pending one-site trial")
        self.assertEqual(dict(pending["facts"]), {
            "Owner": retained["trial"]["owner"], "Open question": retained["trial"]["question"],
        })
        self.assertEqual(dict(product_nodes["trial"]["facts"])["State"], "Awaiting review")
        self.assertNotIn("Handoff read back", dict(product_nodes["trial"]["facts"]))
        self.assertNotIn("customer-private", json.dumps(product))
        self.assertNotIn(("remember", "product"), views)

    def test_rejects_effect_receipt_that_fresh_execution_cannot_reproduce(self):
        def change(events):
            receipt = next(event for event in events if event["event"] == "verified_notice")
            receipt["receipt"]["elapsed"] = 25

        with self.assertRaisesRegex(ReplayMismatch, "fresh read or effect changed at verified_notice"):
            self.run_modified(change)

    def test_rejects_recorded_token_for_another_job(self):
        def change(events):
            approval = next(event for event in events if event["event"] == "approved")
            approval["approval"]["job"] = "notify-9"

        with self.assertRaisesRegex(ReplayMismatch, "recorded approval differs on job"):
            self.run_modified(change)

    def test_rejects_tool_argument_without_matching_native_call(self):
        def change(events):
            proposal = next(event for event in events if event.get("tool") == "save_trial")
            proposal["arguments"]["question"] = "Unrecorded question?"

        with self.assertRaisesRegex(ReplayMismatch, "missing its native model request"):
            self.run_modified(change)


class NorthControlHTTPTest(unittest.TestCase):
    def setUp(self):
        # Feed HTTP requests through the real handler without binding a test port.
        self.roster = ArchiveRoster(Path(__file__).resolve().parents[1])
        self.addCleanup(self.roster.close)
        self.story = StoryCase(Path(__file__).resolve().parents[1])
        self.activity = WorkdayArchive(Path(__file__).resolve().parents[1])
        self.addCleanup(self.story.close)
        with patch("judge_replay.JudgeServer", side_effect=lambda address, handler: handler):
            self.handler = create_server(build_views(replay(say=lambda _: None)), 0)

    def request(self, path, payload=None, headers=None):
        method = "POST" if payload is not None else "GET"
        code, _, data = self.raw_request(method, path, payload, headers)
        return code, json.loads(data)

    def raw_request(self, method, path, payload=None, headers=None):
        body = json.dumps(payload).encode() if payload is not None else b""
        fields = {"Host": "127.0.0.1:8765", **(headers or {})}
        if body:
            fields.update({"Content-Type": "application/json", "Content-Length": str(len(body))})
        request = f"{method} {path} HTTP/1.0\r\n"
        request += "".join(f"{key}: {value}\r\n" for key, value in fields.items())
        output = io.BytesIO()
        stream = io.BytesIO(request.encode() + b"\r\n" + body)
        client = SimpleNamespace(makefile=lambda *_: stream, sendall=output.write)
        with patch.object(self.handler, "log_message"):
            self.handler(client, ("127.0.0.1", 0), SimpleNamespace(server_port=8765, roster=self.roster, story=self.story,
                                 activity=self.activity, project_summary=None))
        head, data = output.getvalue().split(b"\r\n\r\n", 1)
        return int(head.split()[1]), head.decode("iso-8859-1"), data

    def test_film_supports_playback_probes_and_seeking(self):
        route = "/video/coherence-engine.mp4"
        film = (Path(__file__).resolve().parents[1] / "viewer" / route[1:]).read_bytes()
        size = len(film)
        self.assertEqual(film[4:8], b"ftyp")
        code, head, body = self.raw_request("HEAD", route)
        self.assertEqual((code, body), (200, b""))
        self.assertIn(f"Content-Length: {size}", head)
        self.assertIn("Accept-Ranges: bytes", head)
        self.assertIn("Content-Type: video/mp4", head)
        self.assertIn("Content-Security-Policy: default-src 'self'", head)
        code, head, body = self.raw_request("GET", route)
        self.assertEqual(code, 200)
        self.assertNotIn("Content-Range:", head)
        self.assertEqual(body, film)
        for span, start, stop in [
            ("0-1", 0, 2), ("927-140100", 927, 140101), ("-10", size - 10, size),
            (f"{size - 20}-", size - 20, size), (f"{size - 5}-{size + 6}", size - 5, size),
        ]:
            with self.subTest(span=span):
                code, head, body = self.raw_request("GET", route, headers={"Range": "bytes=" + span})
                self.assertEqual(code, 206)
                self.assertEqual(body, film[start:stop])
                self.assertIn(f"Content-Range: bytes {start}-{stop - 1}/{size}", head)
                self.assertIn(f"Content-Length: {stop - start}", head)
        for span in ("-0", "10-9", f"{size}-"):
            with self.subTest(span=span):
                code, head, body = self.raw_request("GET", route, headers={"Range": "bytes=" + span})
                self.assertEqual((code, body), (416, b""))
                self.assertIn(f"Content-Range: bytes */{size}", head)
        code, head, body = self.raw_request("GET", "/home.js", headers={"Range": "bytes=0-1"})
        self.assertEqual(code, 200)
        self.assertNotIn("Accept-Ranges:", head)
        self.assertGreater(len(body), 2)

    def action(self, action, current, role="delivery", **fields):
        return self.request("/api/north-control", {
            "action": action, "role": role, "run_id": current["run_id"], **fields,
        })

    def test_relate_browser_reports_when_bolt_is_disabled(self):
        self.assertEqual(self.request("/api/relate-browser"), (200, {"bolt": None}))

    def test_home_preview_replays_both_poles_without_changing_the_full_run(self):
        _, initial = self.request("/api/north-control?role=delivery")
        _, disconnected = self.action("disconnect", initial)
        with patch("judge_replay.run_north_scenario", wraps=run_north_scenario) as run:
            expected = {"component": "north-critical", "connected_target": "notify-8",
                        "disconnected_target": None}
            self.assertEqual(self.request("/api/north-preview"), (200, expected))
            self.assertEqual(self.request("/api/north-preview"), (200, expected))
            self.assertEqual([call.args[0] for call in run.call_args_list], [PENDING, DISCONNECTED])
        _, full = self.request("/api/north-control?role=delivery")
        self.assertEqual(full, disconnected)

    def test_home_preview_refuses_a_disconnected_fixture_with_a_target(self):
        connected = run_north_scenario(PENDING)
        disconnected = run_north_scenario(DISCONNECTED)
        disconnected["target"] = connected["target"]
        with patch("judge_replay.run_north_scenario", side_effect=[connected, disconnected]):
            self.assertEqual(self.request("/api/north-preview"),
                             (503, {"error": "The rename preview is unavailable."}))

    def test_workdays_return_all_assigned_events_and_only_admitted_sources(self):
        bundle = self.activity.root / "aster-harbor-archive.tar.gz"
        with tarfile.open(bundle) as package, package.extractfile(EVENTS) as source:
            originals = json.load(source)
        for day in range(1, 21):
            status, payload = self.request(f"/api/workday?day={day}")
            self.assertEqual(status, 200)
            expected = [event for event in originals if event["day"] == day]
            self.assertCountEqual([row["_id"] for row in payload["events"]],
                                  [row["_id"] for row in expected])
            keys = {record["id"] for record in payload["records"]}
            self.assertTrue(all(set(row["records"]) <= keys for row in payload["events"]))
        _, day17 = self.request("/api/workday?day=17")
        self.assertEqual((day17["date"], len(day17["events"]), len(day17["records"])),
                         ("2026-11-24", 54, 29))
        self.assertEqual(sum(row["timestamp"].startswith("2026-11-25") for row in day17["events"]), 19)
        incident = next(row for row in day17["events"] if row["type"] == "incident_opened")
        ids = {record["id"]: record for record in day17["records"]}
        self.assertEqual({ids[key]["app"] for key in incident["records"]}, {"Slack", "Jira"})
        jira = next(key for key in incident["records"] if ids[key]["app"] == "Jira")
        status, record = self.request(f"/api/workday-record?day=17&record={jira}")
        self.assertEqual(status, 200)
        self.assertTrue(record["final_export"])
        self.assertIn("ENG-124", record["content"])
        self.assertEqual(self.request(f"/api/workday-record?day=1&record={jira}")[0], 404)
        self.assertEqual(self.request("/api/workday?day=24")[0], 400)
        self.assertEqual(self.request("/api/workday-record?day=17&record=../outside")[0], 400)

    def test_published_workday_verifier_runs_from_the_project(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "-B", "docs/hackathon-review/verify_organization_archive.py"],
            cwd=root, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Verified all 20 dates", result.stdout)

    def test_project_summary_reads_the_published_archive_and_roster(self):
        with patch("judge_replay.run_north_scenario", side_effect=AssertionError("North must stay independent")):
            code, summary = self.request("/api/project-summary")
        self.assertEqual(code, 200)
        groups = summary.pop("community_groups")
        vectors = summary.pop("recurrence_vectors")
        self.assertEqual(summary, {
            "workdays": 20, "events": 1178, "records": 396, "apps": 10,
            "people": 14, "agents": 14, "nodes": 40369, "relationships": 73189,
            "observations": 12332, "communities": 8, "embedded_passages": 1771,
            "node_kinds": 50, "relationship_types": 47, "community_members": 443,
            "dimensions": 256, "sourced_observations": 12332, "evidence_sources": 12332,
        })
        self.assertEqual([
            (group["id"], group["name"], group["records"], group["concepts"]) for group in groups
        ], [
            ("community:00df9b6151cf", "Buffered replay, Device timestamp, Delivery timestamp", 140, 3),
            ("community:5bbfdb9414e4", "Operator freshness, Escalation ownership", 87, 2),
            ("community:c1b42cc04394", "Project Tideglass", 72, 1),
            ("community:e20e8feba967", "HarborQueue", 60, 1),
            ("community:0af84d696fa1", "Linked records", 36, 0),
            ("community:722a98714f8c", "Account freshness clause", 23, 1),
            ("community:3ba2434a4020", "Linked records", 13, 0),
            ("community:526e3b5c0b0a", "Linked records", 4, 0),
        ])
        self.assertEqual(len(groups), summary["communities"])
        self.assertEqual(sum(group["records"] for group in groups), 435)
        self.assertEqual(sum(group["concepts"] for group in groups), 8)
        self.assertEqual(sum(group["records"] + group["concepts"] for group in groups), summary["community_members"])
        self.assertEqual([len(vector) for vector in vectors], [256, 256])
        self.assertTrue(all(math.isfinite(value) for vector in vectors for value in vector))
        self.assertAlmostEqual(vectors[0][0], 0.1432489753)
        self.assertAlmostEqual(vectors[1][0], 0.1217744127)
        with patch.object(self.story, "native_store", side_effect=OSError("private path")):
            self.assertEqual(self.request("/api/project-summary"),
                             (503, {"error": "Archive counts are unavailable."}))

    def test_decision_chapter_serves_readback_and_refuses_invalid_selectors(self):
        code, chapter = self.request("/api/story?chapter=4")
        self.assertEqual((code, chapter["day"], chapter["evidence"][0]["author"]), (200, 19, "Jules"))
        for query in ("", "chapter=0", "chapter=6", "chapter=abc", "chapter=1&chapter=3",
                      "chapter=4&owner=Jules", "chapter=04"):
            with self.subTest(query=query):
                self.assertEqual(self.request("/api/story?" + query)[0], 400)
        with patch.object(self.story, "read", side_effect=ValueError("internal source path")):
            code, unavailable = self.request("/api/story?chapter=2")
            self.assertEqual(code, 503)
            self.assertNotIn("internal source path", str(unavailable))

    def test_organization_day_queries_the_archive_independently_of_north(self):
        _, before = self.request("/api/north-control")
        code, assignment = self.request("/api/organization-roster?day=20")
        self.assertEqual((code, assignment["owner"], assignment["day"]), (200, "Inez", 20))
        self.assertEqual(assignment["agent_id"], "agent:aster-harbor:inez")
        for invalid in ("", "day=0", "day=21", "day=two", "day=1&day=20", "day=1&owner=Inez"):
            self.assertEqual(self.request("/api/organization-roster?" + invalid)[0], 400)
        with patch.object(self.roster, "read", side_effect=OSError("fixture unavailable")):
            self.assertEqual(self.request("/api/organization-roster?day=1")[0], 503)
        self.assertEqual(self.request("/api/north-control")[1]["run_id"], before["run_id"])

    def test_controls_run_fresh_role_scoped_experiments(self):
        self.assertEqual(self.request("/api/view?scene=respond&role=legal")[0], 200)
        code, pending = self.request("/api/north-control?role=delivery")
        self.assertEqual((code, pending["status"]), (200, "approval_pending"))
        self.assertEqual(pending["counts"], {
            "Resolved targets": 1, "Proposals": 1, "Effects": 0, "Receipts": 0,
        })
        with patch("judge_replay.run_north_scenario", wraps=run_north_scenario) as run:
            code, missing = self.action("disconnect", pending)
            self.assertEqual((code, missing["status"]), (200, "unresolved"))
            self.assertEqual(missing["sources"], pending["sources"])
            self.assertNotIn("private-note", json.dumps(missing))
            self.assertTrue(all(count == 0 for count in missing["counts"].values()))
            self.assertEqual(self.action("approve", pending, "operations")[0], 409)
            code, restored = self.action("restore", missing)
            self.assertEqual((code, restored["status"]), (200, "approval_pending"))
            self.assertEqual(restored["sources"], pending["sources"])
            self.assertEqual(self.action("approve", restored)[0], 409)
            self.assertEqual(self.action("approve", restored, "operations", token="arbitrary")[0], 400)
            _, operations = self.request("/api/north-control?role=operations")
            proposal = operations["proposal"]
            self.assertEqual(tuple(proposal[key] for key in ("job", "site", "revision", "hours")),
                             ("notify-8", "north", "north-v2", 24))
            self.assertNotIn("sources", operations)
            code, approved = self.action("approve", operations, "operations")
            self.assertEqual((code, approved["status"]), (200, "verified"))
            self.assertNotIn("north-customer-inbox", json.dumps(approved))
            self.assertEqual(self.action("approve", operations, "operations")[0], 409)
            self.assertEqual(self.action("approve", approved, "operations")[0], 409)
            self.assertEqual(run.call_count, 3)

        _, verified = self.request("/api/north-control?role=verifier")
        self.assertNotIn("sources", verified)
        self.assertEqual(verified["run_id"], approved["run_id"])
        self.assertEqual(verified["verification"]["receipt"]["recipient"], "north-customer-inbox")
        code, reset = self.action("reset", verified)
        self.assertEqual((code, reset["status"], reset["counts"]), (200, "approval_pending", pending["counts"]))
        self.assertEqual(len({x["run_id"] for x in (pending, missing, restored, approved, reset)}), 5)
        _, readback = self.request("/api/north-control?role=verifier")
        self.assertIsNone(readback["verification"]["receipt"])
        self.assertEqual(readback["handoff"], "open")

    def test_invalid_requests_leave_the_current_run_in_place(self):
        _, pending = self.request("/api/north-control")
        payload = {"action": "disconnect", "role": "delivery", "run_id": pending["run_id"]}
        self.assertEqual(self.request("/api/north-control?role=product")[0], 400)
        self.assertEqual(self.action("pretend", pending)[0], 400)
        self.assertEqual(self.request("/api/north-control", payload, {"Origin": "https://elsewhere.test"})[0], 403)
        self.assertEqual(self.request("/api/north-control")[1]["run_id"], pending["run_id"])

    def test_failed_rerun_clears_a_verified_result_and_allows_reset(self):
        _, pending = self.request("/api/north-control?role=operations")
        _, approved = self.action("approve", pending, "operations")
        with patch("judge_replay.run_north_scenario", side_effect=OSError("test failure")):
            code, failed = self.action("disconnect", approved)
        self.assertEqual(code, 500)
        self.assertNotEqual(failed["run_id"], approved["run_id"])
        self.assertEqual(set(failed), {"run_id", "error"})
        self.assertEqual(self.request("/api/north-control?role=verifier"), (500, failed))
        self.assertEqual(self.action("approve", approved, "operations")[0], 409)
        self.assertEqual(self.action("reset", failed)[1]["status"], "approval_pending")


if __name__ == "__main__":
    unittest.main()
