"""Preserve and verify the simulator's completed Sol Low week."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copy2
from statistics import median

from bson import json_util
from pymongo import MongoClient
import yaml

from sol_week import EFFORT, MODEL, MONGO_URI

REVISION = "1da5e4b51e22f4a82db4b003becc9cb42cfec34b"
SOURCE_DOCS = {".json", ".jsonl", ".md", ".txt", ".csv", ".eml"}


def write(path, doc):
    path.write_text(json_util.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def collect_tree(source, destination):
    entries = {}
    for item in sorted(source.rglob("*")):
        if not item.is_file() or item.suffix not in SOURCE_DOCS:
            continue
        if item.suffix == ".json":
            json.loads(item.read_text(encoding="utf-8"))
        if item.suffix == ".jsonl":
            for line in item.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    json.loads(line)
        relative = item.relative_to(source)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(item, target)
        entries[relative.as_posix()] = sha256(target.read_bytes()).hexdigest()
    return entries


def audit_exports(root, jira_rows, design_rows, events, slack_rows, *, require_design=True):
    jira_files = {path.stem: path for path in (root / "jira").glob("*.json")}
    jira_by_id = {row["id"]: row for row in jira_rows}
    jira_ids = set(jira_by_id)
    design_ids = {row["_id"] for row in design_rows}
    design_events = [event for event in events if event["type"] == "confluence_created"
                     and event["facts"].get("type") == "design_doc"]
    event_ids = [event["artifact_ids"]["confluence"] for event in design_events]
    spawned = {ticket for event in design_events for ticket in event["artifact_ids"]["spawned_tickets"]}
    if set(jira_files) != jira_ids:
        raise RuntimeError(f"Jira export differs, DB-only {sorted(jira_ids - set(jira_files))}, "
                           f"file-only {sorted(set(jira_files) - jira_ids)}.")
    fields = ("id", "title", "status", "assignee", "updated_at")
    for ticket, path in jira_files.items():
        native = json.loads(path.read_text(encoding="utf-8"))
        if any(native.get(field) != jira_by_id[ticket].get(field) for field in fields):
            raise RuntimeError(f"Jira export disagrees with the database for {ticket}.")
    if ((require_design and not design_ids) or Counter(event_ids) != Counter(design_ids)
            or not spawned <= jira_ids):
        raise RuntimeError(f"Design trace differs, pages {sorted(design_ids)}, events {sorted(event_ids)}, "
                           f"missing spawned tickets {sorted(spawned - jira_ids)}.")
    expected = Counter()
    for row in slack_rows:
        doc = {key: value for key, value in row.items() if key not in {"_id", "file_path", "channel"}}
        path = Path(row["file_path"]).resolve().relative_to(root.resolve()).as_posix()
        expected[path, json.dumps(doc, sort_keys=True)] += 1
    actual = Counter()
    for path in (root / "slack" / "channels").rglob("*.json"):
        relative = path.relative_to(root).as_posix()
        for doc in json.loads(path.read_text(encoding="utf-8")):
            actual[relative, json.dumps(doc, sort_keys=True)] += 1
    if not expected or actual != expected:
        raise RuntimeError(f"Slack export differs, {(expected - actual).total()} DB-only, "
                           f"{(actual - expected).total()} file-only messages.")
    metrics_path = root / "datadog" / "metrics.jsonl"
    metrics = [json.loads(line) for line in metrics_path.read_text().splitlines() if line.strip()]
    if not metrics or any(row.get("provenance") != "orgforge_post_run_interpolation" for row in metrics):
        raise RuntimeError("Datadog export provenance is incomplete.")
    return {"jira_records": len(jira_ids), "design_events": len(event_ids), "spawned_jira": len(spawned),
            "slack_messages": expected.total(), "derived_telemetry_rows": len(metrics)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    args = parser.parse_args()
    week = args.work / "week"
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    receipt = read(week / "simulation-receipt.json")
    config = yaml.safe_load((week / "run-config.yaml").read_text())
    baseline_config = yaml.safe_load((args.baseline / "run-config.yaml").read_text())
    config_exclusions = {"quality_preset", "model_presets"}
    baseline_scope = {k: v for k, v in baseline_config.items() if k not in config_exclusions}
    current_scope = {k: v for k, v in config.items() if k not in config_exclusions}
    for scope in (baseline_scope, current_scope):
        for key in ("output_dir", "db_name"):
            scope["simulation"].pop(key)
    if current_scope != baseline_scope:
        raise RuntimeError("Scenario settings differ from the original five-day run.")
    assert receipt["days"] == list(range(1, 6))
    assert receipt["model"] == MODEL and receipt["reasoning_effort"] == EFFORT
    runtime_log = (args.work / "generation.log").read_text()
    assert "OrgForge full cycle returned" in runtime_log
    errors = Counter(re.findall(r"^\s*(\w+Error: [^\n]+?)\s*$", runtime_log, flags=re.M))
    if errors:
        raise RuntimeError(f"The generation logged exceptions: {dict(errors)}")
    client = MongoClient(MONGO_URI)
    db = client[receipt["database"]]
    events = list(db.events.find().sort([("day", 1), ("timestamp", 1), ("_id", 1)]))
    checkpoints = sorted(x["day"] for x in db.checkpoints.find({}, {"day": 1}))
    assert checkpoints == receipt["days"]
    assert receipt["event_counts"] == dict(Counter(event["type"] for event in events))
    assert any(e["type"] == "employee_departed" and e["facts"]["name"] == "Jordan"
               and e["day"] == 3 for e in events)
    assert any(e["type"] == "employee_hired" and e["facts"]["name"] == "Janice"
               and e["day"] == 4 for e in events)
    audit = [json.loads(line) for line in (week / "model-completions.jsonl").read_text().splitlines()]
    assert len(audit) == receipt["model_calls"]
    assert all(row["model"] == MODEL and row["reasoning_effort"] == EFFORT for row in audit)
    assert all(row["ok"] and not row.get("tool_events") for row in audit)
    dest = args.out
    export_dir = week / "generated"
    assert (args.work / "source" / "export").resolve() == export_dir.resolve()
    jira_rows = list(db.jira_tickets.find({}, {"_id": 0}))
    design_rows = list(db.confluence_pages.find({
        "metadata.tags": "design_doc", "metadata.is_chunk": False
    }, {"_id": 1}))
    export_checks = audit_exports(export_dir, jira_rows, design_rows, events, list(db.slack_messages.find()))
    main_entries = collect_tree(export_dir, dest / "corpus")
    assert {"confluence", "jira", "slack", "datadog"} <= {
        Path(name).parts[0] for name in main_entries
    }
    snapshot = read(dest / "corpus" / "simulation_snapshot.json")
    for name in ("run-config.yaml", "model-completions.jsonl"):
        copy2(week / name, dest / name)
    write(dest / "events.json", events)
    search = {}
    for collection, index in (("confluence_pages", "confluence_search"), ("events", "event_text_search")):
        value = next(iter(db[collection].list_search_indexes(index)), {})
        search[index] = {"status": value.get("status"), "queryable": value.get("queryable", False)}

    baseline_receipt = read(args.baseline / "receipt.json")
    receipt.update(
        source_revision=REVISION, scenario_settings_match=True, events=len(events),
        artifacts_by_directory=dict(sorted(Counter(Path(name).parts[0] for name in main_entries).items())),
        export_checks=export_checks,
        search_indexes=search, final_system_health=snapshot["system_health"],
        resolved_incidents=snapshot["resolved_incidents"],
        model_median_wall_seconds=round(median(row["wall_seconds"] for row in audit), 3),
        runtime_exception_lines=dict(errors),
        baseline_counts={"events": baseline_receipt["events"],
                         "artifacts": sum(baseline_receipt["artifacts_by_directory"].values())},
    )
    receipt["standard_credit_equivalent"] = round((
        (receipt["tokens"]["input_tokens"] - receipt["tokens"]["cached_input_tokens"]) * 50
        + receipt["tokens"]["cached_input_tokens"] * 2.5
        + receipt["tokens"]["output_tokens"] * 250
    ) / 1_000_000, 2)
    write(dest / "receipt.json", receipt)
    write(dest / "manifest.json", {"corpus": main_entries,
                                   "expected_exclusions": ["Non-document files", "Simulator log files"]})
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
