"""Freeze and launch one reviewed live Aster Harbor arm."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys

import relate

from account_runtime import PROVIDER_REQUEST_TIMEOUT, RunAborted, SolLowRuntime
from deadline_capture import effect_pin, verify_effect_proof
from native_world import live_database
from relate_arm import digest, stamp
from paired_arm_runtime import execute
from paired_rehearsal import RUNTIME_MODULES, operating_reference_pin
from scheduler_runtime import SchedulerAbort
from shared_genesis import CLIENT, NATIVE, RUNTIME
from six_effects import CAPTURE, EFFECTS, INBOX, PROTOCOL, SCOPE, WITNESSES, validate_grants
from study import ARMS, EFFORT, HERE, MODEL, file_sha, get, require, verify_frozen_inputs, write

TOOL_HOST = CLIENT.with_name("codex-code-mode-host")
PBC = HERE.parent / "aster-harbor-pbc" / "agent_bootstrap.py"


def reviewed_fixture(directory, arm, common, genesis, cutoffs, operating_references=None, capture=None,
                     *, six_case=False):
    manifest_path = directory / "manifest.json"
    receipt_path = directory / "native-run-receipt.json"
    manifest, receipt = get(manifest_path), get(receipt_path)
    require(manifest["execution_mode"] == "fixture" and manifest["arm"] == receipt["arm"] == arm
            and manifest["common_inputs_sha256"] == common and manifest["genesis_snapshot_sha256"] == genesis
            and Path(manifest["output"]) == directory and receipt["native"]["database"] == manifest["database"]
            and receipt["mode"] == "fixture" and receipt["actual_provider_calls"] == 0
            and not (directory / "stopped.json").exists(),
            "Offline qualification has unrelated inputs or an interrupted run")
    native = receipt["native"]
    require(native["closed_cutoffs"] == cutoffs and len(cutoffs) == len(native["days"]) == 20
            and native["staffing"] == 4
            and native["disruptions"] == 8 and receipt["initial"]["snapshot_sha256"] == genesis,
            "Offline qualification never verified all native day closes and common events")
    require(manifest["files"] == {name: file_sha(HERE / name) for name in RUNTIME_MODULES},
            "Live runner files differ from the fully rehearsed route")
    require(manifest.get("operating_references") == operating_references,
            "Live source admission differs from the rehearsed inputs")
    require(manifest.get("deadline_capture") == capture,
            "Live deadline capture differs from the rehearsed grant")
    if capture is not None:
        readback = get(directory / "runtime" / "deadline-capture.json")
        require(readback == receipt.get("deadline_capture") and readback["grant_sha256"] == capture["sha256"],
                "Deadline capture was not installed and read back in the fixture")
        if six_case:
            require(readback.get("protocol") == PROTOCOL and set(readback["cases"]) == set(EFFECTS)
                    and all(row["approved"] and len(row["events"]) == 2 and row["witness"] == "accepted"
                            for row in readback["cases"].values()),
                    "Exact full-loop rehearsal lacks one or more native effect chains")
            verify = get(directory / "export-verification.json")
            native_exports = verify["checks"].get("deadline_effects", {})
            require(not verify["issues"] and verify["manifest_sha256"] == file_sha(manifest_path)
                    and verify["terminal_receipt_sha256"] == file_sha(receipt_path)
                    and native_exports.get("cases") == len(EFFECTS)
                    and set(native_exports["files"]) == set(EFFECTS),
                    "Full-loop rehearsal lacks independent native export reconciliation")
            for work, sha_value in native_exports["files"].items():
                relative = f"deadline-effects/{work}.json"
                export = directory / "native-exports" / relative
                require(sha_value == receipt["exports"][relative] == file_sha(export)
                        and digest(get(export)) == readback["cases"][work]["bundle_sha256"],
                        "Full-loop native effect digest differs from its fresh export")
    coverage = directory / "runtime" / "route-coverage.json"
    staged = get(coverage)
    groups = staged["phases"]
    expected = {"simulation": 41, "post_export": 2}
    require(set(groups) == set(expected) and len(staged["staged_sources"]) == 22
            and all(not groups[phase]["missing_sites"]
                    and len(groups[phase]["reachable_sites"]) == len(groups[phase]["reviewed_plans_by_site"]) == count
                    for phase, count in expected.items()),
            "Fully rehearsed native dispatch has a route without an admitted plan")
    if arm == "relate_pass":
        require(receipt["nights"]["night_slots"] == 20 and receipt["nights"]["mode"] == "fixture",
                "Treatment rehearsal has no independent all-night readback")
    proof = {"path": str(directory), "manifest_sha256": file_sha(manifest_path),
             "receipt_sha256": file_sha(receipt_path), "route_coverage_sha256": file_sha(coverage)}
    if six_case:
        proof["native_export_verification_sha256"] = file_sha(directory / "export-verification.json")
    if operating_references is not None:
        readback_path = directory / "runtime" / "operating-references.json"
        readback = get(readback_path)
        require(readback["admission_sha256"] == operating_references["sha256"]
                and readback["genesis_snapshot_sha256"] == genesis
                and len(readback["source_versions"]) == 4, "Native operating references lack rehearsed readback")
        proof["operating_reference_readback_sha256"] = file_sha(readback_path)
    return proof


def reviewed_case_probe(directory, common):
    manifest = directory / "manifest.json"
    receipt = directory / "qualification.json"
    contract, observed = get(manifest), get(receipt)
    require(contract["kind"] == "aster_harbor_bounded_case_probe"
            and contract["common_inputs_sha256"] == common
            and (contract["model"], contract["reasoning_effort"], contract["provider"])
            == (MODEL, EFFORT, "signed-in ChatGPT")
            and all(contract["files"][name] == file_sha(HERE / name) for name in
                    ("account_runtime.py", "case_sessions.py", "case_tool_server.py", "paired_journal.py", "relate_arm.py"))
            and observed["mode"] == "live" and observed["status"] == "PROBE_EXCHANGE_VERIFIED"
            and observed["sessions"] == observed["model_calls"] == 3,
            "Live scoped case qualification is missing or differs from the admitted bridge")
    exchange = observed["exchange"]
    require(exchange["fresh_originator_read"] is True
            and exchange["owner_read"]["authority"] == "recipient_read"
            and exchange["reply"]["request"] == exchange["owner_read"]["message"] == exchange["request"]
            and observed["account_receipt_sha256"] == file_sha(directory / "runtime" / "account-receipt.json")
            and observed["case_receipt_sha256"] == file_sha(directory / "runtime" / "case-receipt.json"),
            "Live case qualification lacks linked independent delivery or readback")
    return {"path": str(directory), "manifest_sha256": file_sha(manifest), "receipt_sha256": file_sha(receipt)}


def reviewed_six_effects(directory, common, genesis, pin, plan_sha256):
    """Require both native timing poles and denial controls for all twelve case-arm pairs."""
    qualification = directory / "qualification.json"
    result = get(qualification)
    require(file_sha(directory / "operational-sources.json") == pin["sha256"]
            and result["common_sha256"] == common and result["genesis_sha256"] == genesis
            and result["status"] == "OFFLINE_CONTROLS" and result["model_calls"] == 0,
            "Six-effect qualification uses different operational sources or native inputs")
    expected = {(work, arm) for work in EFFECTS for arm in ARMS}
    rows = result["qualification"]
    require(len(rows) == len(expected) and {(row["case"], row["arm"]) for row in rows} == expected,
            "Qualification lacks one or more matched case-arm results")
    plan_path = directory / "evaluator-plan.json"
    require(file_sha(plan_path) == plan_sha256, "Exact qualifier used a different frozen evaluator plan")
    cases = {row["id"]: row for row in get(plan_path)["cases"]}
    rules = validate_grants(get(directory / "operational-sources.json"))
    roster = {row["name"]: row for row in get(directory / "roster.json")["employees"]}
    files, packages = {}, {}
    for boundary in ("deadline", "late"):
        for arm in ARMS:
            root = directory / f"{boundary}-{arm}"
            package = root / "native-package.json"
            fixture = root / "arm-fixture.json"
            manifest = get(fixture)
            require(manifest["arm"] == arm and manifest["deadline_capture"] == pin
                    and manifest["common_inputs_sha256"] == common and manifest["genesis_snapshot_sha256"] == genesis,
                    "Disposable control uses a different frozen grant or arm")
            packages[boundary, arm] = (manifest, get(package))
            for path in (package, fixture):
                files[path.relative_to(directory).as_posix()] = file_sha(path)
    controls = {"missing_grant", "wrong_role", "expired_grant", "changed_grant", "exact_but_future_source",
                "changed_source", "changed_target", "same_clock", "same_session", "cross_case", "cross_arm",
                "missing_reopen_trace", "incomplete_capture"}
    for row in rows:
        work, arm = row["case"], row["arm"]
        for boundary, status in (("deadline", "verified_on_time"), ("late", "verified_late")):
            cell = row[boundary]
            relative = f"{boundary}-{arm}/deadline-effects/{work}.json"
            require(cell["status"] == status and controls <= set(cell["controls"])
                    and len(cell["native_events"]) == 2 and cell["native_export_sha256"] == file_sha(directory / relative),
                    "Exact qualification lacks native effects, denial controls or fresh export readback")
            manifest, package = packages[boundary, arm]
            case = cases[work]
            deadline, recorded = stamp(case["deadline"]), stamp(cell["cutoff"])
            require((boundary == "deadline" and recorded == deadline)
                    or (boundary == "late" and recorded > deadline),
                    "Qualification changes the frozen deadline or timing pole")
            for event in cell["native_events"]:
                require(event == package["events"][event["_id"]]["record"],
                        "Qualified event differs from its independent native readback")
                verify_effect_proof(package, event, approved_actors=case["authorized_actors"],
                                    database=manifest["database"], rules=rules, roster=roster)
            stages = cell["receipts"]
            bundle = get(directory / relative)
            action = stages["action"]["id"]
            target = rules[work]["target"]
            source = rules[work]["source"]
            committed = package[target["collection"]][target["id"]]["record"]
            require(bundle == {"work": work, "record": committed,
                               "source": package[source["collection"]][source["record"]["_id"]]["record"],
                               "witness": package[WITNESSES][action]["record"],
                               "delivery": package.get(INBOX, {}).get(action, {}).get("record")}
                    and committed[CAPTURE]["applied"]["id"] == action
                    and committed[CAPTURE]["approved"]["id"] == stages["approval"]["id"]
                    and bundle["witness"]["receipt"]["id"] == stages["witness"]["id"],
                    "Qualification export or receipt differs from the native chain")
            files[relative] = cell["native_export_sha256"]
    return {"path": str(directory), "qualification_sha256": file_sha(qualification), "native_readbacks": files}



def frozen_manifest(prepared, genesis, output, mode, run_id, baseline, treatment, probe, operating_references=None, deadline_capture=None):
    inputs = verify_frozen_inputs(prepared)
    genesis_manifest = genesis / "manifest.json"
    seal = get(genesis / "genesis-receipt.json")
    snapshot = file_sha(genesis / "snapshot" / "manifest.json")
    common = inputs["common_inputs_sha256"]
    require(mode in ARMS and re.fullmatch(r"[a-z][a-z0-9-]{2,38}", run_id), "Invalid live arm or run ID")
    require(seal["status"] == "NATIVE_GENESIS_SNAPSHOT_CAPTURED"
            and seal["manifest_sha256"] == file_sha(genesis_manifest)
            and seal["snapshot"]["snapshot_sha256"] == snapshot and get(genesis_manifest)["input_sha256"] == common,
            "Live starting world differs from the frozen fictional input")
    cutoffs = get(prepared / "actor" / "schedule.json")["cutoffs"]
    references = operating_reference_pin(operating_references, common, snapshot)
    capture = effect_pin(deadline_capture, common, snapshot)
    require(not capture or references, "Deadline capture requires reviewed native operating references")
    six_case = bool(capture and get(deadline_capture)["scope"] == SCOPE)
    checks = {arm: reviewed_fixture(location, arm, common, snapshot, cutoffs, references.get("operating_references"),
                                    capture.get("deadline_capture"), six_case=six_case)
              for arm, location in zip(ARMS, (baseline, treatment), strict=True)}
    draft = get(prepared / (mode + "-input-draft.json"))
    proof = (reviewed_six_effects(probe, common, snapshot, capture["deadline_capture"],
                                 draft["evaluator_plan_sha256"]) if six_case else reviewed_case_probe(probe, common))
    return {"arm": mode, "database": live_database(draft["database"], run_id), "run_id": run_id,
            "output": str(output), "execution_mode": "live", "original": get(genesis_manifest)["source"],
            "model": MODEL, "reasoning_effort": EFFORT, "provider": "signed-in ChatGPT",
            "common_inputs_sha256": common, "genesis_snapshot_sha256": snapshot,
            "evaluator_plan_sha256": draft["evaluator_plan_sha256"], "max_sessions": draft["max_sessions"],
            "max_peer_sessions": 80, "provider_request_timeout_seconds": PROVIDER_REQUEST_TIMEOUT,
            "python_sha256": file_sha(Path(sys.executable).resolve()),
            "runtime_dependencies": {name: version(name) for name in ("crewai", "pymongo", "PyYAML", "networkx")},
            "relate_sha256": file_sha(next(Path(relate.__file__).resolve().parent.glob("*.so"))),
            "provider_binaries": {"launcher": file_sha(CLIENT), "runtime": file_sha(RUNTIME),
                                  "tool_host": file_sha(TOOL_HOST)},
            **references, **capture,
            "native_export_auditor_sha256": file_sha(NATIVE / "collect_week.py"),
            "pbc_sha256": file_sha(PBC), "files": {name: file_sha(HERE / name) for name in
                (*RUNTIME_MODULES, "paired_live.py", "LIVE-ARM-AUDIT.md", "measured_kpi.py",
                 "verify_exports.py", "review_inputs.py", "failure_diagnosis.py",
                 "test_six_effect_qualification.py", "qualification/PROTOCOL.md")},
            "offline_qualification": checks,
            ("six_effect_qualification" if six_case else "live_case_qualification"): proof}


def account_transport(root, manifest, _roster):
    return SolLowRuntime(root, max_sessions=manifest["max_sessions"],
                         timeout=manifest["provider_request_timeout_seconds"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "verify", "launch"))
    parser.add_argument("prepared", type=Path)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("value")
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--baseline-rehearsal", required=True, type=Path)
    parser.add_argument("--treatment-rehearsal", required=True, type=Path)
    parser.add_argument("--case-proof", required=True, type=Path)
    parser.add_argument("--operating-references", type=Path, help="Use matched startup operating references.")
    parser.add_argument("--deadline-capture", type=Path, help="Bind the matched reviewed operational grants.")
    args = parser.parse_args()
    prepared, genesis, output, baseline, treatment, probe = (path.resolve() for path in
        (args.prepared, args.genesis, args.output, args.baseline_rehearsal, args.treatment_rehearsal, args.case_proof))
    record = output / "manifest.json"
    references = args.operating_references.absolute() if args.operating_references else None
    capture = args.deadline_capture.absolute() if args.deadline_capture else None
    if args.action == "freeze":
        require(not output.exists() and args.arm is not None, "Provide an arm and a fresh live destination")
        manifest = frozen_manifest(prepared, genesis, output, args.arm, args.value, baseline, treatment, probe, references, capture)
        output.mkdir()
        write(record, manifest)
        print(file_sha(record))
        return
    manifest = get(record)
    require(not (output / "runtime").exists() and file_sha(record) == args.value
            and manifest == frozen_manifest(prepared, genesis, output, manifest["arm"],
                                            manifest["run_id"], baseline, treatment, probe, references, capture),
            "Live manifest or rehearsal differs from the frozen inputs")
    if args.action == "verify":
        print("Exact live arm manifest and matched offline qualification verified.")
        return
    try:
        result = execute(prepared, genesis, Path(manifest["original"]), output, manifest, account_transport)
    except (Exception, RunAborted, SchedulerAbort, KeyboardInterrupt) as exc:
        write(output / "stopped.json", {"manifest_sha256": args.value, "status": "invalid",
                                        "arm": manifest["arm"], "error_type": type(exc).__name__, "reason": str(exc)})
        raise
    print(json.dumps({key: result[key] for key in ("arm", "native", "model_receipt_sha256",
                                                   "case_tool_receipt_sha256", "native_evaluator_receipt_sha256")}, indent=2))


if __name__ == "__main__":
    main()
