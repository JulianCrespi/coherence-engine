"""Exercise the scoped sprint handoff through native OrgForge."""

from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import unittest

from account_runtime import RunAborted, crew_adapter
from native_actor import NativeAdmission, stage_actor_overlay
from native_stage import paired_configuration
from native_world import patch_flow, restore_genesis, verify_initial_world
from planner_evidence import PlannerEvidence
from planner_rehearsal import identity
from planner_renderers import PlannerDispatch, load_planner_templates
from relate_arm import Startup, build
from scheduler_runtime import SchedulerRuntime
from shared_genesis import connection, environment, native_flow, stage_source
from sprint_runtime import ENGINEERING, PRODUCT, TICKETS, SprintRuntime, patch_sprint, reviewed_sprint_plans
from study import file_sha, get
import relate
import yaml


class RecordedSprintProvider:
    def __init__(self, *, invalid=False):
        self.rows = []
        self.stopped = None
        self.invalid = invalid

    def stop(self, reason):
        self.stopped = reason

    def call_model(self, *, messages, model, reasoning_effort, session_id, binding, schema=None):
        packet = json.loads(messages[1]["content"])
        if binding["site"] == PRODUCT:
            output = "Verify Tideglass replay accuracy."
        elif binding["site"] == ENGINEERING:
            output = "Verify Tideglass replay after a reconnect."
        elif self.invalid:
            output = "I have no ticket proposal."
        else:
            output = json.dumps([{"title": f"Verify replay sample {index + 1}", "story_points": 2,
                                  "description": "Replay the logged sample. Record the validation result."}
                                 for index in range(packet["sprint"]["ticket_count"])])
        self.rows.append((binding, packet))
        return {"output_text": output, "response_id": session_id}


@unittest.skipUnless(os.getenv("ASTER_HARBOR_SPRINT_QUALIFICATION"),
                     "Set ASTER_HARBOR_SPRINT_QUALIFICATION to an unused three-path input descriptor")
class NativeSprint(unittest.TestCase):
    def test_product_engineering_and_department_native_handoff(self):
        prepared, genesis, output = (Path(part) for part in os.environ["ASTER_HARBOR_SPRINT_QUALIFICATION"].split(":"))
        tag = os.environ["ASTER_HARBOR_SPRINT_TAG"]
        binding = identity(prepared, genesis, output, tag)
        output.mkdir()
        environment(output, binding["native_database"])
        roster = get(prepared / "actor" / "roster.json")
        schedule = get(prepared / "actor" / "schedule.json")
        source = Path(binding["native_source"])
        snapshot = genesis / "snapshot"
        scenario = yaml.safe_load((prepared / "actor" / "scenario.yaml").read_bytes())
        evidence = PlannerEvidence(roster)
        evidence.capture_genesis_pages(snapshot, binding["shared_genesis_sha256"])
        path = output / "startup.rl"
        build(roster, path)

        def pbc_restore(**values):
            with relate.connect(str(path), read_only=True) as graph:
                return Startup(graph).restore(**values)

        admission = NativeAdmission(roster, pbc_restore=pbc_restore, source_provider=evidence.records,
                                    plans=reviewed_sprint_plans(scenario), run_id=tag)
        scheduler = SchedulerRuntime(admission, PlannerDispatch(admission, load_planner_templates(source), scenario),
                                     source_snapshot=evidence.snapshot)
        mode = os.getenv("ASTER_HARBOR_SPRINT_INVALID") == "1"
        recorder = RecordedSprintProvider(invalid=mode)
        sprint = SprintRuntime(scheduler, recorder, scenario, role_records=lambda _, task, rows: rows)
        exports = output / "native"
        exports.mkdir()
        staged = stage_source(prepared, source, exports, output, binding["native_database"])
        config = staged / "config" / "config.yaml"
        configured = paired_configuration(scenario)
        configured["simulation"].update(output_dir=str(exports), db_name=binding["native_database"])
        config.write_text(yaml.safe_dump(configured, sort_keys=False), encoding="utf-8")
        stage_actor_overlay(staged / "src", scratch_root=output)
        flow_path = staged / "src" / "flow.py"
        patch_flow(flow_path, file_sha(flow_path))
        patch_sprint(flow_path, file_sha(flow_path))
        with connection(binding["native_database"]) as client:
            flow = native_flow(staged, crew_adapter(sprint, sprint))
            sprint.install(flow)
            memory = flow.Memory(mongo_client=client)
            restore_genesis(memory, output / "initial-exports", snapshot, binding["shared_genesis_sha256"],
                            event_type=flow.SimEvent, verification_tag=tag)
            simulation = flow.OrgForgeSimulation(mem=memory)
            verify_initial_world(simulation, snapshot, binding["shared_genesis_sha256"])
            simulation._clock.reset_to_business_start(flow.ALL_NAMES)
            memory.context_for_sprint_planning = lambda **kwargs: "PRIVATE OPERATOR SENTINEL"
            with scheduler.day_scope(simulation, 1, schedule["dates"][0], cutoff=schedule["cutoffs"][0]):
                if mode:
                    with self.assertRaisesRegex(RunAborted, "must|failed"):
                        simulation._handle_sprint_planning()
                else:
                    simulation._handle_sprint_planning()
            self.assertNotIn("PRIVATE OPERATOR SENTINEL", str(recorder.rows))
            self.assertEqual([binding["site"] for binding, _ in recorder.rows[:2]], [PRODUCT, ENGINEERING])
            self.assertEqual(recorder.rows[1][1]["evidence"][-1]["content"], "Verify Tideglass replay accuracy.")
            if mode:
                self.assertEqual(memory._db["jira_tickets"].count_documents({}), 0)
                return
            calls = Counter(binding["site"] for binding, _ in recorder.rows)
            self.assertEqual(calls, {PRODUCT: 1, ENGINEERING: 1, TICKETS: len(scenario["leads"])})
            for binding, packet in recorder.rows[2:]:
                self.assertEqual(packet["evidence"][-1]["content"], "Verify Tideglass replay after a reconnect.")
                self.assertEqual(packet["evidence"][-1]["version"], binding["admission"]["sprint_theme_version"])
                self.assertLessEqual(datetime.fromisoformat(packet["sprint"]["meeting"]),
                                     datetime.fromisoformat(binding["cutoff"]))
            count = sum(packet["sprint"]["ticket_count"] for _, packet in recorder.rows[2:])
            self.assertEqual(memory._db["jira_tickets"].count_documents({}), count)
            self.assertEqual(memory._db["events"].count_documents({"type": "sprint_planned"}), 1)
            self.assertEqual(memory._db["events"].count_documents({"type": "jira_ticket_created"}), count)
            self.assertEqual(memory._db["checkpoints"].count_documents({}), 0)
