"""Record a read during a pinned Aster Harbor CEO trial.

`trial_read.py RUN_DIR DAY TOOL JSON` reads protocol.json from RUN_DIR.
The protocol binds generation, state_dir, client_path, mcp_client_sha256,
proxy_sha256, and max_reads_per_reader. Each reserved slot consumes budget,
including failures and pending calls left by an interrupted process.
"""

import argparse
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile


REQUIRED_FIELDS = {
    "ceo_search": {"topic", "day"},
    "ceo_compare": {"topic", "before_day", "after_day"},
    "ceo_overview": {"day"},
}


def publish(path, receipt, *, reservation=False):
    """Publish a complete JSON file without exposing a partially written file."""
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(receipt, file, indent=2, ensure_ascii=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
            if reservation:
                os.link(temporary, path)
            else:
                os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def reserve(lane, budget, tool, raw_arguments):
    lane.mkdir(exist_ok=True)
    with (lane / ".receipt-lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for number in range(1, budget + 1):
            path = lane / f"call-{number:02}.json"
            try:
                publish(path, {"status": "pending", "tool": tool, "input_json": raw_arguments}, reservation=True)
            except FileExistsError:
                continue
            return path
    raise ValueError(f"This trial has used its {budget} reads")


def check_binding(protocol_path, protocol_raw, state, client, protocol):
    if protocol_path.read_bytes() != protocol_raw:
        raise ValueError("The trial protocol changed")
    if json.loads((state / "current.json").read_text())["generation"] != protocol["generation"]:
        raise ValueError("The published archive changed")
    if sha256(client.read_bytes()).hexdigest() != protocol["mcp_client_sha256"]:
        raise ValueError("The trial client differs from the pinned client")
    if sha256(Path(__file__).read_bytes()).hexdigest() != protocol["proxy_sha256"]:
        raise ValueError("The recorder differs from the pinned recorder")


def check_request(tool, arguments, through):
    required = REQUIRED_FIELDS.get(tool)
    if (required is None or not isinstance(arguments, dict) or not required <= arguments.keys()
            or arguments.keys() - required - {"limit"}):
        raise ValueError("The tool request is outside this trial's schema")
    for field, value in arguments.items():
        if field.endswith("day") and (type(value) is not int or not 1 <= value <= through):
            raise ValueError("The tool request exceeds this trial's cutoff")
    if tool == "ceo_compare" and arguments["before_day"] >= arguments["after_day"]:
        raise ValueError("The comparison requires an earlier day")


def check_response(tool, arguments, response, generation):
    if response["generation"] != generation:
        raise ValueError("The response uses a different archive generation")
    day = arguments["after_day"] if tool == "ceo_compare" else arguments["day"]
    if response["as_of"]["through_day"] != day:
        raise ValueError("The response uses a different cutoff")
    if tool == "ceo_compare" and (
        response["earlier"]["through_day"] != arguments["before_day"]
        or response["newly_known"]["through_day"] != day
        or response["newly_known"]["after_day"] != arguments["before_day"]
    ):
        raise ValueError("The response uses a different comparison window")


def run_trial(root, through, tool, raw_arguments):
    protocol_path = root / "protocol.json"
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    budget = protocol["max_reads_per_reader"]
    if through not in {1, 20} or type(budget) is not int or not 1 <= budget <= 8:
        raise ValueError("The trial requires Day 1 or 20 and a budget of up to eight reads")

    receipt_path = reserve(root / f"day{through}", budget, tool, raw_arguments)
    receipt = {"tool": tool}
    try:
        arguments = json.loads(raw_arguments)
        receipt["arguments"] = arguments
        check_request(tool, arguments, through)
        state = Path(protocol["state_dir"])
        client = Path(protocol["client_path"])
        if not state.is_absolute() or not client.is_absolute():
            raise ValueError("The trial requires absolute state and client paths")
        check_binding(protocol_path, protocol_raw, state, client, protocol)
        call = subprocess.run(
            [sys.executable, "-B", str(client), tool, json.dumps(arguments)],
            text=True, capture_output=True, timeout=20,
        )
        receipt["exit_code"] = call.returncode
        if call.returncode:
            raise ValueError((call.stderr or call.stdout).strip()[-1200:] or "The trial client failed")
        response = json.loads(call.stdout)
        check_response(tool, arguments, response, protocol["generation"])
        check_binding(protocol_path, protocol_raw, state, client, protocol)
        receipt.update(status="completed", response=response)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        if "arguments" not in receipt:
            receipt["input_json"] = raw_arguments
        receipt.update(status="failed", error=str(error))
        publish(receipt_path, receipt)
        raise ValueError(str(error)) from error
    publish(receipt_path, receipt)
    return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("day", type=int)
    parser.add_argument("tool")
    parser.add_argument("arguments")
    args = parser.parse_args()
    try:
        print(json.dumps(run_trial(args.run_dir, args.day, args.tool, args.arguments), ensure_ascii=False))
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
