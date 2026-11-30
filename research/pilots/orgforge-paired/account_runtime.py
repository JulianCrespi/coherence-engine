"""Run scoped native and nightly requests on the signed-in Sol Low route."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import threading
from time import monotonic

from shared_genesis import CLIENT, DISABLED_TOOLS, RUNTIME, SCRUB_PREFIXES
from study import EFFORT, MODEL, encode, file_sha, write

ACCOUNT_ROUTE = "signed-in ChatGPT"
TEXT_ONLY = {"agent_message", "reasoning"}
TRANSPORT_VERSION = 3
PROVIDER_REQUEST_TIMEOUT = 2100
CAPACITY_RETRY = re.compile(
    r"codex_core::responses_retry: stream disconnected - retrying sampling request "
    r"\((\d+)/(\d+) in (\d+(?:\.\d+)?)s\)[^\n]*"
    r"sampling_error=Selected model is at capacity\."
)
SCOPED_SERVER = "aster_harbor_case"


class RunAborted(SystemExit):
    """Stop native execution even when OrgForge handles ordinary model errors."""


def require(condition, message):
    if not condition:
        raise RunAborted(message)


def model_environment():
    return {key: value for key, value in os.environ.items()
            if not key.startswith(SCRUB_PREFIXES)
            and key.upper() not in {"ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY"}}


def command(client, empty_directory, schema, scoped_tools=None):
    args = [str(client), "-a", "on-request" if scoped_tools else "never", "exec",
            "--ignore-user-config", "--ephemeral",
            "--skip-git-repo-check", "--sandbox", "read-only", "-C", str(empty_directory),
            "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"',
            "-c", 'forced_login_method="chatgpt"', "-c", 'model_provider="openai"',
            "-c", "project_doc_max_bytes=0", "-c", 'web_search="disabled"',
            "-c", "skills.bundled.enabled=false", "-c", "skills.include_instructions=false",
            "-c", "features.skip_host_skill_discovery=true", "-c", "analytics.enabled=false",
            "-c", "suppress_unstable_features_warning=true"]
    for feature in (*DISABLED_TOOLS, "browser_use_external", "request_permissions_tool", "skill_search"):
        args.extend(("--disable", feature))
    if scoped_tools is not None:
        config = "mcp_servers." + SCOPED_SERVER
        args.extend(("-c", 'approvals_reviewer="auto_review"',
                     "--enable", "code_mode_host", "--enable", "code_mode_only_strict_3p_tools",
                     "-c", f"{config}.command={json.dumps(str(scoped_tools.command))}",
                     "-c", f"{config}.args={json.dumps(list(scoped_tools.args))}",
                     "-c", f"{config}.required=true"))
    if schema is not None:
        args.extend(("--output-schema", str(schema)))
    return [*args, "--json", "-"]


def validate_messages(messages):
    require(isinstance(messages, (list, tuple)) and 1 <= len(messages) <= 8,
            "Provider requires a scoped message packet")
    for row in messages:
        require(isinstance(row, dict) and set(row) == {"role", "content"}
                and row["role"] in {"system", "developer", "user"}
                and type(row["content"]) is str and row["content"].strip(),
                "Provider accepts scoped text only")
    return tuple({"role": row["role"], "content": row["content"]} for row in messages)


def project(events, status):
    threads, usages, answers, terminal_errors, unexpected = [], [], [], [], []
    for event in events:
        kind = event.get("type")
        if kind == "thread.started":
            threads.append(event.get("thread_id"))
        elif kind == "turn.completed":
            usages.append(event.get("usage"))
        elif kind in {"turn.failed", "error"}:
            terminal_errors.append(event.get("error", event.get("message")))
        elif kind == "item.completed":
            item = event.get("item") or {}
            item_kind = item.get("type")
            if item_kind == "agent_message":
                answers.append(item.get("text"))
            elif item_kind not in TEXT_ONLY:
                unexpected.append({"type": item_kind, "message": item.get("message")})
    if status != 0 or terminal_errors:
        return None, "Signed-in CLI failed: " + str(terminal_errors or f"exit {status}")
    if unexpected:
        return None, "Text-only model session attempted an unexpected operation: " + str(unexpected)
    if not (len(threads) == len(usages) == 1 and type(threads[0]) is str and threads[0]
            and isinstance(usages[0], dict) and answers and isinstance(answers[-1], str)
            and answers[-1].strip()):
        return None, "Incomplete signed-in session transcript"
    return {"output_text": answers[-1].strip(), "response_id": threads[0], "usage": usages[0]}, None


def capacity_retries(stderr):
    """Summarize capacity backoff from the signed-in client's own diagnostics."""
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    return [{"attempt": int(attempt), "limit": int(limit), "backoff_seconds": float(delay)}
            for attempt, limit, delay in CAPACITY_RETRY.findall(stderr or "")]


class SolLowRuntime:
    """Keep one durable request and response ledger across an arm's workers."""

    def __init__(self, root, *, max_sessions, client=CLIENT, runtime=RUNTIME, run_process=subprocess.run,
                 timeout=PROVIDER_REQUEST_TIMEOUT):
        require(type(max_sessions) is int and max_sessions > 0, "Invalid signed-in model budget")
        require(type(timeout) is int and timeout > 0, "Invalid provider deadline")
        self.root = Path(root)
        self.client, self.runtime = Path(client), Path(runtime)
        self.run_process, self.timeout, self.max_sessions = run_process, timeout, max_sessions
        self.root.mkdir()
        self.lock = threading.Lock()
        self.signature = self.client_signature()
        self.client_pin, self.runtime_pin = file_sha(self.client), file_sha(self.runtime)
        require(self.client_signature() == self.signature, "Signed-in client changed during pinning")
        self.seen = set()
        self.threads = set()
        self.ready = False
        self.stopped = None

    def client_signature(self):
        values = [path.stat() for path in (self.client, self.runtime)]
        return tuple((item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
                     for item in values)

    def verify_client(self, *, strong=False):
        require(self.client_signature() == self.signature, "Signed-in client changed after freeze")
        if strong:
            require(file_sha(self.client) == self.client_pin and file_sha(self.runtime) == self.runtime_pin,
                    "Signed-in client bytes changed after freeze")

    def check_account(self):
        with self.lock:
            self.verify_client(strong=True)
            result = self.run_process([str(self.client), "login", "status"], env=model_environment(),
                                      capture_output=True, text=True, check=False, timeout=20)
            require(result.returncode == 0 and "Logged in using ChatGPT" in
                    (result.stdout + result.stderr).splitlines(), "Signed-in ChatGPT account unavailable")
            if not self.ready:
                write(self.root / "account-route.json",
                      {"route": ACCOUNT_ROUTE, "model": MODEL, "reasoning_effort": EFFORT,
                       "client_sha256": self.client_pin, "runtime_sha256": self.runtime_pin,
                       "max_sessions": self.max_sessions, "transport_version": TRANSPORT_VERSION,
                       "request_timeout_seconds": self.timeout})
                self.ready = True

    def _reserve(self, session_id):
        with self.lock:
            require(self.ready, "Account login route was not verified")
            require(self.stopped is None, "Arm stopped before dispatch: " + str(self.stopped))
            self.verify_client()
            require(session_id not in self.seen, "Duplicate native model session")
            require(len(self.seen) < self.max_sessions, "Frozen native model budget exhausted")
            self.seen.add(session_id)
            session = self.root / f"session-{len(self.seen):05d}"
            session.mkdir()
            return session

    def stop(self, reason):
        with self.lock:
            if self.stopped is None:
                self.stopped = str(reason)
                write(self.root / "stopped.json", {"reason": self.stopped, "reserved_sessions": len(self.seen)})

    def call_model(self, *, messages, model, reasoning_effort, session_id, schema=None,
                   binding=None, scoped_tools=None):
        require(model == MODEL and reasoning_effort == EFFORT, "Model or reasoning effort changed")
        require(type(session_id) is str and 0 < len(session_id) <= 240, "Missing trusted model session ID")
        packet = validate_messages(messages)
        require(schema is None or isinstance(schema, dict), "Invalid response schema")
        require(binding is None or isinstance(binding, dict), "Invalid native binding receipt")
        if scoped_tools is not None:
            require(getattr(scoped_tools, "server_name", None) == SCOPED_SERVER
                    and Path(scoped_tools.command).is_absolute()
                    and callable(scoped_tools.filter_events) and callable(scoped_tools.receipt_sha256)
                    and binding is not None and binding.get("phase") == "simulation"
                    and binding.get("site") == "case:work",
                    "Scoped model tools require one matched work-session contract")
        # Serialize before reserving a session so a bad caller cannot spend its budget.
        packet_bytes = encode({"messages": packet})
        request = {"session_id": session_id, "model": MODEL, "reasoning_effort": EFFORT,
                   "route": ACCOUNT_ROUTE, "packet_sha256": sha256(packet_bytes).hexdigest(),
                   "client_sha256": self.client_pin, "runtime_sha256": self.runtime_pin,
                   "binding": binding, "request_timeout_seconds": self.timeout,
                   "schema_sha256": sha256(encode(schema)).hexdigest() if schema else None}
        if scoped_tools is not None:
            request["scoped_server"] = SCOPED_SERVER
            request["tool_command_sha256"] = sha256(encode([str(scoped_tools.command), *scoped_tools.args])).hexdigest()
        encode(request)
        root = self._reserve(session_id)
        work = root / "empty"
        work.mkdir()
        (root / "admitted-packet.json").write_bytes(packet_bytes)
        write(root / "request.json", request)
        spec = None
        if schema is not None:
            spec = root / "response-schema.json"
            write(spec, schema)
        prompt = ("You are completing a task for the fictional Aster Harbor Instruments simulation. "
                  "Use the provided task and authorized source records. Return only the requested output.\n\n"
                  + "\n\n".join(f"[{row['role'].upper()}]\n{row['content']}" for row in packet))
        started = monotonic()
        result = None
        error = None
        capacity = []
        try:
            environment = model_environment()
            if scoped_tools is not None:
                environment["PATH"] = f"{self.client.parent}:/usr/bin:/bin:/usr/sbin:/sbin"
            process = self.run_process(command(self.client, work, spec, scoped_tools), input=prompt, text=True,
                                       capture_output=True, env=environment,
                                       timeout=self.timeout, check=False)
            (root / "event-stream.jsonl").write_text(process.stdout, encoding="utf-8")
            (root / "client.stderr").write_text(process.stderr, encoding="utf-8")
            capacity = capacity_retries(process.stderr)
            events = [json.loads(line) for line in process.stdout.splitlines() if line.strip()]
            if scoped_tools is not None:
                events = scoped_tools.filter_events(events)
            result, error = project(events, process.returncode)
            if result is not None and scoped_tools is not None:
                receipt = scoped_tools.receipt_sha256()
                if not isinstance(receipt, str) or re.fullmatch(r"[0-9a-f]{64}", receipt) is None:
                    result, error = None, "Scoped tool activity lacks its native receipt digest"
                else:
                    result["scoped_tools_sha256"] = receipt
        except subprocess.TimeoutExpired as exc:
            for name, content in (("event-stream.jsonl", exc.stdout), ("client.stderr", exc.stderr)):
                if content is not None:
                    (root / name).write_bytes(content.encode() if isinstance(content, str) else content)
            capacity = capacity_retries(exc.stderr)
            error = f"Signed-in model request timed out after {self.timeout} seconds"
            if capacity:
                last = capacity[-1]
                error += (f" during {MODEL} capacity retry {last['attempt']}/{last['limit']}"
                          f" with {last['backoff_seconds']:.3f} seconds advertised backoff")
        except (OSError, TypeError, ValueError, AttributeError, RuntimeError) as exc:
            error = f"Signed-in model transcript error: {exc}"
        if result is not None:
            with self.lock:
                if result["response_id"] in self.threads:
                    result, error = None, "Signed-in response reused a thread"
                else:
                    self.threads.add(result["response_id"])
        receipt = {"model": MODEL, "reasoning_effort": EFFORT, "session_id": session_id,
                   "status": "completed" if result is not None else "failed",
                   "error": error, "seconds": round(monotonic() - started, 3)}
        if capacity:
            receipt["provider_capacity_retries"] = capacity
        if result is not None:
            receipt.update(result)
        write(root / "result.json", receipt)
        if result is None:
            self.stop(error)
            raise RunAborted(error)
        return {"output_text": result["output_text"], "response_id": result["response_id"],
                "model": MODEL, "reasoning_effort": EFFORT}

    def seal(self, path, run_id, *, arm, input_sha256):
        require(type(run_id) is str and run_id.strip(), "Missing experiment run ID")
        require(arm in {"baseline", "relate_pass"} and isinstance(input_sha256, str)
                and len(input_sha256) == 64 and all(ch in "0123456789abcdef" for ch in input_sha256),
                "Missing model ledger arm or common input digest")
        with self.lock:
            self.verify_client(strong=True)
            require(self.stopped is None and self.seen and len(self.threads) == len(self.seen),
                    "An interrupted or empty model ledger cannot seal")
            rows = []
            for index in range(1, len(self.seen) + 1):
                folder = self.root / f"session-{index:05d}"
                request = json.loads((folder / "request.json").read_bytes())
                result = json.loads((folder / "result.json").read_bytes())
                binding = request["binding"]
                require(isinstance(binding, dict) and type(binding.get("day")) is int
                        and 1 <= binding["day"] <= 20 and binding.get("phase") in
                        {"simulation", "night", "post_export"}, "Model receipt lacks a trusted day and phase")
                require(result["status"] == "completed" and request["session_id"] == result["session_id"]
                        and result["session_id"] in self.seen and result["response_id"] in self.threads
                        and request["model"] == result["model"] == MODEL
                        and request["reasoning_effort"] == result["reasoning_effort"] == EFFORT
                        and request["packet_sha256"] == file_sha(folder / "admitted-packet.json"),
                        "Model receipt bytes or settings disagree")
                row = {"session_id": result["session_id"], "response_id": result["response_id"],
                             "day": binding["day"], "phase": binding["phase"], "status": result["status"],
                             "model": MODEL, "reasoning_effort": EFFORT, "receipt_sha256": file_sha(folder / "result.json"),
                             "request_sha256": file_sha(folder / "request.json")}
                if "scoped_server" in request:
                    require(request["scoped_server"] == SCOPED_SERVER
                            and re.fullmatch(r"[0-9a-f]{64}", result.get("scoped_tools_sha256", "")),
                            "Model work session lost the native tool receipt")
                    row["scoped_tools_sha256"] = result["scoped_tools_sha256"]
                rows.append(row)
            require(len({row["response_id"] for row in rows}) == len({row["session_id"] for row in rows}) == len(rows),
                    "Model receipt reused a response or native request")
            write(path, {"run_id": run_id, "arm": arm, "input_sha256": input_sha256,
                         "status": "completed", "model": MODEL, "reasoning_effort": EFFORT,
                         "route": ACCOUNT_ROUTE, "calls": rows})


def crew_adapter(scheduler, transport):
    """Forward only the scheduler's reconstructed payload on the native entry point."""

    from crewai import BaseLLM
    from native_actor import AdmissionDenied
    from scheduler_runtime import SchedulerAbort

    class ScopedSolLow(BaseLLM):
        def supports_function_calling(self):
            return False

        def get_context_window_size(self):
            return 16_384

        def call(self, messages, tools=None, callbacks=None, available_functions=None,
                 from_task=None, from_agent=None, response_model=None):
            try:
                require(not tools and not available_functions, "Native task delegated unexpected tools")
                principal, packet, admission = scheduler.prepare_call(messages, from_agent)
                response = transport.call_model(
                    messages=packet, model=MODEL, reasoning_effort=EFFORT, session_id=principal.session_id,
                    schema=response_model.model_json_schema() if response_model is not None else None,
                    binding={"site": principal.site, "principal": principal.principal_id,
                             "assignment": principal.assignment, "work": principal.work_id,
                             "day": principal.day, "phase": principal.phase,
                             "cutoff": principal.cutoff.isoformat(), "admission": admission},
                )
                return self._apply_stop_words(response["output_text"])
            except (AdmissionDenied, RunAborted, SchedulerAbort) as exc:
                transport.stop(str(exc))
                raise RunAborted(str(exc)) from exc

    return ScopedSolLow(model=MODEL)
