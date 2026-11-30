"""Freeze and run a full native paired-arm rehearsal with an offline responder."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path
import re
import sys

import relate

from account_runtime import RunAborted
from ceremony_routes import NO_EXTERNAL_STATEMENT
from conversation_routes import turn_keys
from native_actor import AdmissionDenied
from paired_arm_runtime import execute
from planner_rehearsal import RecordedProvider
from deadline_capture import effect_pin
from scheduler_runtime import SchedulerAbort
from study import ARMS, EFFORT, HERE, MODEL, file_sha, get, require, verify_frozen_inputs, write

RUNTIME_MODULES = (
    "account_runtime.py", "business_runtime.py", "case_sessions.py", "case_tool_server.py", "ceremony_routes.py",
    "conversation_routes.py", "deadline_capture.py", "live_night.py", "native_actor.py", "native_case_records.py", "native_stage.py",
    "native_world.py", "paired_arm_runtime.py", "paired_clock.py", "paired_journal.py", "paired_rehearsal.py", "planner_evidence.py",
    "planner_rehearsal.py", "planner_renderers.py", "records_routes.py", "relate_arm.py", "scheduler_runtime.py",
    "scope_check.py", "shared_genesis.py", "sprint_runtime.py", "study.py", "theme_renderer.py", "FULL-REHEARSAL-AUDIT.md",
    "work_routes.py", "six_effects.py",
)


def operating_reference_pin(path, common, genesis):
    if path is None:
        return {}
    require(path.is_absolute() and path.is_file() and not path.is_symlink(),
            "Operating references require one reviewed local artifact")
    record = get(path)
    require(record["common_inputs_sha256"] == common and record["genesis_inventory_sha256"] == genesis,
            "Operating references differ from the frozen common inputs or genesis")
    return {"operating_references": {"path": str(path), "sha256": file_sha(path)}}


def qualification_manifest(prepared, genesis, output, arm, name, operating_references=None, deadline_capture=None):
    inputs = verify_frozen_inputs(prepared)
    receipt = get(genesis / "genesis-receipt.json")
    sealed = get(genesis / "manifest.json")
    require(arm in ARMS and re.fullmatch(r"[a-z][a-z0-9]{0,10}", name), "Invalid fixture arm or run ID")
    require(receipt["manifest_sha256"] == file_sha(genesis / "manifest.json")
            and sealed["input_sha256"] == inputs["common_inputs_sha256"]
            and receipt["snapshot"]["snapshot_sha256"] == file_sha(genesis / "snapshot" / "manifest.json"),
            "Fixture genesis inputs differ from the sealed pair")
    draft = get(prepared / (arm + "-input-draft.json"))
    database = draft["database"].removesuffix("_" + arm) + "_verify_" + name + "_" + arm
    require(len(database.encode()) <= 63, "Rehearsal namespace too long")
    return {"arm": arm, "database": database, "execution_mode": "fixture", "run_id": name,
            "output": str(output), "original": sealed["source"], "common_inputs_sha256": inputs["common_inputs_sha256"],
            "genesis_snapshot_sha256": receipt["snapshot"]["snapshot_sha256"],
            "model": MODEL, "reasoning_effort": EFFORT, "max_sessions": draft["max_sessions"],
            "max_peer_sessions": 80, "python_sha256": file_sha(Path(sys.executable).resolve()),
            "runtime_dependencies": {name: version(name) for name in ("crewai", "pymongo", "PyYAML")},
            "relate_sha256": file_sha(next(Path(relate.__file__).resolve().parent.glob("*.so"))),
            **operating_reference_pin(operating_references, inputs["common_inputs_sha256"],
                                      receipt["snapshot"]["snapshot_sha256"]),
            **effect_pin(deadline_capture, inputs["common_inputs_sha256"], receipt["snapshot"]["snapshot_sha256"]),
            "files": {name: file_sha(HERE / name) for name in RUNTIME_MODULES}}


def replay_prefix(root):
    """Bind completed planning replies from a stopped live first day for offline replay."""
    if root is None:
        return None
    status = get(root / "stopped.json")
    require(status["status"] == "invalid" and status["manifest_sha256"] == file_sha(root / "manifest.json"),
            "Replay prefix is not from an exact stopped live attempt")
    sites = {"day_planner.py:1173", "day_planner.py:331", "day_planner.py:860",
             "flow.py:1160", "flow.py:1186", "flow.py:1250"}
    rows = []
    for folder in sorted((root / "runtime" / "model-sessions").glob("session-*")):
        request_path, response_path = folder / "request.json", folder / "result.json"
        request, response = get(request_path), get(response_path)
        binding = request["binding"]
        if binding["day"] != 1 or binding.get("site") not in sites:
            continue
        require(request["session_id"] == response["session_id"] and response["status"] == "completed"
                and (request["model"], request["reasoning_effort"]) == (MODEL, EFFORT)
                and (response["model"], response["reasoning_effort"]) == (MODEL, EFFORT),
                "Replay source response differs from its pinned request")
        rows.append({"route": [binding["site"], binding["principal"], binding["work"]],
                     "response": str(response_path), "sha256": file_sha(response_path),
                     "request_sha256": file_sha(request_path)})
    require(len(rows) == len({tuple(row["route"]) for row in rows}) == 18,
            "The recorded first-day replay requires all 18 planning and sprint replies")
    return {"attempt": str(root), "status_sha256": file_sha(root / "stopped.json"), "calls": rows}


class ArmRecorder:
    """Exercise native branches with deliberately cautious output and exact schemas."""

    def __init__(self, _root, manifest, roster):
        self.manifest, self.roster = manifest, roster
        self.calls = []
        self.stopped = None
        self.planning = RecordedProvider(roster, None)
        self.replay = {tuple(row["route"]): row for row in (manifest.get("replay_prefix") or {}).get("calls", [])}
        self.exercised_replay = set()

    def check_account(self):
        pass

    def stop(self, reason):
        self.stopped = reason

    def call_model(self, *, messages, model, reasoning_effort, session_id, binding, schema=None, scoped_tools=None):
        require(self.stopped is None, "Fixture stopped before a later native model call")
        require(len(self.calls) < self.manifest["max_sessions"] and model == MODEL and reasoning_effort == EFFORT,
                "Fixture changed the frozen model route or exceeded caps")
        site = binding.get("site", "coherence:night")
        self.calls.append({"site": site, "phase": binding["phase"], "day": binding["day"]})
        route = (site, binding.get("principal"), binding.get("work"))
        if binding["day"] == 1 and route in self.replay:
            row = self.replay[route]
            require(route not in self.exercised_replay and file_sha(Path(row["response"])) == row["sha256"],
                    "Live-prefix fixture changed or repeated a recorded planning reply")
            self.exercised_replay.add(route)
            return {"output_text": get(Path(row["response"]))["output_text"], "response_id": session_id,
                    "model": MODEL, "reasoning_effort": EFFORT}
        body = json.loads(messages[1]["content"])
        if "work_state" in body:
            response = reply(site, body["work_state"], body["context"])
        elif binding["phase"] == "night":
            response = {"disposition": "no_change", "note": "Preserve the verified source wording."}
        elif site == "case:work":
            require(scoped_tools is not None and "scope" in body, "Case wiring does not have native tools")
            query = {"query": "AH EXT current delivery handoff evidence"}
            item = {"type": "mcp_tool_call", "id": session_id, "server": scoped_tools.server_name,
                    "tool": "case_search", "arguments": query}
            result = scoped_tools._handle({"method": "tools/call",
                                           "params": {"name": "case_search", "arguments": query}})
            require(not result["isError"], "Rehearsal case reader refused the scheduled scope")
            events = [
                {"type": "item.started", "item": item},
                {"type": "item.completed", "item": {**item, "status": "completed", "result": result}},
            ]
            if session_id.startswith("case-effect:"):
                def call(name, arguments):
                    entry = dict(item, id=f"{session_id}:{name}", tool=name, arguments=arguments)
                    answer = scoped_tools._handle({"method": "tools/call",
                                                   "params": {"name": name, "arguments": arguments}})
                    require(not answer["isError"], f"Scripted native effect operation failed: {answer}")
                    events.extend(({"type": "item.started", "item": entry},
                                   {"type": "item.completed", "item": dict(entry, status="completed", result=answer)}))
                    return json.loads(answer["content"][0]["text"])

                state = call("case_effect", {})
                role = session_id.rsplit(":", 1)[1]
                if role == "authority":
                    call("case_authorize_effect", {"proposal": state["draft"]})
                elif role == "executor":
                    call("case_apply_effect", {"receipt_id": state["approved"]})
                else:
                    call("case_witness_effect", {"receipt_id": state["applied"]})
            scoped_tools.filter_events(events)
            response = "Offline recorded case control."
        elif site == "day_planner.py:331":
            team = binding["work"].removeprefix("planning:department:")
            active = [row["name"] for row in self.roster["employees"] if row["team"] == f"department:{team}"
                      and row["from_day"] <= binding["day"] < row["until_day"]]
            response = {"dept_theme": "Review current work", "planner_reasoning": "Review routine operations.",
                        "engineer_plans": [{"name": name, "focus_note": "Review the queue",
                                            "agenda": [{"activity_type": "deep_work", "description": "Review the queue",
                                                        "estimated_hrs": 1.0}]} for name in active]}
        else:
            return self.planning.call_model(messages=messages, model=model, reasoning_effort=reasoning_effort,
                                            session_id=session_id, binding=binding, schema=schema)
        output = response if isinstance(response, str) else json.dumps(response)
        return {"output_text": output, "response_id": session_id, "model": model, "reasoning_effort": reasoning_effort}


def reply(site, facts, context):
    ordinal = int(site.rsplit(":", 1)[1])
    note = "I checked the recorded scope and left the result open for verification."
    if "scheduled_speakers" in facts:
        if "host" in facts:
            return {"opening": note, "discussion": [{"speaker": name, "message": note}
                                                     for name in facts["scheduled_speakers"] if name != facts["host"]],
                    "closing": note}
        return dict.fromkeys(turn_keys(facts), note)
    if ordinal in {1404, 1949}:
        return {"message": note, "summary": "The participants left the result open."} if facts["final"] else facts["speaker"] + ": " + note
    if ordinal == 3127:
        return {"outcome": "unresolved", "gap_domain": "evidence", "evidence": note}
    if ordinal == 346:
        return {"comment": note, facts["completion_flag"]: False}
    if ordinal == 946:
        return {"comment": note, "verdict": "changes_requested"}
    if ordinal == 2794:
        author = facts.get("author") or facts.get("review_reply", {}).get("author") or context.get("persona")
        return author + ": " + note
    if ordinal == 472:
        return "## What Changed\nThe scoped work still needs a recorded check.\n\n## Why\nKeep the result open until review."
    if ordinal in {2361, 2508}:
        ticket = facts.get("ticket_id") or facts.get("ticket", {}).get("id")
        return {"subject": f"Update on {ticket}" if ordinal == 2361 else "Progress update", "body": note}
    if ordinal in {819, 884}:
        field = "comment" if ordinal == 819 else "monitor_name"
        return [{"id": row["id"], field: note} for row in facts["rows"]]
    if ordinal in {300, 417, 690}:
        body = {"markdown_doc": "## Review\nThe evidence leaves an open question.", "aliases": ["verification"]}
        if ordinal == 417:
            body.update(new_tickets=[], self_audit={})
        return body
    if ordinal == 1647:
        return ("## What Went Well\nThe team preserved dated evidence.\n## What Didn't\n"
                "Some testimony remains unavailable.\n## Action Items\nLian to review evidence next sprint."
                if "scrum" in str(facts).casefold() else "- Review documented facts.\n- Keep open items.\n- Review provenance.")
    if ordinal == 2737:
        return NO_EXTERNAL_STATEMENT + " Ask the liaison to obtain a dated account."
    if ordinal == 1099:
        if facts["category"] == "vendor":
            return "SUBJECT: Service question\n---\nCan you confirm the current support status?"
        return {"subject": "Support follow-up", "body": "Can you confirm the next step for our team?",
                "email_type": facts["intent"]}
    if ordinal in {736, 1385}:
        body = {"body": note, "crm_stage": facts.get("stage", "Prospecting")}
        if ordinal == 1385:
            body["email_type"] = "question"
        return body
    return note


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "execute"))
    parser.add_argument("prepared", type=Path)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("value")
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--replay-prefix", type=Path, help="Offline only. Use the pinned stopped first-day replies.")
    parser.add_argument("--operating-references", type=Path, help="Admit exact shared startup operating references.")
    parser.add_argument("--deadline-capture", type=Path, help="Bind the matched reviewed operational grants.")
    args = parser.parse_args()
    prepared, genesis, output = (path.resolve() for path in (args.prepared, args.genesis, args.output))
    record = output / "manifest.json"
    references = args.operating_references.absolute() if args.operating_references else None
    capture = args.deadline_capture.absolute() if args.deadline_capture else None
    if args.action == "freeze":
        require(not output.exists() and args.arm is not None, "Provide an arm and a fresh rehearsal destination")
        manifest = qualification_manifest(prepared, genesis, output, args.arm, args.value, references, capture)
        if args.replay_prefix:
            manifest["replay_prefix"] = replay_prefix(args.replay_prefix.resolve())
        output.mkdir()
        write(record, manifest)
        print(file_sha(record))
        return
    try:
        manifest = get(record)
        expected = qualification_manifest(prepared, genesis, output, manifest["arm"], manifest["run_id"], references, capture)
        if "replay_prefix" in manifest:
            expected["replay_prefix"] = replay_prefix(Path(manifest["replay_prefix"]["attempt"]))
        require(file_sha(record) == args.value and manifest == expected,
            "Offline qualification digest or scope changed")
        result = execute(prepared, genesis, Path(manifest["original"]), output, manifest, ArmRecorder)
    except (RunAborted, SchedulerAbort, AdmissionDenied, RuntimeError, ValueError, OSError) as exc:
        failure = output / "stopped.json"
        if not failure.exists():
            write(failure, {"manifest_sha256": args.value, "mode": "fixture", "actual_provider_calls": 0,
                            "reason": str(exc), "scored_arms": 0})
        raise
    print(json.dumps({key: value for key, value in result.items() if key in
                      {"arm", "mode", "native", "fixture_routes", "actual_provider_calls"}}, indent=2))


if __name__ == "__main__":
    main()
