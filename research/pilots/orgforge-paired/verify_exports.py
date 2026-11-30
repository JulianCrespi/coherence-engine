"""Independently reconcile paired native exports with their simulator database."""

import argparse
from collections import Counter
from email import policy
from email.parser import BytesParser
import json
from pathlib import Path
import re
import sys

from pymongo import MongoClient

from native_stage import native_schedule
from native_world import verify_native
from shared_genesis import ATLAS, ATLAS_VERSION, NATIVE
from six_effects import PROTOCOL, SCOPE, SixEffectCapture
from study import encode, file_sha, get, require, verify_frozen_inputs, write

sys.path.insert(0, str(NATIVE))
from collect_week import audit_exports

SNAPSHOT = {
    "confluence_pages": "confluence_pages", "jira_tickets": "jira_tickets", "emails": "emails",
    "slack_threads": "slack_messages", "pr_registry": "pull_requests", "sf_accounts": "sf_accounts",
    "sf_opps": "sf_opps", "zd_tickets": "zd_tickets",
}


def row_counts(items):
    return Counter(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in items)


def document_files(directory, pattern):
    paths = list(directory.rglob(pattern))
    chosen = {path.stem: path for path in paths}
    require(len(chosen) == len(paths), f"Duplicate native document ID in {directory.name}")
    return chosen


def check_docs(directory, collection, project):
    rows = {row["_id"]: row for row in collection.find({}) if not row.get("metadata", {}).get("is_chunk")}
    files = document_files(directory, "*.md")
    differing = [key for key in sorted(rows.keys() & files.keys()) if project(files[key]) != rows[key]["content"].strip()]
    return {"database": len(rows), "files": len(files), "database_only": sorted(rows.keys() - files.keys()),
            "file_only": sorted(files.keys() - rows.keys()), "different_ids": differing}


def zoom_text(path):
    content = path.read_text(encoding="utf-8").split("\n---\n", 1)[1].strip()
    return re.sub(r"(?m)^\*\*\[\d{2}:\d{2}:\d{2}\] (.+?):\*\* ", r"\1: ",
                  re.sub(r"\n\n(?=\*\*\[\d{2}:\d{2}:\d{2}\] )", "\n", content))


def check_emails(root, collection):
    refs = {}
    mismatches = []
    for row in collection.find({}):
        stored = Path(row["eml_path"])
        if not stored.resolve().is_relative_to(root.resolve()) or not stored.is_file():
            mismatches.append({"id": row["embed_id"], "fields": ["eml_path"]})
            continue
        path = stored.resolve().relative_to(root.resolve()).as_posix()
        parsed = BytesParser(policy=policy.default).parsebytes(stored.read_bytes())
        previous = refs.get(path)
        try:
            fields = {"subject": str(parsed["Subject"]),
                      "body": parsed.get_body(preferencelist=("plain",)).get_content().strip(),
                      "from_addr": parsed["From"].addresses[0].addr_spec, "to_addr": parsed["To"].addresses[0].addr_spec,
                      "direction": str(parsed["X-OrgForge-Direction"]), "timestamp": dict(parsed.raw_items())["Date"]}
            different = [key for key, value in fields.items() if str(row[key]).strip() != value]
        except (AttributeError, IndexError, KeyError) as exc:
            mismatches.append({"id": row["embed_id"], "path": path, "parse_error": str(exc)})
        else:
            if different or previous is not None:
                mismatches.append({"id": row["embed_id"], "fields": different, "path": path,
                                   "path_reused_from": previous})
        refs.setdefault(path, row["embed_id"])
    files = {path.relative_to(root).as_posix() for path in (root / "emails").rglob("*.eml")}
    return {"database": collection.count_documents({}), "files": len(files),
            "file_only": sorted(files - refs.keys()), "mismatches": mismatches}


def reconcile(prepared, run, output, *, fixture=False):
    inputs = verify_frozen_inputs(prepared)
    manifest, terminal = get(run / "manifest.json"), get(run / "native-run-receipt.json")
    scope = "fixture" if fixture else "live"
    require(manifest["execution_mode"] == terminal["mode"] == scope
            and manifest["arm"] == terminal["arm"] and Path(manifest["output"]) == run
            and manifest["common_inputs_sha256"] == inputs["common_inputs_sha256"]
            and not (run / "stopped.json").exists(), "Export evidence does not identify the completed arm")
    if not fixture:
        approval = get(run / "launch-disposition.json")
        require(approval["manifest_sha256"] == file_sha(run / "manifest.json"),
                "Completed live exports lack their exact approved launch record")
    root = (run / "native-exports").resolve(strict=True)
    observed = {path.relative_to(root).as_posix(): file_sha(path) for path in root.rglob("*") if path.is_file()}
    require(observed == terminal["exports"], "Native export bytes or file population changed after the run")
    actor_schedule = get(prepared / "actor" / "schedule.json")
    schedule = native_schedule(actor_schedule)
    snapshot = get(root / "simulation_snapshot.json")
    checks, issues = {}, []
    with MongoClient(ATLAS) as client:
        require(client.server_info()["version"] == ATLAS_VERSION, "Isolated Atlas version changed")
        db = client[manifest["database"]]
        native = verify_native(db, schedule)
        grant = manifest.get("deadline_capture")
        if grant is not None and get(Path(grant["path"]))["scope"] == SCOPE:
            capture = SixEffectCapture(db, manifest, actor_schedule, get(prepared / "actor" / "roster.json"))
            bundles = root / "deadline-effects"
            readback = {work: capture.bundle(work) for work in capture.rules}
            paths = document_files(bundles, "*.json")
            require(set(paths) == set(readback), "Native effect export case population differs")
            differences = sorted(work for work, path in paths.items() if get(path) != readback[work])
            checks["deadline_effects"] = {"protocol": PROTOCOL, "cases": len(readback),
                                          "different_ids": differences,
                                          "files": {work: file_sha(path) for work, path in paths.items()}}
            if differences:
                issues.append("Native deadline effect bundles differ from the reopened database")
        require(json.loads(encode(native)) == terminal["native"], "Simulator native state differs from the terminal receipt")
        for field, collection in SNAPSHOT.items():
            projection = {"_id": 0, "embedding": 0} if field == "confluence_pages" else {"_id": 0}
            database = row_counts(db[collection].find({}, projection))
            exported = row_counts(snapshot[field])
            checks[field] = {"database": database.total(), "snapshot": exported.total(),
                             "database_only": (database - exported).total(), "snapshot_only": (exported - database).total()}
            if database != exported:
                issues.append(f"Snapshot differs for {field}")
        try:
            checks["native_artifacts"] = audit_exports(
                root, list(db.jira_tickets.find({}, {"_id": 0})),
                list(db.confluence_pages.find({"metadata.tags": "design_doc", "metadata.is_chunk": False}, {"_id": 1})),
                list(db.events.find({})), list(db.slack_messages.find({})), require_design=not fixture,
            )
        except (KeyError, RuntimeError, ValueError) as exc:
            issues.append(str(exc))
        for name, collection, parser in (
            ("confluence", db.confluence_pages, lambda path: path.read_text(encoding="utf-8").strip()),
            ("zoom", db.zoom_transcripts, zoom_text),
        ):
            try:
                checks[name] = result = check_docs(root / name, collection, parser)
            except (IndexError, OSError, ValueError) as exc:
                issues.append(f"Cannot reconcile native {name} files ({exc})")
            else:
                if any(result[key] for key in ("database_only", "file_only", "different_ids")):
                    issues.append(f"Native {name} files differ from their database records")
        checks["email_files"] = result = check_emails(root, db.emails)
        if result["file_only"] or result["mismatches"]:
            issues.append("Native email files differ from their database records")
    proof = {"origin": scope, "arm": manifest["arm"], "run_id": manifest["run_id"],
             "manifest_sha256": file_sha(run / "manifest.json"), "terminal_receipt_sha256": file_sha(run / "native-run-receipt.json"),
             "native": native, "corpus": str(root), "file_counts": dict(Counter(Path(name).parts[0] for name in observed)),
             "checks": checks, "issues": issues,
             "other_exports": "The terminal SHA-256 inventory covers post-run files and logs without direct DB representations."}
    require(not output.exists() and not output.is_symlink(), "Refusing to replace a native export verification")
    write(output, proof)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prepared", "run", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    result = reconcile(args.prepared.resolve(), args.run.resolve(), args.output.resolve(), fixture=args.fixture)
    print(json.dumps({"arm": result["arm"], "file_counts": result["file_counts"], "issues": result["issues"]}))
    sys.exit(bool(result["issues"]))
