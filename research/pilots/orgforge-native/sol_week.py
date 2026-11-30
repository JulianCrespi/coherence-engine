"""Run the frozen fictional OrgForge scenario through signed-in Codex."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from typing import ClassVar

from crewai import BaseLLM, Crew, Task
from pymongo import MongoClient
import yaml

MODEL = "gpt-6.2-sol"
EFFORT = "low"
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex")
MONGO_URI = "mongodb://127.0.0.1:27029/?directConnection=true&serverSelectionTimeoutMS=4000"


class SolLowLLM(BaseLLM):
    """Translate CrewAI messages to one isolated Codex completion."""

    model: str = MODEL
    provider: str = "codex_account"
    receipts: Path
    work_dir: Path
    stage: str = "genesis"
    _write_lock: ClassVar = threading.Lock()

    def supports_function_calling(self):
        return False

    def get_context_window_size(self):
        return 16_384

    def call(self, messages, tools=None, callbacks=None, available_functions=None,
             from_task=None, from_agent=None, response_model=None):
        if tools or available_functions:
            raise ValueError("This simulation adapter accepts text-only tasks.")
        formatted = self._format_messages(messages)
        if any(message.get("files") or not isinstance(message.get("content"), str)
               for message in formatted):
            raise ValueError("The adapter accepts fictional text records only.")
        rendered = "\n\n".join(
            f"[{message['role'].upper()}]\n{message['content']}" for message in formatted
        )
        prompt = (
            "Complete the fictional OrgForge simulation writing or planning request below. "
            "Use only the supplied text. Do not access files, tools, or web services. "
            "Return the requested result directly in the requested format. "
            "Preserve any response markers the request requires.\n\n" + rendered
        )
        env = os.environ.copy()
        for key in ("OPENAI_API_KEY", "CODEX_API_KEY"):
            env.pop(key, None)
        args = [
            str(CODEX), "exec", "--ignore-user-config", "--ephemeral",
            "--skip-git-repo-check", "--sandbox", "read-only", "-C", str(self.work_dir),
            "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"',
            "-c", "project_doc_max_bytes=0", "-c", 'web_search="disabled"', "--json",
        ]
        if response_model is not None:
            schema = self.work_dir.parent / f"schema-{threading.get_ident()}.json"
            schema.write_text(json.dumps(response_model.model_json_schema()))
            args.extend(["--output-schema", str(schema)])
        args.append("-")
        row = {
            "model": MODEL,
            "reasoning_effort": EFFORT,
            "stage": self.stage,
            "agent_role": getattr(from_agent, "role", None),
            "prompt_sha256": sha256(prompt.encode()).hexdigest(),
            "prompt_chars": len(prompt),
        }
        started = time.monotonic()
        error = None
        content = ""
        try:
            proc = subprocess.run(args, input=prompt, env=env, text=True, capture_output=True,
                                  timeout=150, check=False)
            events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
            items = [event["item"] for event in events if event["type"] == "item.completed"]
            messages = [item["text"] for item in items if item["type"] == "agent_message"]
            usage = [event["usage"] for event in events if event["type"] == "turn.completed"]
            failures = [event["error"]["message"] for event in events if event["type"] == "turn.failed"]
            tool_events = [item["type"] for item in items
                           if item["type"] not in {"agent_message", "reasoning", "error"}]
            row.update(usage=usage[-1] if usage else None, tool_events=tool_events)
            if proc.returncode != 0 or not messages or len(usage) != 1 or tool_events:
                error = " | ".join(failures) or f"Unexpected Codex response, exit {proc.returncode}"
            else:
                content = messages[-1].strip()
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            error = str(exc)
        row.update(ok=not error, error=error, wall_seconds=round(time.monotonic() - started, 3),
                   output_chars=len(content))
        with self._write_lock, self.receipts.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row) + "\n")
        if error:
            failure = error.lower()
            if any(reason in failure for reason in (
                "usage limit", "rate limit", "model_not_found", "unauthorized", "login",
            )):
                raise SystemExit(error)
            raise RuntimeError(error)
        usage = row["usage"]
        self._track_token_usage_internal({
            "prompt_tokens": usage["input_tokens"],
            "completion_tokens": usage["output_tokens"],
            "total_tokens": usage["input_tokens"] + usage["output_tokens"],
            "cached_prompt_tokens": usage["cached_input_tokens"],
        })
        return self._apply_stop_words(content)


def configure(out, database):
    import config_loader

    config = config_loader.CONFIG
    if config["simulation"]["company_name"] != "Apex Athletics":
        raise ValueError("Expected the fictional Apex Athletics scenario.")
    if config["simulation"]["max_days"] != 5 or config["insider_threat"]["enabled"]:
        raise ValueError("Expected a five-day business scenario with insider-threat mode disabled.")
    config["simulation"].update(output_dir=str(out / "generated"), db_name=database)
    config["quality_preset"] = "sol_low"
    config["model_presets"] = {
        "sol_low": {"provider": "codex_account", "planner": MODEL, "worker": MODEL, "reasoning_effort": EFFORT}
    }
    export_dir = out / "generated"
    if config_loader.EXPORT_DIR.resolve() != export_dir.resolve():
        raise RuntimeError("OrgForge's default and configured exports must use the same directory.")
    config_loader.EXPORT_DIR = export_dir
    config_loader.BASE = str(export_dir)
    config_loader._PRESET_NAME = "sol_low"
    config_loader._PRESET = config["model_presets"]["sol_low"]
    config_loader._PROVIDER = "codex_account"
    (out / "run-config.yaml").write_text(yaml.safe_dump(config, sort_keys=False))


def run(args, work_dir):
    sys.path.insert(0, str(args.source / "src"))
    configure(args.out, args.database)
    os.environ["DB_NAME"] = args.database
    os.environ["MONGO_URI"] = MONGO_URI
    client = MongoClient(MONGO_URI)
    client.admin.command("ping")
    if client[args.database].list_collection_names():
        raise SystemExit(f"Refusing to initialize a populated database: {args.database}")
    llm = SolLowLLM(model=MODEL, receipts=args.out / "model-completions.jsonl", work_dir=work_dir)

    # Flow builds its two provider objects on import. Inject the single account
    # adapter at that constructor boundary before any simulator task can run.
    import crewai

    original_llm = crewai.LLM

    def build_configured_model(*positional, **kwargs):
        if positional or kwargs.get("model") != MODEL:
            raise ValueError("The Sol Low week has exactly one configured model.")
        return llm

    crewai.LLM = build_configured_model
    try:
        import flow
    finally:
        crewai.LLM = original_llm

    if flow.PLANNER_MODEL is not llm or flow.WORKER_MODEL is not llm:
        raise RuntimeError("Planner and writer must share the Sol Low account adapter.")
    version = subprocess.check_output([str(CODEX), "--version"], text=True).strip()
    if args.probe:
        llm.stage = "probe"
        from agent_factory import make_agent

        agent = make_agent("OrgForge probe", "Return one readiness JSON object.", "Fictional exercise.", llm)
        task = Task(description='Return exactly the JSON object {"status":"ready"}.',
                    expected_output='{"status":"ready"}', agent=agent)
        result = Crew(agents=[agent], tasks=[task], verbose=False).kickoff()
        if json.loads(result.raw) != {"status": "ready"}:
            raise RuntimeError("CrewAI did not receive the requested JSON.")
        print("OrgForge model probe passed", version, flush=True)
        return

    started = time.monotonic()
    print("OrgForge Sol Low week started", version, flush=True)
    memory = flow.genesis.initialize(config=flow.CONFIG, planner_llm=llm)
    llm.stage = "simulation"
    flow.OrgForgeSimulation(mem=memory).run()
    db = client[args.database]
    days = list(range(1, 6))
    summaries = sorted(row["day"] for row in db.events.find({"type": "day_summary"}, {"day": 1}))
    checkpoints = sorted(row["day"] for row in db.checkpoints.find({}, {"day": 1}))
    if summaries != days or checkpoints != days:
        raise RuntimeError(f"Expected five day summaries and checkpoints, got {summaries} and {checkpoints}.")
    receipts = [json.loads(line) for line in llm.receipts.read_text().splitlines()]
    if not receipts or any(row["model"] != MODEL or row["reasoning_effort"] != EFFORT for row in receipts):
        raise RuntimeError("Model receipts do not verify the Sol Low run.")
    tokens = Counter()
    for row in receipts:
        if row.get("usage"):
            tokens.update(row["usage"])
    receipt = {
        "model": MODEL,
        "reasoning_effort": EFFORT,
        "client": version,
        "database": args.database,
        "database_version": client.server_info()["version"],
        "days": days,
        "event_counts": dict(Counter(row["type"] for row in db.events.find({}, {"type": 1}))),
        "model_calls": len(receipts),
        "model_call_errors": sum(not row["ok"] for row in receipts),
        "tokens": dict(tokens),
        "elapsed_seconds": round(time.monotonic() - started, 1),
    }
    (args.out / "simulation-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("OrgForge full cycle returned", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    args.source = args.source.resolve()
    args.out = args.out.resolve()
    export_alias = args.source / "export"
    if export_alias.exists() or export_alias.is_symlink():
        raise SystemExit("Run in a fresh OrgForge source copy with no export directory.")
    args.out.mkdir(parents=True, exist_ok=False)
    export_dir = args.out / "generated"
    export_dir.mkdir()
    export_alias.symlink_to(export_dir, target_is_directory=True)
    os.chdir(args.source)
    with tempfile.TemporaryDirectory(prefix="orgforge-sol-workspace-") as temp:
        run(args, Path(temp))


if __name__ == "__main__":
    main()
