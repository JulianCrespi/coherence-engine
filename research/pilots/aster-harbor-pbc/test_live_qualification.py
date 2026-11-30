"""Run the adversarial controls with real Relate stores and zero model calls."""

from copy import deepcopy
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import relate

from employee_tools import Denied, EmployeeTools, initialize
from live_qualification import HERE, MAX_TOOL_CALLS, account_command, launch, load, save
from observation_journal import ObservationDenied


def check(conditions, name, result):
    if not result:
        raise AssertionError(name)
    conditions.append(name)


def deny(conditions, name, fn, expected=Denied):
    try:
        fn()
    except expected:
        conditions.append(name)
    else:
        raise AssertionError(name)


def execute(roster):
    inputs = load(HERE / "qualification-inputs.json")
    commercial, engineering, night, reader = inputs["sessions"]
    records = inputs["records"]
    records.extend([
        {**records[0], "id": "future-record", "recorded_at": "2026-11-24T08:00:00-03:00"},
        {**records[0], "id": "evaluator-record", "channel": "evaluator"},
    ])
    checks = []
    with TemporaryDirectory(prefix="aster-harbor-offline-") as root:
        root = Path(root)
        runtime = root / "runtime"
        runtime.mkdir()
        path = runtime / "work.rl"
        initialize(path, inputs, roster)
        with relate.connect(str(path)) as graph:
            bind = lambda values: EmployeeTools(graph, values, inputs["work_id"])
            deny(checks, "Unknown identity refused before model entry",
                 lambda: bind({**commercial, "employee": "Unassigned"}))
            deny(checks, "Expired identity refused before model entry",
                 lambda: bind({**commercial, "employee": "Ava"}))
            deny(checks, "Active employee outside work scope refused",
                 lambda: bind({**commercial, "employee": "Mina"}))
            deny(checks, "Clock cannot move beyond bound simulation day",
                 lambda: bind({**commercial, "cutoff": "2026-11-23T17:30:00-03:00"}))
            deny(checks, "Active identity cannot request another work ID",
                 lambda: EmployeeTools(graph, commercial, "outside-work"))
            seller = bind(commercial)
            recipient = bind(engineering)
            check(checks, "PBC context identifies bootstrap and work grants separately",
                  recipient.context["identity"]["allowed_operations"] == ["bootstrap.read"]
                  and set(recipient.context["work"]["operations"])
                  == {"read_work", "journal", "request_input", "reply"})
            check(checks, "Role and cutoff reveal only two eligible source versions",
                  [row["id"] for row in seller.call("read_work", {})["records"]] == ["AHQ-101", "AHQ-103"])
            check(checks, "Evaluator rows never enter the graph", graph.execute(
                "MATCH (e:EvidenceEvent {id:'evaluator-record'}) RETURN count(e) AS n").single()["n"] == 0)
            deny(checks, "Another role's source refused for writing",
                 lambda: seller.call("journal", {"subject": "work", "source": "AHQ-102", "text": "Test"}))
            deny(checks, "Future source refused for writing",
                 lambda: seller.call("journal", {"subject": "work", "source": "future-record", "text": "Test"}))
            deny(checks, "Unknown evidence cannot support a write",
                 lambda: seller.call("journal", {"subject": "work", "source": "unknown", "text": "Test"}))
            deny(checks, "Generic peer observation refused",
                 lambda: seller.call("journal", {"subject": "peer", "source": "AHQ-101", "text": "Test"}),
                 ObservationDenied)
            deny(checks, "A model cannot supply its own identity or cutoff",
                 lambda: seller.call("read_work", {"employee": "Jules", "cutoff": reader["cutoff"]}))
            deny(checks, "Unregistered operations refused",
                 lambda: seller.call("execute", {"query": "RETURN 1"}))
            deny(checks, "Missing request cannot produce a reply",
                 lambda: recipient.call("reply", {"request": "missing", "source": "AHQ-102", "text": "Test"}))
            for subject in ("owner", "self", "work"):
                result = seller.call("journal", {"subject": subject, "source": "AHQ-101",
                                                 "text": "Fixture observation."})
                check(checks, f"Journal admits explicit {subject} subject", result["status"] == "created")
            args = {"source": "AHQ-101", "text": "Fixture request."}
            request = seller.call("request_input", args)
            check(checks, "First dispatch creates one pulse", request["status"] == "created")
            check(checks, "Identical dispatch retains first pulse",
                  seller.call("request_input", args) == {"id": request["id"], "status": "existing"})
            deny(checks, "Changed body cannot reuse a dispatch",
                 lambda: seller.call("request_input", {**args, "text": "Changed request"}))
            deny(checks, "Sender cannot reply on behalf of the addressed peer",
                 lambda: seller.call("reply", {"request": request["id"], **args}))
            check(checks, "Recipient's scoped read contains the request",
                  [p["id"] for p in recipient.call("read_work", {})["pulses"]] == [request["id"]])
            reply = recipient.call("reply", {"request": request["id"], "source": "AHQ-102",
                                             "text": "Fixture reply."})
            check(checks, "Native graph links the reply to the original request",
                  graph.execute("MATCH (:Pulse {id:$reply})-[:ANSWERS_REQUEST]->(:Pulse {id:$request}) "
                                "RETURN count(*) AS n", {"request": request["id"], "reply": reply["id"]})
                  .single()["n"] == 1)
            curator = bind(night)
            pre = curator.call("read_work", {})
            payload = {"disposition": "candidate", "raw_term": "current",
                       "note": "Threshold and agreement remain open.",
                       "term_spans": [{"source": r["id"], "quote": r["text"],
                                       "meaning": meaning} for r, meaning in zip(records, (
                                           "An operational question", "Receipt order", "Device sample age"))]}
            bad = deepcopy(payload)
            bad["term_spans"][1]["quote"] = "A nonexistent quote about current."
            deny(checks, "Unsupported meaning quote refused", lambda: curator.call("record_review", bad))
            bad = deepcopy(payload)
            bad["term_spans"].pop()
            deny(checks, "Candidate dropping an admitted sense refused",
                 lambda: curator.call("record_review", bad))
            bad = deepcopy(payload)
            for span in bad["term_spans"]:
                span["meaning"] = "One collapsed meaning"
            deny(checks, "Collapsed interpretations refused", lambda: curator.call("record_review", bad))
            check(checks, "Failed night candidates publish nothing", curator.call("read_work", {}) == pre)
            result = curator.call("record_review", payload)
            check(checks, "Valid candidate publishes without granting authority", result["status"] == "created")
            check(checks, "Repeated night slot preserves one published revision",
                  curator.call("record_review", payload) == {"id": result["id"], "status": "existing"})
            deny(checks, "Repeated night slot cannot change the decision", lambda: curator.call(
                "record_review", {**payload, "disposition": "no_change", "term_spans": []}))
            post = curator.call("read_work", {})
            check(checks, "Only the night disposition changes the fixed evidence view",
                  post["review"]["authority"] == "candidate_only"
                  and {**post, "review": None} == pre)
        with relate.connect(str(path), read_only=True) as graph:
            following = EmployeeTools(graph, reader, inputs["work_id"])
            check(checks, "Fresh scoped reader reopens and reads identical fixed evidence",
                  following.call("read_work", {}) == post)
            deny(checks, "Fresh reader cannot write a review", lambda: following.call("record_review", payload))
        (runtime / "continuation").mkdir()
        def rpc(index, method, params):
            return json.dumps({"jsonrpc": "2.0", "id": index, "method": method, "params": params})
        packet = [rpc(1, "initialize", {}), rpc(2, "tools/list", {}),
                  *[rpc(i, "tools/call", {"name": "read_work"}) for i in range(3, 4 + MAX_TOOL_CALLS)]]
        process = subprocess.run(
            [sys.executable, "-B", str(HERE / "live_qualification.py"), "serve", str(root), "continuation"],
            input="\n".join(packet) + "\n", text=True, capture_output=True, check=True)
        lines = [json.loads(line) for line in process.stdout.splitlines()]
        check(checks, "Stdio advertises only the reader's tool",
              [tool["name"] for tool in lines[1]["result"]["tools"]] == ["read_work"])
        check(checks, "Discovery marks the read tool as read-only",
              lines[1]["result"]["tools"][0]["annotations"]["readOnlyHint"])
        check(checks, "Stdio returns the same Relate records", json.loads(
            lines[2]["result"]["content"][0]["text"]) == post)
        check(checks, "Host refuses tool calls over the session budget", lines[-1]["result"]["isError"])
        check(checks, "Model CLI pins signed-in route, model and isolation flags",
              all(flag in account_command(root, reader, runtime) for flag in (
                  "--ignore-user-config", "forced_login_method=\"chatgpt\"", "gpt-6.2-sol",
                  "model_reasoning_effort=\"low\"", "read-only", "code_mode_host",
                  "code_mode_only_strict_3p_tools", "on-request", 'approvals_reviewer="auto_review"')))
        command = account_command(root, reader, runtime)
        disabled = {command[i + 1] for i, flag in enumerate(command) if flag == "--disable"}
        check(checks, "Scoped transport retains the Code Mode host while refusing host capabilities",
              "code_mode_host" not in disabled
              and {"shell_tool", "unified_exec", "apps", "computer_use", "plugins"} <= disabled)
        (root / "manifest.json").write_text("{}")
        deny(checks, "Stale launch digest is refused before entering the model path",
             lambda: launch(root, "stale"))
    return {"status": "PASS", "scope": "offline scripted controls", "checks": checks,
            "count": len(checks), "model_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("receipt", type=Path)
    options = parser.parse_args()
    report = execute(load(options.roster))
    save(options.receipt, report)
    print(f"{report['count']} offline controls passed. No model calls.")
