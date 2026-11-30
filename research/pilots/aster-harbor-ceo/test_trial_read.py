"""Exercise the trial recorder through real concurrent CLI processes."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest


RECORDER = Path(__file__).with_name("trial_read.py")
FAKE_CLIENT = """
import json
import os
from pathlib import Path
import sys
import time

args = json.loads(sys.argv[2])
topic = args.get("topic", "")
state = Path(__file__).with_name("state")
pointer = state / "current.json"
generation = json.loads(pointer.read_text())["generation"]
barrier = Path(__file__).with_name("barrier")
(barrier / str(os.getpid())).touch()
if topic == "fail":
    sys.exit("client refused this request")
if topic == "change":
    pointer.write_text(json.dumps({"generation": "new"}))
if topic == "wrong cutoff":
    args["day"] += 1
count = int(os.environ.get("CEO_TEST_BARRIER", "0"))
if topic == "wait for release" or count:
    cutoff = time.monotonic() + 8
    while not (barrier / "release").exists():
        if topic != "wait for release" and len(list(barrier.iterdir())) >= count:
            break
        if time.monotonic() >= cutoff:
            sys.exit("read did not execute concurrently")
        time.sleep(0.01)
print(json.dumps({"generation": generation, "as_of": {"through_day": args["day"]}, "topic": topic}))
"""


class TrialReadTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(TemporaryDirectory())
        self.root = Path(self.temp)
        self.client = self.root / "client.py"
        self.client.write_text(FAKE_CLIENT)
        self.state = self.root / "state"
        self.state.mkdir()
        (self.state / "current.json").write_text(json.dumps({"generation": "test-generation"}))
        (self.root / "barrier").mkdir()
        self.protocol = {
            "generation": "test-generation",
            "state_dir": str(self.state),
            "client_path": str(self.client),
            "proxy_sha256": sha256(RECORDER.read_bytes()).hexdigest(),
            "mcp_client_sha256": sha256(self.client.read_bytes()).hexdigest(),
            "max_reads_per_reader": 8,
        }
        (self.root / "protocol.json").write_text(json.dumps(self.protocol))

    def command(self, topic, tool="ceo_search", *, day=20):
        return [
            sys.executable, "-B", str(RECORDER), str(self.root), "20", tool,
            json.dumps({"topic": topic, "day": day}),
        ]

    def receipts(self):
        return {
            filename.stem: json.loads(filename.read_text())
            for filename in sorted((self.root / "day20").glob("call-*.json"))
        }

    def test_concurrent_calls_have_unique_receipts_and_shared_budget(self):
        # The fake client waits for all eight admitted readers before returning.
        env = os.environ | {"CEO_TEST_BARRIER": "8"}
        calls = [
            subprocess.Popen(self.command(f"request {number}"), stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=env)
            for number in range(12)
        ]
        outputs = [(proc, *proc.communicate(timeout=12)) for proc in calls]
        successes = [json.loads(stdout)["topic"] for proc, stdout, _ in outputs if proc.returncode == 0]
        denials = [stderr for proc, _, stderr in outputs if proc.returncode == 2]
        self.assertEqual(len(successes), 8)
        self.assertEqual(len(denials), 4)
        self.assertTrue(all("used its 8 reads" in stderr for stderr in denials))
        receipts = self.receipts()
        self.assertEqual(set(receipts), {f"call-{number:02}" for number in range(1, 9)})
        self.assertEqual({entry["arguments"]["topic"] for entry in receipts.values()}, set(successes))
        self.assertTrue(all(entry["status"] == "completed" for entry in receipts.values()))

    def test_denied_and_failed_calls_consume_their_slots(self):
        probes = [
            (self.command("outside cutoff", day=21), "exceeds this trial's cutoff"),
            (self.command("unsupported", tool="other"), "outside this trial's schema"),
            (self.command("fail"), "client refused"),
            (self.command("wrong cutoff"), "different cutoff"),
            (self.command("change"), "published archive changed"),
            (self.command("failed before execution"), "published archive changed"),
        ]
        for command, reason in probes:
            result = subprocess.run(command, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)
            self.assertIn(reason, result.stderr)
        self.assertEqual(len(self.receipts()), len(probes))
        self.assertTrue(all(entry["status"] == "failed" for entry in self.receipts().values()))
        self.assertEqual(len(list((self.root / "barrier").iterdir())), 3)

    def test_interrupted_reader_leaves_reserved_slot(self):
        proc = subprocess.Popen(self.command("wait for release"), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 6
            while not list((self.root / "barrier").iterdir()) and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(list((self.root / "barrier").iterdir()))
            self.assertEqual(self.receipts()["call-01"]["status"], "pending")
        finally:
            proc.kill()
            (self.root / "barrier" / "release").touch()
            proc.communicate(timeout=5)
        next_call = subprocess.run(self.command("retry"), capture_output=True, text=True, timeout=10)
        self.assertEqual(next_call.returncode, 0, next_call.stderr)
        receipts = self.receipts()
        self.assertEqual(receipts["call-01"]["status"], "pending")
        self.assertIn("wait for release", receipts["call-01"]["input_json"])
        self.assertEqual(receipts["call-02"]["response"]["topic"], "retry")


if __name__ == "__main__":
    unittest.main()
