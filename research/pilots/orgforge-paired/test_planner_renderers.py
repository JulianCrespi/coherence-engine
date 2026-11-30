"""Test scoped planner dispatch and both native response shapes offline."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from native_actor import AdmissionDenied, NativeAdmission, Record, register_factory_agent, stage_actor_overlay
from planner_renderers import (
    COORDINATOR_SITE, DEPARTMENT_SITE, CoordinatorFacts, CoordinatorTeam,
    DepartmentFacts, PlannerDispatch, PlannerStamp, ReviewAssignment, SourceRef,
    TeamMember, load_planner_templates, planner_plan,
)


from native_actor import configured_native_source

SOURCE = configured_native_source()
DAY = "2026-11-02"
STAMP = datetime.fromisoformat(DAY + "T09:00:00-03:00")
ASSIGNMENT = "assignment:aster-harbor:teo:1"
COORDINATOR_ID = "service:orgforge:org_coordinator"
DEPT_WORK = "planner:department:sales"
ORG_WORK = "planner:org"
OPAQUE = "OPAQUE-CRM-HISTORY-MUST-NOT-REACH-PROVIDER"
DEPARTMENT = "Sales_Marketing"
AGENT = "agent:aster-harbor:teo"

ROSTER = {
    "company": "Aster Harbor Instruments",
    "calendar": [DAY],
    "employees": [
        {"name": "Teo", "agent": AGENT, "owner": "person:Teo", "assignment": ASSIGNMENT,
         "role": "Commercial Lead", "team": "department:Sales_Marketing", "from_day": 1, "until_day": 21},
        {"name": "Ava", "agent": "agent:aster-harbor:ava", "owner": "person:Ava",
         "assignment": "assignment:aster-harbor:ava:1", "role": "Customer Account Lead",
         "team": "department:Sales_Marketing", "from_day": 1, "until_day": 13},
        {"name": "Inez", "agent": "agent:aster-harbor:inez", "owner": "person:Inez",
         "assignment": "assignment:aster-harbor:inez:1", "role": "People Operations Lead",
         "team": "department:HR_Ops", "from_day": 1, "until_day": 21},
    ],
}
SCENARIO = {
    "simulation": {"company_name": "Aster Harbor Instruments", "company_description": "maintains Tideglass"},
    "leads": {DEPARTMENT: "Teo", "HR_Ops": "Inez"},
    "personas": {"Teo": {"style": "separates time and decisions", "role": "Commercial Lead"}},
    "org_lifecycle": {"scheduled_hires": []},
}


class FixtureAgent:
    pass


def startup(**request):
    return {"session_id": request["session_id"], "relationship": "REPRESENTS",
            "identity": {"agent_id": AGENT, "owner": "Teo", "owner_id": "person:Teo",
                         "assignment_id": ASSIGNMENT, "team_id": "department:" + DEPARTMENT,
                         "day": 1, "date": DAY}}


@unittest.skipUnless(SOURCE is not None and SOURCE.exists(), "Requires pinned OrgForge source")
class PlannerRendererTests(unittest.TestCase):
    def setUp(self):
        self.templates = load_planner_templates(SOURCE)
        self.stamp = PlannerStamp(1, DAY, STAMP, 84, 0.56)
        self.history = Record("AH-PRIOR", "v1", "Admitted dispatch history", "work", DEPT_WORK,
                              STAMP, STAMP, frozenset({ASSIGNMENT}))
        self.dept_plan = Record("AH-PLAN", "v1", "Scoped Sales plan for the day", "work", ORG_WORK,
                                STAMP, STAMP, frozenset({COORDINATOR_ID}))
        self.review = Record("AH-PR-9", "v3", json.dumps(
            {"ticket_id": "SALES-3", "pr_id": "PR-9", "reviewers": ["Ava"]}
        ), "work", DEPT_WORK, STAMP, STAMP, frozenset({ASSIGNMENT}))
        self.records = [self.history, self.dept_plan, self.review]
        self.admission = NativeAdmission(ROSTER, pbc_restore=startup,
            source_provider=lambda _: self.records,
            plans={"department": planner_plan(self.templates, DEPARTMENT_SITE, DEPT_WORK),
                   "coordinator": planner_plan(self.templates, COORDINATOR_SITE, ORG_WORK)},
        )
        self.dispatch = PlannerDispatch(self.admission, self.templates, SCENARIO)
        self.department = DepartmentFacts(
            self.stamp, DEPARTMENT, "Teo",
            (TeamMember("Teo", "Commercial Lead", ("dispatch wording",), 60, 5.5),
             TeamMember("Ava", "Customer Account Lead", ("customer records",), 44, 6)),
            False, (("SALES-1", "Teo"), ("SALES-3", "Teo")), ("SALES-2",), (),
            (SourceRef("history", *self.history.reference),),
        )
        self.coordinator = CoordinatorFacts(
            self.stamp, (CoordinatorTeam(DEPARTMENT, "Teo", ("Teo", "Ava"), 60, 52),
                         CoordinatorTeam("HR_Ops", "Inez", ("Inez",), 32, 32)),
            (SourceRef("department_plan", *self.dept_plan.reference),),
        )
        self.old = [{"role": "user", "content": OPAQUE}]

    @contextmanager
    def scope(self, work):
        with self.admission.activation(), self.admission.simulation_clock(1, STAMP), self.admission.work_scope(work):
            yield

    def test_admits_only_typed_department_facts_and_granted_versions(self):
        ref = SourceRef("review", *self.review.reference)
        facts = replace(self.department, in_review=(ReviewAssignment("SALES-3", "PR-9", ("Ava",), ref),),
                        sources=(*self.department.sources, ref))
        with self.scope(DEPT_WORK):
            agent = register_factory_agent(FixtureAgent(), DEPARTMENT_SITE, "Teo")
            principal, prompt, receipt = self.dispatch.prepare_call(self.old, agent, facts, plan_id="department")
        payload = json.loads(prompt[1]["content"])
        self.assertEqual(principal.assignment, ASSIGNMENT)
        self.assertIn("NON-ENGINEERING TEAMS", payload["task"])
        for token in ('"engineer_plans"', "Teo: 5.5h", "[SALES-1] → Teo",
                      "[SALES-2]", "SALES-3] → PR-9", "AH-PR-9@v3", "AH-PRIOR@v1"):
            self.assertIn(token, payload["task"])
        self.assertEqual(payload["persona"]["style"], "separates time and decisions")
        self.assertNotIn(OPAQUE, str(prompt))
        self.assertNotIn("Scoped Sales plan", str(prompt))
        self.assertEqual(receipt["source_versions"], [self.history.reference, self.review.reference])

    def test_denies_future_wrong_grant_forged_record_and_wrong_work(self):
        future = replace(self.history, version="future", recorded_at=STAMP.replace(minute=1))
        private = replace(self.history, version="private", audience=frozenset({COORDINATOR_ID}))
        wrong_work = replace(self.history, version="wrong-work", work_id=ORG_WORK)
        self.records.extend([future, private, wrong_work])
        with self.scope(DEPT_WORK):
            agent = register_factory_agent(FixtureAgent(), DEPARTMENT_SITE, "Teo")
            for bad in (future, private, wrong_work):
                with self.assertRaisesRegex(AdmissionDenied, "outside the shared grant"):
                    self.dispatch.prepare_call(self.old, agent, replace(
                        self.department, sources=(SourceRef("history", *bad.reference),)), plan_id="department")
            with self.assertRaisesRegex(AdmissionDenied, "Missing typed native planner facts"):
                self.dispatch.prepare_call(self.old, agent, {"sprint_history": OPAQUE}, plan_id="department")
            with self.assertRaisesRegex(AdmissionDenied, "snapshot is outside"):
                self.dispatch.prepare_call(self.old, agent, replace(
                    self.department, stamp=replace(self.stamp, recorded_at=future.recorded_at)), plan_id="department")
            with self.assertRaisesRegex(AdmissionDenied, "Department roster differs"):
                self.dispatch.prepare_call(self.old, agent, replace(
                    self.department, members=self.department.members[:1]), plan_id="department")
            wrong = replace(self.review, content='{"pr_id":"PR-UNRELATED"}')
            self.records[self.records.index(self.review)] = wrong
            ref = SourceRef("review", *self.review.reference)
            with self.assertRaisesRegex(AdmissionDenied, "differs from the scoped source"):
                self.dispatch.prepare_call(self.old, agent, replace(self.department,
                    sources=(ref,), in_review=(ReviewAssignment("SALES-3", "PR-9", ("Ava",), ref),)),
                    plan_id="department")
            with self.assertRaisesRegex(AdmissionDenied, "rules differ"):
                drifted = replace(self.templates, department="Unreviewed template replacement")
                PlannerDispatch(self.admission, drifted, SCENARIO).prepare_call(
                    self.old, agent, self.department, plan_id="department")

    def test_coordinator_retains_native_json_without_employee_source(self):
        with self.scope(ORG_WORK):
            agent = register_factory_agent(FixtureAgent(), COORDINATOR_SITE, "org_coordinator")
            principal, prompt, receipt = self.dispatch.prepare_call(
                self.old, agent, self.coordinator, plan_id="coordinator")
            self.assertEqual(principal.principal_id, COORDINATOR_ID)
            text = json.loads(prompt[1]["content"])["task"]
            self.assertIn('"collision": null', text)
            self.assertIn('"artifact_hint"', text)
            self.assertIn("AH-PLAN@v1", text)
            self.assertNotIn("Admitted dispatch history", str(prompt))
            self.assertNotIn(OPAQUE, str(prompt))
            self.assertEqual(receipt["source_versions"], [self.dept_plan.reference])

    @unittest.skipUnless(importlib.util.find_spec("crewai"), "Requires pinned native CrewAI")
    def test_staged_native_planners_consume_their_real_response_contracts(self):
        import yaml
        from crewai.llms.base_llm import BaseLLM

        dispatch = self.dispatch
        seen = []

        class Recorder(BaseLLM):
            route: str

            def supports_function_calling(self):
                return False

            def call(self, messages, from_agent=None, **kwargs):
                facts, plan = {
                    "department": (case.department, "department"),
                    "collision": (case.coordinator, "coordinator"),
                    "quiet": (case.coordinator, "coordinator"),
                }[self.route]
                _, packet, _ = dispatch.prepare_call(messages, from_agent, facts, plan_id=plan)
                seen.append((self.route, str(messages), str(packet)))
                response = {
                    "department": {"dept_theme": "Review dispatch evidence", "planner_reasoning": "Review the clocks.",
                                   "engineer_plans": [
                                       {"name": "Teo", "focus_note": "Prepare dispatch review",
                                        "agenda": [{"activity_type": "ticket_progress", "description": "Review wording",
                                                    "estimated_hrs": 2, "related_id": "SALES-1"}]},
                                       {"name": "Ava", "focus_note": "Document source clocks",
                                        "agenda": [{"activity_type": "deep_work", "description": "Review receipts",
                                                    "estimated_hrs": 2}]}]},
                    "collision": {"collision": {"event_type": "leadership_sync", "actors": ["Teo", "Inez"],
                                                "rationale": "Align handoff timing.", "priority": 2,
                                                "facts_hint": {"tension_level": "medium"}, "artifact_hint": "slack"}},
                    "quiet": {"collision": None},
                }[self.route]
                return "Thought: Ready.\nFinal Answer: " + json.dumps(response)

        case = self
        inherited = Path(__file__).parent.parent / "orgforge-four-weeks" / "scenario.yaml"
        config = yaml.safe_load(inherited.read_text())
        with TemporaryDirectory(prefix="aster-harbor-planner-native-") as tmp:
            root = Path(tmp)
            src = root / "src"
            shutil.copytree(SOURCE, src, ignore=shutil.ignore_patterns("__pycache__"))
            stage_actor_overlay(src, scratch_root=root)
            (root / "config").mkdir()
            (root / "config" / "config.yaml").write_text(yaml.safe_dump(config))
            sys.path.insert(0, str(src))
            try:
                import day_planner
                from planner_models import DepartmentDayPlan, OrgDayPlan, SprintContext

                clock = SimpleNamespace(now=lambda _: STAMP)
                native_log = []
                mem = SimpleNamespace(
                    get_event_log=lambda: [], log_dept_plan=lambda **row: native_log.append(row),
                    log_event=lambda _: None, get_author_domain_tokens=lambda _: set(),
                    persona_history=lambda *_a, **_kw: [],
                )
                graph = SimpleNamespace(_stress={"Teo": 60, "Ava": 44}, stress_tone_hint=lambda _: "")
                state = SimpleNamespace(team_morale=0.56, system_health=84, active_incidents=[],
                                        persona_stress={"Teo": 60, "Ava": 44, "Inez": 32})
                scheduler = SprintContext(dict(self.department.owned_tickets),
                    list(self.department.available_tickets), [], {"Teo": 5.5, "Ava": 6}, [])
                dispatch = PlannerDispatch(self.admission, self.templates, config)
                self.department = dispatch.department_facts(
                    stamp=self.stamp, department=DEPARTMENT, active_members=("Teo", "Ava"),
                    stress=graph._stress, sprint_context=scheduler, sources=self.department.sources,
                )
                dept = day_planner.DepartmentPlanner(DEPARTMENT, ["Teo", "Ava"], config,
                    Recorder(model="offline-recorder", route="department"), clock)
                with self.scope(DEPT_WORK):
                    plan = dept.plan("Tideglass review", 1, DAY, state, mem, graph, [],
                                     sprint_context=scheduler, crm_summary=OPAQUE)
                self.assertIsInstance(plan, DepartmentDayPlan)
                self.assertEqual(plan.engineer_plans[0].agenda[0].related_id, "SALES-1")
                self.assertEqual(native_log[0]["theme"], "Review dispatch evidence")
                for route in ("collision", "quiet"):
                    coordinator = day_planner.OrgCoordinator(config, Recorder(model="offline-recorder", route=route))
                    with self.scope(ORG_WORK):
                        output = coordinator.coordinate({DEPARTMENT: plan}, state, 1, DAY, "Tideglass", crm_context=OPAQUE)
                    self.assertIsInstance(output, OrgDayPlan)
                    self.assertEqual(len(output.collision_events), route == "collision")
                    if output.collision_events:
                        self.assertEqual(output.collision_events[0].actors, ["Teo", "Inez"])
            finally:
                sys.path.remove(str(src))
        self.assertEqual([row[0] for row in seen], ["department", "collision", "quiet"])
        self.assertTrue(all(OPAQUE in legacy and OPAQUE not in scoped for _, legacy, scoped in seen))


if __name__ == "__main__":
    unittest.main(verbosity=2)
