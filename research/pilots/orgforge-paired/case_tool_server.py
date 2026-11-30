"""Expose one locally bound controller tool session over MCP stdio."""

import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep

PROTOCOL = "2025-11-25"
SERVER_NAME = "aster_harbor_case"
MAX_LINE = 1_048_576
MAILBOX_REQUEST_LIMIT = 32
TIMEOUT = 8


def publish(path, payload):
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_LINE:
        raise ValueError("Oversized case tool packet")
    staged = path.with_suffix(".staged")
    with staged.open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        path.hardlink_to(staged)
    finally:
        staged.unlink()


def read_packet(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_LINE:
        raise ValueError("Missing, linked, or oversized case tool packet")
    return json.loads(path.read_bytes())


def rpc(directory, sequence, method, parameters):
    failed = directory / "failed.json"
    if failed.exists():
        raise RuntimeError(read_packet(failed)["error"])
    publish(directory / f"request-{sequence}.json", {"method": method, "params": parameters})
    response = directory / f"response-{sequence}.json"
    expires = monotonic() + TIMEOUT
    while not response.exists():
        if failed.exists():
            raise RuntimeError(read_packet(failed)["error"])
        if monotonic() >= expires:
            raise RuntimeError("Case tool controller did not respond")
        sleep(0.01)
    return read_packet(response)


def dispatch(directory, request, sequence):
    method = request.get("method")
    params = request.get("params", {})
    if method == "initialize":
        return {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": "1"}}
    if method == "ping":
        return {}
    if method in {"tools/list", "tools/call"}:
        return rpc(directory, next(sequence), method, params)
    raise ValueError("Unsupported MCP method")


def serve(path):
    endpoint = Path(path)
    sequence = iter(range(1, MAILBOX_REQUEST_LIMIT + 1))
    while line := sys.stdin.buffer.readline(MAX_LINE + 1):
        if len(line) > MAX_LINE or not line.endswith(b"\n"):
            raise ValueError("Oversized MCP packet")
        request = json.loads(line)
        if "id" not in request:
            continue
        response = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            response["result"] = dispatch(endpoint, request, sequence)
        except StopIteration:
            response["error"] = {"code": -32603, "message": "Case tool mailbox frame limit reached. End the turn."}
        except (OSError, RuntimeError, ValueError, TypeError) as error:
            response["error"] = {"code": -32603, "message": str(error)}
        print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected the one private controller mailbox")
    serve(sys.argv[1])
