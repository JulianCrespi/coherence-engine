"""Qualify the native first-day planners on the sealed Aster Harbor starting state."""

import argparse
from collections import Counter
from contextlib import contextmanager
import importlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys

import relate
import yaml

from account_runtime import RunAborted, SolLowRuntime, crew_adapter
from native_actor import AdmissionDenied, NativeAdmission, stage_actor_overlay
from native_stage import paired_configuration
from native_world import patch_flow, require_search_ready, restore_genesis, verify_initial_world
from planner_evidence import PlannerEvidence
from planner_renderers import COORDINATOR_SITE, DEPARTMENT_SITE, PlannerDispatch, load_planner_templates
from scheduler_runtime import SchedulerAbort, SchedulerRuntime, reviewed_plans
from shared_genesis import ATLAS_VERSION, CLIENT, RUNTIME, connection, environment, native_flow, stage_source
from sprint_runtime import ENGINEERING, PRODUCT, TICKETS, SprintRuntime, patch_sprint, reviewed_sprint_plans
from study import EFFORT, HERE, MODEL, file_sha, get, require, verify_frozen_inputs, write
from theme_renderer import THEME_SITE, THEME_WORK, ThemeRenderer, theme_plan

PBC = HERE.parent / "aster-harbor-pbc" / "agent_bootstrap.py"
PINS = ("account_runtime.py", "native_actor.py", "native_stage.py", "native_world.py", "planner_evidence.py",
        "planner_rehearsal.py", "planner_renderers.py", "scheduler_runtime.py", "shared_genesis.py",
        "sprint_runtime.py", "study.py", "theme_renderer.py", "PLANNER-REHEARSAL-AUDIT.md", "SPRINT-RUNTIME.md")
BUDGET = 12
SPRINT_BUDGET = 22
FIXTURE_RATIFICATION = (
    "Verify Tideglass readings after reconnection by checking timestamp mapping against both sources, "
    "comparing original samples and replayed copies in HarborQueue, tracing duplicates through the export, "
    "reviewing the test results with Field Engineering and Support, and using the next account preview "
    "to confirm operators can distinguish a recent measurement from a delayed replay based on separate "
    "indicators for receipt time, measurement time, and displayed sample age."
)


def identity(prepared, genesis, attempt, tag, *, include_sprint=False):
    prior = verify_frozen_inputs(prepared)
    receipt = get(genesis / "genesis-receipt.json")
    old = get(genesis / "manifest.json")
    require(receipt["status"] == "NATIVE_GENESIS_SNAPSHOT_CAPTURED"
            and receipt["manifest_sha256"] == file_sha(genesis / "manifest.json")
            and old["input_sha256"] == prior["common_inputs_sha256"]
            and receipt["snapshot"]["snapshot_sha256"] == file_sha(genesis / "snapshot" / "manifest.json"),
            "Shared Genesis receipt or input binding changed")
    require(isinstance(tag, str) and re.fullmatch(r"[a-z][a-z0-9]{0,11}", tag),
            "Invalid isolated planner namespace")
    database = f"orgforge_aster_paired_{prior['pair_id']}_verify_{tag}_baseline"
    require(len(database.encode()) <= 63, "Planner verification database name exceeds native limit")
    return {"kind": "native_planner_qualification", "output": str(attempt), "tag": tag,
            "model": MODEL, "reasoning_effort": EFFORT,
            "max_sessions": SPRINT_BUDGET if include_sprint else BUDGET,
            "include_sprint": include_sprint,
            "day": 1, "common_input_sha256": prior["common_inputs_sha256"],
            "shared_genesis_sha256": receipt["snapshot"]["snapshot_sha256"],
            "native_database": database, "native_source": old["source"],
            "cli_sha256": file_sha(CLIENT), "runtime_sha256": file_sha(RUNTIME),
            "pbc_sha256": file_sha(PBC),
            "python_sha256": file_sha(Path(sys.executable).resolve()),
            "runtime_dependencies": {name: version(name) for name in ("crewai", "pymongo", "PyYAML")},
            "relate_sha256": file_sha(next(Path(relate.__file__).resolve().parent.glob("*.so"))),
            "files": {name: file_sha(HERE / name) for name in PINS}}


def freeze(prepared, genesis, attempt, tag, *, include_sprint=False):
    require(not attempt.exists() and not attempt.is_symlink(), "Planner attempt already exists")
    manifest = identity(prepared, genesis, attempt, tag, include_sprint=include_sprint)
    attempt.mkdir()
    write(attempt / "manifest.json", manifest)
    return file_sha(attempt / "manifest.json")


def check(prepared, genesis, attempt, digest):
    manifest_file = attempt / "manifest.json"
    require(file_sha(manifest_file) == digest, "Planner qualification launch digest differs")
    expected = get(manifest_file)
    require(identity(prepared, genesis, attempt, expected["tag"], include_sprint=expected["include_sprint"]) == expected,
            "Planner qualification inputs, source, or audit changed")
    require(not (attempt / "runtime").exists(), "Planner attempt is single-use")
    return expected


class RecordedProvider:
    """Exercise real native call sites with deterministic replies in offline rehearsal."""

    def __init__(self, roster, evidence):
        self.roster, self.evidence = roster, evidence
        self.calls = []

    def check_account(self):
        pass

    def stop(self, reason):
        pass

    def call_model(self, *, messages, model, reasoning_effort, session_id, binding, schema):
        require(model == MODEL and reasoning_effort == EFFORT, "Unexpected fixture model binding")
        packet = json.loads(messages[1]["content"])
        require(packet["context"]["site"] == binding["site"], "Planner binding and payload differ")
        require("operator-only-sentinel" not in messages[1]["content"], "Opaque native history reached recorder")
        self.calls.append({"binding": binding, "session_id": session_id})
        if binding["site"] == THEME_SITE:
            output = "Maintain Tideglass while checking the queue."
        elif binding["site"] == DEPARTMENT_SITE:
            team = binding["work"].removeprefix("planning:department:")
            output = json.dumps({"dept_theme": "Review queue operations", "planner_reasoning": "Review existing operations.",
                "engineer_plans": [{"name": row["name"], "focus_note": "Review routine work",
                                    "agenda": [{"activity_type": "deep_work", "description": "Review routine work",
                                                "estimated_hrs": 1.0}]}
                                   for row in self.roster["employees"] if row["team"] == f"department:{team}"
                                   and row["from_day"] == 1]})
        elif binding["site"] == COORDINATOR_SITE:
            require(binding["site"] == COORDINATOR_SITE and len(packet["evidence"]) == 7,
                    "Roster coordinator did not receive seven separately scoped department plans")
            output = '{"collision":null}'
        elif binding["site"] == PRODUCT:
            output = "Verify the Tideglass replay and log real reconnect evidence."
        elif binding["site"] == ENGINEERING:
            require(packet["evidence"][-1]["author"] != packet["persona"]["name"],
                    "Sprint Product and Engineering sessions must be independent")
            output = FIXTURE_RATIFICATION
        else:
            require(binding["site"] == TICKETS and packet["evidence"][-1]["content"] ==
                    FIXTURE_RATIFICATION, "Department lost the ratified sprint theme")
            output = json.dumps([{"title": f"Verify replay sample {index + 1}", "story_points": 2,
                                  "description": "Replay the logged sample. Record the validation result."}
                                 for index in range(packet["sprint"]["ticket_count"])])
        return {"output_text": output, "response_id": session_id, "model": model, "reasoning_effort": reasoning_effort}


def execute(prepared, genesis, attempt, digest, *, offline=False):
    binding = check(prepared, genesis, attempt, digest)
    runtime = attempt / "runtime"
    runtime.mkdir()
    environment(runtime, binding["native_database"])
    scenario = yaml.safe_load((prepared / "actor" / "scenario.yaml").read_bytes())
    roster = get(prepared / "actor" / "roster.json")
    schedule = get(prepared / "actor" / "schedule.json")
    source = Path(binding["native_source"])
    snapshot = genesis / "snapshot"
    evidence = PlannerEvidence(roster)
    evidence.capture_genesis_pages(snapshot, binding["shared_genesis_sha256"])
    from relate_arm import Startup, build

    pbc_path = runtime / "employee-startup.rl"
    build(roster, pbc_path)

    def pbc_restore(**kwargs):
        with relate.connect(str(pbc_path), read_only=True) as graph:
            return Startup(graph).restore(**kwargs)

    templates = load_planner_templates(source)
    plans = reviewed_plans(templates, scenario) | {THEME_WORK: theme_plan()}
    if binding["include_sprint"]:
        plans.update(reviewed_sprint_plans(scenario))
    admission = NativeAdmission(roster, pbc_restore=pbc_restore, source_provider=evidence.records,
                                plans=plans, run_id=binding["tag"])
    scheduler = SchedulerRuntime(admission, PlannerDispatch(admission, templates, scenario),
                                 source_snapshot=evidence.snapshot, theme_renderer=ThemeRenderer(admission, scenario),
                                 publish=evidence.publish)
    transport = (RecordedProvider(roster, evidence) if offline else
                 SolLowRuntime(runtime / "model-sessions", max_sessions=binding["max_sessions"]))
    bootstrap = runtime / "bootstrap-exports"
    bootstrap.mkdir()
    live = stage_source(prepared, source, bootstrap, runtime, binding["native_database"])
    staged_config = paired_configuration(scenario)
    staged_config["simulation"].update(output_dir=str(bootstrap), db_name=binding["native_database"])
    (live / "config" / "config.yaml").write_text(yaml.safe_dump(staged_config, sort_keys=False), encoding="utf-8")
    stage_actor_overlay(live / "src", scratch_root=runtime)
    native = live / "src" / "flow.py"
    patch_flow(native, file_sha(native))
    sprint = None
    if binding["include_sprint"]:
        patch_sprint(native, file_sha(native))
        sprint = SprintRuntime(scheduler, transport, scenario, role_records=lambda _principal, _task, rows: rows)
    llm = crew_adapter(sprint or scheduler, sprint or transport)
    with connection(binding["native_database"]) as client:
        require(client.server_info()["version"] == ATLAS_VERSION, "Atlas Local runtime changed")
        flow = native_flow(live, llm)
        scheduler.install(importlib.import_module("day_planner"))
        if sprint is not None:
            sprint.install(flow)
        memory = flow.Memory(mongo_client=client)
        exported = runtime / "initial-exports"
        restored = restore_genesis(memory, exported, snapshot, binding["shared_genesis_sha256"],
                                   event_type=flow.SimEvent, verification_tag=binding["tag"])
        sim = flow.OrgForgeSimulation(mem=memory)
        initial = verify_initial_world(sim, snapshot, binding["shared_genesis_sha256"])
        require_search_ready(memory._db)
        sim._clock.reset_to_business_start(flow.ALL_NAMES)
        if offline:
            memory.previous_day_context = lambda _: "operator-only-sentinel"
            memory.context_for_sprint_planning = lambda **_: "operator-only-sentinel"
        transport.check_account()
        sprint_readback = None
        with scheduler.day_scope(sim, 1, schedule["dates"][0], cutoff=schedule["cutoffs"][0]):
            result = sim._day_planner.plan(state=sim.state, mem=memory, graph_dynamics=sim.graph_dynamics,
                                           clock=sim._clock)
            if sprint is not None:
                sim._handle_sprint_planning()
                database = memory._db
                tickets = list(database["jira_tickets"].find({}))
                events = list(database["events"].find({"type": "sprint_planned"}))
                creation = list(database["events"].find({"type": "jira_ticket_created"}))
                ticket_ids = {row["id"] for row in tickets}
                require(len(events) == 1 and tickets and len(creation) == len(tickets) == len(ticket_ids)
                        and {row["artifact_ids"]["jira"] for row in creation} == ticket_ids
                        and set(events[0]["artifact_ids"]["jira_tickets"]) == ticket_ids
                        and {row["dept"] for row in tickets} == set(scenario["leads"]),
                        "Native sprint output or database witness is incomplete")
                sprint_readback = {"theme": sim.state.sprint.sprint_theme, "tickets": sorted(
                    ({"id": row["id"], "department": row["dept"], "title": row["title"]} for row in tickets),
                    key=lambda row: row["id"]), "database_event_count": len(creation) + 1}
        expected = {name for name in scenario["org_chart"] if name != "CEO"}
        require(result.day == 1 and set(result.dept_plans) == expected and result.org_theme.strip(),
                "Native planner did not output the entire Day 1 planning scope")
        require(memory._db["checkpoints"].count_documents({}) == 0,
                "Planner qualification advanced a scored day")
    receipt = {"status": "NATIVE_PLANNING_QUALIFIED", "evidence_origin": "offline_fixture" if offline else "live_account",
               "manifest_sha256": digest, "native_day": 1, "planned_departments": sorted(expected),
               "model": MODEL, "reasoning_effort": EFFORT, "native_business_days_completed": 0, "scored_arms": 0,
               "initial": initial, "restore": restored}
    if sprint_readback:
        receipt["sprint"] = sprint_readback
    if offline:
        receipt["fixture_routes"] = dict(Counter(row["binding"]["site"] for row in transport.calls))
        receipt["live_calls"] = 0
    else:
        ledger = attempt / "model-qualification-ledger.json"
        transport.seal(ledger, binding["tag"], arm="baseline", input_sha256=binding["common_input_sha256"])
        receipt["live_calls"] = len(get(ledger)["calls"])
        receipt["model_ledger_sha256"] = file_sha(ledger)
    write(attempt / "qualification.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "check", "offline", "launch"))
    parser.add_argument("prepared", type=Path)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("attempt", type=Path)
    parser.add_argument("value")
    parser.add_argument("--include-sprint", action="store_true", help="Freeze the separate native sprint scope")
    args = parser.parse_args()
    prepared, genesis, attempt = (value.resolve() for value in (args.prepared, args.genesis, args.attempt))
    if args.action == "freeze":
        print(freeze(prepared, genesis, attempt, args.value, include_sprint=args.include_sprint))
    elif args.action == "check":
        check(prepared, genesis, attempt, args.value)
        print("Exact planner qualification manifest verified.")
    else:
        try:
            result = execute(prepared, genesis, attempt, args.value, offline=args.action == "offline")
        except (AdmissionDenied, RunAborted, SchedulerAbort, ValueError, TypeError) as exc:
            if not (attempt / "refusal.json").exists():
                write(attempt / "refusal.json", {"manifest_sha256": args.value, "reason": str(exc), "scored_arms": 0})
            raise SystemExit(str(exc)) from exc
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
