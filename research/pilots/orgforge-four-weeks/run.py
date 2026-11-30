"""Prepare and run one full native OrgForge month on the signed-in Sol Low adapter."""

import argparse
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from time import monotonic

import yaml

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent / "orgforge-native"
SOURCE = Path("/private/tmp/orgforge-sol-repaired.ooPrva/final/source")
CODEX = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex")
DAYS = 20
SEED = 20261127
MODEL = "gpt-6.2-sol"
EFFORT = "low"
PRESET = "sol_low"
PROVIDER = "codex_account"
DATABASE = "orgforge_aster_harbor_20261127"
REVISION = "1da5e4b51e22f4a82db4b003becc9cb42cfec34b"


def require(state, text):
    if not state:
        raise ValueError(text)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, content):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(content, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def selection(work):
    files = {name: digest(HERE / name) for name in ("run.py", "scenario.yaml", "collect.py")}
    files.update({f"orgforge-native/{name}": digest(NATIVE / name)
                  for name in ("sol_week.py", "collect_week.py", "verify_upstream.py",
                               "orgforge.patch")})
    for path in sorted((work / "source" / "src").rglob("*.py")):
        files[path.relative_to(work).as_posix()] = digest(path)
    files["source/config/config.yaml"] = digest(work / "source" / "config" / "config.yaml")
    return files


def check_scenario(config):
    presets = {PRESET: {"provider": PROVIDER, "planner": MODEL, "worker": MODEL,
                        "reasoning_effort": EFFORT}}
    require(config.get("quality_preset") == PRESET and config.get("model_presets") == presets,
            "OrgForge requires GPT-6.2 Sol Low for planning and generation")
    simulation = config["simulation"]
    roster = config["org_chart"]
    people = [person for members in roster.values() for person in members]
    require(simulation["company_name"] == "Aster Harbor Instruments"
            and simulation["domain"].endswith(".example"), "expected the fictional Aster Harbor company")
    require(simulation["max_days"] == DAYS and date.fromisoformat(simulation["start_date"]).weekday() == 0,
            "expected four complete business weeks")
    dates = [date.fromisoformat(simulation["start_date"]) + timedelta(days=i) for i in range(28)]
    require(sum(value.weekday() < 5 for value in dates) == DAYS, "invalid business calendar")
    require(len(people) == len(set(people)) == len(config["personas"])
            and set(people) == set(config["personas"]) and len(roster) == 8, "invalid personas or departments")
    require(all(lead in roster[dept] for dept, lead in config["leads"].items()), "lead is outside their department")
    require(set(config["roles"].values()) <= set(roster), "configured role has no department")
    require(all(roster.values()), "empty department")
    lifecycle = config["org_lifecycle"]
    require(len(lifecycle["scheduled_hires"]) == 2 and len(lifecycle["scheduled_departures"]) == 2,
            "expected two arrivals and two departures")
    for row in lifecycle["scheduled_departures"]:
        require(row["name"] in roster[row["dept"]]
                and row["name"] not in config["leads"].values() and 1 < row["day"] < DAYS,
                "departure would break team coverage")
    for row in lifecycle["scheduled_hires"]:
        require(row["name"] not in people and row["dept"] in roster and 1 < row["day"] < DAYS,
                "invalid hire configuration")
    require(all(values["enabled"] for values in config["crm"].values())
            and not config["insider_threat"]["enabled"], "expected the business and lifecycle pipeline")
    return [value.isoformat() for value in dates if value.weekday() < 5]


def prepare(work):
    config = yaml.safe_load((HERE / "scenario.yaml").read_text())
    dates = check_scenario(config)
    work.mkdir(parents=True, exist_ok=False)
    (work / "source").mkdir()
    shutil.copytree(SOURCE / "src", work / "source" / "src",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (work / "source" / "config").mkdir()
    config["simulation"].update(output_dir=str(work / "generated"), db_name=DATABASE)
    (work / "source" / "config" / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False))
    with (work / "source" / "config" / "config.yaml").open() as stream:
        require(check_scenario(yaml.safe_load(stream)) == dates, "prepared scenario differs")
    write_json(work / "manifest.json", {
        "pipeline": "OrgForge genesis, daily planner and writers, lifecycle and post-simulation exports",
        "upstream_revision": REVISION, "provider": PROVIDER,
        "model": MODEL, "effort": EFFORT, "seed": SEED,
        "business_days": dates, "database": DATABASE, "files": selection(work),
        "python": sys.version.split()[0], "codex_binary_sha256": digest(CODEX),
    })
    print(f"Prepared {len(dates)} business days, {len(config['personas'])} initial agents", flush=True)


def approved(work):
    manifest = json.loads((work / "manifest.json").read_text())
    clearance = json.loads((work / "clearance.json").read_text())
    require(clearance.get("reviewers") == ["critical/plan", "devils-advocate"]
            and clearance.get("audit_sha256") == digest(work / "PRE_RUN_AUDIT.md")
            and clearance.get("manifest_sha256") == digest(work / "manifest.json"), "audit binding mismatch")
    require(clearance.get("decision") == "clear", "run requires adversarial launch clearance")
    require((manifest.get("provider"), manifest.get("model"), manifest.get("effort"))
            == (PROVIDER, MODEL, EFFORT), "manifest does not bind the required model and route")
    require(manifest["files"] == selection(work) and manifest["codex_binary_sha256"] == digest(CODEX),
            "audited source or runtime has changed")
    require(not (work / "source" / ".env").exists(), "unexpected environment file")
    config = yaml.safe_load((work / "source" / "config" / "config.yaml").read_text())
    require(check_scenario(config) == manifest["business_days"], "prepared scenario differs")
    return manifest


def generate(work):
    manifest = approved(work)
    for name in ("OPENAI_API_KEY", "CODEX_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        os.environ.pop(name, None)
    os.environ.update(
        CREWAI_DISABLE_TELEMETRY="true", CREWAI_TRACING_ENABLED="false",
        OTEL_SDK_DISABLED="true", DO_NOT_TRACK="1", HF_HUB_OFFLINE="1",
        LITELLM_LOCAL_MODEL_COST_MAP="True", AWS_EC2_METADATA_DISABLED="true",
        CREWAI_STORAGE_DIR=str(work / "runtime" / "crewai"),
        XDG_CACHE_HOME=str(work / "runtime" / "cache"),
        XDG_CONFIG_HOME=str(work / "runtime" / "config"),
        DB_NAME=DATABASE,
    )
    sys.path.insert(0, str(NATIVE))
    import sol_week
    import crewai
    from pymongo import MongoClient

    os.environ["MONGO_URI"] = sol_week.MONGO_URI
    with MongoClient(sol_week.MONGO_URI) as client:
        client.admin.command("ping")
        db = client[DATABASE]
        require(not db.list_collection_names(), "refusing to initialize a populated database")
        output = work / "generated"
        output.mkdir(exist_ok=False)
        source = work / "source"
        (source / "export").symlink_to(output, target_is_directory=True)
        os.chdir(source)
        sys.path.insert(0, str(source / "src"))
        random.seed(SEED)

        with TemporaryDirectory(prefix="orgforge-month-model-cwd-") as temp:
            temp = Path(temp)
            shim = temp / "codex"
            shim.write_text(
                '#!/bin/sh\nif [ "$1" = "exec" ]; then\n  shift\n'
                f'  exec "{CODEX}" -a never exec --disable shell_tool --disable unified_exec --disable plugins "$@"\n'
                f'fi\nexec "{CODEX}" "$@"\n'
            )
            shim.chmod(0o700)
            sol_week.CODEX = shim
            model = sol_week.SolLowLLM(model=MODEL, receipts=work / "model-completions.jsonl",
                                       work_dir=temp)
            original = crewai.LLM

            def build(*args, **kwargs):
                require(not args and kwargs.get("model") == MODEL, "unexpected provider or model")
                return model

            crewai.LLM = build
            try:
                import flow
            finally:
                crewai.LLM = original
            require(flow.PLANNER_MODEL is model and flow.WORKER_MODEL is model and flow.CONFIG["simulation"]["max_days"] == DAYS,
                    "native flow did not bind both model roles and the requested duration")
            started = monotonic()
            memory = flow.genesis.initialize(config=flow.CONFIG, planner_llm=model)
            model.stage = "simulation"
            flow.OrgForgeSimulation(mem=memory).run()

        planned = list(range(1, DAYS + 1))
        summaries = sorted(row["day"] for row in db.events.find({"type": "day_summary"}, {"day": 1}))
        checkpoints = sorted(row["day"] for row in db.checkpoints.find({}, {"day": 1}))
        require(summaries == checkpoints == planned, f"Incomplete month: summaries {summaries}, checkpoints {checkpoints}")
        receipts = [json.loads(line) for line in (work / "model-completions.jsonl").read_text().splitlines()]
        require(receipts and all(row["model"] == MODEL and row["reasoning_effort"] == EFFORT
                                 for row in receipts), "unverified model provenance")
        tokens = Counter()
        for receipt in receipts:
            tokens.update(receipt.get("usage") or {})
        write_json(work / "simulation-receipt.json", {
            "days": planned, "dates": manifest["business_days"], "model": MODEL, "reasoning_effort": EFFORT,
            "model_calls": len(receipts), "model_call_errors": sum(not row["ok"] for row in receipts),
            "elapsed_seconds": round(monotonic() - started, 1),
            "database_version": client.server_info()["version"], "tokens": tokens,
            "event_counts": Counter(row["type"] for row in db.events.find({}, {"type": 1})),
        })
        print("The full OrgForge pipeline returned all 20 business days.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("prepare", "run"))
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    (prepare if args.step == "prepare" else generate)(args.work.resolve())


if __name__ == "__main__":
    main()
