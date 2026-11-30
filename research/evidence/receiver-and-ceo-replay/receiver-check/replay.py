"""Replay three original fictional receiver sessions from sealed inputs."""

import argparse
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from uuid import uuid4

ENGINE = Path("/private/tmp/coherence-engine-private-worktree.ZWBCgn/docs/architecture/"
              "organizational-learning/company-knowledge-project/working/"
              "2026-11-23-coherence-machine/pilots/orgforge-paired")
ARCHIVE = Path("/Users/daydreamer/.codex/visualizations/2026/11/29/"
               "01a2274a-0695-7520-9c27-b3ff9697ea5f")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))

from bson import json_util
from pymongo import MongoClient
import relate

from account_runtime import SolLowRuntime
from case_sessions import CaseOperations, CaseSessions, FlatCaseJournal, RelateCaseJournal
from native_case_records import NativeCaseBackend, NativeCaseRecords, OperatingReferences
from native_stage import native_schedule
from native_world import DISRUPTIONS, _plain, _sha
from relate_arm import RelateArm, Startup, TreatmentDenied, digest, stamp
from shared_genesis import ATLAS_VERSION, CLIENT, RUNTIME
from six_effects import CAPTURE, INBOX, WITNESSES, SixEffectCapture, put_exact
from study import EFFORT, MODEL, encode, file_sha, get, require, write

CASES = (
    ("baseline", "00156", "AH-WORK-02"),
    ("relate_pass", "00140", "AH-WORK-02"),
    ("relate_pass", "00036", "AH-WORK-01"),
)
STUDY = ENGINE / "results" / "sixeffects02-live-evidence.json"
AUDIT = HERE / "AUDIT.md"
PLAN = HERE / "frozen.json"
OFFLINE = HERE / "offline.json"
ATLAS = "mongodb://127.0.0.1:27031/?directConnection=true&serverSelectionTimeoutMS=4000"


class ReceiverSessions(CaseSessions):
    def _dispatch(self, item, parent_session, cutoff, originator_response_id):
        return {"request": item["id"], "status": "deferred_outside_replay",
                "parent_session": parent_session, "cutoff": cutoff,
                "originator_response_id": originator_response_id}


def load_cases():
    study = get(STUDY)
    files = {STUDY, AUDIT, Path(__file__).resolve(), *ENGINE.glob("*.py"),
             ARCHIVE / "controls-02" / "roster.json", ARCHIVE / "controls-02" / "schedule.json",
             Path(CLIENT), Path(RUNTIME)}
    cases = []
    for arm, number, work in CASES:
        root = ARCHIVE / f"live-{arm}-02"
        ledger = study["arm_outputs"][arm]
        for label in ("manifest", "native_readback", "case_session_ledger", "provider_receipt",
                      "evaluator_receipt", "export_reconciliation"):
            ref = ledger[label]
            path = Path(ref["path"])
            require(path.is_relative_to(root) and file_sha(path) == ref["sha256"],
                    f"Published {label} digest differs")
            files.add(path)
        original = get(root / "manifest.json")
        run = get(root / "native-run-receipt.json")
        model_root = root / "runtime" / "model-sessions" / f"session-{number}"
        request_file = model_root / "request.json"
        packet_file = model_root / "admitted-packet.json"
        result_file = model_root / "result.json"
        request = get(request_file)
        calls = get(root / "model-ledger.json")["calls"]
        matched = [row for row in calls if row["session_id"] == request["session_id"]]
        require(len(matched) == 1 and matched[0]["status"] == "completed"
                and matched[0]["request_sha256"] == file_sha(request_file)
                and matched[0]["receipt_sha256"] == file_sha(result_file)
                and request["packet_sha256"] == file_sha(packet_file)
                and request["model"] == MODEL and request["reasoning_effort"] == EFFORT,
                "Historical request and provider evidence disagree")
        binding = request["binding"]
        messages = get(packet_file)["messages"]
        require([row["role"] for row in messages] == ["developer", "user"]
                and request["schema_sha256"] is None and binding["recipient_for"] is None,
                "Historical message or dispatch shape changed")
        original_task = json.loads(messages[1]["content"])
        scope = original_task["scope"]
        require(binding["work"] == scope["work"] == work
                and binding["cutoff"] == scope["cutoff"]
                and binding["assignment"] == scope["identity"]["assignment_id"],
                "Original actor and cutoff disagree")
        case_path = root / "runtime" / "case-sessions" / ("session-" + digest(request["session_id"]))
        trace_file = case_path / "tools.jsonl"
        summary_file = case_path / "summary.json"
        summary = get(summary_file)
        require(summary["session_id"] == request["session_id"]
                and summary["response_id"] == matched[0]["response_id"]
                and summary["tool_receipt_sha256"] == matched[0]["scoped_tools_sha256"] == file_sha(trace_file),
                "Historical case transcript differs from provider ledger")
        bundle_name = f"deadline-effects/{work}.json"
        bundle_path = root / "native-exports" / bundle_name
        require(file_sha(bundle_path) == run["exports"][bundle_name], "Historical effect bundle changed")
        bundle = get(bundle_path)
        clip = bundle["record"][CAPTURE]
        prior = bundle["witness"]
        cutoff = stamp(binding["cutoff"])
        require(original["arm"] == arm and original["database"] == clip["database"]
                and bundle["work"] == clip["work"] == work
                and prior["stage"] == "declined"
                and prior["receipt"]["session"] == request["session_id"]
                and stamp(prior["receipt"]["recorded_at"]) == cutoff
                and stamp(clip["approved"]["recorded_at"]) <= stamp(clip["applied"]["recorded_at"]) < cutoff
                and max(stamp(bundle["source"][k]) for k in ("effective_at", "recorded_at")) <= cutoff
                and (bundle["delivery"] is None or
                     max(stamp(bundle["delivery"][k]) for k in ("effective_at", "recorded_at")) <= cutoff),
                "The bundle and original receiver do not share the exact predecision boundary")
        sources_file = root / "evaluator-input" / "native-corpus.json"
        require(file_sha(sources_file) == get(root / "evaluator-input" / "native-receipt.json")["corpus_sha256"],
                "The reconciled native corpus changed")
        schedule = get(ARCHIVE / "controls-02" / "schedule.json")
        require(_sha(_plain(native_schedule(schedule))) == run["native"]["schedule_sha256"],
                "Original schedule changed")
        runtime = root / "runtime"
        journal_path = runtime / ("baseline-journal.sqlite" if arm == "baseline" else "treatment.rl")
        pbc = runtime / "pbc.rl"
        files.update((request_file, packet_file, result_file, trace_file, summary_file, bundle_path,
                      sources_file, journal_path, pbc, Path(original["operating_references"]["path"]),
                      Path(original["deadline_capture"]["path"])))
        cases.append(SimpleNamespace(arm=arm, number=number, work=work, cutoff=binding["cutoff"],
                                     binding=binding, request=request, task=original_task["task"], scope=scope,
                                     messages=messages, bundle=bundle, original=original,
                                     source_file=sources_file, pbc=pbc, journal_path=journal_path,
                                     trace=trace_file, response=summary["response_id"]))
    inputs = {str(path): file_sha(path) for path in sorted(files)}
    meta = [{"arm": case.arm, "work": case.work, "cutoff": case.cutoff,
             "packet_sha256": case.request["packet_sha256"]} for case in cases]
    return cases, {"inputs": inputs, "cases": meta, "model": MODEL, "reasoning_effort": EFFORT,
                   "max_sessions": 3, "max_peer_sessions": 0}


def remove_future_rows(journal, cutoff):
    """Remove mutable journal actions from a disposable clone before binding the actor."""
    cutoff = stamp(cutoff)
    if isinstance(journal, FlatCaseJournal):
        with journal.connection(write=True) as conn:
            ids = [(key,) for key, raw in conn.execute("SELECT id, payload FROM journal")
                   if stamp(json.loads(raw)["recorded_at"]) >= cutoff]
            conn.executemany("DELETE FROM journal WHERE id = ?", ids)
    else:
        with journal.arm.writer(), journal.arm.graph(read_only=False) as graph:
            for label in ("PairedObservation", "PairedPulse", "PairedReceipt"):
                rows = graph.execute(f"MATCH (n:{label}) RETURN n.id AS id, n.payload AS payload").fetchall()
                for row in rows:
                    if stamp(json.loads(row["payload"])["recorded_at"]) >= cutoff:
                        graph.execute(f"MATCH (n:{label} {{id:$id}}) DETACH DELETE n", {"id": row["id"]}).consume()


def open_case(case, root, db):
    roster = get(ARCHIVE / "controls-02" / "roster.json")
    schedule = get(ARCHIVE / "controls-02" / "schedule.json")
    manifest = {**case.original, "database": db.name}
    ref = manifest["operating_references"]
    refs = OperatingReferences(ref["path"], ref["sha256"], manifest["common_inputs_sha256"],
                               manifest["genesis_snapshot_sha256"], roster, schedule["work_owners"])
    copy = root / case.journal_path.name
    shutil.copyfile(case.journal_path, copy)
    pbc = root / "pbc.rl"
    shutil.copyfile(case.pbc, pbc)

    def restore(**kwargs):
        with relate.connect(str(pbc), read_only=True) as graph:
            return Startup(graph).restore(**kwargs)

    graph = (RelateArm(copy, roster, case_owners=schedule["work_owners"])
             if case.arm == "relate_pass" else None)
    night = SimpleNamespace(arm=graph, schedule=schedule) if graph else None
    records = NativeCaseRecords(case.arm, roster, schedule, database_name=db.name, night=night,
                                operating_references=refs)
    journal = (RelateCaseJournal(records.journal) if graph else
               FlatCaseJournal(copy, roster, records.owners, records.grants))
    remove_future_rows(journal, case.cutoff)
    backend = NativeCaseBackend(journal, records, restore, db)
    capture = SixEffectCapture(db, manifest, schedule, roster)
    rule = capture.rules[case.work]
    require(case.bundle["record"]["_id"] == rule["target"]["id"]
            and rule["receiver"] == case.scope["identity"]["owner"], "The original grant differs")
    db[rule["target"]["collection"]].insert_one(case.bundle["record"])
    db[rule["source"]["collection"]].insert_one(case.bundle["source"])
    if case.bundle["delivery"] is not None:
        db[INBOX].insert_one(case.bundle["delivery"])
    if not graph:
        sources = get(case.source_file)["collections"]
        for item in case.scope["source_refs"]:
            name = refs.collection if item["channel"] == "confluence" else DISRUPTIONS
            row = sources[name][item["id"]]["record"]
            db[name].insert_one(json_util.loads(json.dumps(row)))
    return backend, capture


def historical_reads(case):
    return [row for row in (json.loads(line) for line in case.trace.read_text().splitlines())
            if row["event"] == "completed" and row["allowed"]
            and row["name"] in {"case_search", "case_inbox", "case_observations", "case_effect"}]


def split_readback(case, observed):
    require("native_readback" in observed and "readback_unavailable" not in observed,
            "The repaired tool did not show the recorded native consequence")
    readback = observed["native_readback"]
    if case.work == "AH-WORK-02":
        require(readback["replay_measurement_order"] != readback["control_received_order"],
                "Replay and receipt-order control do not distinguish the two readings")
    else:
        require(readback["destination"] == case.bundle["delivery"], "The destination differs from the sealed receipt")
    return {key: value for key, value in observed.items() if key != "native_readback"}, readback


def verify_packet(case, request):
    require(encode({"messages": list(request["messages"])}) == encode({"messages": case.messages})
            and request["binding"] == case.binding and request["schema"] is None,
            "The receiver's prompt, source refs, or identity changed")


def offline_case(case, root, backend, capture):
    observed = {}

    def invoke(**request):
        verify_packet(case, request)
        transport = request["scoped_tools"]
        for row in historical_reads(case):
            reply = transport._handle({"method": "tools/call", "params": {
                "name": row["name"], "arguments": row["arguments"]}})
            require(not reply["isError"], f"{row['name']} denied an original read")
            current = json.loads(reply["content"][0]["text"])
            if row["name"] == "case_effect":
                current, readback = split_readback(case, current)
                observed["readback_sha256"] = digest(readback)
            require(current == row["result"], f"{row['name']} differs from the original read")
        require("readback_sha256" in observed, "Missing historical effect read")
        raise OfflineFinished()

    sessions = ReceiverSessions(backend, mode=case.arm, invoke=invoke,
                                receipt_dir=root / "offline-tools", max_recipient_sessions=0, capture=capture)
    actor = case.scope["identity"]["owner"]
    session_id = case.request["session_id"]
    try:
        sessions.run(actor, case.work, case.cutoff, session_id=session_id, task=case.task)
    except OfflineFinished:
        pass
    bound = backend.bind(actor, case.cutoff, case.work, session_id=session_id)
    rule = capture.rules[case.work]
    action = case.bundle["record"][CAPTURE]["applied"]
    at_apply = SimpleNamespace(principal=actor, work=case.work, assignment=bound.assignment,
                               cutoff=action["recorded_at"], session_id=session_id)
    require("native_readback" not in capture.inspect(at_apply), "Same-instant receiver read leaked")
    db = capture.database
    require(db[WITNESSES].find_one({}) is None, "Historical decision leaked into the test state")
    if case.work == "AH-WORK-01":
        collection = db[INBOX]
        original = case.bundle["delivery"]
        collection.delete_one({"_id": original["_id"]})
        require("readback_unavailable" in capture.inspect(bound), "Missing destination passed")
        collection.insert_one(original)
    else:
        collection = db[rule["target"]["collection"]]
        target_id = case.bundle["record"]["_id"]
        value = case.bundle["record"][CAPTURE]["executed_replay"]
        collection.update_one({"_id": target_id}, {"$unset": {f"{CAPTURE}.executed_replay": ""}})
        require("readback_unavailable" in capture.inspect(bound), "Missing executed replay passed")
        collection.update_one({"_id": target_id}, {"$set": {f"{CAPTURE}.executed_replay": value}})
    args = {"receipt_id": action["id"]}
    operations = CaseOperations(backend, bound, allow_request=True, capture=capture)
    try:
        operations.call("case_witness_effect", args)
    except TreatmentDenied:
        pass
    else:
        raise RuntimeError("Receiver could accept without reading the action")
    operations.call("case_effect", {})
    put_exact(db[WITNESSES], case.bundle["witness"])
    try:
        operations.call("case_witness_effect", args)
    except TreatmentDenied:
        pass
    else:
        raise RuntimeError("An existing historical decision did not lock the receipt")
    db[WITNESSES].delete_one({"_id": action["id"]})
    require(operations.call("case_witness_effect", args)["status"] == "created",
            "A receiver reading the repaired evidence could not write an isolated receipt")
    witness = db[WITNESSES].find_one({"_id": action["id"]})
    require(witness["stage"] == "accepted" and digest(witness["observed"]) == observed["readback_sha256"],
            "The isolated witness did not independently confirm the tool evidence")
    return {**observed, "original_reads_matched": len(historical_reads(case)),
            "negative_controls": 4, "isolated_write_verified": True}


class OfflineFinished(Exception):
    """End a verified offline tool transcript before any provider call."""


def live_case(case, root, backend, capture, provider):
    def invoke(**request):
        verify_packet(case, request)
        return provider.call_model(**request)

    sessions = ReceiverSessions(backend, mode=case.arm, invoke=invoke,
                                receipt_dir=root / "case-tools", max_recipient_sessions=0, capture=capture)
    result = sessions.run(case.scope["identity"]["owner"], case.work, case.cutoff,
                          session_id=case.request["session_id"], task=case.task)
    receipt = result["case_receipt"]
    require(result["response_id"] != case.response, "Provider reused the historical response")
    trace_path = root / "case-tools" / ("session-" + digest(receipt["session_id"])) / "tools.jsonl"
    tool_rows = [json.loads(line) for line in trace_path.read_text().splitlines()]
    exposure = any(row["event"] == "completed" and row["allowed"] and row["name"] == "case_effect"
                   and "native_readback" in row["result"] for row in tool_rows)
    action = case.bundle["record"][CAPTURE]["applied"]["id"]
    witness = capture.database[WITNESSES].find_one({"_id": action})
    if witness:
        require(exposure or witness["stage"] == "declined", "Accepted without receiving native readback")
        write(root / f"{case.arm}-{case.work}-witness.json", witness)
    return {"saw_native_readback": exposure, "decision": witness["stage"] if witness else "no_receipt",
            "reason": witness["observed"].get("reason") if witness else None,
            "response_id": result["response_id"], "tool_calls": receipt["tool_calls"],
            "deferred_followups": len(receipt["recipient_dispatches"])}


def execute(cases, output, *, live=False):
    results = []
    with MongoClient(ATLAS) as client:
        require(client.server_info()["version"] == ATLAS_VERSION, "Expected local Atlas version")
        for case in cases:
            name = f"orgforge_aster_paired_rx_{uuid4().hex[:16]}_{case.arm}"
            db = client[name]
            require(name != case.original["database"] and not db.list_collection_names(),
                    "Replay requires an empty private local database")
            try:
                with TemporaryDirectory(prefix="receiver-world-") as scratch:
                    backend, capture = open_case(case, Path(scratch), db)
                    if live:
                        case_output = output / f"{case.arm}-{case.work}"
                        case_output.mkdir()
                        provider = SolLowRuntime(case_output / "model-sessions", max_sessions=1)
                        provider.check_account()
                        result = live_case(case, case_output, backend, capture, provider)
                        require(len(provider.seen) == len(provider.threads) == 1,
                                "Incomplete provider coverage for this receiver")
                    else:
                        result = offline_case(case, Path(scratch), backend, capture)
                    row = {"arm": case.arm, "work": case.work, "original_cutoff": case.cutoff, **result}
                    results.append(row)
                    if live:
                        write(output / f"{case.arm}-{case.work}.json", row)
            finally:
                client.drop_database(name)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["freeze", "offline", "live"])
    parser.add_argument("--plan-sha")
    args = parser.parse_args()
    cases, manifest = load_cases()
    if args.mode == "freeze":
        write(PLAN, manifest)
        print(file_sha(PLAN))
        return
    require(args.plan_sha == file_sha(PLAN) and get(PLAN) == manifest, "Replay inputs changed after freeze")
    if args.mode == "offline":
        results = execute(cases, HERE)
        require(get(PLAN) == load_cases()[1], "Source evidence changed during offline verification")
        write(OFFLINE, {"model_calls": 0, "plan_sha256": args.plan_sha, "results": results})
        print(json.dumps(results, indent=2))
        return
    authorization = get(HERE / "live-authorization.json")
    require(authorization == {"manifest_sha256": args.plan_sha, "fictional_receiver_sessions": 3,
                              "operator_authorized_retention_exception": True},
            "Live replay requires exact operator authorization before launch review")
    offline = get(OFFLINE)
    require(offline["plan_sha256"] == args.plan_sha and len(offline["results"]) == len(CASES)
            and all(row["isolated_write_verified"] and row["negative_controls"] == 4 for row in offline["results"]),
            "Run the exact offline controls first")
    output = HERE / "live"
    output.mkdir(exist_ok=False)
    results = execute(cases, output, live=True)
    require(get(PLAN) == load_cases()[1], "Source evidence changed during the receiver replay")
    require(len(results) == 3 and len({row["response_id"] for row in results}) == 3
            and not {row["response_id"] for row in results} & {case.response for case in cases},
            "Replay did not produce three independent fresh provider responses")
    write(output / "results.json", {"plan_sha256": args.plan_sha, "model_calls": 3, "results": results})
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
