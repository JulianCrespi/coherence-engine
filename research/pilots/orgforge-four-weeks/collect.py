"""Archive and reconcile the new full OrgForge business corpus."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import sys

import yaml

from run import EFFORT, MODEL, DAYS, NATIVE, DATABASE, approved

sys.path.insert(0, str(NATIVE))
from collect_week import audit_exports, collect_tree, write
from sol_week import MONGO_URI
from pymongo import MongoClient


def read(path):
    return json.loads(path.read_text())


def collect(work, dest):
    manifest = approved(work)
    config = yaml.safe_load((work / "source" / "config" / "config.yaml").read_text())
    receipt = read(work / "simulation-receipt.json")
    if receipt["days"] != list(range(1, DAYS + 1)) or receipt["dates"] != manifest["business_days"]:
        raise ValueError("incomplete native run")
    attempts = [json.loads(line) for line in (work / "model-completions.jsonl").read_text().splitlines()]
    if len(attempts) != receipt["model_calls"] or any(
        row["model"] != MODEL or row["reasoning_effort"] != EFFORT for row in attempts
    ):
        raise ValueError("model provenance mismatch")
    dest.mkdir(parents=True, exist_ok=False)
    evaluator = dest / "evaluator"
    evaluator.mkdir()
    issues = []
    export = work / "generated"
    with MongoClient(MONGO_URI) as client:
        db = client[DATABASE]
        events = list(db.events.find().sort([("day", 1), ("timestamp", 1), ("_id", 1)]))
        summaries = [event for event in events if event["type"] == "day_summary"]
        checkpoints = list(db.checkpoints.find().sort([("day", 1), ("_id", 1)]))
        day_dates = [(event["day"], event.get("date")) for event in summaries]
        expected = list(enumerate(manifest["business_days"], 1))
        if day_dates != expected or [(row["day"], row["state"]["date"]) for row in checkpoints] != expected:
            issues.append("Checkpoint or event dates differ from the complete Monday-to-Friday calendar.")
        if dict(Counter(row["type"] for row in events)) != receipt["event_counts"]:
            issues.append("Event counts differ from the generator receipt.")
        lifecycle = config["org_lifecycle"]
        departure = "employee_departed"
        hire = "employee_hired"
        target_lifecycle = {(event["name"], event["day"], kind)
                            for setting, kind in (("scheduled_departures", departure), ("scheduled_hires", hire))
                            for event in lifecycle[setting]}
        found_lifecycle = {(event["facts"]["name"], event["day"], event["type"])
                           for event in events if event["type"] in (departure, hire)}
        if target_lifecycle != found_lifecycle:
            issues.append("Scheduled staffing transitions differ from the native event ledger.")
        try:
            checks = audit_exports(export, list(db.jira_tickets.find({}, {"_id": 0})),
                                   list(db.confluence_pages.find({"metadata.tags": "design_doc",
                                                                "metadata.is_chunk": False}, {"_id": 1})),
                                   events, list(db.slack_messages.find()))
        except (KeyError, TypeError, ValueError, RuntimeError, OSError) as error:
            checks = {}
            issues.append(f"Export reconciliation failed: {error}")
        write(evaluator / "events.json", events)
        write(evaluator / "checkpoints.json", checkpoints)
        write(evaluator / "staffing.json", [row for row in events if row["type"] in (departure, hire)])
        write(evaluator / "incidents.json",
              [row for row in events if row["type"] in ("incident_opened", "incident_resolved",
                                                       "incident_detected", "incident_stalled",
                                                       "knowledge_gap_surfaced")])

    entries = collect_tree(export, dest / "corpus")
    snapshot = "simulation_snapshot.json"
    if snapshot in entries:
        (dest / "corpus" / snapshot).rename(evaluator / snapshot)
        entries.pop(snapshot)
    else:
        issues.append("The native final snapshot was missing.")
    expected_dirs = {"confluence", "jira", "slack", "git", "zoom", "salesforce", "zendesk",
                     "emails", "datadog", "invoices", "nps"}
    folders = Counter(Path(name).parts[0] for name in entries)
    missing = sorted(expected_dirs - folders.keys())
    if missing:
        issues.append(f"Expected native artifact families missing: {missing}")
    if any(not row["ok"] or row.get("tool_events") for row in attempts):
        issues.append("One or more provider attempts failed or contained unexpected tool events.")
    error_lines = Counter(re.findall(r"^\s*(\w+Error: [^\n]+?)\s*$", (work / "generation.log").read_text(), flags=re.M))
    if error_lines:
        issues.append("The native generator log records exceptions.")
    for name in ("manifest.json", "clearance.json", "PRE_RUN_AUDIT.md", "model-completions.jsonl", "generation.log"):
        if name == "manifest.json":
            shutil.copy2(work / name, dest / "run-manifest.json")
        else:
            shutil.copy2(work / name, dest / name)
    shutil.copy2(work / "source/config/config.yaml", dest / "run-config.yaml")
    write(dest / "corpus-manifest.json", {
        "corpus": entries,
        "excluded_from_corpus": {"simulation_snapshot.json": "moved to evaluator",
                                 "simulation.log": "execution log, outside the document corpus",
                                 "source_and_non_document_files": "not source-facing exports"},
        "admission": "Raw fictional exports need role and timestamp filtering before evaluation.",
    })
    final = {**receipt, "quality": "reconciled" if not issues else "review-required", "issues": issues,
             "events": len(events), "source_actor_count": len({name for row in summaries for name in row["actors"]}),
             "active_departments": sorted({dept for row in summaries for dept in row["facts"]["departments_involved"]}),
             "artifacts_by_directory": dict(sorted(folders.items())), "export_checks": checks,
             "runtime_exception_lines": error_lines,
             "staffing_events": sorted([list(item) for item in found_lifecycle], key=lambda x: x[1])}
    write(dest / "receipt.json", final)
    print(json.dumps(final, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    collect(args.work.resolve(), args.destination.resolve())
