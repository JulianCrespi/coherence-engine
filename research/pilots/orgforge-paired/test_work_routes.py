"""Adversarial offline audit of the seven staged work renderers."""

import ast
from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from business_runtime import patch_business, route_table
from native_actor import AdmissionDenied, Principal, digest, stage_actor_overlay
from work_routes import repair_staged, routes


from native_actor import configured_native_source

ARCHIVE = configured_native_source()
NOW = "2026-11-02T15:12:00-03:00"
SAME_UTC = "2026-11-02T18:12:00Z"
PAST = "2026-11-02T15:00:00"
FUTURE = "2026-11-02T18:13:00Z"
MARKER = "opaque unscoped corpus must never enter provider facts"


def employee(site, name, department):
    return Principal(site, "employee", name, f"agent:aster-harbor:{name.lower()}",
                     f"person:{name}", f"assignment:aster-harbor:{name.lower()}:1",
                     f"department:{department}", "native:" + site, 1, "simulation",
                     datetime.fromisoformat(NOW), "fixture-session")


def jira(*, engineering=False):
    return {"id": "AH-19", "title": "Confirm data age", "description": "Distinguish the source clock",
            "assignee": "Jules" if engineering else "Teo",
            "dept": "Engineering_Backend" if engineering else "Sales_Marketing",
            "dept_type": "eng" if engineering else "non_eng", "completion_artifact": "slack" if engineering else "email",
            "status": "In Progress", "created_at": PAST, "updated_at": PAST,
            "root_cause": MARKER, "private_case_notes": MARKER}


def pr():
    question = {"author": "Jules", "text": "Does receipt ordering mask a stale reading?", "timestamp": SAME_UTC,
                "unrelated": MARKER}
    return {"pr_id": "PR-100", "ticket_id": "AH-19", "linked_ticket": "AH-19", "author": "Imani",
            "reviewers": ["Jules"], "title": "Separate two clocks", "description": "Describe the sampled time.",
            "status": "open", "created_at": PAST, "document_supplement": MARKER,
            "comments": [
                question,
                {"author": "Jules", "text": MARKER, "timestamp": FUTURE},
                {"author": "Other", "text": MARKER, "timestamp": PAST},
                {"author": "Jules", "text": MARKER, "date": PAST[:10]},
            ]}


class Store:
    """Record the exact query and project like Mongo, without opening a database."""

    def __init__(self, row, *, disregard_query=False):
        self.row = row
        self.queries = []
        self.disregard_query = disregard_query

    def find_one(self, match, shape):
        self.queries.append((match, shape))
        if not self.disregard_query and any(self.row.get(key) != value for key, value in match.items()):
            return None
        return {key: self.row[key] for key, include in shape.items() if include and key in self.row}


class WorkRouteTests(unittest.TestCase):
    def setUp(self):
        self.routes = route_table(routes())

    @unittest.skipUnless(ARCHIVE is not None and ARCHIVE.exists(), "Requires pinned OrgForge source")
    def test_exact_overlay_routes_and_causal_selector_repairs(self):
        files = sorted({route.file for route in self.routes.values()})
        archived_bytes = {name: (ARCHIVE / name).read_bytes() for name in files}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "src"
            shutil.copytree(ARCHIVE, src, ignore=shutil.ignore_patterns("__pycache__"))
            receipt = stage_actor_overlay(src, scratch_root=root)
            wanted = {name: receipt["overlay_sha256"][name] for name in files}
            patch_business(src, routes(), wanted)
            repaired = repair_staged(src)
            self.assertEqual(repaired["normal_day.py"], digest((src / "normal_day.py").read_bytes()))
            for name in files:
                tree = ast.parse((src / name).read_bytes())
                found = {
                    next(kw.value.value for kw in item.keywords if kw.arg == "_paired_site"):
                    tuple(ast.unparse(expr) for expr in item.args[1].elts)
                    for item in ast.walk(tree) if isinstance(item, ast.Call)
                    and isinstance(item.func, ast.Attribute)
                    and ast.unparse(item.func) == "_paired_business.make_agent"
                }
                self.assertEqual(found, {route.site: route.arguments for route in self.routes.values() if route.file == name})
            after = (src / "normal_day.py").read_text()
            self.assertIn("reviewer, hours=item.estimated_hrs", after)
            self.assertIn("timestamp=review_cutoff) if pr_id", after)
            self.assertIn("'owner': assignee, 'account_name': account_name", after)
            self.assertIn("if opp.get('owner') != sender:", after)
            self.assertIn("'created_at': {'$lte': self._clock.now(reviewer).isoformat()}", after)
            with self.assertRaisesRegex(AdmissionDenied, "selector differs"):
                repair_staged(src)
        self.assertTrue(all((ARCHIVE / name).read_bytes() == archived_bytes[name] for name in files))
        self.assertEqual(len(self.routes), 7)
        self.assertTrue(all(route.event_clock is not None for route in self.routes.values()))
        with self.assertRaisesRegex(AdmissionDenied, "isolated staged native tree"):
            repair_staged(ARCHIVE)

    def test_ticket_progress_preserves_exact_completion_field(self):
        site = "normal_day.py:346"
        route = self.routes[site]
        actor = employee(site, "Teo", "Sales_Marketing")
        record = jira()
        facts = route.capture(actor, "Teo", "AH-19", record, NOW, "is_task_complete", "email", "ticket_progress", 2)
        route.validate('{"comment":"Checked the source clock.","is_task_complete":false}', facts)
        self.assertEqual(facts["source"]["id"], "AH-19")
        self.assertNotIn(MARKER, json.dumps(facts))
        for text in ('{"comment":"Reported work.","is_code_complete":false}',
                     '{"comment":"Reported work.","is_task_complete":"false"}',
                     '{"comment":"Reported work.","is_task_complete":false,"other":"field"}'):
            with self.assertRaises(ValueError):
                route.validate(text, facts)
        for bad in ({**record, "assignee": "Mina"}, {**record, "updated_at": FUTURE},
                    {**record, "dept": "Product"}):
            with self.assertRaises(AdmissionDenied):
                route.capture(actor, "Teo", "AH-19", bad, NOW, "is_task_complete", "email", "ticket_progress", 2)
        with self.assertRaisesRegex(AdmissionDenied, "actor does not match"):
            route.capture(actor, "Ava", "AH-19", record, NOW, "is_task_complete", "email", "ticket_progress", 2)
        with self.assertRaisesRegex(AdmissionDenied, "outside the bound actor cutoff"):
            route.capture(actor, "Teo", "AH-19", record, FUTURE, "is_task_complete", "email", "ticket_progress", 2)

    def test_review_and_reply_preserve_authority_and_committed_comment(self):
        for site in ("normal_day.py:946", "normal_day.py:1241"):
            route = self.routes[site]
            reviewer = employee(site, "Jules", "Engineering_Backend")
            facts = route.capture(reviewer, "Jules", pr(), NOW)
            self.assertEqual(facts["review_round"], 2)
            self.assertNotIn(MARKER, json.dumps(facts))
            with self.assertRaisesRegex(AdmissionDenied, "does not grant review"):
                route.capture(reviewer, "Jules", {**pr(), "reviewers": ["Sora"]}, NOW)
            with self.assertRaisesRegex(AdmissionDenied, "later than the task"):
                route.capture(reviewer, "Jules", {**pr(), "created_at": FUTURE}, NOW)
        normal = self.routes["normal_day.py:946"]
        normal.validate('{"comment":"Check the sample timestamp.","verdict":"changes_requested"}', {})
        with self.assertRaises(ValueError):
            normal.validate('{"comment":"Check the sample timestamp."}', {})
        incident = self.routes["normal_day.py:1241"]
        incident.validate("Does this fix keep both clocks?", {})
        with self.assertRaises(ValueError):
            incident.validate('{"comment":"Missing sample time"}', {})

        reply_site = "normal_day.py:2794"
        author = employee(reply_site, "Imani", "Engineering_Backend")
        reply = self.routes[reply_site]
        collection = Store(pr())
        facts = reply.capture(author, "Imani", "Jules", "PR-100",
                              pr()["comments"][0]["text"], NOW, collection)
        self.assertEqual(collection.queries[0][0], {"author": "Imani", "pr_id": "PR-100"})
        self.assertEqual(facts["review"]["author"], "Jules")
        self.assertNotIn(MARKER, json.dumps(facts))
        self.assertEqual(facts["review"]["recorded_at"], "2026-11-02T18:12:00+00:00")
        reply.validate("Imani: I’ll check the device and receipt clocks.", facts)
        with self.assertRaisesRegex(ValueError, "registered author prefix"):
            reply.validate("Jules: Closed.", facts)
        with self.assertRaisesRegex(AdmissionDenied, "No unique scoped native review comment"):
            reply.capture(author, "Imani", "Jules", "PR-100", MARKER, NOW, collection)

    def test_internal_mail_uses_only_matching_attributed_completion(self):
        site = "normal_day.py:2361"
        route = self.routes[site]
        actor = employee(site, "Teo", "Sales_Marketing")
        ticket = jira()
        ticket["comments"] = [
            {"author": "Teo", "text": '"Checked both clocks."', "created": SAME_UTC, "updated": SAME_UTC},
            {"author": "Teo", "text": MARKER, "created": FUTURE},
        ]
        facts = route.capture(actor, "Teo", "AH-19", ticket, "Teo", "Sales_Marketing", "Checked both clocks.", NOW)
        self.assertEqual(facts["completion_evidence"]["author"], "Teo")
        self.assertNotIn(MARKER, json.dumps(facts))
        absent = route.capture(actor, "Teo", "AH-19", ticket, "Teo", "Sales_Marketing", MARKER, NOW)
        self.assertIsNone(absent["completion_evidence"])
        route.validate('{"subject":"Re: AH-19","body":"I checked the timestamps. Teo"}', facts)
        with self.assertRaises(ValueError):
            route.validate('{"subject":"Reminder","body":"I checked the timestamps. Teo"}', facts)

    def test_sales_requires_exact_owner_opportunity(self):
        site = "normal_day.py:2508"
        route = self.routes[site]
        actor = employee(site, "Teo", "Sales_Marketing")
        opportunity = {"opportunity_id": "OPP-110", "owner": "Teo", "account_name": "Flint Pier Logistics",
                       "stage": "Value Proposition", "created_at": PAST, "updated_at": NOW,
                       "email": MARKER, "touchpoints": [MARKER]}
        store = Store(opportunity)
        args = ("Teo", "AH-19", jira(), MARKER, NOW, "OPP-110", "Flint Pier Logistics", "Customer contact")
        facts = route.capture(actor, *args, store)
        self.assertEqual(store.queries[0][0], {"opportunity_id": "OPP-110", "owner": "Teo",
                                              "account_name": "Flint Pier Logistics"})
        self.assertNotIn("email", store.queries[0][1])
        self.assertNotIn(MARKER, json.dumps(facts))
        self.assertEqual(facts["opportunity"]["id"], "OPP-110")
        self.assertEqual(facts["opportunity_stage"], "Value Proposition")
        self.assertIsNone(facts["completion_evidence"])
        for bad in ({**opportunity, "owner": "Ava"}, {**opportunity, "updated_at": FUTURE}):
            with self.assertRaises(AdmissionDenied):
                route.capture(actor, *args, Store(bad, disregard_query=True))
        route.validate('{"subject":"Tideglass update","body":"The timestamp review is still open. Teo"}', facts)
        with self.assertRaises(ValueError):
            route.validate('{"subject":"AH-19","body":"Internal ticket code"}', facts)
        with self.assertRaises(ValueError):
            route.validate('{"subject":"Update","body":"Check pending","crm_stage":"Closed Won"}', facts)

    def test_native_pr_description_needs_author_and_sections(self):
        site = "flow.py:472"
        route = self.routes[site]
        actor = employee(site, "Jules", "Engineering_Backend")
        record = jira(engineering=True)
        args = ("Jules", "AH-19", "[AH-19] Separate receipt and sampling", NOW, ["Imani"], "PR-100")
        facts = route.capture(actor, *args, Store(record))
        self.assertNotIn(MARKER, json.dumps(facts))
        self.assertEqual(facts["reviewers"], ["Imani"])
        route.validate("## What Changed\nName both recorded clocks.\n\n## Why\nOperators need the distinction.", facts)
        with self.assertRaises(ValueError):
            route.validate("## What Changed\n\n## Why\nUnverified.", facts)
        with self.assertRaises(AdmissionDenied):
            route.capture(actor, *args, Store({**record, "assignee": "Teo"}, disregard_query=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
