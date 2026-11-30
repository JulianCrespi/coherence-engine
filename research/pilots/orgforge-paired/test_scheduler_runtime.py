"""Exercise staged native planner bindings with a transport recorder."""

from contextlib import contextmanager
from datetime import datetime
import importlib.util
import json
from os import environ
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import get_ident
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from native_actor import AdmissionDenied, InstructionPlan, NativeAdmission, Record, register_factory_agent, stage_actor_overlay
from planner_renderers import COORDINATOR_SITE, DEPARTMENT_SITE, PlannerDispatch, SourceRef, load_planner_templates
from scheduler_runtime import (
    COORDINATOR_ID, COORDINATOR_WORK, THEME_SITE, THEME_WORK, PlannerSources,
    SchedulerAbort, SchedulerRuntime, department_work, reviewed_plans,
)
from study import calendar, file_sha, study_roster


from native_actor import configured_native_source

SOURCE = configured_native_source()
SCENARIO = Path(__file__).parent.parent / "orgforge-four-weeks" / "scenario.yaml"
DATE = "2026-11-02"
START = datetime.fromisoformat(DATE + "T09:00:00-03:00")
LATE = datetime.fromisoformat(DATE + "T09:30:00-03:00")
CUTOFF = datetime.fromisoformat(DATE + "T18:30:00-03:00")
OPAQUE = "OPAQUE CRM AND HISTORY SENTINEL"
HAS_NATIVE = SOURCE is not None and SOURCE.is_dir() and importlib.util.find_spec("crewai") is not None


class FixtureAgent:
    pass


class SchedulerContextTests(unittest.TestCase):
    def test_generic_work_scope_clears_after_success_and_rejects_unbound_call(self):
        site = "normal_day.py:1596"
        admission = NativeAdmission(
            {"company": "Aster Harbor Instruments", "calendar": [DATE], "employees": []},
            pbc_restore=None,
            source_provider=lambda _: (),
            plans={"conversation": InstructionPlan(site, "simulation", "conversation", "Admitted task")},
        )
        runtime = SchedulerRuntime(admission, SimpleNamespace(admission=admission),
                                   source_snapshot=lambda _: PlannerSources())
        simulation = SimpleNamespace(_clock=SimpleNamespace(now=lambda _: START))
        with runtime.day_scope(simulation, 1, DATE, cutoff=CUTOFF):
            with runtime.bind_call("conversation"):
                actor = register_factory_agent(FixtureAgent(), site, "async_conversation")
                principal, payload, _ = runtime.prepare_call([{"role": "user", "content": OPAQUE}], actor)
                self.assertEqual(principal.work_id, "conversation")
                self.assertEqual(principal.cutoff, START)
                self.assertNotIn(OPAQUE, str(payload))
        with self.assertRaisesRegex(SchedulerAbort, "No reviewed scheduler binding"):
            with runtime.day_scope(simulation, 1, DATE, cutoff=CUTOFF):
                with self.assertRaisesRegex(SchedulerAbort, "No reviewed scheduler binding"):
                    runtime.prepare_call([], actor)
        with self.assertRaisesRegex(SchedulerAbort, "No reviewed scheduler binding"):
            runtime.prepare_call([], actor)


@unittest.skipUnless(HAS_NATIVE, "Requires pinned OrgForge source and the CrewAI environment")
class NativePlannerSchedulerTests(unittest.TestCase):
    @contextmanager
    def native_module(self, scenario):
        import yaml

        with TemporaryDirectory(prefix="aster-harbor-scheduler-native-") as scratch:
            root = Path(scratch)
            src = root / "src"
            shutil.copytree(SOURCE, src, ignore=shutil.ignore_patterns("__pycache__"))
            stage_actor_overlay(src, scratch_root=root)
            (root / "config").mkdir()
            (root / "config" / "config.yaml").write_text(yaml.safe_dump(scenario))
            with patch.dict(sys.modules):
                for name in ("day_planner", "config_loader", "agent_factory", "planner_models"):
                    sys.modules.pop(name, None)
                sys.modules["flow"] = SimpleNamespace(PERSONAS=scenario["personas"], DEFAULT_PERSONA={})
                sys.path.insert(0, str(src))
                try:
                    import day_planner
                    from planner_models import OrgDayPlan, SprintContext

                    yield day_planner, OrgDayPlan, SprintContext
                finally:
                    sys.path.remove(str(src))

    def fixture(self, deny=None, malformed_department=None):
        import yaml
        from crewai.llms.base_llm import BaseLLM

        scenario = yaml.safe_load(SCENARIO.read_text())
        roster = study_roster(scenario, calendar(scenario), file_sha(SCENARIO))
        by_name = {row["name"]: row for row in roster["employees"] if row["from_day"] == 1}
        templates = load_planner_templates(SOURCE)
        plans = reviewed_plans(templates, scenario)
        plans[THEME_WORK] = InstructionPlan(THEME_SITE, "simulation", THEME_WORK, "One named theme")
        records = [
            Record(f"prior-{department}", "v1", "SCOPED-" + department, "work", department_work(department),
                   START, START, frozenset({by_name[lead]["assignment"]}))
            for department, lead in scenario["leads"].items()
        ]
        records.extend((
            Record("engineer-foreign", "v1", "FOREIGN", "work", department_work("Sales_Marketing"),
                   START, START, frozenset({by_name["Imani"]["assignment"]})),
            Record("sales-future", "v1", "FUTURE", "work", department_work("Sales_Marketing"),
                   LATE, LATE, frozenset({by_name["Teo"]["assignment"]})),
        ))
        requests, seen, model_calls, department_log, publications = [], [], [], [], []
        def pbc_restore(**call):
            employee = next(row for row in by_name.values() if row["agent"] == call["bound_agent_id"])
            return {"session_id": call["session_id"], "relationship": "REPRESENTS",
                    "identity": {"agent_id": employee["agent"], "owner_id": employee["owner"],
                                 "owner": employee["name"], "assignment_id": employee["assignment"],
                                 "team_id": employee["team"], "day": 1, "date": DATE}}

        def source_snapshot(request):
            requests.append((request, get_ident()))
            if request.site != DEPARTMENT_SITE:
                if request.site == COORDINATOR_SITE:
                    return PlannerSources(tuple(SourceRef("department_plan", f"plan-{dept}", "v1")
                                                for dept in request.completed_departments))
                return PlannerSources()
            if request.department == "Sales_Marketing" and deny:
                return PlannerSources((SourceRef("history", deny, "v1"),))
            return PlannerSources((SourceRef("history", f"prior-{request.department}", "v1"),))

        def record_plan(**row):
            department_log.append(row["dept"])

        def publish(output):
            publications.append(output)
            request = output.request
            if request.site == DEPARTMENT_SITE:
                stamp = request.stamp.recorded_at
                records.append(Record(f"plan-{request.department}", "v1", output.output_json, "work",
                                      COORDINATOR_WORK, stamp, stamp, frozenset({COORDINATOR_ID})))

        def render_theme(messages, agent, facts, *, plan_id):
            self.assertEqual(facts.actor, scenario["org_chart"]["CEO"][0])
            self.assertEqual(facts.stamp.day, 1)
            return admission.prepare_call(messages, agent, plan_id=plan_id,
                                          refs=tuple(ref.reference for ref in facts.sources))

        admission = NativeAdmission(roster, pbc_restore=pbc_restore, source_provider=lambda _: tuple(records),
                                     plans=plans)
        runtime = SchedulerRuntime(admission, PlannerDispatch(admission, templates, scenario),
                                   source_snapshot=source_snapshot, theme_renderer=render_theme, publish=publish)

        class Recorder(BaseLLM):
            def supports_function_calling(self):
                return False

            def call(self, messages, from_agent=None, **kwargs):
                principal, payload, receipt = runtime.prepare_call(messages, from_agent)
                seen.append((principal, str(messages), json.loads(payload[-1]["content"]), receipt, get_ident()))
                model_calls.append(principal.site)
                if principal.site == THEME_SITE:
                    response = "Review dispatch source versions."
                elif principal.site == COORDINATOR_SITE:
                    response = json.dumps({"collision": None})
                else:
                    department = principal.team.removeprefix("department:")
                    if department == malformed_department:
                        return "Thought: Ready.\nFinal Answer: []"
                    members = [row["name"] for row in by_name.values() if row["team"] == principal.team]
                    response = json.dumps({
                        "dept_theme": f"Scoped agenda for {department}",
                        "engineer_plans": [{"name": member, "focus_note": "Review evidence", "agenda": [
                            {"activity_type": "deep_work", "description": "Review receipts", "estimated_hrs": 2}]}
                            for member in members],
                    })
                return "Thought: Ready.\nFinal Answer: " + response

        active_names = list(by_name)
        state = SimpleNamespace(day=1, current_date=START, team_morale=0.56, system_health=84,
                                active_incidents=[], persona_stress={name: 30 for name in active_names})
        clock = SimpleNamespace(now=lambda _: START.replace(tzinfo=None))
        mem = SimpleNamespace(
            _db={"sim_config": SimpleNamespace(find_one=lambda _: None)},
            previous_day_context=lambda _: OPAQUE, get_event_log=lambda *a, **kw: [],
            get_recent_day_summaries=lambda **kw: [], log_dept_plan=record_plan, log_event=lambda _: None,
            get_author_domain_tokens=lambda _: set(), persona_history=lambda *_a, **_kw: [],
        )
        graph = SimpleNamespace(_stress=state.persona_stress, stress_tone_hint=lambda _: "")
        return SimpleNamespace(scenario=scenario, state=state, runtime=runtime, clock=clock, mem=mem,
                               graph=graph, recorder=Recorder(model="offline-scheduler-recorder"),
                               seen=seen, model_calls=model_calls, requests=requests, department_log=department_log,
                               publications=publications)

    def run_native_day(self, fixture):
        main_thread = get_ident()
        with self.native_module(fixture.scenario) as (module, plan_type, sprint_type):
            fixture.runtime.install(module)
            with self.assertRaisesRegex(AdmissionDenied, "staged and unbound"):
                fixture.runtime.install(module)
            planner = module.DayPlannerOrchestrator(fixture.scenario, fixture.recorder, fixture.recorder,
                                                    fixture.clock)
            planner._ticket_assigner = SimpleNamespace(build=lambda state, members, **kw:
                sprint_type({}, [], [], {name: 6 for name in members}, []))
            simulation = SimpleNamespace(_clock=fixture.clock)
            with fixture.runtime.day_scope(simulation, 1, DATE, cutoff=CUTOFF):
                result = planner.plan(fixture.state, fixture.mem, fixture.graph, fixture.clock, crm_summary=OPAQUE)
        self.assertIsInstance(result, plan_type)
        return result, main_thread

    def test_real_native_fanout_keeps_work_identity_clock_and_approved_versions(self):
        fixture = self.fixture()
        result, main_thread = self.run_native_day(fixture)
        self.assertEqual(set(result.dept_plans), set(fixture.scenario["leads"]))
        self.assertEqual(fixture.model_calls.count(THEME_SITE), 1)
        self.assertEqual(fixture.model_calls.count(DEPARTMENT_SITE), len(result.dept_plans))
        self.assertEqual(fixture.model_calls.count(COORDINATOR_SITE), 1)
        self.assertEqual(len(fixture.seen), len({row[0].session_id for row in fixture.seen}))
        for principal, legacy, payload, receipt, _ in fixture.seen:
            self.assertIn(OPAQUE, legacy)
            self.assertNotIn(OPAQUE, str(payload))
            self.assertEqual(principal.cutoff, START)
            if principal.site == DEPARTMENT_SITE:
                department = principal.team.removeprefix("department:")
                self.assertEqual(principal.work_id, department_work(department))
                self.assertEqual(receipt["source_versions"], [(f"prior-{department}", "v1")])
                self.assertEqual(payload["evidence"][0]["content"], "SCOPED-" + department)
            elif principal.site == COORDINATOR_SITE:
                self.assertEqual({version[0] for version in receipt["source_versions"]},
                                 {f"plan-{department}" for department in result.dept_plans})
        self.assertEqual(set(fixture.department_log), set(result.dept_plans))
        sales_worker, = [worker for request, worker in fixture.requests if request.department == "Sales_Marketing"]
        coordinator_worker, = [worker for request, worker in fixture.requests if request.site == COORDINATOR_SITE]
        self.assertNotEqual(sales_worker, main_thread)
        self.assertEqual(coordinator_worker, main_thread)
        self.assertEqual(len(fixture.publications), len(result.dept_plans) + 1)
        receipt_by_call = {principal.session_id: receipt for principal, _, _, receipt, _ in fixture.seen}
        for output in fixture.publications:
            self.assertEqual(output.admitted_prompt_sha256,
                             receipt_by_call[output.principal.session_id]["admitted_prompt_sha256"])
            self.assertEqual(output.request.stamp.recorded_at, START)
            self.assertNotIn(OPAQUE, output.output_json)
            if output.request.site == DEPARTMENT_SITE:
                self.assertEqual(json.loads(output.output_json)["theme"],
                                 result.dept_plans[output.request.department].theme)

    def test_future_and_foreign_records_abort_native_worker_before_fallback(self):
        for record_id in ("engineer-foreign", "sales-future"):
            with self.subTest(record_id=record_id):
                fixture = self.fixture(deny=record_id)
                with self.assertRaisesRegex(SchedulerAbort, "outside the shared grant and cutoff"):
                    self.run_native_day(fixture)
                self.assertNotIn(COORDINATOR_SITE, fixture.model_calls)
                self.assertNotIn("Sales_Marketing", fixture.department_log)
                self.assertEqual(fixture.requests[-1][0].department, "Sales_Marketing")
                self.assertFalse(any(output.request.department == "Sales_Marketing"
                                     for output in fixture.publications))

    def test_native_fallback_after_unparseable_model_output_cannot_log_or_publish(self):
        fixture = self.fixture(malformed_department="Sales_Marketing")
        with self.assertRaisesRegex(SchedulerAbort, "Sales_Marketing planner reached its invalid-output fallback"):
            self.run_native_day(fixture)
        self.assertEqual(fixture.seen[-1][0].work_id, department_work("Sales_Marketing"))
        self.assertNotIn(COORDINATOR_SITE, fixture.model_calls)
        self.assertNotIn("Sales_Marketing", fixture.department_log)
        self.assertFalse(any(output.request.department == "Sales_Marketing" for output in fixture.publications))


if __name__ == "__main__":
    unittest.main(verbosity=2)
