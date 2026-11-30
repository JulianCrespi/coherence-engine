"""Verify ceremony and incident routes with the pinned native factories."""

from collections import Counter
from dataclasses import replace
from datetime import datetime
import importlib.util
import json
import os
from pathlib import Path
import random
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from business_runtime import BusinessRuntime, business_plans, patch_business, route_table
from ceremony_routes import DIAGNOSIS, INCIDENT_JIRA, LIAISON, MONITOR, NO_EXTERNAL_STATEMENT, RETRO, STANDUP, routes
from native_actor import AdmissionDenied, NativeAdmission, Principal, stage_actor_overlay
from scheduler_runtime import SchedulerRuntime
from study import calendar, file_sha, study_roster


from native_actor import configured_native_source

SOURCE = configured_native_source()
SCENARIO = Path(__file__).resolve().parent.parent / "orgforge-four-weeks" / "scenario.yaml"
DATE = "2026-11-02"
STAMP = datetime.fromisoformat(DATE + "T09:45:00-03:00")
MEETING = DATE + "T09:15:00"
OPAQUE = "FORBIDDEN_BULK_CONTEXT_MARKER"
FAULT = "HarborQueue replay backlog delays buffered readings."
DIAGNOSIS_TEXT = "HarborQueue retry pressure delayed the oldest buffered readings."
RETRO_TEXT = "## What Went Well\nNo verified outcome.\n## What Didn't\nSources are incomplete.\n## Action Items\nLian checks the replay log next sprint."
ROUTE = route_table(routes())


def principal(site, **updates):
    return replace(Principal(site, "employee", "Imani", "agent:aster-harbor:imani", "person:imani",
                             "assignment:imani", "department:Engineering_Backend", "native:" + site,
                             1, "simulation", STAMP, "fixture-call"), **updates)


def ticket(ticket_id, **updates):
    return {"id": ticket_id, "assignee": "Imani", "dept": "Engineering_Backend", "status": "In Progress",
            "title": "Check the replay log", "created_at": DATE + "T09:00:00", "description": OPAQUE, **updates}


class CeremonyScopeTests(unittest.TestCase):
    def test_standup_checks_current_assignment_and_versions_before_dispatch(self):
        rows = {"ENG-100": ticket("ENG-100"), "ENG-101": ticket("ENG-101", updated_at=DATE + "T09:30:00"),
                "ENG-102": ticket("ENG-102", created_at=DATE + "T10:00:00"), "ENG-103": ticket("ENG-103", assignee="Sora")}
        mem = SimpleNamespace(get_ticket=lambda key, **_: rows[key])
        route = ROUTE[STANDUP]
        args = ("Imani", "Engineering_Backend", ["ENG-100", "ENG-101", "ENG-102"], MEETING, 1, mem)
        facts = route.capture(principal(STANDUP), *args)
        self.assertEqual([row["id"] for row in facts["owned_tickets"]], ["ENG-100"])
        self.assertNotIn(OPAQUE, str(facts))
        self.assertEqual(len(facts["owned_tickets"][0]["source_version"]), 64)
        route.validate("I am checking the replay log for ENG-100.", facts)
        route.validate("ENG-100 is open. I will compare the source timestamps. The threshold still needs "
                       "confirmation. I will ask Support for the dated test.", facts)
        for response in ("ENG-101 is fixed.", "eng-102 is fixed."):
            with self.assertRaisesRegex(ValueError, "outside the assigned"):
                route.validate(response, facts)
        for identity in (principal(STANDUP, name="Sora"), principal(STANDUP, work_id="native:" + RETRO),
                         principal(STANDUP, cutoff=datetime.fromisoformat(DATE + "T09:00:00-03:00"))):
            with self.assertRaises(AdmissionDenied):
                route.capture(identity, *args)
        with self.assertRaisesRegex(AdmissionDenied, "another assignment"):
            route.capture(principal(STANDUP), "Imani", "Engineering_Backend", ["ENG-103"], MEETING, 1, mem)

    def test_incident_recurrence_requires_previous_day_and_exact_witness(self):
        route = ROUTE[INCIDENT_JIRA]
        current = principal(INCIDENT_JIRA, day=2, cutoff=datetime.fromisoformat("2026-11-03T15:00:00-03:00"))
        gap = SimpleNamespace(triggered_by="ENG-101", triggered_on_day=2, domain_hit="HarborQueue", documented_pct=0.26)
        prior = SimpleNamespace(type="incident_opened", day=1, timestamp=DATE + "T11:00:00", artifact_ids={"jira": "ENG-100"})
        args = ("Imani", "ENG-101", "2026-11-03T10:00:00", FAULT, DIAGNOSIS_TEXT, 54, [gap])
        facts = route.capture(current, *args, prior, ("thread-alert", None))
        self.assertEqual(facts["possible_recurrence"]["source_locator"], "jira/ENG-100")
        self.assertEqual(facts["bot_threads"], ["thread-alert"])
        self.assertEqual(facts["simulated_diagnosis"]["diagnosis"], DIAGNOSIS_TEXT)
        with self.assertRaisesRegex(AdmissionDenied, "prior incident witness"):
            route.capture(current, *args, SimpleNamespace(**{**vars(prior), "day": 2}), ())
        with self.assertRaisesRegex(AdmissionDenied, "unrelated"):
            route.capture(current, *args[:-1], [SimpleNamespace(**{**vars(gap), "triggered_by": "ENG-900"})], prior, ())
        with self.assertRaises(ValueError):
            route.validate("word " * 100, facts)

    def test_liaison_rejects_unwitnessed_attribution_and_filters_contact_payload(self):
        route = ROUTE[LIAISON]
        contact = {"name": "Maren Voss", "org": "HarborQueue", "email": OPAQUE, "statement": OPAQUE}
        mem = SimpleNamespace(get_ticket=lambda key, **_: ticket(key, updated_at=DATE + "T10:00:00"))
        facts = route.capture(principal(LIAISON), "Imani", "Engineering_Backend", contact, "ENG-100", MEETING, mem)
        self.assertIsNone(facts["incident_source"])
        self.assertIsNone(facts["external_statement"])
        self.assertNotIn(OPAQUE, str(facts))
        route.validate(NO_EXTERNAL_STATEMENT + " I will request the written report.", facts)
        with self.assertRaisesRegex(ValueError, "missing witness"):
            route.validate("Maren confirmed the fault and promised a patch.", facts)
        with self.assertRaisesRegex(ValueError, "missing witness"):
            route.validate(NO_EXTERNAL_STATEMENT + " Maren promised a patch.", facts)


class Recorder:
    def __init__(self):
        self.rows = []
        self.failure = None

    def stop(self, reason):
        self.failure = reason

    def call_model(self, *, messages, model, reasoning_effort, session_id, binding, schema=None):
        body = json.loads(messages[1]["content"])
        site = binding["site"]
        self.rows.append((binding, body))
        output = {
            STANDUP: "I will review the replay log after the standup.",
            RETRO: RETRO_TEXT if body["work_state"].get("role") == "Scrum Master" else
            "- Verify the log.\n- Ask the on-call engineer.\n- Preserve unknowns.",
            MONITOR: FAULT,
            DIAGNOSIS: DIAGNOSIS_TEXT,
            INCIDENT_JIRA: "Buffered readings are delayed. Compare replay order against the queue log before closing.",
            LIAISON: NO_EXTERNAL_STATEMENT + " I will request a timestamped report.",
        }[site]
        return {"output_text": output, "response_id": session_id}


@unittest.skipUnless(SOURCE is not None and SOURCE.is_dir() and importlib.util.find_spec("crewai"),
                     "Requires the pinned OrgForge tree and CrewAI environment")
class NativeCeremonyTests(unittest.TestCase):
    def test_all_six_reviewed_factories_run_through_native_ceremony_and_incident_methods(self):
        import yaml
        from account_runtime import crew_adapter
        from shared_genesis import native_flow

        scenario = yaml.safe_load(SCENARIO.read_bytes())
        roster = study_roster(scenario, calendar(scenario), file_sha(SCENARIO))
        staff = {row["agent"]: row for row in roster["employees"]}

        def restore(*, bound_agent_id, simulation_day, session_id):
            row = staff[bound_agent_id]
            return {"relationship": "REPRESENTS", "session_id": session_id,
                    "identity": {"agent_id": bound_agent_id, "owner": row["name"], "owner_id": row["owner"],
                                 "assignment_id": row["assignment"], "team_id": row["team"],
                                 "day": simulation_day, "date": DATE}}

        admission = NativeAdmission(roster, pbc_restore=restore, source_provider=lambda _: (),
                                    plans=business_plans(routes()))
        scheduler = SchedulerRuntime(admission, SimpleNamespace(admission=admission), source_snapshot=lambda _: ())
        recorder = Recorder()
        runtime = BusinessRuntime(scheduler, scheduler, recorder, routes())
        original = Path.cwd()
        # Keep CrewAI extension imports outside the patched native module table.
        import crewai  # noqa: F401

        with TemporaryDirectory(prefix="native-ceremony-") as scratch, patch.dict(sys.modules), \
                patch.object(sys, "path", list(sys.path)):
            root = Path(scratch)
            staged = root / "src"
            shutil.copytree(SOURCE, staged, ignore=shutil.ignore_patterns("__pycache__"))
            scenario["simulation"]["output_dir"] = str(root / "export")
            (root / "config").mkdir()
            (root / "export").mkdir()
            (root / "config" / "config.yaml").write_text(yaml.safe_dump(scenario))
            overlay = stage_actor_overlay(staged, scratch_root=root)
            patch_business(staged, routes(), {"flow.py": overlay["overlay_sha256"]["flow.py"]})
            for name in ("flow", "config_loader", "agent_factory", "day_planner", "normal_day"):
                sys.modules.pop(name, None)
            try:
                flow = native_flow(root, crew_adapter(runtime, runtime))
                runtime.install(flow)
                sim, outputs = self.native_simulation(flow)
                rng_state = random.getstate()
                try:
                    random.seed(21)
                    with scheduler.day_scope(sim, 1, DATE, cutoff=DATE + "T20:00:00-03:00"):
                        sim._handle_standup()
                        sim._handle_retrospective()
                        sim._handle_incident()
                finally:
                    random.setstate(rng_state)
            finally:
                os.chdir(original)
        self.assertIsNone(recorder.failure)
        counts = Counter(binding["site"] for binding, _ in recorder.rows)
        self.assertEqual(counts, {STANDUP: 8, RETRO: 3, MONITOR: 1, DIAGNOSIS: 1, INCIDENT_JIRA: 1, LIAISON: 1})
        self.assertNotIn(OPAQUE, str(recorder.rows))
        self.assertEqual(len({binding["admission"]["admitted_prompt_sha256"] for binding, _ in recorder.rows}), 15)
        self.assertTrue(all(binding["work"] == "native:" + binding["site"] for binding, _ in recorder.rows))
        retro = [body["work_state"] for binding, body in recorder.rows if binding["site"] == RETRO]
        self.assertEqual([row["role"] for row in retro], ["Scrum Master", "Engineering Lead", "Scrum Master"])
        self.assertEqual([row["predecessor_status"] for row in retro], ["none", "meeting_after_actor_cutoff", "admitted"])
        self.assertEqual(retro[-1]["predecessor"]["role"], "Engineering Lead")
        incident = {binding["site"]: body["work_state"] for binding, body in recorder.rows
                    if binding["site"] in {MONITOR, DIAGNOSIS, INCIDENT_JIRA, LIAISON}}
        self.assertEqual(incident[DIAGNOSIS]["synthetic_fault"]["content"], FAULT)
        self.assertEqual(incident[INCIDENT_JIRA]["simulated_diagnosis"]["diagnosis"], DIAGNOSIS_TEXT)
        self.assertEqual(incident[LIAISON]["incident_source"]["id"], incident[INCIDENT_JIRA]["incident"])
        self.assertTrue(all(body["context"]["cutoff"] == body["work_state"]["opened_at"]
                            for binding, body in recorder.rows if binding["site"] in {DIAGNOSIS, INCIDENT_JIRA}))
        self.assertIn("retrospective", [event.type for event in outputs["events"]])
        self.assertIn("incident_opened", [event.type for event in outputs["events"]])
        self.assertEqual(len(outputs["jira"]), 1)
        self.assertIn("Compare replay order against the queue log", outputs["jira"][0]["description"])
        self.assertTrue(any(message["text"].startswith(NO_EXTERNAL_STATEMENT) for message in outputs["slack"]))

    def native_simulation(self, flow):
        outputs = {"slack": [], "events": [], "jira": []}
        by_id = {}

        def slack(channel, messages, **kwargs):
            outputs["slack"].extend(messages)
            return "fixture/" + channel, "thread-" + channel

        def save_ticket(row):
            by_id[row["id"]] = row
            outputs["jira"].append(row)

        sim = object.__new__(flow.OrgForgeSimulation)
        sim.state = SimpleNamespace(day=1, current_date=datetime.fromisoformat(DATE), sprint=flow.SprintState(),
                                    actor_cursors={}, system_health=84, team_morale=0.64, daily_theme="Check replay.",
                                    daily_incidents_opened=0, daily_external_contacts=0, active_incidents=[],
                                    org_day_plan=SimpleNamespace(dept_plans={}, sprint_contexts={}))
        sim._clock = flow.SimClock(sim.state)
        sim._clock.reset_to_business_start(flow.ALL_NAMES)
        empty_collection = SimpleNamespace(find=lambda *args, **kwargs: ())
        sim._mem = SimpleNamespace(
            _artifacts=empty_collection, _jira=empty_collection,
            context_for_person=lambda **_: OPAQUE, context_for_retrospective=lambda **_: OPAQUE,
            context_for_incident=lambda **_: OPAQUE, tech_stack_for_prompt=lambda: OPAQUE,
            previous_day_context=lambda _: OPAQUE, get_tech_stack=lambda: {"message_queue": "HarborQueue"},
            get_event_log=lambda: (), log_slack_messages=slack, log_event=outputs["events"].append,
            upsert_ticket=save_ticket, get_ticket=lambda key, **_: by_id.get(key),
        )
        sim._registry = flow.ArtifactRegistry(sim._mem)
        sim._threat = SimpleNamespace(inject_slack=lambda messages, **_: messages)
        sim._day_planner = SimpleNamespace(_extract_cross_signals=lambda *a, **kw: {})
        sim._lifecycle = SimpleNamespace(scan_for_knowledge_gaps=lambda **_: [])
        sim._recurrence_detector = SimpleNamespace(find_prior_incident=lambda *args: None)
        sim._crm = SimpleNamespace(handle_incident_opened=lambda **kw: None)
        sim.graph_dynamics = SimpleNamespace(
            crm_aware_escalation_chain=lambda **_: SimpleNamespace(chain=[("Imani", "on call")]),
            escalation_narrative=lambda _: OPAQUE, apply_incident_stress=lambda _: None,
            record_incident_collaboration=lambda _: None,
            relevant_external_contacts=lambda **_: [{"name": "Maren Voss", "org": "HarborQueue",
                                                      "internal_liaison": "Engineering_Backend"}],
        )
        sim.social_graph = flow.nx.DiGraph()
        sim._get_next_on_call = lambda _: "Imani"
        sim._select_domain_expert = lambda *a, **kw: "Sora"
        sim._store_and_count = lambda **_: None
        sim._record_daily_actor = lambda *a: None
        sim._record_daily_event = lambda _: None
        sim._close_sprint = lambda: None
        self.enterContext(patch.object(flow.persona_utils, "get_voice_card", return_value=OPAQUE))
        return sim, outputs


if __name__ == "__main__":
    unittest.main()
