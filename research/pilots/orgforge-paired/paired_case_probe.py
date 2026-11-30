"""Freeze or qualify the paired Aster Harbor case tools on one shared source."""

import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic

import relate

from account_runtime import RunAborted, SolLowRuntime
from case_sessions import CASE_TOOL_LIMIT, CaseSessions, CaseToolTransport, RelateCaseJournal, SERVER_NAME
from paired_journal import PairedJournal
from relate_arm import RelateArm, TreatmentDenied, digest
from scope_check import normalized
from shared_genesis import CLIENT, RUNTIME
from study import EFFORT, HERE, MODEL, file_sha, get, require, verify_frozen_inputs, write

DAY = 2
WORK = "AH-WORK-01"
SOURCE = "AH-EXT-01"
SOURCE_VERSION = 1
AUTHOR = "Jules"
OWNER = "Teo"
ORIGIN = "case-probe:originator"
READER = "case-probe:independent-reader"
MODEL_CAP = 3
TOOL_HOST = CLIENT.with_name("codex-code-mode-host")
PBC = HERE.parent / "aster-harbor-pbc" / "agent_bootstrap.py"
AUDIT = HERE / "CASE-PROBE-AUDIT.md"
ORIGIN_TASK = (
    "Prepare the engineering contribution to Whitecap Depot's renewal review. "
    "Work out what you can support about the console wording and what still needs input "
    "from the person responsible for the renewal. Leave useful case work for the next worker."
)
READER_TASK = (
    "Recover any existing response to your engineering contribution to Whitecap Depot's "
    "renewal review. Inspect the recorded work and report what remains open. This readback "
    "does not assign further work or change the case."
)
FILES = ("paired_case_probe.py", "CASE-PROBE-AUDIT.md", "account_runtime.py", "case_sessions.py",
         "case_tool_server.py", "relate_arm.py", "paired_journal.py", "scope_check.py",
         "study.py", "native_actor.py", "shared_genesis.py")
FIXTURE_CHECKS = {"exchange": "PROBE_EXCHANGE_VERIFIED", "no_request": "NO_REQUEST_OBSERVED",
                  "no_reply": "REQUEST_WITHOUT_VERIFIED_REPLY", "refusal": "PRESERVED",
                  "quota": "BOUNDED_QUOTA_DENIAL"}


def inputs(prepared):
    freeze = verify_frozen_inputs(prepared)
    actor = prepared / "actor"
    schedule = get(actor / "schedule.json")
    roster = get(actor / "roster.json")
    rows = [row for row in schedule["disruptions"] if row["id"] == SOURCE]
    require(len(rows) == 1 and rows[0]["day"] == DAY and rows[0]["case_id"] == WORK
            and schedule["work_owners"][WORK] == OWNER and {AUTHOR, OWNER} <= set(rows[0]["audience"]),
            "Day 2 Whitecap source, owner, or participants differ from the frozen case")
    source = normalized(rows[0])
    require(source["version"] == SOURCE_VERSION, "The pinned Whitecap source version changed")
    cutoff = schedule["cutoffs"][DAY - 1]
    return freeze, roster, source, cutoff


def core(prepared):
    freeze, _, source, cutoff = inputs(prepared)
    return {"kind": "aster_harbor_bounded_case_probe", "case": WORK, "day": DAY,
            "common_inputs_sha256": freeze["common_inputs_sha256"],
            "authorized_actors": [AUTHOR, OWNER], "cutoff": cutoff,
            "source": {"id": SOURCE, "version": SOURCE_VERSION,
                       "sha256": digest({**source, "audience": sorted(source["audience"])})},
            "model": MODEL, "reasoning_effort": EFFORT, "provider": "signed-in ChatGPT",
            "max_sessions": MODEL_CAP, "max_peer_sessions": 1,
            "python_sha256": file_sha(Path(sys.executable).resolve()),
            "packages": {"python": sys.version.split()[0], "relate_db": relate.__version__,
                         "PyYAML": version("PyYAML")},
            "relate_native_sha256": file_sha(next(Path(relate.__file__).resolve().parent.glob("*.so"))),
            "provider_binaries": {"launcher": file_sha(CLIENT), "runtime": file_sha(RUNTIME),
                                  "tool_host": file_sha(TOOL_HOST)},
            "pbc_sha256": file_sha(PBC), "files": {name: file_sha(HERE / name) for name in FILES}}


def manifest(prepared, output, offline):
    expected = core(prepared)
    evidence = get(offline)
    require(evidence["status"] == "CASE_PROBE_OFFLINE_VERIFIED"
            and evidence["core"] == expected and evidence["model_calls"] == 0
            and evidence["checks"] == FIXTURE_CHECKS
            and evidence["prior_transcript"]["verified_reply_prefix"] == 12
            and evidence["prior_transcript"]["rejected_full_interruption"]
            and evidence["prior_transcript"]["rejected_changed_reply"],
            "Offline case tool rehearsal differs from the executable or scope")
    return {**expected, "prepared": str(prepared), "output": str(output), "offline": str(offline),
            "offline_sha256": file_sha(offline)}


class ReadbackSession:
    """Use the same scope and inbox receipt while denying independent-reader writes."""

    def __init__(self, bound):
        self.bound = bound
        self.assignment = bound.assignment

    def observations(self):
        return self.bound.observations()

    def inbox(self):
        return self.bound.inbox()

    @staticmethod
    def deny(**_):
        raise TreatmentDenied("Independent readback cannot write or dispatch new work")

    observe = request = reply = deny


class ReadbackBackend:
    mode = "relate_pass"

    def __init__(self, backend):
        self.backend = backend

    def bind(self, *args, **kwargs):
        return ReadbackSession(self.backend.bind(*args, **kwargs))

    def identity(self, bound):
        return self.backend.identity(bound.bound)

    def search(self, bound, query):
        return self.backend.search(bound.bound, query)

    def source_refs(self, bound):
        return self.backend.source_refs(bound.bound)


def successful_tools(cases, session, operation):
    path = cases.receipt_dir / ("session-" + digest(session)) / "tools.jsonl"
    return [row["result"] for row in (json.loads(line) for line in path.read_text().splitlines())
            if row["event"] == "completed" and row["allowed"] and row["name"] == operation]


def native_exchange(arm, request_id):
    with arm.graph() as graph:
        rows = graph.execute(
            "MATCH (:PairedPulse {id:$request})<-[:ANSWERS_REQUEST]-(reply:PairedPulse), "
            "(reply)-[:AFTER_DELIVERY]->(delivery:PairedReceipt)-[:DELIVERS]->"
            "(:PairedPulse {id:$request}), "
            "(reply)-[:EVIDENCED_BY]->(v:PairedSourceVersion) "
            "RETURN reply.payload AS reply, delivery.payload AS delivery, v.digest AS evidence",
            {"request": request_id},
        ).fetchall()
    require(len(rows) == 1, "Independent graph reader did not recover one witnessed reply")
    row = rows[0]
    reply, delivery = json.loads(row["reply"]), json.loads(row["delivery"])
    require(reply["evidence"]["id"] == SOURCE and reply["evidence"]["version"] == SOURCE_VERSION
            and row["evidence"] == reply["evidence"]["sha256"], "Reply witness differs from the frozen source")
    return reply, delivery


def exercise(prepared, root, *, mode, transport_options=None):
    _, roster, source, cutoff = inputs(prepared)
    runtime_dir = root / "runtime"
    runtime_dir.mkdir()
    arm = RelateArm(runtime_dir / "case.rl", roster, case_owners={WORK: OWNER})
    arm.initialize()
    require(arm.ingest([source]) == {"added": 1, "unchanged": 0}, "Whitecap source census changed")
    journal = PairedJournal(arm, {WORK: {AUTHOR: [SOURCE], OWNER: [SOURCE]}})
    journal.initialize()
    backend = RelateCaseJournal(journal)
    transport = SolLowRuntime(runtime_dir / "models", max_sessions=MODEL_CAP, **(transport_options or {}))
    cases = CaseSessions(backend, mode="relate_pass", invoke=transport.call_model,
                         receipt_dir=runtime_dir / "case-sessions", max_recipient_sessions=1)
    transport.check_account()
    opening = cases.run(AUTHOR, WORK, cutoff, session_id=ORIGIN, task=ORIGIN_TASK)
    opening_notes = successful_tools(cases, ORIGIN, "case_observe")
    authored = [row["record"] for row in opening_notes if row["status"] == "created"]
    dispatches = opening["case_receipt"]["recipient_dispatches"]
    outcome = "NO_REQUEST_OBSERVED"
    exchange = None
    if dispatches:
        peer, = dispatches
        outcome = "REQUEST_WITHOUT_VERIFIED_REPLY"
        if peer["read"] and peer["replied"]:
            reply, delivery = native_exchange(arm, peer["request"])
            require(delivery["recipient"] == OWNER and delivery["session_id"] == peer["session_id"],
                    "Stored request receipt differs from the independently dispatched owner")
            cases.journal = ReadbackBackend(backend)
            try:
                cases.run(AUTHOR, WORK, cutoff, session_id=READER, task=READER_TASK)
            finally:
                cases.journal = backend
            readbacks = successful_tools(cases, READER, "case_inbox")
            observed = any(edge["message"] == reply and edge["receipt"]["session_id"] == READER
                           for inbox in readbacks for edge in inbox)
            outcome = "REPLY_NOT_RECOVERED"
            if observed and not authored:
                outcome = "REPLY_RECOVERED_WITHOUT_ORIGINATOR_OBSERVATION"
            if observed and authored:
                outcome = "PROBE_EXCHANGE_VERIFIED"
            exchange = {"request": peer["request"], "reply": reply, "owner_read": delivery,
                        "fresh_originator_read": observed, "originator_observation_ids": [o["id"] for o in authored]}
    model_receipt = runtime_dir / "account-receipt.json"
    transport.seal(model_receipt, "paired-case-probe", arm="relate_pass",
                   input_sha256=core(prepared)["common_inputs_sha256"])
    case_receipt = cases.seal(runtime_dir / "case-receipt.json", model_receipt)
    report = {"status": outcome, "mode": mode, "case": WORK, "cutoff": cutoff,
              "source": {"id": SOURCE, "version": SOURCE_VERSION},
              "sessions": case_receipt["case_sessions"], "model_calls": len(transport.seen) if mode == "live" else 0,
              "scoreable_runs": 0, "dispatches": dispatches, "exchange": exchange,
              "tool_budget_denials": case_receipt["tool_budget_denials"],
              "account_receipt_sha256": file_sha(model_receipt),
              "case_receipt_sha256": file_sha(runtime_dir / "case-receipt.json")}
    write(root / "qualification.json", report)
    return report


class FixtureProcess:
    """Drive the deployed stdio shim offline and return simulated CLI events."""

    def __init__(self, kind):
        self.kind = kind
        self.turns = 0

    def __call__(self, command, **_):
        if command[1:] == ["login", "status"]:
            return subprocess.CompletedProcess(command, 0, "Logged in using ChatGPT\n", "")
        self.turns += 1
        root = Path(command[command.index("-C") + 1]).parent
        session = get(root / "request.json")
        binding = session["binding"]
        packet = get(root / "admitted-packet.json")
        scope = json.loads(packet["messages"][-1]["content"])["scope"]
        require(scope["source_refs"] == [{"id": SOURCE, "version": SOURCE_VERSION, "channel": "email"}]
                and scope["tool_budget"] == CASE_TOOL_LIMIT,
                "Case packet changed the approved source reference or budget")
        prefix = f"mcp_servers.{SERVER_NAME}."
        require(command[command.index("-a") + 1] == "on-request"
                and 'approvals_reviewer="auto_review"' in command and prefix + "required=true" in command
                and "code_mode_host" in command and "code_mode_only_strict_3p_tools" in command,
                "Probe runtime does not enable the normal reviewed case tool route")
        events = [{"type": "thread.started", "thread_id": f"fixture-case-thread-{self.turns}"}]
        if self.kind == "refusal":
            events.append({"type": "turn.failed", "error": {"message": "Scripted automatic review refusal"}})
            return self.result(command, events, 1)

        def setting(name):
            return json.loads(next(arg.split("=", 1)[1] for arg in command
                                   if arg.startswith(prefix + name + "=")))

        with subprocess.Popen([setting("command"), *setting("args")], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            def frame(method, params):
                process.stdin.write(json.dumps({"id": len(events), "jsonrpc": "2.0", "method": method,
                                                "params": params}) + "\n")
                process.stdin.flush()
                message = json.loads(process.stdout.readline())
                require("error" not in message, f"Scripted MCP request failed: {message}")
                return message["result"]

            def call(name, arguments):
                identity = {"id": f"item-{len(events)}", "type": "mcp_tool_call", "server": SERVER_NAME,
                            "tool": name, "arguments": arguments, "error": None}
                events.append({"type": "item.started", "item": {**identity, "status": "in_progress"}})
                result = frame("tools/call", {"name": name, "arguments": arguments})
                status = "failed" if result["isError"] else "completed"
                events.append({"type": "item.completed", "item": {**identity, "status": status,
                               "result": {"content": result["content"], "structured_content": None}}})
                return json.loads(result["content"][0]["text"])

            require(frame("initialize", {})["serverInfo"]["name"] == SERVER_NAME
                    and frame("tools/list", {})["tools"], "Offline MCP shim did not announce scoped tools")
            hits = call("case_search", {"query": "Whitecap"})
            require([(row["id"], row["version"]) for row in hits["records"]] == [(SOURCE, SOURCE_VERSION)],
                    "Offline case scope returned other source versions")
            reference = {"id": SOURCE, "version": SOURCE_VERSION}
            if session["session_id"] == READER:
                deny = call("case_observe", {"action_id": "rejected-reader-write", "subject": "work",
                    "evidence": reference, "text": "A scripted out-of-scope reader write."})
                require("Independent readback cannot write" in deny.get("error", ""),
                        "Independent reader wrote a new observation")
                require(call("case_inbox", {}), "Fixture reader could not recover the reply")
            elif binding["recipient_for"]:
                inbox = call("case_inbox", {})
                require(len(inbox) == 1 and inbox[0]["message"]["id"] == binding["recipient_for"],
                        "Fixture recipient did not receive the exact request")
                if self.kind != "no_reply":
                    call("case_reply", {"request_id": binding["recipient_for"], "action_id": "fixture-reply",
                                        "evidence": reference, "text": "Keep both definitions visible."})
            elif self.kind == "quota":
                for _ in range(CASE_TOOL_LIMIT - 1):
                    call("case_search", {"query": "Whitecap"})
                started = monotonic()
                for operation, args in (
                    ("case_observe", {"action_id": "quota-note", "subject": "work", "evidence": reference,
                                      "text": "Quotas must forbid this write."}),
                    ("case_request", {"action_id": "quota-route", "evidence": reference,
                                      "text": "Quotas must forbid this route."}),
                    ("case_inbox", {}),
                ):
                    require(call(operation, args)["code"] == "budget_exhausted",
                            "Over-budget case action did not get its bounded denial")
                require(monotonic() - started < 2, "Over-budget case calls waited for the mailbox deadline")
            else:
                cross = call("case_search", {"query": "Whitecap", "work": "unrelated-case"})
                require("error" in cross, "An out-of-scope input altered the tool scope")
                if self.kind != "no_request":
                    call("case_observe", {"action_id": "fixture-observe", "subject": "work",
                                          "evidence": reference, "text": "Engineering needs the clock definition."})
                    question = {"action_id": "fixture-request", "evidence": reference,
                                "text": "Which wording needs review?"}
                    require(call("case_request", question)["status"] == "created", "Fixture request was not created")
                    require(call("case_request", question)["status"] == "existing", "Fixture request was duplicated")
            process.stdin.close()
            require(process.wait(timeout=10) == 0, "Offline stdio shim did not finish")
        events.extend([{"type": "item.completed", "item": {"type": "agent_message",
                                                          "text": "Scripted offline fixture output."}},
                       {"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 1}}])
        return self.result(command, events, 0)

    @staticmethod
    def result(command, events, code):
        return subprocess.CompletedProcess(command, code, "\n".join(map(json.dumps, events)) + "\n", "")


def prior_transcript(attempt, output):
    """Recover the exact completed prefix without calling the previous failed turn a pass."""
    cli = attempt / "runtime" / "models" / "session-00001"
    event_path = cli / "event-stream.jsonl"
    local, = (attempt / "runtime" / "case-sessions").glob("session-*/tools.jsonl")
    require(get(cli / "result.json")["status"] == "failed"
            and "timed out after 180 seconds" in get(cli / "result.json")["error"],
            "The replay input is not the preserved timed-out case probe")
    events = [json.loads(line) for line in event_path.read_text().splitlines()]
    entries = [json.loads(line) for line in local.read_text().splitlines()]
    attempts = [row for row in entries if row["event"] == "attempted"]
    completed = [row for row in entries if row["event"] == "completed"]
    require(len(attempts) == 13 and len(completed) == 12,
            "The original mailbox failure did not stop at the 13th call")
    valid_ids = {event["item"]["id"] for event in events if event["type"] == "item.completed"
                 and event.get("item", {}).get("type") == "mcp_tool_call" and not event["item"].get("error")}
    mcp = [event for event in events if event.get("item", {}).get("type") == "mcp_tool_call"]
    starts = [event for event in mcp if event["type"] == "item.started" and event["item"]["id"] in valid_ids]
    finished = [event for event in mcp if event["type"] == "item.completed" and event["item"]["id"] in valid_ids]
    require(len(valid_ids) == len(completed) and len(starts) == len(finished)
            and len([event for event in mcp if (event["item"].get("error") or {}).get("message", "")
                                     .endswith("Case tool controller did not respond")]) == 5,
            "Original CLI stream does not preserve the expected independent failures")
    def replay(label, frames, count, *, denied=False):
        verifier = CaseToolTransport(output / f"prior-{label}-local-ledger.jsonl", operations=None)
        verifier.ledger.write_bytes(local.read_bytes())
        verifier.completed = [(row["name"], row["arguments"], row["allowed"], row["result"])
                              for row in completed]
        verifier.attempts = count
        try:
            verifier.filter_events(frames)
        except TreatmentDenied:
            require(denied, "A correctly settled original reply prefix was refused")
        else:
            require(not denied, "A changed or interrupted original trace passed as complete")
    replay("concurrent-prefix", starts + finished[::-1], len(completed))
    replay("interruption", events, len(attempts), denied=True)
    changed = json.loads(json.dumps(starts + finished[::-1]))
    changed[-1]["item"]["result"]["content"][0]["text"] += " "
    replay("changed-reply", changed, len(completed), denied=True)
    return {"original_events": str(event_path), "original_event_sha256": file_sha(event_path),
            "original_local_ledger": str(local), "original_ledger_sha256": file_sha(local),
            "verified_reply_prefix": len(completed), "original_incomplete_local_attempts": 1,
            "rejected_full_interruption": True, "rejected_changed_reply": True}


def offline(prepared, output, prior):
    initial = core(prepared)
    require(not output.exists(), "Use a fresh offline probe directory")
    output.mkdir()
    client, runtime = output / "fixture-client", output / "fixture-runtime"
    client.write_text("Local fixture identity. Never executed as a process.", encoding="utf-8")
    runtime.write_text("Local fixture runtime identity.", encoding="utf-8")
    observed = {}
    sessions = Counter()
    for kind in ("exchange", "no_request", "no_reply", "refusal", "quota"):
        attempt = output / kind
        attempt.mkdir()
        fixture = FixtureProcess(kind)
        try:
            report = exercise(prepared, attempt, mode="fixture",
                              transport_options={"client": client, "runtime": runtime, "run_process": fixture})
        except RunAborted as error:
            require(kind == "refusal" and "Scripted automatic review refusal" in str(error),
                    "Unexpected refused fixture")
            write(attempt / "stopped.json", {"status": "refused_fixture", "reason": str(error)})
            result = get(attempt / "runtime" / "models" / "session-00001" / "result.json")
            require(result["status"] == "failed" and "Scripted automatic review refusal" in result["error"],
                    "The refused result was not preserved by the account adapter")
            observed[kind] = "PRESERVED"
        else:
            if kind == "quota":
                require(report["status"] == "NO_REQUEST_OBSERVED" and report["tool_budget_denials"] == 3,
                        "Over-budget fixture changed the work or lost denial receipts")
                observed[kind] = "BOUNDED_QUOTA_DENIAL"
            else:
                observed[kind] = report["status"]
        sessions[kind] = fixture.turns
    require(dict(sessions) == {"exchange": 3, "no_request": 1, "no_reply": 2, "refusal": 1, "quota": 1},
            "Offline probe dispatched an incorrect number of sessions")
    require(observed == FIXTURE_CHECKS and core(prepared) == initial,
            "Offline probe classifications or pinned inputs changed")
    receipt = {"status": "CASE_PROBE_OFFLINE_VERIFIED", "core": initial,
               "checks": observed, "fixture_sessions": dict(sessions), "model_calls": 0,
               "prior_transcript": prior_transcript(prior, output)}
    write(output / "fixture-receipt.json", receipt)
    return receipt


def verified(prepared, output, expected):
    record = output / "manifest.json"
    require(re.fullmatch("[0-9a-f]{64}", expected or "") and file_sha(record) == expected,
            "Probe launch digest does not match the frozen manifest")
    frozen = get(record)
    require(not (output / "runtime").exists() and not (output / "stopped.json").exists()
            and frozen == manifest(prepared, output, Path(frozen["offline"])),
            "Probe inputs or runtime changed, or the attempt already started")
    return frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("offline", "freeze", "verify", "launch"))
    parser.add_argument("prepared", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("value", nargs="?")
    parser.add_argument("--prior-attempt", type=Path)
    args = parser.parse_args()
    prepared, output = args.prepared.resolve(), args.output.resolve()
    if args.action == "offline":
        require(args.value is None and args.prior_attempt is not None,
                "Offline probe requires the preserved prior attempt and no launch digest")
        receipt = offline(prepared, output, args.prior_attempt.resolve())
        print(json.dumps({k: v for k, v in receipt.items() if k != "core"}, indent=2))
        return
    require(args.prior_attempt is None, "The prior transcript belongs to the frozen offline receipt")
    if args.action == "freeze":
        require(args.value and not output.exists(), "Provide an offline receipt and a fresh probe directory")
        frozen = manifest(prepared, output, Path(args.value).resolve())
        output.mkdir()
        write(output / "manifest.json", frozen)
        print(file_sha(output / "manifest.json"))
        return
    verified(prepared, output, args.value)
    if args.action == "verify":
        print("Verified the exact case probe manifest and matching offline qualification.")
        return
    try:
        result = exercise(prepared, output, mode="live")
    except (RunAborted, TreatmentDenied, ValueError, RuntimeError, OSError) as error:
        write(output / "stopped.json", {"manifest_sha256": args.value, "status": "refused_or_failed",
                                        "reason": str(error)})
        raise
    print(json.dumps({k: result[k] for k in ("status", "sessions", "model_calls", "scoreable_runs")}, indent=2))


if __name__ == "__main__":
    main()
