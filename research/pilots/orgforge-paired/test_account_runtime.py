"""Exercise the signed-in transport through an offline subprocess recorder."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from account_runtime import PROVIDER_REQUEST_TIMEOUT, RunAborted, SolLowRuntime
from study import EFFORT, MODEL


def events(*, response="recorded-thread", item=None, terminal=True):
    rows = [{"type": "thread.started", "thread_id": response},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Review dispatch wording."}}]
    if item is not None:
        rows.append({"type": "item.completed", "item": item})
    if terminal:
        rows.append({"type": "turn.completed", "usage": {"input_tokens": 15, "output_tokens": 3}})
    return "\n".join(json.dumps(row) for row in rows) + "\n"


class TransportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(prefix="aster-transport-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.client = self.root / "test-client"
        self.binary = self.root / "test-binary"
        self.client.write_text("offline client")
        self.binary.write_text("offline native executable")
        self.invocations = []
        self.stream = events()
        self.diagnostics = ""
        self.login = "Logged in using ChatGPT\n"
        self.transport = SolLowRuntime(self.root / "model-ledger", max_sessions=2, client=self.client,
                                       runtime=self.binary, run_process=self.run_process)
        self.packet = [{"role": "user", "content": "Fictional scoped working context."}]

    def run_process(self, args, **options):
        if args[-2:] == ["login", "status"]:
            return subprocess.CompletedProcess(args, 0, stdout="", stderr=self.login)
        self.invocations.append((args, options))
        if isinstance(self.stream, Exception):
            raise self.stream
        return subprocess.CompletedProcess(args, 0, stdout=self.stream, stderr=self.diagnostics)

    def call(self, session_id="native:theme:1", **overrides):
        spec = {"messages": self.packet, "model": MODEL, "reasoning_effort": EFFORT,
                "session_id": session_id, "binding": {"day": 1, "phase": "simulation"}}
        return self.transport.call_model(**(spec | overrides))

    def test_account_scope_budget_and_ordered_completion(self):
        self.transport.check_account()
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake-nonlive", "CODEX_API_KEY": "fake-nonlive",
                                    "HTTPS_PROXY": "https://proxy.invalid"}):
            first = self.call()
            self.assertEqual(first, {"output_text": "Review dispatch wording.", "response_id": "recorded-thread",
                                     "model": MODEL, "reasoning_effort": EFFORT})
        args, options = self.invocations[0]
        cwd = Path(args[args.index("-C") + 1])
        self.assertFalse(list(cwd.iterdir()))
        self.assertIn("--ignore-user-config", args)
        self.assertIn("--ephemeral", args)
        self.assertIn('forced_login_method="chatgpt"', args)
        self.assertIn("Fictional scoped working context", options["input"])
        self.assertFalse(any(key in options["env"] for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "HTTPS_PROXY")))
        with self.assertRaisesRegex(RunAborted, "Duplicate"):
            self.call()
        self.stream = events(response="night-thread")
        self.call("night:1", binding={"day": 1, "phase": "night"})
        with self.assertRaisesRegex(RunAborted, "budget"):
            self.call("native:theme:2")
        receipt = self.root / "verified.json"
        self.transport.seal(receipt, "paired-arm", arm="baseline", input_sha256="a" * 64)
        rows = json.loads(receipt.read_bytes())["calls"]
        self.assertEqual([row["phase"] for row in rows], ["simulation", "night"])
        self.assertEqual(len(self.invocations), 2)

    def test_no_account_or_unscoped_request_never_calls_model(self):
        with self.assertRaisesRegex(RunAborted, "not verified"):
            self.call()
        self.login = "Logged in using API key\n"
        with self.assertRaisesRegex(RunAborted, "unavailable"):
            self.transport.check_account()
        self.login = "Logged in using ChatGPT\n"
        self.transport.check_account()
        with self.assertRaisesRegex(RunAborted, "Model or"):
            self.call(model="other")
        with self.assertRaisesRegex(RunAborted, "text only"):
            self.call(messages=[{"role": "user", "content": "Test", "files": ["evaluator.json"]}])
        self.binary.write_text("not the pinned executable")
        with self.assertRaisesRegex(RunAborted, "changed"):
            self.call()
        self.assertEqual(self.invocations, [])

    def test_disallowed_tool_and_missing_turn_fail_closed(self):
        self.transport.check_account()
        self.stream = events(item={"type": "web_search"})
        with self.assertRaisesRegex(RunAborted, "unexpected operation"):
            self.call()
        failed = self.transport.root / "session-00001"
        self.assertIn("web_search", (failed / "event-stream.jsonl").read_text())
        self.assertEqual(json.loads((failed / "result.json").read_bytes())["status"], "failed")
        with self.assertRaisesRegex(RunAborted, "stopped"):
            self.call("second")
        with self.assertRaisesRegex(RunAborted, "interrupted"):
            self.transport.seal(self.root / "false-seal.json", "paired-arm", arm="baseline", input_sha256="a" * 64)

    def test_duplicate_provider_thread_and_timeout_are_retained(self):
        self.transport.check_account()
        self.call()
        with self.assertRaisesRegex(RunAborted, "reused a thread"):
            self.call("second")
        reply = json.loads((self.transport.root / "session-00002" / "result.json").read_bytes())
        self.assertEqual(reply["error"], "Signed-in response reused a thread")
        timed_out = SolLowRuntime(self.root / "retry", max_sessions=1, client=self.client,
                                  runtime=self.binary, run_process=self.run_process, timeout=180)
        timed_out.check_account()
        self.stream = subprocess.TimeoutExpired("fake", 180, output=b"partial output", stderr=b"diagnosis")
        with self.assertRaisesRegex(RunAborted, "timed out"):
            timed_out.call_model(messages=self.packet, model=MODEL, reasoning_effort=EFFORT, session_id="timeout")
        self.assertEqual((timed_out.root / "session-00001" / "event-stream.jsonl").read_bytes(), b"partial output")

    def test_provider_capacity_retry_retains_one_pinned_session(self):
        self.transport.check_account()
        self.diagnostics = (
            "WARN codex_core::responses_retry: stream disconnected - retrying sampling request "
            "(1/5 in 314.999838875s)... turn_id=offline-replay retries=1 max_retries=5 "
            "sampling_error=Selected model is at capacity. Please try a different model."
        )
        observed_backoff = 314.999838875
        self.assertGreater(PROVIDER_REQUEST_TIMEOUT, 5 * observed_backoff + 180)
        result = self.call()
        self.assertEqual(result["model"], MODEL)
        self.assertEqual(result["reasoning_effort"], EFFORT)
        args, options = self.invocations[0]
        self.assertEqual(args[args.index("-m") + 1], MODEL)
        self.assertEqual(options["timeout"], PROVIDER_REQUEST_TIMEOUT)
        self.assertEqual(len(self.invocations), 1)
        folder = self.transport.root / "session-00001"
        request = json.loads((folder / "request.json").read_bytes())
        self.assertEqual(request["request_timeout_seconds"], PROVIDER_REQUEST_TIMEOUT)
        receipt = json.loads((folder / "result.json").read_bytes())
        expected = [{"attempt": 1, "limit": 5, "backoff_seconds": observed_backoff}]
        self.assertEqual(receipt["provider_capacity_retries"], expected)
        self.assertEqual(receipt["status"], "completed")
        self.stream = subprocess.TimeoutExpired(
            "fake", PROVIDER_REQUEST_TIMEOUT, output=b"partial", stderr=self.diagnostics.encode(),
        )
        with self.assertRaisesRegex(RunAborted, "capacity retry 1/5 with 315.000 seconds"):
            self.call("second")
        failed = json.loads((self.transport.root / "session-00002/result.json").read_bytes())
        self.assertEqual(failed["provider_capacity_retries"], expected)
        self.assertEqual(failed["status"], "failed")
        self.assertNotIn("response_id", failed)
        self.assertEqual(len(self.invocations), 2)

    def test_tampered_input_invalidates_model_seal(self):
        self.transport.check_account()
        self.call()
        (self.transport.root / "session-00001" / "admitted-packet.json").write_text("changed")
        with self.assertRaisesRegex(RunAborted, "receipt bytes"):
            self.transport.seal(self.root / "false-seal.json", "paired-arm", arm="baseline", input_sha256="a" * 64)


if __name__ == "__main__":
    unittest.main()
