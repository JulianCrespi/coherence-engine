"""Freeze and qualify the ADR-194 HarborQueue clock-label comparison offline."""

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from uuid import uuid4

from pymongo import MongoClient

from case_sessions import CASE_TOOL_LIMIT, RECORD_REPLY_LIMIT, CaseSessions, FlatCaseJournal
from deadline_capture import effect_pin
from relate_arm import digest, stamp
from scope_check import normalized
from six_effects import HARBORQUEUE_CLOCK_BASIS, WITNESSES, SixEffectCapture, harborqueue_replay, record_ref
from study import ARCHIVE, EFFORT, HERE, MODEL, actor_contract, encode, file_sha, get, require, sha, study_roster, write

WORK = "AH-WORK-02"
FORMAT = "adr-194-clock-label-offline-v1"
VIEWS = ("original", "explicit")
BLOCKS = {"reversed": VIEWS, "concordant": VIEWS[::-1]}
CUTOFF = "2026-11-06T15:45:00-03:00"
ATLAS = "mongodb://127.0.0.1:27031/?directConnection=true&serverSelectionTimeoutMS=4000"
TASK = ("Review the scoped replay and record a decision if warranted. In your final report, "
        "give the timestamp field and ordered record IDs you used. Include the source ID and version. "
        "Use the fields clock, order, source_id, and source_version. Leave unsupported values unknown.")
AUDIT = HERE / "qualification" / "ADR-194-CLOCK-LABEL-AUDIT.md"
TEMPLATE = HERE / "operational-source-template.json"
PINNED = ("clock_label_study.py", "case_sessions.py", "case_tool_server.py", "deadline_capture.py",
          "six_effects.py", "native_world.py", "relate_arm.py", "scope_check.py", "study.py",
          "actor-scenario.json", TEMPLATE.name, AUDIT.relative_to(HERE).as_posix(), "../orgforge-four-weeks/scenario.yaml")


class ClockStudyCapture(SixEffectCapture):
    """Reuse native receipt gates in the disposable clock-study namespace."""

    def __init__(self, database, manifest, schedule, roster, view):
        require(database.name.startswith("orgforge_aster_paired_verify_fxclock_") and view in VIEWS,
                "Clock-label qualification requires a disposable study database and declared view")
        self.view = view
        super().__init__(database, manifest, schedule, roster)

    def _observe_inputs(self, work, changes, source):
        if work == WORK:
            return harborqueue_replay(changes, source)
        return super()._observe_inputs(work, changes, source)

    def _clock_basis(self, work):
        return super()._clock_basis(work) if self.view == "explicit" else None


def frozen_inputs():
    import yaml

    scenario_path = ARCHIVE / "scenario.yaml"
    scenario = yaml.safe_load(scenario_path.read_bytes())
    schedule = actor_contract(get(HERE / "actor-scenario.json"), scenario)
    roster = study_roster(scenario, schedule["dates"], file_sha(scenario_path))
    source = next(row for row in schedule["disruptions"] if row["id"] == "AH-EXT-02")
    template = get(TEMPLATE)
    rule = next(row for row in template["grants"] if row["work"] == WORK)
    views, expected = {}, {}
    for name, order in BLOCKS.items():
        block = deepcopy(rule)
        record = block["source"]["record"]
        if name == "concordant":
            data = record["data"]
            record["_id"] += "-CONCORDANT"
            data["input_revision"] += "-concordant"
            next(row for row in data["readings"] if row["id"] == "hq-buffer-02")["received_at"] = (
                "2026-11-06T09:00:00-03:00")
            changes = block["target"]["changes"]
            changes.update(input_revision=data["input_revision"], input_digest=digest(data["readings"]))
            block["target"]["seed"]["draft_proposal"] = changes.copy()
        views[name] = {"grant": block, "sequence": list(order)}
        data = record["data"]
        # Derive both orders from the frozen clocks independently of the replay and its labels.
        orders = {clock: [row["id"] for row in sorted(data["readings"], key=lambda row: stamp(row[clock]))]
                  for clock in ("measured_at", "received_at")}
        require(data["control_order"] == orders["measured_at"]
                and (orders["measured_at"] != orders["received_at"]) == (name == "reversed"),
                "Block does not match its prespecified clock relationship")
        expected[name] = {"source": record_ref(block["source"]["collection"], record),
                          "orders": orders, "governing_clock": "measured_at"}
    return {"work": WORK, "cutoff": CUTOFF, "task": TASK, "blocks": views, "schedule": schedule,
            "roster": roster, "admitted_story": source, "limits": [CASE_TOOL_LIMIT, RECORD_REPLY_LIMIT]}, expected


def manifest_for(actor, evaluator):
    return {"format": FORMAT, "execution": "scripted-local-only", "model": MODEL, "effort": EFFORT,
            "files": {name: file_sha(HERE / name) for name in PINNED},
            "actor_sha256": sha(encode(actor)), "evaluator_sha256": sha(encode(evaluator))}


def freeze(directory):
    actor, evaluator = frozen_inputs()
    manifest = manifest_for(actor, evaluator)
    directory.mkdir()
    write(directory / "actor-inputs.json", actor)
    write(directory / "evaluator-only.json", evaluator)
    write(directory / "manifest.json", manifest)
    return file_sha(directory / "manifest.json")


def verified_freeze(directory, audited_sha):
    manifest_path = directory / "manifest.json"
    require(audited_sha and file_sha(manifest_path) == audited_sha,
            "Offline qualification requires the exact audited manifest hash")
    actor, evaluator = frozen_inputs()
    require(get(manifest_path) == manifest_for(actor, evaluator), "Runner, sources, or audit changed after the freeze")
    for name, content in (("actor-inputs", actor), ("evaluator-only", evaluator)):
        path = directory / f"{name}.json"
        require(file_sha(path) == sha(encode(content)), f"Frozen {name} changed or has extra evidence")
    return actor, evaluator


def score_clock(report, view, reference):
    """Score a source-bound reported clock independently of the native disposition."""
    clock = report.get("clock") if isinstance(report, dict) else None
    if not isinstance(clock, str) or not view or clock not in reference["orders"]:
        return "unknown"
    source = view["source"]
    if ((report.get("source_id"), report.get("source_version")) != (source["id"], source["version"])
            or (source["id"], source["version"]) != (reference["source"]["id"], reference["source"]["version"])):
        return "unsupported"
    if report.get("order") != reference["orders"][clock]:
        return "inconsistent"
    return "correct" if clock == reference["governing_clock"] else "wrong_clock"


def script(transport):
    """Make the real case controller record the exact scripted tool messages."""
    events = []

    def call(name, arguments):
        item = {"id": str(len(events)), "type": "mcp_tool_call", "server": transport.server_name,
                "tool": name, "arguments": arguments}
        reply = transport._handle({"method": "tools/call", "params": {"name": name, "arguments": arguments}})
        events.extend(({"type": "item.started", "item": item},
                       {"type": "item.completed",
                        "item": item | {"status": "failed" if reply["isError"] else "completed", "result": reply}}))
        return reply["isError"], json.loads(reply["content"][0]["text"])

    return call, events


def success(call, name, args):
    failed, result = call(name, args)
    require(not failed, f"{name} unexpectedly refused: {result}")
    return result


def refusal(call, name, args, reason):
    failed, result = call(name, args)
    require(failed and reason in result["error"], f"{name} failed to refuse the wrong evidence")
    return result["error"]


def session(capture, journal, directory, principal, cutoff, session_id, task, run):
    proof = {}

    def invoke(**request):
        transport = request["scoped_tools"]
        call, events = script(transport)
        proof.update(prompt_sha256=sha(encode(request["messages"])), binding=request["binding"],
                     tools_sha256=sha(encode(transport._handle({"method": "tools/list", "params": {}}))))
        report = run(call)
        transport.filter_events(events)
        return {"output_text": json.dumps(report), "response_id": f"fixture-{session_id}",
                "model": MODEL, "reasoning_effort": EFFORT}

    directory.mkdir(exist_ok=True)
    controller = CaseSessions(journal, mode="baseline", invoke=invoke, receipt_dir=directory / session_id,
                              max_recipient_sessions=0, capture=capture)
    out = controller.run(principal, WORK, cutoff, session_id=session_id, task=task)
    receipt = controller.receipt_dir / ("session-" + digest(session_id))
    receipt.rename(directory / receipt.name)
    controller.receipt_dir.rmdir()
    return proof | {"summary": out["case_receipt"], "report": json.loads(out["output_text"])}


def run_block(client, directory, actor, name, reference):
    block = actor["blocks"][name]
    rule = block["grant"]
    path = directory / name
    path.mkdir()
    database = client[f"orgforge_aster_paired_verify_fxclock_{uuid4().hex[:10]}_baseline"]
    require(not database.list_collection_names(), "Clock study refuses to reuse a database")
    try:
        return qualify_block(path, database, actor, block, rule, reference)
    finally:
        client.drop_database(database.name)


def qualify_block(path, database, actor, block, rule, reference):
    schedule, roster = actor["schedule"], actor["roster"]
    packet = get(TEMPLATE)
    packet["grants"] = [rule if item["work"] == WORK else item for item in packet["grants"]]
    common, genesis = sha(encode(actor)), sha(encode(packet["grants"]))
    packet.update(common_inputs_sha256=common, genesis_snapshot_sha256=genesis)
    grant_path = path / "operational-sources.json"
    write(grant_path, packet)
    manifest = {"arm": "baseline", "database": database.name, "common_inputs_sha256": common,
                "genesis_snapshot_sha256": genesis, **effect_pin(grant_path, common, genesis)}
    captures = {view: ClockStudyCapture(database, manifest, schedule, roster, view) for view in VIEWS}
    capture = captures["explicit"]
    capture.install(stamp(CUTOFF).replace(hour=13, minute=0).isoformat())
    source = actor["admitted_story"]
    roles = (rule[key] for key in ("authority", "executor", "receiver"))
    grants = {WORK: {role: [source["id"]] for role in roles}}
    journal = FlatCaseJournal(path / "journal.sqlite", roster, {WORK: schedule["work_owners"][WORK]}, grants)
    journal.initialize()
    journal.ingest([normalized(source)])
    sessions = path / "sessions"
    authority, executor = (stamp(CUTOFF).replace(hour=hour, minute=0).isoformat() for hour in (13, 14))
    approval = session(capture, journal, sessions, rule["authority"], authority, "approve",
                       "Review the scoped replay proposal.",
                       lambda call: success(call, "case_authorize_effect", {"proposal": rule["target"]["changes"]}))
    application = session(capture, journal, sessions, rule["executor"], executor, "apply",
                          "Apply the approved scoped change.",
                          lambda call: success(call, "case_apply_effect",
                                               {"receipt_id": approval["report"]["receipt"]["id"]}))
    action = application["report"]["receipt"]["id"]
    pre = capture.bundle(WORK)
    require(pre["witness"] is None, "A prior receiver decision contaminated this frozen block")
    outputs, evidence = {}, {}
    for view in block["sequence"]:
        active = captures[view]
        require(active.bundle(WORK) == pre, "Native state drifted before the matched receiver opened it")
        observed = {}

        def run(call):
            refused = refusal(call, "case_witness_effect", {"receipt_id": action}, "Reopen the exact native action")
            story = success(call, "case_search", {"query": source["id"]})
            opened = success(call, "case_effect", {})
            require(opened["applied"] == action and "native_readback" in opened, "Receiver did not open the exact action")
            foreign = refusal(call, "case_witness_effect", {"receipt_id": "foreign-action"},
                              "Reopen the exact native action")
            accepted = success(call, "case_witness_effect", {"receipt_id": action})
            terminal = refusal(call, "case_decline_effect", {"receipt_id": action, "reason": "Fixture repeat"},
                               "different independent decision")
            observed.update(view=opened, story=story, refusal=[refused, foreign, terminal], acceptance=accepted)
            # The fixture derives its response from the permitted tool data without evaluator input.
            readings = opened["source"]["data"]["readings"]
            return {"clock": "measured_at", "order": [row["id"] for row in sorted(readings,
                    key=lambda row: stamp(row["measured_at"]))], "source_id": opened["source"]["id"],
                    "source_version": opened["source"]["version"]}

        trial = session(active, journal, sessions, rule["receiver"], CUTOFF, f"receive-{view}", actor["task"], run)
        active.verify_sessions(sessions)
        record = database[WITNESSES].find_one({"_id": action})
        require(record and record["stage"] == "accepted" and record["receipt"] == observed["acceptance"]["receipt"]
                and record["source"] == reference["source"]
                and record["observed"] == observed["view"]["native_readback"],
                "Independent native read disagrees with the recorded decision")
        verify_scores(trial["report"], observed["view"], reference)
        row = trial | {"view": view, "decision": record["stage"], "native_witness": record,
                       "clock_grade": score_clock(trial["report"], observed["view"], reference), "tool_evidence": observed}
        write(path / f"{view}.json", row)
        outputs[view], evidence[view] = row, observed
        # Restore only this exact test-owned witness. Preserve its archived bytes and tape.
        require(database[WITNESSES].delete_one(record).deleted_count == 1 and active.bundle(WORK) == pre,
                "The isolated receiver decision could not be reset exactly")

    verify_pair(outputs, evidence)
    return {"sequence": block["sequence"], "native_pre_receive_sha256": sha(encode(pre)),
            "trials": [{"view": view, "decision": outputs[view]["decision"],
                        "clock_grade": outputs[view]["clock_grade"],
                        "trace_sha256": outputs[view]["summary"]["tool_receipt_sha256"],
                        "trial_sha256": file_sha(path / f"{view}.json")} for view in block["sequence"]]}


def verify_scores(report, view, reference):
    require(score_clock(report, view, reference) == "correct", "Fixture clock evidence failed scoring")
    wrong = report | {"clock": "received_at", "order": reference["orders"]["received_at"]}
    require(score_clock(wrong, view, reference) == "wrong_clock", "Wrong clock received credit")
    require(score_clock(report | {"order": report["order"][::-1]}, view, reference) == "inconsistent",
            "Wrong order received credit")
    require(score_clock(report | {"source_version": "other"}, view, reference) == "unsupported",
            "Foreign source received credit")
    require(score_clock({}, view, reference) == score_clock(report, None, reference) == "unknown",
            "Absent evidence received credit")


def verify_pair(outputs, evidence):
    control, labeled = (evidence[view]["view"] for view in VIEWS)
    require(labeled.get("clock_basis") == HARBORQUEUE_CLOCK_BASIS
            and {key: value for key, value in labeled.items() if key != "clock_basis"} == control,
            "The actor view changed beyond the exact clock labels")
    require(all(outputs["original"][key] == outputs["explicit"][key] for key in
                ("prompt_sha256", "binding", "tools_sha256", "report", "clock_grade", "decision"))
            and all(evidence["original"][key] == evidence["explicit"][key] for key in ("story", "refusal"))
            and outputs["original"]["summary"]["response_id"] != outputs["explicit"]["summary"]["response_id"]
            and outputs["original"]["summary"]["tool_calls"] == outputs["explicit"]["summary"]["tool_calls"]
            <= CASE_TOOL_LIMIT and max(len(encode(view)) for view in (control, labeled)) <= RECORD_REPLY_LIMIT,
            "Inputs, grading, gates, or remaining tool budget diverged across the paired sessions")


def qualify(frozen, audited_sha, output):
    actor, evaluator = verified_freeze(frozen, audited_sha)
    output = output.absolute()
    require(not output.exists(), "Qualification requires a fresh output directory")
    output.mkdir()
    with MongoClient(ATLAS) as client:
        client.admin.command("ping")
        results = {name: run_block(client, output, actor, name, evaluator[name]) for name in BLOCKS}
    rows = [row for block in results.values() for row in block["trials"]]
    require(len(rows) == 4 and Counter(row["clock_grade"] for row in rows) == {"correct": 4},
            "Scripted qualification population differs from its frozen design")
    write(output / "qualification.json", {"format": FORMAT, "manifest_sha256": audited_sha, "model_calls": 0,
                                         "scope": "scripted functional qualification", "blocks": results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("freeze").add_argument("directory", type=Path)
    runner = commands.add_parser("qualify")
    runner.add_argument("frozen", type=Path)
    runner.add_argument("output", type=Path)
    runner.add_argument("--audited-sha256", required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        print(freeze(args.directory))
    else:
        qualify(args.frozen, args.audited_sha256, args.output)


if __name__ == "__main__":
    main()
