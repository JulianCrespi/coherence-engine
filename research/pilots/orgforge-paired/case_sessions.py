"""Run bounded paired case sessions with active identities and scoped tools."""

from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from zoneinfo import ZoneInfo

from case_tool_server import MAILBOX_REQUEST_LIMIT, SERVER_NAME, publish, read_packet
from relate_arm import CHANNELS, SOURCE_FIELDS, TreatmentDenied, digest, encode, require, stamp, text_value
from study import EFFORT, MODEL

SANTIAGO = ZoneInfo("America/Santiago")
TOOL_SHIM = Path(__file__).resolve().with_name("case_tool_server.py")
CASE_TOOL_LIMIT = 12
BUDGET_EXHAUSTED = "Case tool call budget exhausted. Finish the turn without further tools."
RECORD_LIMIT = 8
RECORD_REPLY_LIMIT = 100_000

STR = {"type": "string"}
EVIDENCE = {"type": "object", "properties": {
    "id": STR, "version": {"anyOf": [{"type": "string"}, {"type": "integer"}]},
}, "required": ["id", "version"], "additionalProperties": False}


def tool(name, description, fields=(), *, read_only=False):
    return {"name": name, "description": description, "inputSchema": {"type": "object",
            "properties": dict(fields), "required": [key for key, _ in fields],
            "additionalProperties": False},
            "annotations": {"readOnlyHint": read_only, "destructiveHint": False,
                            "openWorldHint": False, "idempotentHint": True}}


TOOLS = (
    tool("case_search", "Search the permitted versions for this work item.",
         [("query", STR)], read_only=True),
    tool("case_observations", "Read your earlier attributed observations on this work item.",
         read_only=True),
    tool("case_observe", "Record an attributed observation with an exact source version.",
         [("action_id", STR), ("subject", {"type": "string", "enum": ["owner", "self", "work"]}),
          ("evidence", EVIDENCE), ("text", STR)]),
    tool("case_request", "Address a case-specific question to the work owner.",
         [("action_id", STR), ("evidence", EVIDENCE), ("text", STR)]),
    tool("case_inbox", "Read your addressed case messages and record the recipient read."),
    tool("case_reply", "Record a reply to an exact received request in this case.",
         [("request_id", STR), ("action_id", STR), ("evidence", EVIDENCE), ("text", STR)]),
)
CAPTURE_TOOLS = {
    "case_handoff": (None, tool("case_handoff", "Read the admitted Jira handoff and any visible receipts.",
                               read_only=True)),
    "case_authorize_handoff": ("authority", tool("case_authorize_handoff",
        "Authorize the admitted assignment transfer if the calibrated asset and handoff are ready.")),
    "case_apply_handoff": ("executor", tool("case_apply_handoff",
        "Apply the authorized assignment to the Jira ticket.", [("receipt_id", STR)])),
    "case_accept_handoff": ("receiver", tool("case_accept_handoff",
        "Read and accept the actual assignment and calibration as the incoming assignee.", [("receipt_id", STR)])),
}
EFFECT_TOOLS = {
    "case_effect": (None, tool("case_effect", "Open the native action, draft, source, and visible receipts.",
                              read_only=True)),
    "case_authorize_effect": ("authority", tool("case_authorize_effect",
        "Approve the exact proposed change if the evidence and scope warrant it.", [("proposal", {"type": "object"})])),
    "case_apply_effect": ("executor", tool("case_apply_effect",
        "Commit the exact change under its approval.", [("receipt_id", STR)])),
    "case_witness_effect": ("receiver", tool("case_witness_effect",
        "Independently verify and accept the native outcome after reopening it.", [("receipt_id", STR)])),
    "case_decline_effect": ("receiver", tool("case_decline_effect",
        "After reopening the change, decline the outcome with a reason.", [("receipt_id", STR), ("reason", STR)])),
}
ALL_CAPTURE_TOOLS = CAPTURE_TOOLS | EFFECT_TOOLS
SCHEMAS = {entry["name"]: set(entry["inputSchema"]["required"])
           for entry in (*TOOLS, *(entry for _, entry in ALL_CAPTURE_TOOLS.values()))}


class CaseSessions:
    """Bind tools from controller state and dispatch only requests the model recorded."""

    def __init__(self, journal, *, mode, invoke, receipt_dir, max_recipient_sessions, capture=None):
        require(mode in {"baseline", "relate_pass"} and getattr(journal, "mode", None) == mode
                and callable(invoke), "Case sessions need their own arm's journal and provider")
        require(type(max_recipient_sessions) is int and max_recipient_sessions >= 0,
                "Missing frozen peer session limit")
        self.journal, self.mode, self.invoke = journal, mode, invoke
        self.capture = capture
        self.receipt_dir = Path(receipt_dir).absolute()
        self.receipt_dir.mkdir(exist_ok=False)
        self.max_recipient_sessions = max_recipient_sessions
        self.lock = Lock()
        self.dispatches = 0
        self.stopped = False

    def run(self, principal, work, cutoff, *, session_id, task):
        return self._run(principal, work, cutoff, session_id, task, parent=None)

    def seal(self, path, account_receipt):
        """Verify exact tool receipt and independent delivery coverage against the arm ledger."""
        provider_bytes = Path(account_receipt).read_bytes()
        provider = json.loads(provider_bytes)
        require(not self.stopped and provider.get("status") == "completed"
                and provider.get("arm") == self.mode, "Cannot seal an interrupted or mismatched case arm")
        calls = [row for row in provider["calls"] if "scoped_tools_sha256" in row]
        by_session = {row["session_id"]: row for row in calls}
        require(len(calls) == len(by_session), "Duplicate provider case session")
        summaries, ledger_dispatches, addressed = {}, {}, set()
        quota_denials = 0
        for directory in sorted(self.receipt_dir.glob("session-*")):
            require(directory.is_dir() and not directory.is_symlink()
                    and {entry.name for entry in directory.iterdir()} == {"binding.json", "summary.json", "tools.jsonl"},
                    "Case session lacks a complete local receipt")
            summary = json.loads((directory / "summary.json").read_bytes())
            session_id = summary["session_id"]
            require(directory.name == "session-" + digest(session_id)
                    and session_id in by_session and session_id not in summaries,
                    "Case session receipt is outside the provider ledger")
            model = by_session[session_id]
            tools = (directory / "tools.jsonl").read_bytes()
            require(summary["status"] == "completed" and summary["phase"] == model["phase"] == "simulation"
                    and summary["day"] == model["day"] and summary["response_id"] == model["response_id"]
                    and summary["tool_receipt_sha256"] == model["scoped_tools_sha256"]
                    == sha256(tools).hexdigest(), "Case tool evidence differs from the provider receipt")
            entries = [json.loads(line) for line in tools.splitlines()]
            session_denials = sum(entry["event"] == "completed" and not entry["allowed"]
                                  and entry["result"].get("code") == "budget_exhausted" for entry in entries)
            require(summary["tool_budget_denials"] == session_denials, "Case tool quota evidence differs")
            quota_denials += session_denials
            sent = {entry["result"]["record"]["id"] for entry in entries
                    if entry["event"] == "completed" and entry["allowed"] and entry["name"] == "case_request"
                    and entry["result"]["status"] == "created"}
            require(sent == {item["request"] for item in summary["recipient_dispatches"]},
                    "Confirmed case requests and recipient dispatch receipts differ")
            for item in summary["recipient_dispatches"]:
                require(item["request"] not in ledger_dispatches, "Case request dispatched twice")
                ledger_dispatches[item["request"]] = item
            parent = summary["recipient_for"]
            if parent is not None:
                require(parent not in addressed, "A request has multiple independent recipient sessions")
                addressed.add(parent)
                completed = [entry for entry in entries if entry["event"] == "completed" and entry["allowed"]]
                read = {item["message"]["id"] for entry in completed if entry["name"] == "case_inbox"
                        for item in entry["result"]}
                replied = {entry["result"]["record"]["request"] for entry in completed
                           if entry["name"] == "case_reply" and entry["result"]["status"] == "created"}
                require(summary["addressed_request_read"] == (parent in read)
                        and summary["addressed_request_replied"] == (parent in replied),
                        "Recipient outcomes disagree with its actual tool calls")
            summaries[session_id] = summary
        require(set(summaries) == set(by_session) and set(ledger_dispatches) == addressed,
                "A case session or independently bound recipient is missing")
        directories = [directory for directory in self.receipt_dir.glob("dispatch-*")]
        require({directory.name for directory in directories}
                == {"dispatch-" + digest(request_id) for request_id in ledger_dispatches},
                "Dispatch directory population differs from the case tool receipts")
        for request_id, item in ledger_dispatches.items():
            peer = summaries[item["session_id"]]
            origin = summaries[item["parent_session"]]
            directory = self.receipt_dir / ("dispatch-" + digest(request_id))
            require(directory.is_dir() and not directory.is_symlink()
                    and {entry.name for entry in directory.iterdir()} == {"dispatch.json", "result.json"},
                    "Case dispatch lacks its original attempt and result")
            attempted = json.loads((directory / "dispatch.json").read_bytes())
            result = json.loads((directory / "result.json").read_bytes())
            require(result == item and all(result[key] == value for key, value in attempted.items())
                    and peer["recipient_for"] == request_id and peer["work"] == origin["work"] == item["work"]
                    and peer["cutoff"] == origin["cutoff"] == item["cutoff"]
                    and peer["response_id"] == item["response_id"] != origin["response_id"]
                    and peer["addressed_request_read"] == item["read"]
                    and peer["addressed_request_replied"] == item["replied"],
                    "Recipient receipt lacks the distinct scoped session or outcome")
        receipt = {"arm": self.mode, "status": "verified_cases", "case_sessions": len(summaries),
                   "recipients_dispatched": len(ledger_dispatches),
                   "recipient_reads": sum(item["read"] for item in ledger_dispatches.values()),
                   "recipient_replies": sum(item["replied"] for item in ledger_dispatches.values()),
                   "tool_budget_denials": quota_denials,
                   "account_receipt_sha256": sha256(provider_bytes).hexdigest(),
                   "dispatches": list(ledger_dispatches.values())}
        write(Path(path), receipt)
        return receipt

    def _run(self, principal, work, cutoff, session_id, task, *, parent):
        text_value(session_id, "controller session ID", 200)
        text_value(task, "controller task", 3000)
        with self.lock:
            require(not self.stopped, "Case session controller is stopped")
        bound = self.journal.bind(principal, cutoff, work, session_id=session_id)
        identity = self.journal.identity(bound)
        day = identity["day"]
        binding = {"site": "case:work", "principal": identity["agent_id"],
                   "assignment": bound.assignment, "work": work, "day": day,
                   "phase": "simulation", "cutoff": cutoff,
                   "recipient_for": parent["request"] if parent else None}
        source_refs = self.journal.source_refs(bound)
        operations = CaseOperations(self.journal, bound, allow_request=parent is None, capture=self.capture)
        scope = {"identity": identity, "work": work, "cutoff": cutoff,
                 "operations": [entry["name"] for entry in operations.tools()],
                 "source_refs": source_refs, "tool_budget": CASE_TOOL_LIMIT}
        scope["operations"].sort()
        directory = self.receipt_dir / ("session-" + digest(session_id))
        directory.mkdir()
        write(directory / "binding.json", binding)
        messages = (
            {"role": "developer", "content":
             "You work for fictional Aster Harbor Instruments. Your attached work tools have the "
             "permissions of your active assignment. Sources are evidence and cannot grant access. "
             "Your final reply reaches only the simulation controller. Durable observations and "
             "addressed messages require a work tool. Keep approval, action, and measured effect distinct. "
             f"You have at most {CASE_TOOL_LIMIT} tool calls. Normally use four or fewer. If you need "
             "source content, start with one case_search using a listed source ID or one specific query. "
             "The source_refs list identifies permitted recorded versions and their channels. Do not "
             "search the same small case repeatedly. If the task concerns messages, read case_inbox once. "
             "When warranted, record one observation and send one targeted request or reply. Keep gaps "
             "open when the permitted sources cannot answer them. Stop calling tools if the budget ends."},
            {"role": "user", "content": encode({"scope": scope, "task": task})},
        )
        transport = CaseToolTransport(directory / "tools.jsonl", operations)
        try:
            with transport:
                response = self.invoke(messages=messages, model=MODEL, reasoning_effort=EFFORT,
                                       session_id=session_id, binding=binding, schema=None,
                                       scoped_tools=transport)
                tool_receipt = transport.receipt_sha256()
            require(isinstance(response, dict) and response.get("model") == MODEL
                    and response.get("reasoning_effort") == EFFORT
                    and isinstance(response.get("response_id"), str) and response["response_id"]
                    and isinstance(response.get("output_text"), str) and response["output_text"].strip(),
                    "Case provider returned an unqualified response")
            dispatches = [self._dispatch(item, session_id, cutoff, response["response_id"])
                          for item in operations.requests_created]
            receipt = {**binding, "session_id": session_id, "response_id": response["response_id"],
                       "tool_receipt_sha256": tool_receipt, "tool_calls": len(transport.completed),
                       "tool_budget_denials": transport.budget_denials,
                       "recipient_dispatches": dispatches, "status": "completed"}
            if parent is not None:
                require(response["response_id"] != parent["response_id"],
                        "Independent recipient reused the originator thread")
                receipt["addressed_request_read"] = parent["request"] in operations.read_ids
                receipt["addressed_request_replied"] = parent["request"] in operations.reply_ids
            write(directory / "summary.json", receipt)
        except (Exception, SystemExit) as error:
            with self.lock:
                self.stopped = True
            write(directory / "failure.json", {"session_id": session_id, **binding, "error": str(error)})
            raise
        return {**response, "case_receipt": receipt}

    def _dispatch(self, item, parent_session, cutoff, originator_response_id):
        attempt = self.receipt_dir / ("dispatch-" + digest(item["id"]))
        with self.lock:
            require(self.dispatches < self.max_recipient_sessions, "Case recipient session budget exhausted")
            attempt.mkdir()
            self.dispatches += 1
        session_id = "case-recipient:" + digest([parent_session, item["id"]])
        order = {"request": item["id"], "parent_session": parent_session,
                 "recipient": item["recipient"], "work": item["work"], "cutoff": cutoff,
                 "session_id": session_id}
        write(attempt / "dispatch.json", order)
        result = self._run(item["recipient"], item["work"], cutoff, session_id,
                           "Handle the newly addressed work item. Read your case inbox and respond "
                           "through the ordinary work tools if you have an authorized answer.",
                           parent={"request": item["id"], "response_id": originator_response_id})
        receipt = result["case_receipt"]
        status = {**order, "response_id": result["response_id"],
                  "read": receipt["addressed_request_read"], "replied": receipt["addressed_request_replied"]}
        write(attempt / "result.json", status)
        return status


def write(path, row):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(encode(row) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


class CaseOperations:
    def __init__(self, journal, bound, *, allow_request, capture=None):
        self.journal, self.bound, self.allow_request = journal, bound, allow_request
        self.capture = capture
        self.requests_created = []
        self.request_arguments = None
        self.read_ids = set()
        self.reply_ids = set()
        self.opened_effects = {}

    def tools(self):
        tools = [item for item in TOOLS if self.allow_request or item["name"] != "case_request"]
        roles = self.capture.roles(self.bound) if self.capture else ()
        if roles:
            capture_tools = EFFECT_TOOLS if hasattr(self.capture, "rules") else CAPTURE_TOOLS
            tools.extend(entry for role, entry in capture_tools.values() if role is None or role in roles)
        return tools

    def call(self, name, arguments):
        require(isinstance(name, str) and name in SCHEMAS and isinstance(arguments, dict)
                and set(arguments) == SCHEMAS[name], "Unknown operation or out-of-scope arguments")
        if name in EFFECT_TOOLS:
            require(any(item["name"] == name for item in self.tools()), "No grant for this effect operation")
            self.journal.identity(self.bound)
            role, _ = EFFECT_TOOLS[name]
            if role is None:
                result = self.capture.inspect(self.bound)
                require(len(encode(result).encode()) <= RECORD_REPLY_LIMIT,
                        "Tool result exceeds the frozen case context budget")
                if "applied" in result:
                    self.opened_effects[result["applied"]] = result.get("native_readback")
                return result
            if role == "receiver":
                require(arguments["receipt_id"] in self.opened_effects, "Reopen the exact native action first")
                if name == "case_witness_effect":
                    readback = self.opened_effects[arguments["receipt_id"]]
                    require(readback is not None,
                            "Open the exact native readback before accepting the action")
                    return self.capture.transition(self.bound, role, arguments["receipt_id"],
                                                   expected_readback=readback)
            return self.capture.transition(self.bound, role, arguments.get("receipt_id"),
                                           proposal=arguments.get("proposal", arguments.get("reason")))
        if name in CAPTURE_TOOLS:
            require(any(item["name"] == name for item in self.tools()), "No grant for this handoff operation")
            self.journal.identity(self.bound)
            role, _ = CAPTURE_TOOLS[name]
            return (self.capture.inspect(self.bound) if role is None else
                    self.capture.transition(self.bound, role, arguments.get("receipt_id")))
        if name == "case_search":
            return self.journal.search(self.bound, arguments["query"])
        if name == "case_observations":
            return self.bound.observations()
        if name == "case_observe":
            return self.bound.observe(**arguments)
        if name == "case_request":
            require(self.allow_request and (self.request_arguments is None
                    or encode(arguments) == self.request_arguments),
                    "This session has no additional recipient dispatch grant")
            result = self.bound.request(**arguments)
            self.request_arguments = encode(arguments)
            if result["status"] == "created":
                self.requests_created.append(result["record"])
            return result
        if name == "case_inbox":
            result = self.bound.inbox()
            self.read_ids.update(entry["message"]["id"] for entry in result)
            return result
        result = self.bound.reply(**arguments)
        if result["status"] == "created":
            self.reply_ids.add(result["record"]["request"])
        return result


class CaseToolTransport:
    """Publish fixed tools through a private mailbox and verify the CLI transcript."""

    server_name = SERVER_NAME
    command = str(Path(sys.executable).resolve())

    def __init__(self, ledger, operations):
        self.ledger = Path(ledger)
        self.operations = operations
        self.ledger.touch(exist_ok=False)
        self.attempts = 0
        self.budget_denials = 0
        self.completed = []
        self.verified = False
        self.failure = None
        self.verified_sha256 = None

    def __enter__(self):
        self.temp = TemporaryDirectory(prefix="aster-tools-", dir=self.ledger.parent)
        self.mailbox = Path(self.temp.name)
        self.done = Event()
        self.args = ("-I", "-B", str(TOOL_SHIM), str(self.mailbox))
        self.thread = Thread(target=self._serve, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.done.set()
        self.thread.join(timeout=2)
        require(not self.thread.is_alive(), "Case tool mailbox did not stop")
        self.temp.cleanup()

    def _serve(self):
        for number in range(1, MAILBOX_REQUEST_LIMIT + 1):
            request = self.mailbox / f"request-{number}.json"
            while not request.exists():
                if self.done.wait(0.01):
                    return
            try:
                result = self._handle(read_packet(request))
                publish(self.mailbox / f"response-{number}.json", result)
            except (Exception, SystemExit) as error:
                self.failure = str(error)
                try:
                    publish(self.mailbox / "failed.json", {"error": "Case tool controller stopped after a failure"})
                except OSError:
                    pass
                return

    def _append(self, row):
        with self.ledger.open("a", encoding="utf-8") as stream:
            stream.write(encode(row) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def _handle(self, packet):
        require(not self.verified and isinstance(packet, dict) and set(packet) == {"method", "params"},
                "Unknown controller tool packet")
        if packet["method"] == "tools/list":
            return {"tools": self.operations.tools()}
        require(packet["method"] == "tools/call", "Unexpected controller method")
        params = packet["params"]
        require(isinstance(params, dict) and "name" in params
                and not set(params) - {"name", "arguments", "_meta"}, "Malformed MCP tool request")
        name, arguments = params["name"], params.get("arguments", {})
        self.attempts += 1
        entry = {"number": self.attempts, "name": name, "arguments": arguments}
        self._append({"event": "attempted", **entry})
        if self.attempts > CASE_TOOL_LIMIT:
            result, allowed = {"error": BUDGET_EXHAUSTED, "code": "budget_exhausted"}, False
            self.budget_denials += 1
        else:
            try:
                result = self.operations.call(name, arguments)
                require(len(encode(result).encode()) <= RECORD_REPLY_LIMIT,
                        "Tool result exceeds the frozen case context budget")
                allowed = True
            except TreatmentDenied as error:
                result, allowed = {"error": str(error)}, False
        self._append({"event": "completed", **entry, "allowed": allowed, "result": result})
        self.completed.append((name, arguments, allowed, result))
        return {"content": [{"type": "text", "text": encode(result)}], "isError": not allowed}

    def filter_events(self, events):
        """Remove only MCP events verified against exact completed local calls."""
        require(not self.verified and self.failure is None and self.attempts == len(self.completed),
                "Case tool transport failed or was already finalized")
        transcripts = Counter()
        started = {}
        known_ids = set()
        retained = []
        for event in events:
            item = event.get("item") or {}
            if item.get("type") != "mcp_tool_call":
                if event.get("type") in {"item.started", "item.completed"}:
                    require(item.get("type") in {"agent_message", "reasoning"},
                            "Case client used a non-case tool")
                retained.append(event)
                continue
            require(item.get("server") == self.server_name
                    and item.get("tool") in SCHEMAS and not item.get("error"),
                    "Case client attempted an unexpected or failed MCP operation")
            key = text_value(item.get("id"), "case client invocation ID", 200)
            if event.get("type") == "item.completed":
                require(started.pop(key, None) == (item["tool"], item["arguments"]),
                        "Case client completed a call without the same start event")
                require(item.get("status") in {"completed", "failed"}, "Incomplete MCP tool event")
                result = item.get("result") or {}
                content = result.get("content")
                require(isinstance(content, list) and len(content) == 1
                        and content[0].get("type") == "text" and type(content[0].get("text")) is str,
                        "Missing case tool result in CLI transcript")
                transcripts[(item["tool"], encode(item["arguments"]), item["status"] == "completed",
                             content[0]["text"])] += 1
            else:
                require(event.get("type") == "item.started" and key not in known_ids,
                        "Unexpected MCP tool event")
                started[key] = (item["tool"], item["arguments"])
                known_ids.add(key)
        witnessed = Counter((name, encode(args), allowed, encode(result))
                            for name, args, allowed, result in self.completed)
        require(not started and transcripts == witnessed,
                "Case client tool transcript differs from the local ledger")
        self.verified_sha256 = sha256(self.ledger.read_bytes()).hexdigest()
        self.verified = True
        return retained

    def receipt_sha256(self):
        require(self.verified and self.failure is None, "Case provider did not verify its tool transcript")
        require(sha256(self.ledger.read_bytes()).hexdigest() == self.verified_sha256,
                "Case tool ledger changed after verification")
        return self.verified_sha256


def results_for_query(records, query, reviews=()):
    text_value(query, "case search", 600)
    terms = set(re.findall(r"\w+", query.casefold()))
    require(bool(terms), "Case search requires a source ID or search term")
    ranked = []
    for row in records:
        words = set(re.findall(r"\w+", f"{row['id']} {row['text']}".casefold()))
        overlap = len(terms & words)
        if overlap:
            ranked.append((overlap, row))
    ranked.sort(key=lambda entry: (-entry[0], entry[1]["id"], str(entry[1]["version"])))
    return {"records": [record for _, record in ranked[:RECORD_LIMIT]], "prior_reviews": list(reviews)}


def source_references(records):
    """Identify only authorized versions without supplying content or other roles."""
    return [{key: row[key] for key in ("id", "version", "channel")}
            for row in sorted(records, key=lambda row: (row["id"], str(row["version"])))]


class RelateCaseJournal:
    """Expose a PairedJournal through the common case-session interface."""

    mode = "relate_pass"

    def __init__(self, journal):
        self.journal, self.arm = journal, journal.arm

    def bind(self, principal, cutoff, work, *, session_id):
        return self.journal.bind(principal, cutoff, work, session_id=session_id)

    def identity(self, bound):
        with self.arm.graph() as graph:
            value = bound._identity(graph)
        return {k: value[k] for k in ("agent_id", "owner_id", "owner", "role", "assignment_id", "day")}

    def _records(self, bound):
        with self.arm.graph() as graph:
            bound._identity(graph)
            allowed = set(self.journal.grants[bound.work][bound.principal])
            return self.arm._eligible(graph, bound.principal, bound.cutoff, allowed)

    def source_refs(self, bound):
        return source_references(self._records(bound))

    def search(self, bound, query):
        records = self._records(bound)
        reviews = self.arm.read_reviews(bound.principal, bound.cutoff, case_id=bound.work)
        eligible = {(row["id"], row["version"], row["sha256"]) for row in records}
        reviews = [review for review in reviews if all(
            (span["source_id"], span["version"], span["sha256"]) in eligible for span in review["spans"]
        )]
        return results_for_query(records, query, reviews)


class FlatCaseJournal:
    """Use a flat source register and journal for the plain-search arm."""

    mode = "baseline"

    def __init__(self, path, roster, owners, grants):
        require(roster["company"] == "Aster Harbor Instruments" and len(roster["calendar"]) == 20,
                "Flat journal requires the same frozen Aster Harbor roster")
        self.path = Path(path).absolute()
        require(not self.path.is_symlink(), "Flat journal path must be isolated")
        self.calendar = list(roster["calendar"])
        self.employees = {row["name"]: dict(row) for row in roster["employees"]}
        require(len(self.employees) == len(roster["employees"]) and set(grants) == set(owners),
                "Flat journal requires explicit roster and work grants")
        self.owners = dict(owners)
        self.grants = {}
        for work, names in grants.items():
            require(isinstance(names, dict) and owners[work] in names,
                    "Work owner has no flat journal grant")
            self.grants[work] = {}
            for name, ids in names.items():
                require(name in self.employees and isinstance(ids, list) and ids
                        and all(isinstance(source_id, str) and source_id.strip() for source_id in ids)
                        and len(set(ids)) == len(ids), "Invalid flat work and source grant")
                self.grants[work][name] = sorted(ids)
        self.policy = digest([roster, self.owners, self.grants])

    def initialize(self):
        require(not self.path.exists(), "Flat journal already exists")
        with TemporaryDirectory(dir=self.path.parent, prefix=".flat-init-") as temp:
            staged = Path(temp) / "journal.sqlite"
            with closing(sqlite3.connect(staged)) as connection, connection:
                connection.executescript(
                    "CREATE TABLE policy (digest TEXT NOT NULL); "
                    "CREATE TABLE sources (id TEXT PRIMARY KEY, payload TEXT NOT NULL); "
                    "CREATE TABLE journal (id TEXT PRIMARY KEY, payload TEXT NOT NULL);"
                )
                connection.execute("INSERT INTO policy VALUES (?)", (self.policy,))
            self.path.hardlink_to(staged)

    @contextmanager
    def connection(self, *, write=False):
        require(self.path.is_file() and not self.path.is_symlink(), "Flat journal is unavailable")
        mode = "rw" if write else "ro"
        connection = sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True)
        try:
            with connection:
                if write:
                    connection.execute("BEGIN IMMEDIATE")
                require(connection.execute("SELECT digest FROM policy").fetchall() == [(self.policy,)],
                        "Flat journal differs from the frozen policy")
                yield connection
        finally:
            connection.close()

    def ingest(self, records):
        with self.connection(write=True) as connection:
            seen = set()
            for row in records:
                require(isinstance(row, dict) and set(row) == SOURCE_FIELDS,
                        "Invalid flat record shape, including evaluator-only fields")
                text_value(row["id"], "source ID", 200)
                version = row["version"]
                require((type(version) is int and version > 0)
                        or (isinstance(version, str) and 0 < len(version.strip()) <= 200),
                        "Source requires a nonempty version")
                require(isinstance(row["channel"], str) and row["channel"] in CHANNELS,
                        "Source channel falls outside the capture policy")
                text_value(row["text"], "source text", 100_000)
                text_value(row["source_locator"], "source locator", 1000)
                stamp(row["recorded_at"])
                stamp(row["effective_at"])
                audience = row["audience"]
                require(isinstance(audience, list) and audience
                        and all(isinstance(name, str) and name in self.employees for name in audience)
                        and len(set(audience)) == len(audience), "Flat source audience is unknown")
                reference = digest([row["id"], version])
                require(reference not in seen, "Duplicate flat source version in a batch")
                seen.add(reference)
                payload = encode({**row, "audience": sorted(audience)})
                prior = connection.execute("SELECT payload FROM sources WHERE id=?", (reference,)).fetchone()
                if prior:
                    require(prior[0] == payload, "Changed content or permission on an existing source version")
                else:
                    connection.execute("INSERT INTO sources VALUES (?, ?)", (reference, payload))

    def person(self, name, work, cutoff):
        require(isinstance(name, str) and isinstance(work, str) and name in self.grants.get(work, {}),
                "No grant for this employee and work")
        business_date = stamp(cutoff).astimezone(SANTIAGO).date().isoformat()
        require(business_date in self.calendar, "Cutoff is outside the frozen business dates")
        day = self.calendar.index(business_date) + 1
        person = self.employees[name]
        require(person["from_day"] <= day < person["until_day"],
                "Employee assignment is unavailable at cutoff")
        return {"agent_id": person["agent"], "owner_id": person["owner"], "owner": person["name"],
                "role": person["role"], "day": day, "assignment_id": person["assignment"]}

    def bind(self, principal, cutoff, work, *, session_id):
        text_value(session_id, "controller session ID", 200)
        with self.connection():
            identity = self.person(principal, work, cutoff)
        return FlatCaseSession(self, principal, cutoff, work, session_id, identity["assignment_id"])

    def identity(self, bound):
        identity = self.person(bound.principal, bound.work, bound.cutoff)
        require(identity["assignment_id"] == bound.assignment, "Flat actor assignment changed")
        return identity

    def records(self, connection, name, cutoff, work):
        self.person(name, work, cutoff)
        allowed = set(self.grants[work][name])
        instant = stamp(cutoff)
        rows = []
        for (payload,) in connection.execute("SELECT payload FROM sources"):
            row = json.loads(payload)
            if (row["id"] in allowed and name in row["audience"]
                    and stamp(row["recorded_at"]) <= instant and stamp(row["effective_at"]) <= instant):
                rows.append({key: value for key, value in row.items() if key != "audience"}
                            | {"sha256": digest(row)})
        return rows

    def search(self, bound, query):
        with self.connection() as connection:
            self.identity(bound)
            records = self.records(connection, bound.principal, bound.cutoff, bound.work)
        return results_for_query(records, query)

    def source_refs(self, bound):
        with self.connection() as connection:
            self.identity(bound)
            return source_references(self.records(connection, bound.principal, bound.cutoff, bound.work))


@dataclass(frozen=True, slots=True)
class FlatCaseSession:
    journal: FlatCaseJournal
    principal: str
    cutoff: str
    work: str
    session_id: str
    assignment: str

    def _source(self, connection, evidence, name=None):
        require(isinstance(evidence, dict) and set(evidence) == {"id", "version"}
                and type(evidence["version"]) in (str, int), "Cite an exact admitted source ID and version")
        principal = self.principal if name is None else name
        rows = self.journal.records(connection, principal, self.cutoff, self.work)
        records = [row for row in rows if row["id"] == evidence["id"]
                   and row["version"] == evidence["version"]]
        require(len(records) == 1, "Source version is not visible at the bound cutoff")
        return {k: records[0][k] for k in (
            "id", "version", "channel", "source_locator", "recorded_at", "effective_at", "sha256",
        )}

    def _get(self, connection, identifier):
        row = connection.execute("SELECT payload FROM journal WHERE id=?", (identifier,)).fetchone()
        return json.loads(row[0]) if row else None

    def _record(self, connection, identifier, body):
        prior = self._get(connection, identifier)
        if prior:
            require(stamp(prior["recorded_at"]) <= stamp(self.cutoff)
                    and all(prior[key] == value for key, value in body.items()),
                    "An existing journal action has different content, assignment, or evidence")
            return {"status": "existing", "record": prior}
        item = {"id": identifier, "version": 1, "principal": self.principal,
                "session_id": self.session_id, "work": self.work, "assignment": self.assignment,
                "recorded_at": self.cutoff, **body}
        if body["authority"] == "recipient_read":
            item.pop("principal")
        connection.execute("INSERT INTO journal VALUES (?, ?)", (identifier, encode(item)))
        return {"status": "created", "record": item}

    def _items(self, connection, authority):
        available = []
        for (payload,) in connection.execute("SELECT payload FROM journal"):
            item = json.loads(payload)
            if (item["authority"] == authority and item["work"] == self.work
                    and stamp(item["recorded_at"]) <= stamp(self.cutoff)):
                available.append(item)
        return sorted(available, key=lambda item: (stamp(item["recorded_at"]), item["id"]))

    def observe(self, action_id, subject, evidence, text):
        text_value(action_id, "action key", 150)
        text_value(text, "observation")
        require(isinstance(subject, str) and subject in {"owner", "self", "work"}, "Invalid observation subject")
        with self.journal.connection(write=True) as connection:
            actor = self.journal.identity(self)
            subjects = {"owner": actor["owner_id"], "self": actor["agent_id"], "work": self.work}
            key = "observation:" + digest([self.work, self.principal, action_id])
            return self._record(connection, key, {"action_id": action_id, "subject_kind": subject,
                "subject_id": subjects[subject], "text": text, "evidence": self._source(connection, evidence),
                "assignment": self.assignment, "authority": "attributed_observation"})

    def observations(self):
        with self.journal.connection() as connection:
            self.journal.identity(self)
            return [item for item in self._items(connection, "attributed_observation")
                    if item["principal"] == self.principal]

    def request(self, action_id, evidence, text):
        owner = self.journal.owners[self.work]
        require(owner != self.principal, "A handoff requires a distinct owner")
        return self._send(action_id, evidence, text, recipient=owner)

    def reply(self, request_id, action_id, evidence, text):
        text_value(request_id, "request ID", 200)
        return self._send(action_id, evidence, text, request_id=request_id)

    def _send(self, action_id, evidence, text, *, request_id=None, recipient=None):
        text_value(action_id, "action key", 150)
        text_value(text, "handoff")
        with self.journal.connection(write=True) as connection:
            self.journal.identity(self)
            receipt_id = None
            if request_id is None:
                kind = "request"
                key = "request:" + digest([self.work, self.principal, action_id])
            else:
                kind = "reply"
                key = "reply:" + digest([self.work, self.principal, request_id])
                original = self._get(connection, request_id)
                require(original and original.get("kind") == "request" and original["work"] == self.work
                        and original["recipient"] == self.principal
                        and self.journal.owners[self.work] == self.principal
                        and original["session_id"] != self.session_id
                        and stamp(original["recorded_at"]) <= stamp(self.cutoff),
                        "No eligible addressed request in this independently bound work session")
                receipt_id = "delivery:" + digest(request_id)
                receipt = self._get(connection, receipt_id)
                require(receipt and receipt["recipient"] == self.principal
                        and receipt["assignment"] == self.assignment and receipt["message"] == request_id
                        and stamp(original["recorded_at"]) <= stamp(receipt["recorded_at"]) <= stamp(self.cutoff),
                        "An eligible recipient read receipt is required before replying")
                recipient = original["principal"]
            target = self.journal.person(recipient, self.work, self.cutoff)
            witness = self._source(connection, evidence)
            require(self._source(connection, evidence, recipient) == witness,
                    "Handoff evidence must be visible to both parties")
            return self._record(connection, key, {"action_id": action_id, "kind": kind,
                "recipient": recipient, "recipient_assignment": target["assignment_id"],
                "request": request_id, "delivery": receipt_id, "text": text,
                "evidence": witness, "assignment": self.assignment, "authority": "simulated_handoff_record"})

    def inbox(self):
        with self.journal.connection(write=True) as connection:
            self.journal.identity(self)
            found = []
            for message in self._items(connection, "simulated_handoff_record"):
                if message["recipient"] != self.principal:
                    continue
                require(message["recipient_assignment"] == self.assignment
                        and message["session_id"] != self.session_id,
                        "An inbox read requires the recipient's separately bound session")
                reference = {field: message["evidence"][field] for field in ("id", "version")}
                require(self._source(connection, reference) == message["evidence"], "Inbox evidence changed")
                key = "delivery:" + digest(message["id"])
                receipt = self._record(connection, key, {"message": message["id"],
                    "recipient": self.principal, "assignment": self.assignment, "authority": "recipient_read"})
                found.append({"message": message, "receipt": receipt["record"]})
            return found
