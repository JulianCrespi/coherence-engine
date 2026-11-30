"""Prepare and execute one shared native Aster Harbor genesis."""

import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import random
import shlex
import subprocess
import sys
import threading

from study import (EFFORT, HERE, MODEL, allowed_tree, copy_audited_source, file_sha, get, require,
                   verify_frozen_inputs, write)


NATIVE = HERE.parent / "orgforge-native"
CLIENT = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex")
RUNTIME = CLIENT.parent.parent / "CodexCLI.app/Contents/MacOS/codex"
ATLAS = "mongodb://127.0.0.1:27031/?directConnection=true&serverSelectionTimeoutMS=4000"
ATLAS_VERSION = "8.3.17"
IMAGE = "sha256:fb1a87032dfdfee3f232067853ff9adaa36cf253b2a59486e3cba5907c0b6f09"
LIBRARIES = ("crewai", "pymongo", "PyYAML", "networkx")
DISABLED_TOOLS = ("shell_tool", "unified_exec", "plugins", "hooks", "apps", "memories",
                  "browser_use", "computer_use", "multi_agent", "multi_agent_v2",
                  "image_generation", "in_app_browser", "in_app_local_automation", "view_image")
SCRUB_PREFIXES = ("OPENAI_", "ANTHROPIC_", "AZURE_OPENAI_", "GOOGLE_", "GEMINI_", "CODEX_",
                  "DYLD_", "LD_")


def manifest(prepared, original, stage):
    report = verify_frozen_inputs(prepared)
    common = get(prepared / "common.json")
    allowed_tree(original, common["source_files"])
    config = get(prepared / "actor" / "schedule.json")
    return {
        "kind": "shared_native_genesis",
        "source": str(original),
        "destination": str(stage),
        "pair_id": report["pair_id"],
        "input_sha256": report["common_inputs_sha256"],
        "model": MODEL, "reasoning_effort": EFFORT, "account_route": "signed-in ChatGPT",
        "max_sessions": config["max_shared_genesis_sessions"],
        "database": f"orgforge_aster_paired_{report['pair_id']}_genesis", "seed": config["seed"],
        "mongo_uri": ATLAS, "mongo_version": ATLAS_VERSION, "container_image": IMAGE,
        "python": sys.version.split()[0],
        "python_binary_sha256": file_sha(Path(sys.executable).resolve()),
        "libraries": {name: importlib.metadata.version(name) for name in LIBRARIES},
        "files": {name: file_sha(HERE / name) for name in (
            "native_world.py", "study.py", "shared_genesis.py", "GENESIS-AUDIT.md", "test_shared_genesis.py")},
        "provider_adapter_sha256": file_sha(NATIVE / "sol_week.py"),
        "cli_sha256": file_sha(CLIENT), "runtime_sha256": file_sha(RUNTIME),
    }


def freeze(prepared, original, stage):
    require(not stage.exists() and not stage.is_symlink(), "Refusing to replace an existing genesis attempt")
    statement = manifest(prepared, original, stage)
    stage.mkdir()
    target = stage / "manifest.json"
    write(target, statement)
    return file_sha(target)


def check_launch(prepared, stage, expected):
    target = stage / "manifest.json"
    require(file_sha(target) == expected, "Genesis launch digest does not match")
    frozen = get(target)
    original = Path(frozen["source"])
    require(frozen == manifest(prepared, original, stage), "Genesis inputs, runtime, or audit changed")
    require(not (stage / "runtime").exists(), "Genesis attempts may execute only once")
    return frozen, original


def environment(runtime, database):
    for name in tuple(os.environ):
        if name.startswith(SCRUB_PREFIXES) or name.upper() in {"ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY"}:
            os.environ.pop(name)
    os.environ.update(
        MONGO_URI=ATLAS, DB_NAME=database, CREWAI_DISABLE_TELEMETRY="true",
        CREWAI_TRACING_ENABLED="false", OTEL_SDK_DISABLED="true", DO_NOT_TRACK="1",
        LITELLM_LOCAL_MODEL_COST_MAP="True", HF_HUB_OFFLINE="1",
        AWS_EC2_METADATA_DISABLED="true", CREWAI_STORAGE_DIR=str(runtime / "crewai"),
        XDG_CONFIG_HOME=str(runtime / "config"), XDG_CACHE_HOME=str(runtime / "cache"),
    )


def connection(db):
    from pymongo import MongoClient

    client = MongoClient(ATLAS)
    client.admin.command("ping")
    require(not client[db].list_collection_names(), "Genesis database is already occupied")
    return client


def stage_source(prepared, original, output, runtime, database):
    import yaml

    live = runtime / "source"
    live.mkdir()
    common = get(prepared / "common.json")
    copy_audited_source(original, live / "src", common["source_files"])
    (live / "config").mkdir()
    config = yaml.safe_load((prepared / "actor" / "scenario.yaml").read_bytes())
    config["simulation"].update(output_dir=str(output), db_name=database)
    (live / "config" / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    (live / "export").symlink_to(output, target_is_directory=True)
    return live


def cli_shim(runtime):
    command = [str(CLIENT), "-a", "never", "exec", "-c", 'forced_login_method="chatgpt"',
               "-c", 'model_provider="openai"', "-c", "skills.bundled.enabled=false",
               "-c", "skills.include_instructions=false", "-c", "features.skip_host_skill_discovery=true",
               "-c", "suppress_unstable_features_warning=true", "-c", "analytics.enabled=false"]
    for feature in DISABLED_TOOLS:
        command.extend(("--disable", feature))
    shim = runtime / "codex"
    shim.write_text('#!/bin/sh\nset -eu\n[ "$1" = exec ]\nshift\nexec '
                    + shlex.join(command) + ' "$@"\n', encoding="utf-8")
    shim.chmod(0o700)
    return shim


def build_model(stage, model_cwd, budget, client):
    sys.path.insert(0, str(NATIVE))
    import sol_week

    require((sol_week.MODEL, sol_week.EFFORT) == (MODEL, EFFORT), "Provider adapter substituted the model")
    sol_week.CODEX = client
    lock = threading.Lock()
    calls = 0

    class GenesisModel(sol_week.SolLowLLM):
        def call(self, *args, **kwargs):
            nonlocal calls
            with lock:
                if calls >= budget:
                    raise SystemExit("Frozen shared Genesis model budget exhausted")
                calls += 1
            return super().call(*args, **kwargs)

    return GenesisModel(model=MODEL, receipts=stage / "model-completions.jsonl",
                        work_dir=model_cwd, stage="paired_shared_genesis")


def native_flow(live, model):
    import crewai

    os.chdir(live)
    sys.path.insert(0, str(live / "src"))
    original = crewai.LLM

    def build(*args, **kwargs):
        require(not args and kwargs.get("model") == MODEL, "Native model configuration drift")
        return model

    crewai.LLM = build
    try:
        import flow
    finally:
        crewai.LLM = original
    require(flow.PLANNER_MODEL is model and flow.WORKER_MODEL is model, "Native routes differ")
    return flow


def execute(prepared, stage, expected):
    frozen, original = check_launch(prepared, stage, expected)
    runtime = stage / "runtime"
    runtime.mkdir()
    environment(runtime, frozen["database"])
    account = subprocess.run([str(CLIENT), "login", "status"], capture_output=True, text=True,
                             check=False, timeout=20)
    require(account.returncode == 0
            and "Logged in using ChatGPT" in (account.stdout + account.stderr).splitlines(),
            "Shared genesis requires the configured signed-in ChatGPT account")
    with connection(frozen["database"]) as mongo:
        actual_version = mongo.server_info()["version"]
        require(actual_version == frozen["mongo_version"], "Atlas Local backend version changed")
        evidence = {"mongodb_version": actual_version, "uri": ATLAS}
        output = runtime / "generated"
        output.mkdir()
        model_cwd = runtime / "actor-cwd"
        model_cwd.mkdir()
        live = stage_source(prepared, original, output, runtime, frozen["database"])
        model = build_model(stage, model_cwd, frozen["max_sessions"], cli_shim(runtime))
        flow = native_flow(live, model)
        random.seed(frozen["seed"])
        memory = flow.genesis.initialize(config=flow.CONFIG, planner_llm=model)
        simulation = flow.OrgForgeSimulation(mem=memory)
        simulation.genesis_phase()
        attempts = [json.loads(line) for line in model.receipts.read_text().splitlines()]
        require(0 < len(attempts) <= frozen["max_sessions"]
                and all(row["ok"] and row["model"] == MODEL and row["reasoning_effort"] == EFFORT
                        and not row.get("tool_events") for row in attempts),
                "Shared genesis model ledger is incomplete or contains unexpected calls")
        require(not list(memory._db.checkpoints.find()), "Shared genesis executed a native business day")
        from native_world import capture_genesis, require_search_ready
        evidence["search"] = require_search_ready(memory._db)
        result = capture_genesis(memory, output, stage / "snapshot", simulation)
    write(stage / "genesis-receipt.json",
          {"status": "NATIVE_GENESIS_SNAPSHOT_CAPTURED", "manifest_sha256": expected,
           "database": frozen["database"], "model_sessions": len(attempts), "model": MODEL,
           "reasoning_effort": EFFORT, "native_business_days": 0, "scored_arms": 0,
           "backend": evidence, "snapshot": result})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "verify", "launch"))
    parser.add_argument("inputs", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("argument")
    args = parser.parse_args()
    inputs, stage = args.inputs.resolve(), args.stage.resolve()
    if args.action == "freeze":
        print(freeze(inputs, Path(args.argument).resolve(), stage))
    elif args.action == "verify":
        check_launch(inputs, stage, args.argument)
        print("Genesis manifest verified with zero model calls.")
    else:
        execute(inputs, stage, args.argument)


if __name__ == "__main__":
    main()
