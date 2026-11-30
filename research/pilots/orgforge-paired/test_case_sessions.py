"""Offline preflight for matched case tools and distinct recipient dispatch.

Exercise the same scenario permissions via flat and Relate backends. Drive a
real MCP stdio subprocess with scripted requests. Label every provider
response as fixture. Refuse cross-case or future data, foreign or fabricated
CLI events, repeated dispatch, and a recipient with the input thread ID.
"""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest

from account_runtime import SolLowRuntime
from case_sessions import CASE_TOOL_LIMIT, CaseSessions, FlatCaseJournal, RelateCaseJournal, SERVER_NAME
from paired_journal import PairedJournal
from relate_arm import RelateArm, TreatmentDenied
from study import EFFORT, MODEL
from test_relate_arm import BEFORE, CLOSE, NEXT_CLOSE, WORK, fixture_roster, source

EVIDENCE = {"id": "badge", "version": 1}
OBSERVE = {"action_id": "owner-note", "subject": "work", "evidence": EVIDENCE,
           "text": "The work has a source-backed question."}
REQUEST = {"action_id": "request-clock", "evidence": EVIDENCE, "text": "Which clock applies?"}


class FixtureClient:
    """Use actual MCP frames and produce a distinctly labeled test trace."""

    def __init__(self, *, mutation=None, no_reply=False, repeat_thread=False, exhaust_quota=False):
        self.mutation = mutation
        self.no_reply = no_reply
        self.repeat_thread = repeat_thread
        self.exhaust_quota = exhaust_quota
        self.calls = []
        self.outputs = {}
        self.requests = {}

    def __call__(self, *, messages, model, reasoning_effort, session_id, binding, schema, scoped_tools):
        assert model == MODEL and reasoning_effort == EFFORT and schema is None
        events = self.transcript(messages, session_id, binding, scoped_tools)
        survivors = scoped_tools.filter_events(events)
        assert survivors == [events[0]]
        return {"model": MODEL, "reasoning_effort": EFFORT, "response_id": events[0]["thread_id"],
                "output_text": "Scripted fixture output."}

    def transcript(self, messages, session_id, binding, scoped_tools):
        assert binding["phase"] == "simulation" and binding["site"] == "case:work"
        user = json.loads(messages[-1]["content"])
        assert set(user) == {"scope", "task"} and set(user["scope"]) == {
            "identity", "work", "cutoff", "operations", "source_refs", "tool_budget",
        }
        assert user["scope"]["tool_budget"] == CASE_TOOL_LIMIT
        assert user["scope"]["source_refs"] == [{"channel": "jira", "id": source_id, "version": 1}
                                                  for source_id in ("badge", "dispatch")]
        self.calls.append({"session_id": session_id, **binding})
        thread = "fixture-thread-" + str(1 if self.repeat_thread else len(self.calls))
        events = [{"type": "thread.started", "thread_id": thread}]
        with subprocess.Popen([scoped_tools.command, *scoped_tools.args], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            def frame(method, params):
                assert process.stdin is not None and process.stdout is not None
                process.stdin.write(json.dumps({"id": len(events), "jsonrpc": "2.0",
                                                "method": method, "params": params}) + "\n")
                process.stdin.flush()
                line = process.stdout.readline()
                assert line, f"stdio exited before responding to {method}"
                response = json.loads(line)
                assert "error" not in response, response
                return response["result"]
            assert frame("initialize", {})["serverInfo"]["name"] == SERVER_NAME
            tool_names = {item["name"] for item in frame("tools/list", {})["tools"]}
            assert tool_names == set(user["scope"]["operations"])
            def call(name, arguments):
                cursor = f"tool-{len(events)}"
                common = {"id": cursor, "type": "mcp_tool_call", "server": SERVER_NAME, "tool": name,
                          "arguments": arguments, "error": None}
                events.append({"type": "item.started", "item": {**common, "status": "in_progress"}})
                response = frame("tools/call", {"name": name, "arguments": arguments})
                result = json.loads(response["content"][0]["text"])
                status = "failed" if response["isError"] else "completed"
                events.append({"type": "item.completed", "item": {**common, "status": status,
                               "result": {"content": response["content"], "structured_content": None}}})
                return result
            response = {}
            if self.exhaust_quota:
                for _ in range(CASE_TOOL_LIMIT):
                    call("case_search", {"query": "current"})
                started = monotonic()
                response["over_quota"] = [call("case_request", REQUEST), call("case_observe", OBSERVE),
                                           call("case_search", {"query": "current"})]
                response["replied_quickly"] = monotonic() - started < 2
            elif not binding["recipient_for"]:
                response["records"] = call("case_search", {"query": "current"})
                response["spoof"] = call("case_search", {"query": "current", "employee": "Mina"})
                response["observe"] = call("case_observe", OBSERVE)
                response["request"] = call("case_request", REQUEST)
                response["retry"] = call("case_request", REQUEST)
            else:
                response["search"] = call("case_search", {"query": "current"})
                if not self.no_reply:
                    response["inbox"] = call("case_inbox", {})
                    assert len(response["inbox"]) == 1
                    response["reply"] = call("case_reply", {"request_id": binding["recipient_for"],
                        "action_id": "case-response", "evidence": EVIDENCE,
                        "text": "The authorized note distinguishes the clocks."})
            if self.mutation is not None:
                self.mutation(events)
            self.outputs[session_id] = response
            assert process.stdin is not None
            process.stdin.close()
            assert process.wait(timeout=10) == 0
        return events


class CaseSessionTransportTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.roster = fixture_roster()
        self.owners = {WORK: "Jules"}
        self.grants = {WORK: {"Jules": ["badge", "dispatch", "future"],
                             "Teo": ["badge", "dispatch", "future"], "Ava": ["badge"]}}
        self.records = [
            source("badge", "The current indicator uses the packet arrival clock.",
                   audience=["Jules", "Teo", "Ava"]),
            source("dispatch", "Dispatch means age of the current measurement at the device."),
            source("future", "Current future source.", recorded_at=CLOSE) | {"effective_at": NEXT_CLOSE},
            source("other-work", "Current record outside this work scope."),
        ]

    def arm_for(self, mode):
        if mode == "baseline":
            arm = FlatCaseJournal(self.root / "flat.sqlite", self.roster, self.owners, self.grants)
            arm.initialize()
            arm.ingest(self.records)
            return arm
        arm = RelateArm(self.root / "relate.rl", self.roster, case_owners=self.owners)
        arm.initialize()
        arm.ingest(self.records)
        scope = {"case_id": WORK, "principal": "Jules", "source_ids": ["badge", "dispatch"]}
        arm.day_close(1, BEFORE, [scope], lambda packet: {
            "disposition": "candidate", "raw_term": "current", "note": "No operational ruling.",
            "spans": [{"source_id": row["id"], "version": row["version"], "quote": row["text"],
                       "meaning": "The arrival clock." if row["id"] == "badge" else "Device sample age."}
                      for row in packet["records"]],
        })
        journal = PairedJournal(arm, self.grants)
        journal.initialize()
        return RelateCaseJournal(journal)

    def controller(self, mode, provider, *, budget=4):
        return CaseSessions(self.arm_for(mode), mode=mode, invoke=provider,
                            receipt_dir=self.root / (mode + "-case"), max_recipient_sessions=budget)

    def launch(self, controller, session="origin"):
        return controller.run("Teo", WORK, CLOSE, session_id=session,
                              task="Review the customer wording and leave work for the next shift.")

    def test_distinct_recipient_and_same_raw_communications_in_both_arms(self):
        projected = {}
        for mode in ("baseline", "relate_pass"):
            fixture = FixtureClient()
            controller = self.controller(mode, fixture)
            result = self.launch(controller)
            dispatch, = result["case_receipt"]["recipient_dispatches"]
            self.assertTrue(dispatch["read"] and dispatch["replied"])
            self.assertNotEqual(dispatch["response_id"], result["response_id"])
            self.assertEqual({row["principal"] for row in fixture.calls},
                             {"agent:aster-harbor:teo", "agent:aster-harbor:jules"})
            self.assertEqual(fixture.outputs["origin"]["retry"]["status"], "existing")
            self.assertEqual(set(fixture.outputs["origin"]["spoof"]), {"error"})
            self.assertEqual({r["id"] for r in fixture.outputs["origin"]["records"]["records"]},
                             {"badge", "dispatch"})
            self.assertEqual(len(list((self.root / (mode + "-case")).glob("dispatch-*"))), 1)
            recipient = fixture.outputs[dispatch["session_id"]]
            projected[mode] = (recipient["search"], recipient["inbox"], recipient["reply"])
        self.assertEqual(projected["baseline"][1:], projected["relate_pass"][1:])
        self.assertEqual(projected["baseline"][0]["records"], projected["relate_pass"][0]["records"])
        self.assertEqual(projected["baseline"][0]["prior_reviews"], [])
        self.assertEqual(projected["relate_pass"][0]["prior_reviews"][0]["disposition"], "candidate")
        self.assertFalse((self.root / "flat.sqlite").with_suffix(".rl").exists())

    def test_recipient_who_declines_leaves_dispatch_open(self):
        fixture = FixtureClient(no_reply=True)
        result = self.launch(self.controller("baseline", fixture))
        record, = result["case_receipt"]["recipient_dispatches"]
        self.assertFalse(record["read"] or record["replied"])
        self.assertEqual(len(fixture.calls), 2)

    def test_thread_reuse_and_recipient_budget_abort_with_original_receipts(self):
        for mode, fixture, budget, message in (
            ("baseline", FixtureClient(repeat_thread=True), 4, "reused"),
            ("relate_pass", FixtureClient(), 0, "budget exhausted"),
        ):
            with self.subTest(mode=mode):
                controller = self.controller(mode, fixture, budget=budget)
                with self.assertRaisesRegex(TreatmentDenied, message):
                    self.launch(controller)
                self.assertEqual(len(fixture.calls), 2 if budget else 1)
                self.assertTrue(list((self.root / (mode + "-case")).glob("session-*/failure.json")))
                with self.assertRaisesRegex(TreatmentDenied, "controller is stopped"):
                    self.launch(controller, session="different")

    def test_fabricated_provider_tool_result_does_not_dispatch(self):
        def falsify(events):
            item = next(event["item"] for event in events if event["type"] == "item.completed")
            item["result"]["content"][0]["text"] = "{}"
        fixture = FixtureClient(mutation=falsify)
        controller = self.controller("baseline", fixture)
        with self.assertRaisesRegex(TreatmentDenied, "differs"):
            self.launch(controller)
        self.assertEqual(len(fixture.calls), 1)
        self.assertEqual(list((self.root / "baseline-case").glob("dispatch-*")), [])
        self.assertTrue(list((self.root / "baseline-case").glob("session-*/tools.jsonl")))

    def test_verbatim_reply_and_concurrent_settle_order_are_checked_independently(self):
        def concurrent(events):
            starts = [event for event in events if event["type"] == "item.started"]
            completions = [event for event in events if event["type"] == "item.completed"]
            events[1:] = starts + completions[::-1]
        fixture = FixtureClient(mutation=concurrent)
        result = self.launch(self.controller("baseline", fixture))
        self.assertTrue(result["case_receipt"]["recipient_dispatches"][0]["replied"])

        def respell(events):
            concurrent(events)
            result = next(event["item"]["result"] for event in events if event["type"] == "item.completed")
            result["content"][0]["text"] = " " + result["content"][0]["text"]
        with self.assertRaisesRegex(TreatmentDenied, "differs"):
            self.launch(self.controller("relate_pass", FixtureClient(mutation=respell)))

    def test_excess_calls_return_bounded_denials_without_dispatch_or_wait(self):
        fixture = FixtureClient(exhaust_quota=True)
        controller = self.controller("relate_pass", fixture)
        result = self.launch(controller)
        self.assertTrue(fixture.outputs["origin"]["replied_quickly"])
        self.assertEqual(result["case_receipt"]["tool_budget_denials"], 3)
        self.assertEqual(result["case_receipt"]["tool_calls"], CASE_TOOL_LIMIT + 3)
        self.assertEqual([item["code"] for item in fixture.outputs["origin"]["over_quota"]],
                         ["budget_exhausted"] * 3)
        self.assertEqual(result["case_receipt"]["recipient_dispatches"], [])
        self.assertEqual(len(fixture.calls), 1)
        self.assertEqual(controller.journal.journal.bind(
            "Teo", CLOSE, WORK, session_id="native-inspection",
        ).observations(), [])

    def test_foreign_or_uncompleted_tool_events_are_refused(self):
        def foreign(events):
            events.append({"type": "item.started", "item": {"type": "command_execution"}})
        fixture = FixtureClient(mutation=foreign)
        with self.assertRaisesRegex(TreatmentDenied, "non-case tool"):
            self.launch(self.controller("baseline", fixture))
        def missing(events):
            events.pop()
        fixture = FixtureClient(mutation=missing)
        with self.assertRaisesRegex(TreatmentDenied, "differs"):
            self.launch(self.controller("relate_pass", fixture))

    def test_expired_plan_admission_precedes_provider(self):
        fixture = FixtureClient()
        controller = self.controller("baseline", fixture)
        with self.assertRaisesRegex(TreatmentDenied, "assignment"):
            controller.run("Ava", WORK, NEXT_CLOSE, session_id="expired", task="Review.")
        with self.assertRaisesRegex(TreatmentDenied, "grant"):
            controller.run("Jules", "outside", CLOSE, session_id="unknown-case", task="Review.")
        self.assertEqual(fixture.calls, [])

    def test_actual_account_runtime_admits_case_calls_to_its_whole_arm_ledger(self):
        fixture = FixtureClient()
        client = self.root / "scripted-client"
        runtime = self.root / "scripted-runtime"
        client.write_text("Offline fixture launcher identity.")
        runtime.write_text("Offline fixture runtime identity.")

        def fixture_process(args, **_):
            if args[1:] == ["login", "status"]:
                return subprocess.CompletedProcess(args, 0, "Logged in using ChatGPT\n", "")
            self.assertEqual(args[args.index("-a") + 1], "on-request")
            self.assertIn('approvals_reviewer="auto_review"', args)
            self.assertIn("code_mode_host", args)
            self.assertIn("code_mode_only_strict_3p_tools", args)
            self.assertIn(f"mcp_servers.{SERVER_NAME}.required=true", args)
            self.assertIn("--ignore-user-config", args)
            provider_work = Path(args[args.index("-C") + 1]).parent
            binding = json.loads((provider_work / "request.json").read_text())["binding"]
            session = json.loads((provider_work / "request.json").read_text())["session_id"]
            admitted = json.loads((provider_work / "admitted-packet.json").read_text())["messages"]
            prefix = f"mcp_servers.{SERVER_NAME}."
            helper = SimpleNamespace(
                command=json.loads(next(arg.split("=", 1)[1] for arg in args
                                        if arg.startswith(prefix + "command="))),
                args=json.loads(next(arg.split("=", 1)[1] for arg in args if arg.startswith(prefix + "args="))),
            )
            events = fixture.transcript(admitted, session, binding, helper)
            events.extend([
                {"type": "item.completed", "item": {"type": "agent_message", "text": "Offline fixture."}},
                {"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 1}},
            ])
            return subprocess.CompletedProcess(args, 0, "\n".join(map(json.dumps, events)) + "\n", "")

        transport = SolLowRuntime(self.root / "account", max_sessions=2, client=client, runtime=runtime,
                                  run_process=fixture_process)
        transport.check_account()
        controller = self.controller("baseline", transport.call_model)
        result = self.launch(controller)
        seal = self.root / "sealed-fixture.json"
        transport.seal(seal, "fixture-run", arm="baseline", input_sha256="a" * 64)
        calls = json.loads(seal.read_text())["calls"]
        self.assertEqual(len(calls), 2)
        self.assertEqual({row["response_id"] for row in calls}, {"fixture-thread-1", "fixture-thread-2"})
        self.assertEqual(calls[0]["scoped_tools_sha256"], result["case_receipt"]["tool_receipt_sha256"])
        self.assertTrue(all(row["scoped_tools_sha256"] for row in calls))
        case_seal = controller.seal(self.root / "case-sealed-fixture.json", seal)
        self.assertEqual(case_seal["case_sessions"], 2)
        self.assertEqual(case_seal["recipient_replies"], 1)
        dispatch = next(controller.receipt_dir.glob("dispatch-*/result.json"))
        dispatch.unlink()
        with self.assertRaisesRegex(TreatmentDenied, "original attempt and result"):
            controller.seal(self.root / "case-false-seal.json", seal)
