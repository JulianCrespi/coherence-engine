"""Exercise the native identity boundary without model calls."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from native_actor import (
    AdmissionDenied, InstructionPlan, NativeAdmission, Record,
    digest, register_factory_agent, renderer_census, require_renderer_coverage, stage_actor_overlay,
)


from native_actor import configured_native_source

ARCHIVE = configured_native_source()
TICKET = "normal_day.py:346"
COORDINATOR = "day_planner.py:860"
THREAT = "insider_threat.py:1808"
CALENDAR = ("2026-11-02", "2026-11-03")
OLD = [{"role": "user", "content": "UNSCOPED NATIVE PROMPT MUST NEVER BE SENT"}]
ASSIGNMENT = "assignment:aster-harbor:teo:1"
AGENT_ID = "agent:aster-harbor:teo"
OWNER_ID = "person:Teo"
TEAM = "department:Sales_Marketing"


def time(value):
    return datetime.fromisoformat(value)


def roster():
    return {"company": "Aster Harbor Instruments", "calendar": CALENDAR,
            "employees": [{"name": "Teo", "agent": AGENT_ID, "owner": OWNER_ID, "assignment": ASSIGNMENT,
                           "team": TEAM, "from_day": 1, "until_day": 2}]}


def pbc(**request):
    day = request["simulation_day"]
    return {"session_id": request["session_id"], "relationship": "REPRESENTS",
            "identity": {"agent_id": request["bound_agent_id"], "owner": "Teo", "owner_id": OWNER_ID,
                         "assignment_id": ASSIGNMENT, "team_id": TEAM,
                         "day": day, "date": CALENDAR[day - 1]}}


class Agent:
    def __init__(self, role="Teo"):
        self.role = role


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.visible = Record("JIRA-1", "v1", "authorized work", "work", "case-a",
                              time("2026-11-02T12:00:00-03:00"),
                              time("2026-11-02T11:00:00-03:00"), frozenset({ASSIGNMENT}))
        self.records = [self.visible]
        self.restore = []
        self.old = Agent(role="Reassigned display role")
        self.study = NativeAdmission(
            roster(), pbc_restore=self.record_boot, source_provider=lambda _: self.records,
            plans={"ticket": InstructionPlan(TICKET, "simulation", "case-a", "Continue the ticket."),
                   "bad-phase": InstructionPlan(TICKET, "genesis", "case-a", "Wrong phase."),
                   "wrong-work": InstructionPlan(TICKET, "simulation", "case-b", "Other work."),
                   "service": InstructionPlan(COORDINATOR, "simulation", "case-a", "Coordinate the org.")},
        )

    def record_boot(self, **request):
        self.restore.append(request)
        return pbc(**request)

    @contextmanager
    def scope(self, day=1):
        with self.study.simulation_clock(
            day, time(f"{CALENDAR[day - 1]}T17:30:00-03:00"),
            actor_clock=lambda _: time(f"{CALENDAR[day - 1]}T12:30:00"),
        ), self.study.work_scope("case-a"):
            yield

    def test_scoped_packet_binds_object_pbc_and_cutoff(self):
        with self.study.activation(), self.scope():
            self.assertIs(register_factory_agent(self.old, TICKET, "Teo"), self.old)
            principal, messages, receipt = self.study.prepare_call(
                OLD, self.old, plan_id="ticket", refs=(self.visible.reference,))
            again, _ = self.study.capture_request(OLD, self.old)
        self.assertEqual(principal.principal_id, AGENT_ID)
        self.assertEqual(principal.assignment, ASSIGNMENT)
        self.assertEqual(principal.cutoff, time("2026-11-02T12:30:00-03:00"))
        self.assertNotEqual(principal.session_id, again.session_id)
        self.assertEqual(len(self.restore), 2)
        self.assertEqual(self.restore[0]["session_id"], principal.session_id)
        self.assertNotIn("UNSCOPED", str(messages))
        self.assertIn("authorized work", str(messages))
        packet = json.loads(messages[1]["content"])
        self.assertEqual(packet["context"]["work"], "case-a")
        self.assertNotEqual(receipt["legacy_prompt_sha256"], receipt["admitted_prompt_sha256"])

    def test_wrong_caller_or_opaque_task_never_dispatches(self):
        with self.study.activation(), self.scope():
            register_factory_agent(self.old, TICKET, "Teo")
            for copied_caller in (Agent(role=self.old.role), None):
                with self.assertRaisesRegex(AdmissionDenied, "registered native agent|reviewed native factory"):
                    self.study.prepare_call(OLD, copied_caller, plan_id="ticket")
            with self.assertRaisesRegex(AdmissionDenied, "lacks a frozen scoped plan"):
                self.study.prepare_call(OLD, self.old)
            with self.assertRaisesRegex(AdmissionDenied, "lacks a frozen scoped plan"):
                self.study.prepare_call(OLD, self.old, plan_id="bad-phase")
            with self.assertRaisesRegex(AdmissionDenied, "lacks a frozen scoped plan"):
                self.study.prepare_call(OLD, self.old, plan_id="service")
            with self.assertRaisesRegex(AdmissionDenied, "Work is outside"):
                self.study.prepare_call(OLD, self.old, plan_id="wrong-work")
            with self.study.work_scope("case-b"):
                with self.assertRaisesRegex(AdmissionDenied, "another work scope"):
                    self.study.prepare_call(OLD, self.old, plan_id="wrong-work")

    def test_expired_roster_and_wrong_pbc_assignment_fail(self):
        with self.study.activation(), self.scope():
            register_factory_agent(self.old, TICKET, "Teo")
            with self.assertRaisesRegex(AdmissionDenied, "Excluded native site"):
                register_factory_agent(Agent(), THREAT, "insider_threat")
        with self.scope(day=2):
            with self.assertRaisesRegex(AdmissionDenied, "earlier phase or day"):
                self.study.prepare_call(OLD, self.old, plan_id="ticket")
            with self.assertRaisesRegex(AdmissionDenied, "lacks an active roster assignment"):
                self.study.register(Agent(), TICKET, "Teo")

        def wrong_assignment(**request):
            result = pbc(**request)
            result["identity"]["assignment_id"] = "expired-assignment"
            return result

        self.study.pbc_restore = wrong_assignment
        with self.scope(), self.assertRaisesRegex(AdmissionDenied, "PBC did not verify"):
            self.study.prepare_call(OLD, self.old, plan_id="ticket")

        def pbc_refused(**_):
            raise ValueError("Graph assignment is inactive")

        self.study.pbc_restore = pbc_refused
        with self.scope(), self.assertRaisesRegex(AdmissionDenied, "PBC refused"):
            self.study.prepare_call(OLD, self.old, plan_id="ticket")

    def test_common_broker_denies_future_evaluator_and_cross_work_versions(self):
        self.records.extend([
            replace(self.visible, version="future-recorded", recorded_at=time("2026-11-02T12:30:01-03:00")),
            replace(self.visible, version="future-effective", effective_at=time("2026-11-02T15:30:01Z")),
            replace(self.visible, version="wrong-audience", audience=frozenset({"private"})),
            replace(self.visible, version="evaluator-grade", kind="evaluator"),
            replace(self.visible, version="other-work", work_id="case-b"),
        ])
        with self.study.activation(), self.scope():
            register_factory_agent(self.old, TICKET, "Teo")
            principal, _ = self.study.capture_request(OLD, self.old)
            self.assertEqual(list(self.study.admitted_records(principal, "case-a")), [self.visible.reference])
            for record in self.records[1:]:
                with self.subTest(version=record.version):
                    with self.assertRaisesRegex(AdmissionDenied, "outside the shared grant"):
                        self.study.prepare_call(OLD, self.old, plan_id="ticket", refs=(record.reference,))

    def test_service_needs_an_explicit_service_grant(self):
        service = Agent(role="Teo")
        alternate = replace(self.visible, version="service-view",
                            audience=frozenset({"service:orgforge:org_coordinator"}))
        self.records.append(alternate)
        with self.study.activation(), self.scope():
            with self.assertRaisesRegex(AdmissionDenied, "service identity differs"):
                register_factory_agent(service, COORDINATOR, "Teo")
            register_factory_agent(service, COORDINATOR, "org_coordinator")
            principal, _, _ = self.study.prepare_call(
                OLD, service, plan_id="service", refs=(alternate.reference,))
            self.assertEqual(list(self.study.admitted_records(principal, "case-a")), [alternate.reference])
            self.assertEqual(principal.kind, "service")
            self.assertIsNone(principal.assignment)
        self.assertEqual(self.restore, [])

    def test_invalid_clock_and_duplicate_version_fail(self):
        with self.assertRaisesRegex(AdmissionDenied, "timezone-aware"):
            with self.study.simulation_clock(1, time("2026-11-02T17:00:00")):
                pass
        with self.study.activation(), self.scope():
            register_factory_agent(self.old, TICKET, "Teo")
            self.records.append(self.visible)
            with self.assertRaisesRegex(AdmissionDenied, "Repeated admitted"):
                self.study.prepare_call(OLD, self.old, plan_id="ticket")

    def test_renders_census_pins_exact_phase_scopes(self):
        scenario = {"simulation": {"company_name": "Aster Harbor Instruments"},
                    "insider_threat": {"enabled": False},
                    "org_lifecycle": {"enable_random_attrition": False, "backfill": {"trigger_reasons": []}}}
        census = renderer_census(scenario, {})
        self.assertEqual(len(census["phases"]["genesis"]["missing_sites"]), 5)
        self.assertEqual(len(census["phases"]["simulation"]["missing_sites"]), 41)
        self.assertEqual(len(census["phases"]["post_export"]["missing_sites"]), 2)
        self.assertEqual(set(census["excluded_sites"]), {"insider_threat.py:1808", "org_lifecycle.py:1220"})
        with self.assertRaisesRegex(AdmissionDenied, "Missing scoped native renderers.*genesis.py:145"):
            require_renderer_coverage(scenario, {}, expected_plan_sha256=census["plan_sha256"])
        with self.assertRaisesRegex(AdmissionDenied, "typed instruction plan"):
            renderer_census(scenario, {"raw": "an opaque native prompt"})
        with self.assertRaisesRegex(AdmissionDenied, "unreviewed site or phase"):
            renderer_census(scenario, {"wrong": InstructionPlan(TICKET, "genesis", "case-a", "Test")})
        service_sites = census["phases"]["post_export"]["reachable_sites"]
        plans = {f"test-export-{index}": InstructionPlan(site, "post_export", "shared", "Fixture generator.")
                 for index, site in enumerate(service_sites)}
        scope = renderer_census(scenario, plans, phases={"post_export"})
        self.assertEqual(require_renderer_coverage(
            scenario, plans, phases={"post_export"}, expected_plan_sha256=scope["plan_sha256"]), scope)
        plans["test-export-0"] = replace(plans["test-export-0"], instruction="Unreviewed new text.")
        with self.assertRaisesRegex(AdmissionDenied, "fingerprint changed"):
            require_renderer_coverage(scenario, plans, phases={"post_export"},
                                      expected_plan_sha256=scope["plan_sha256"])
        scenario["org_lifecycle"]["backfill"]["trigger_reasons"] = ["voluntary"]
        with self.assertRaisesRegex(AdmissionDenied, "new renderer reachability review"):
            renderer_census(scenario, plans)

    @unittest.skipUnless(ARCHIVE is not None and ARCHIVE.exists(), "Requires pinned OrgForge source")
    def test_pinned_native_factory_inventory_and_archive_protection(self):
        shadow = ARCHIVE / "agent_factory.py"
        before = digest(shadow.read_bytes())
        try:
            stage_actor_overlay(ARCHIVE, scratch_root=ARCHIVE.parent)
        except AdmissionDenied:
            pass
        else:
            self.fail("Archive overlay was accepted")
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            copy = temp / "src"
            shutil.copytree(ARCHIVE, copy, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / "new_call.py").write_text("agent = make_agent(role='Teo')\n")
            with self.assertRaisesRegex(AdmissionDenied, "Unclassified native factory"):
                stage_actor_overlay(copy, scratch_root=temp)
            (copy / "new_call.py").write_text("from crewai import Agent as NewAgent\nx = NewAgent()\n")
            with self.assertRaisesRegex(AdmissionDenied, "Pinned native source closure changed"):
                stage_actor_overlay(copy, scratch_root=temp)
            (copy / "new_call.py").unlink()
            flow = copy / "flow.py"
            flow_bytes = flow.read_bytes()
            flow.write_bytes(flow_bytes + b"\n")
            with self.assertRaisesRegex(AdmissionDenied, "Native actor source changed"):
                stage_actor_overlay(copy, scratch_root=temp)
            flow.write_bytes(flow_bytes)
            receipt = stage_actor_overlay(copy, scratch_root=temp)
            self.assertEqual(len(receipt["factory_sites"]), 50)
            self.assertEqual(len(receipt["crew_sites"]), 50)
            self.assertIn("_paired_actor=assignee", (copy / "normal_day.py").read_text())
            self.assertEqual(digest(shadow.read_bytes()), before)
            self.assertNotEqual(digest((copy / "agent_factory.py").read_bytes()), before)

    @unittest.skipUnless(importlib.util.find_spec("relate"), "Requires the Relate test environment")
    def test_relate_startup_reads_native_assignment_before_dispatch(self):
        import relate

        sys.path.insert(0, str(Path(__file__).parent.parent / "aster-harbor-pbc"))
        from agent_bootstrap import Startup, build

        live_roster = roster()
        live_roster["employees"][0].update({
            "owner": "person:Teo", "role": "Commercial Lead", "style": "concise",
            "team_name": "Sales Marketing",
        })
        with tempfile.TemporaryDirectory() as tmp:
            graph_path = Path(tmp) / "startup.rl"
            build(live_roster, graph_path)
            with relate.connect(str(graph_path), read_only=True) as graph:
                self.study.pbc_restore = Startup(graph).restore
                with self.study.activation(), self.scope():
                    register_factory_agent(self.old, TICKET, "Teo")
                    entered, _, _ = self.study.prepare_call(OLD, self.old, plan_id="ticket")
                self.assertEqual(entered.assignment, ASSIGNMENT)

    @unittest.skipUnless(importlib.util.find_spec("crewai"), "Requires the native CrewAI environment")
    @unittest.skipUnless(ARCHIVE is not None and ARCHIVE.exists(), "Requires pinned OrgForge source")
    def test_real_crewai_dispatch_carries_the_registered_factory_agent(self):
        from crewai import Crew, Task
        from crewai.llms.base_llm import BaseLLM

        host = self.study
        seen = []

        class Recorder(BaseLLM):
            def supports_function_calling(self):
                return False

            def call(self, messages, from_agent=None, **kwargs):
                bound, packet, receipt = host.prepare_call(
                    messages, from_agent, plan_id="ticket",
                    select_refs=lambda _, sources: [record.reference for record in sources],
                )
                seen.append((bound, packet, receipt))
                return "Thought: The simulation response is ready.\nFinal Answer: Worked on the source."

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            shutil.copytree(ARCHIVE, src, ignore=shutil.ignore_patterns("__pycache__"))
            stage_actor_overlay(src, scratch_root=root)
            spec = importlib.util.spec_from_file_location("test_staged_agent_factory", src / "agent_factory.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with host.activation(), self.scope():
                agent = module.make_agent(role="Display role does not establish permissions",
                                          goal="Continue the ticket", backstory="Native backstory",
                                          llm=Recorder(model="offline-recorder"),
                                          _paired_site=TICKET, _paired_actor="Teo")
                task = Task(description=OLD[0]["content"], expected_output="One sentence", agent=agent)
                output = str(Crew(agents=[agent], tasks=[task]).kickoff())
        self.assertEqual(output, "Worked on the source.")
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0].owner, OWNER_ID)
        self.assertNotIn("UNSCOPED", str(seen[0][1]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
