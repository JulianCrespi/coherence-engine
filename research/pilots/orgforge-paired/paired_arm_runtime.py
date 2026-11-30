"""Compose the complete native causal loop for one isolated Aster Harbor arm."""

from collections import Counter
from datetime import datetime
import importlib
from pathlib import Path

import relate
import yaml

from account_runtime import crew_adapter
from business_runtime import BusinessRuntime, business_plans, patch_business
import ceremony_routes
import conversation_routes
from deadline_capture import DeadlineCapture
from six_effects import SCOPE, SixEffectCapture, isolate_crm_draft
import paired_clock
from live_night import LiveNight
from native_actor import NativeAdmission, Principal, renderer_census, require_renderer_coverage, stage_actor_overlay
from native_case_records import NativeCaseBackend, NativeCaseRecords, OperatingReferences
from native_stage import native_schedule, paired_configuration
from native_world import patch_flow, require_search_ready, restore_genesis, verify_initial_world, verify_native
from planner_evidence import PlannerEvidence
from planner_renderers import PlannerDispatch, load_planner_templates
from records_routes import repair_staged as repair_delivery
import records_routes
from relate_arm import RelateArm, Startup, build
from scheduler_runtime import SchedulerRuntime, reviewed_plans
from scope_check import normalized
from shared_genesis import ATLAS_VERSION, connection, environment, native_flow, stage_source
from sprint_runtime import SprintRuntime, patch_sprint, reviewed_sprint_plans
from study import file_sha, get, require, write
from theme_renderer import THEME_WORK, ThemeRenderer, theme_plan
import work_routes


def all_routes():
    return work_routes.routes() + ceremony_routes.routes() + records_routes.routes() + conversation_routes.routes()


def reviewed_catalog(scenario, source):
    routes = all_routes()
    templates = load_planner_templates(source)
    plans = reviewed_plans(templates, scenario) | {THEME_WORK: theme_plan()}
    plans.update(reviewed_sprint_plans(scenario))
    plans.update(business_plans(routes))
    phases = ("simulation", "post_export")
    census = renderer_census(scenario, plans, phases=phases)
    require_renderer_coverage(scenario, plans, expected_plan_sha256=census["plan_sha256"], phases=phases)
    return routes, templates, plans, census


def apply_native_overlays(src, root, routes, *, six_case=False):
    stage_actor_overlay(src, scratch_root=root)
    flow = src / "flow.py"
    patch_flow(flow, file_sha(flow))
    patch_sprint(flow, file_sha(flow))
    patch_business(src, routes, {route.file: file_sha(src / route.file) for route in routes})
    work_routes.repair_staged(src)
    repair_delivery(src)
    conversation_routes.repair_staged(src)
    paired_clock.repair_staged(src)
    if six_case:
        isolate_crm_draft(src)
    staged_flow = flow.read_text(encoding="utf-8")
    static_roster = '        all_names = [n for dept in CONFIG["org_chart"].values() for n in dept]'
    static_department = '            dept = dept_of_name(name, CONFIG["org_chart"])'
    require(staged_flow.count(static_roster) == staged_flow.count(static_department) == 1,
            "Standup roster patch no longer matches the pinned native method")
    staged_flow = staged_flow.replace(static_roster, "        all_names = list(ALL_NAMES)", 1)
    staged_flow = staged_flow.replace(static_department, "            dept = dept_of_name(name, LIVE_ORG_CHART)", 1)
    pending = flow.with_suffix(".standup-tmp")
    with pending.open("x", encoding="utf-8") as stream:
        stream.write(staged_flow)
    pending.replace(flow)
    executed = {}
    for path in sorted(src.rglob("*.py")):
        compile(path.read_bytes(), str(path), "exec")
        executed[path.relative_to(src).as_posix()] = file_sha(path)
    return executed


def case_publisher(case_records, baseline, evidence):
    def publish(simulation, entry):
        evidence.capture_disruption(entry)
        if baseline is not None:
            baseline.ingest([normalized(entry)])
    return publish


def case_opening(sessions, case_records, capture=None):
    def open_work(simulation, day, date):
        schedule = case_records.schedule
        duty = case_records.roster
        for work, owner in case_records.owners.items():
            sources = [item for item in case_records.entries.values()
                       if item["case_id"] == work and item["day"] <= day]
            if not sources:
                continue
            fresh = [row for row in sources if row["day"] == day]
            if fresh:
                latest = max(fresh, key=lambda row: datetime.fromisoformat(row["recorded_at"]))
                cutoff = latest["recorded_at"]
                # The source audience and active roster determine the first look.
                actors = [name for name in latest["audience"] if name != owner
                          and duty[name]["from_day"] <= day < duty[name]["until_day"]]
                recipient = actors[0] if actors else owner
            else:
                cutoff, recipient = f"{date}T09:00:00-03:00", owner
            sessions.run(recipient, work, cutoff, session_id=f"case-work:{day}:{work}",
                         task="Review the open fictional work item using the available case records. "
                              "Decide what is known, what still needs verification, and whether your role "
                              "can take a next step. Record or route work if it is warranted.")
        if isinstance(capture, SixEffectCapture):
            for clock in ("10:00:00", "13:00:00", "15:45:00"):
                cutoff = f"{date}T{clock}-03:00"
                capture.install(cutoff)
                for work, role, actor in list(capture.pending(cutoff)):
                    known = any(row["case_id"] == work and actor in row["audience"]
                                and datetime.fromisoformat(row["recorded_at"]) <= datetime.fromisoformat(cutoff)
                                for row in case_records.entries.values())
                    if known and duty[actor]["from_day"] <= day < duty[actor]["until_day"]:
                        sessions.run(actor, work, cutoff, session_id=f"case-effect:{day}:{clock}:{work}:{role}",
                                     task="Review the native work and evidence for your assigned role. Decide whether "
                                          "to approve, apply, accept, or decline any scoped action. Preserve open issues.")
        elif capture is not None:
            cutoff = f"{date}T09:00:00-03:00"
            receiver = capture.pending_receiver(cutoff)
            known = any(row["case_id"] == capture.rule["work"] and receiver in row["audience"]
                        and datetime.fromisoformat(row["recorded_at"]) <= datetime.fromisoformat(cutoff)
                        for row in case_records.entries.values())
            if known and duty[receiver]["from_day"] <= day < duty[receiver]["until_day"]:
                sessions.run(receiver, capture.rule["work"], cutoff, session_id=f"handoff-receiver:{day}",
                             task="Review the assigned work using your native handoff tool. Accept if the "
                                  "assignment and calibration are in order. Preserve any open issue.")
    return open_work


def bind_plain_case_backend(backend, case_records, restore, database):
    native_search = backend.search
    identity = backend.identity

    def checked_identity(bound):
        issued = identity(bound)
        boot = restore(bound_agent_id=issued["agent_id"], simulation_day=issued["day"], session_id=bound.session_id)
        require(boot["relationship"] == "REPRESENTS" and boot["session_id"] == bound.session_id
                and all(boot["identity"][key] == value for key, value in issued.items()),
                "Plain case session identity differs from PBC")
        return issued

    def checked_search(bound, query):
        current = checked_identity(bound)
        member = case_records.roster[bound.principal]
        principal = Principal("case:work", "employee", bound.principal, current["agent_id"], current["owner_id"],
                              bound.assignment, member["team"], bound.work, current["day"], "simulation",
                              datetime.fromisoformat(bound.cutoff), bound.session_id)
        found = native_search(bound, query)
        expected = case_records.search(database, principal, query=query)
        require(found["prior_reviews"] == [] and
                [{key: value for key, value in row.items() if key != "sha256"} for row in found["records"]] == expected,
                "Ordinary work search differs from native record versions")
        return found

    backend.identity, backend.search = checked_identity, checked_search


def execute(prepared, genesis, source, root, manifest, transport_factory):
    """Run the native entry point after the caller verifies its exact qualification or launch manifest."""
    from case_sessions import CaseSessions, FlatCaseJournal, RelateCaseJournal

    mode = manifest["execution_mode"]
    arm, db_name = manifest["arm"], manifest["database"]
    verification_tag = manifest["run_id"] if mode == "fixture" else None
    runtime = root / "runtime"
    runtime.mkdir()
    environment(runtime, db_name)
    scenario = yaml.safe_load((prepared / "actor" / "scenario.yaml").read_bytes())
    roster = get(prepared / "actor" / "roster.json")
    schedule = get(prepared / "actor" / "schedule.json")
    snapshot = genesis / "snapshot"
    initial_digest = manifest["genesis_snapshot_sha256"]
    routes, templates, plans, coverage = reviewed_catalog(scenario, source)
    evidence = PlannerEvidence(roster)
    evidence.capture_genesis_pages(snapshot, initial_digest)
    identity_path = runtime / "pbc.rl"
    build(roster, identity_path)

    def restore(**kwargs):
        with relate.connect(str(identity_path), read_only=True) as graph:
            return Startup(graph).restore(**kwargs)

    admission = NativeAdmission(roster, pbc_restore=restore, source_provider=evidence.records,
                                plans=plans, run_id=manifest["run_id"])
    scheduler = SchedulerRuntime(admission, PlannerDispatch(admission, templates, scenario),
                                 source_snapshot=evidence.snapshot, theme_renderer=ThemeRenderer(admission, scenario),
                                 publish=evidence.publish)
    transport = transport_factory(runtime / "model-sessions", manifest, roster)
    sprint = SprintRuntime(scheduler, transport, scenario, role_records=lambda _principal, _task, sources: sources)
    business = BusinessRuntime(scheduler, sprint, sprint, routes,
                               select_sources=lambda route, actor, rows: [row.reference for row in rows
                                                                          if row.work_id == "shared"])
    admission_ref = manifest.get("operating_references")
    operating_references = None
    if admission_ref is not None:
        require(set(admission_ref) == {"path", "sha256"}, "Invalid operating references manifest descriptor")
        operating_references = OperatingReferences(admission_ref["path"], admission_ref["sha256"],
            manifest["common_inputs_sha256"], initial_digest, roster, schedule["work_owners"])
    night = None
    if arm == "relate_pass":
        graph = RelateArm(runtime / "treatment.rl", roster, case_owners=schedule["work_owners"])
        graph.initialize()
        supplemental = (None if operating_references is None else
                        {work: list(paths) for work, paths in operating_references.by_work.items()})
        night = LiveNight(graph, schedule, transport.call_model, receipt_dir=runtime / "nights", mode=mode,
                          scoped_source_ids=supplemental)
    case_records = NativeCaseRecords(arm, roster, schedule, database_name=db_name, night=night,
                                     verification_tag=verification_tag, operating_references=operating_references)
    baseline = None
    if night is None:
        baseline = FlatCaseJournal(runtime / "baseline-journal.sqlite", roster,
                                   case_records.owners, case_records.grants)
        baseline.initialize()
        backend = baseline
    else:
        backend = RelateCaseJournal(case_records.journal)
    bootstrap = runtime / "bootstrap-exports"
    bootstrap.mkdir()
    exports = root / "native-exports"
    staged = stage_source(prepared, source, bootstrap, runtime, db_name)
    config = paired_configuration(scenario)
    config["simulation"].update(output_dir=str(bootstrap), db_name=db_name)
    (staged / "config" / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    pin = manifest.get("deadline_capture")
    six_case = pin is not None and get(Path(pin["path"]))["scope"] == SCOPE
    executed = apply_native_overlays(staged / "src", runtime, routes, six_case=six_case)
    write(runtime / "route-coverage.json", {**coverage, "staged_sources": executed})

    with connection(db_name) as client:
        require(client.server_info()["version"] == ATLAS_VERSION, "Atlas Local runtime changed")
        model = crew_adapter(business, business)
        flow = native_flow(staged, model)
        scheduler.install(importlib.import_module("day_planner"))
        sprint.install(flow)
        business.install(*(importlib.import_module(name) for name in sorted(
            {route.file.removesuffix(".py") for route in routes})))
        memory = flow.Memory(mongo_client=client)
        restored = restore_genesis(memory, exports, snapshot, initial_digest, event_type=flow.SimEvent,
                                    verification_tag=verification_tag,
                                    run_id=manifest["run_id"] if mode == "live" else None)
        # The imports have finished. Every simulator constructor now receives the restored export root.
        flow.BASE = str(exports)
        flow.CONFIG["simulation"]["output_dir"] = str(exports)
        (staged / "export").unlink()
        (staged / "export").symlink_to(exports, target_is_directory=True)
        simulation = flow.OrgForgeSimulation(mem=memory)
        initial = verify_initial_world(simulation, snapshot, initial_digest)
        require_search_ready(memory._db)
        if operating_references is not None:
            source_versions = case_records.seed_operating_references(memory._db, backend)
            write(runtime / "operating-references.json", {"admission_sha256": operating_references.sha256,
                  "genesis_snapshot_sha256": initial_digest, "source_versions": source_versions})
            backend = NativeCaseBackend(backend, case_records, restore, memory._db)
        elif baseline is not None:
            bind_plain_case_backend(baseline, case_records, restore, memory._db)
        capture = None
        if "deadline_capture" in manifest:
            require(operating_references is not None, "Deadline capture requires the PBC-bound case backend")
            if six_case:
                capture = SixEffectCapture(memory._db, manifest, schedule, roster)
            else:
                capture = DeadlineCapture(memory._db, manifest, schedule)
        cases = CaseSessions(backend, mode=arm, invoke=transport.call_model, receipt_dir=runtime / "case-sessions",
                             max_recipient_sessions=manifest["max_peer_sessions"], capture=capture)

        def export_scope(sim, day, cutoff):
            return scheduler.day_scope(sim, day, schedule["dates"][day - 1], cutoff=cutoff, phase="post_export")

        case_records.install(flow, scheduler, post_export_scope=export_scope,
                             after_source=case_publisher(case_records, baseline, evidence), on_open=case_opening(cases, case_records, capture))
        transport.check_account()
        simulation.daily_cycle()
        if capture is not None:
            capture.export_ticket(exports)
        native = verify_native(memory._db, native_schedule(schedule))
        summaries = {path: file_sha(path) for path in sorted(exports.rglob("*")) if path.is_file()}
        require(summaries, "No native exports were emitted")
        result = {"arm": arm, "mode": mode, "model": manifest["model"], "reasoning_effort": manifest["reasoning_effort"],
                  "initial": initial, "restored": restored, "native": native,
                  "exports": {path.relative_to(exports).as_posix(): sha for path, sha in summaries.items()}}
        if night is not None:
            result["nights"] = night.verify_complete()
        if mode == "live":
            from measured_kpi import seal_arm

            ledger = root / "model-ledger.json"
            transport.seal(ledger, manifest["run_id"], arm=arm, input_sha256=manifest["common_inputs_sha256"])
            result["model_receipt_sha256"] = file_sha(ledger)
            case_seal = root / "case-tool-ledger.json"
            cases.seal(case_seal, ledger)
            if capture is not None:
                capture.verify_sessions(cases.receipt_dir)
                result["deadline_capture"] = capture.publish()
                write(runtime / "deadline-capture.json", result["deadline_capture"])
            result["case_tool_receipt_sha256"] = file_sha(case_seal)
            evaluation = prepared / "evaluator" / "plan.json"
            sealed = root / "evaluator-input"
            effect_grant = manifest["deadline_capture"] if isinstance(capture, SixEffectCapture) else None
            seal_arm(memory._db, schedule, evaluation, sealed, run_id=manifest["run_id"], model_receipt=ledger,
                     effect_grant=effect_grant)
            result["native_evaluator_receipt_sha256"] = file_sha(sealed / "native-receipt.json")
        else:
            if capture is not None:
                capture.verify_sessions(cases.receipt_dir)
                result["deadline_capture"] = capture.publish()
                write(runtime / "deadline-capture.json", result["deadline_capture"])
            result["fixture_routes"] = dict(Counter(row["site"] for row in transport.calls))
            result["actual_provider_calls"] = 0
            require(set(transport.replay) == transport.exercised_replay, "Offline prefix did not exercise all pinned replies")
            result["replayed_planning_replies"] = len(transport.exercised_replay)
        write(root / "native-run-receipt.json", result)
        return result
