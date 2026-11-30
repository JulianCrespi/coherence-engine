"""Freeze shared OrgForge genesis and install paired simulation clock boundaries."""

from __future__ import annotations

import ast
from collections import Counter
from contextlib import nullcontext
from dataclasses import asdict
from datetime import date, datetime
from hashlib import file_digest, sha256
import json
from pathlib import Path
import random
import re
import shutil
from time import monotonic, sleep
from zoneinfo import ZoneInfo

from bson import json_util
import networkx as nx


SANTIAGO = ZoneInfo("America/Santiago")
DATABASE = re.compile(r"orgforge_aster_paired_[a-z0-9_]+_(genesis|baseline|relate_pass)")
HEX = re.compile(r"[0-9a-f]{64}")
FORMAT = "aster-harbor-native-genesis-v1"
STAGES = {"employee_hired", "employee_departed"}
DISRUPTIONS = "paired_disruptions"
CLOSES = "paired_day_closes"
INCIDENTS = "paired_incident_dispatch"
SEARCH_INDEXES = {
    "confluence_pages": ("confluence_search", "_id"),
    "events": ("event_text_search", "type"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def stamp(value):
    require(isinstance(value, str), "A simulated instant must be an ISO string")
    instant = datetime.fromisoformat(value)
    require(instant.utcoffset() is not None, "A simulated instant needs a UTC offset")
    return instant


def _plain(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _sha(content):
    return sha256(content).hexdigest()


def _file_sha(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def _write(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.write(b"\n")


def _json(path):
    return json.loads(path.read_bytes())


def _canonical_bson(value):
    return json_util.dumps(value, json_options=json_util.CANONICAL_JSON_OPTIONS, ensure_ascii=False)


def _read_bson(raw):
    return json_util.loads(raw, json_options=json_util.CANONICAL_JSON_OPTIONS)


def _db_stage(db, *allowed):
    match = DATABASE.fullmatch(db.name)
    require(match is not None and match[1] in allowed and len(db.name.encode()) <= 63,
            "Expected an isolated Aster Harbor pair database for this operation")
    return match[1]


def require_new_database(db, *allowed):
    """Call before constructing native Memory, which creates collections."""
    _db_stage(db, *allowed)
    require(not db.list_collection_names(), "Paired database already exists")


def live_database(original, run_id):
    """Derive a fresh persisted attempt namespace from the sealed pair and run."""
    match = DATABASE.fullmatch(original)
    require(match is not None and match[1] in {"baseline", "relate_pass"}
            and type(run_id) is str and re.fullmatch(r"[a-z][a-z0-9-]{2,38}", run_id),
            "Invalid live native namespace or run ID")
    arm = match[1]
    name = original.removesuffix("_" + arm) + "_run_" + _sha(run_id.encode())[:10] + "_" + arm
    require(len(name.encode()) <= 63, "Live native namespace exceeds the database limit")
    return name


def require_search_ready(db, timeout=120):
    """Wait until both native indexes expose the frozen starting records."""
    _db_stage(db, "genesis", "baseline", "relate_pass")
    deadline = monotonic() + timeout
    expected = {name: db[name].count_documents({}) for name in SEARCH_INDEXES}
    while True:
        status = {}
        indexed = {}
        for collection, (name, required_field) in SEARCH_INDEXES.items():
            native = db[collection]
            matches = list(native.list_search_indexes(name))
            status[name] = matches[0]["status"] if len(matches) == 1 else "MISSING"
            require(status[name] not in {"FAILED", "DOES_NOT_EXIST"},
                    f"Native Atlas search index failed: {name}: {status[name]}")
            if status[name] == "READY" and matches[0].get("queryable"):
                results = list(native.aggregate([{"$searchMeta": {
                    "index": name, "exists": {"path": required_field}, "count": {"type": "total"},
                }}]))
                indexed[collection] = results[0]["count"]["total"] if results else 0
        if indexed == expected:
            require(all(db[name].count_documents({}) == count for name, count in expected.items()),
                    "Native Atlas source population changed while indexes caught up")
            return {"status": status, "expected_rows": expected, "indexed_rows": indexed}
        require(monotonic() < deadline,
                f"Native Atlas indexes are not caught up: status {status}, indexed {indexed}, expected {expected}")
        sleep(1)


def _tree(root):
    require(root.is_dir() and not root.is_symlink(), f"Expected a real directory: {root}")
    files, directories = {}, []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        require(not path.is_symlink(), f"Symbolic links are outside the frozen tree: {rel}")
        if path.is_dir():
            directories.append(rel)
        else:
            require(path.is_file(), f"Unsupported entry in the frozen tree: {rel}")
            files[rel] = _file_sha(path)
    return {"files": files, "directories": directories}


def _copy_tree(source, target, inventory):
    require(not target.is_symlink() and (not target.exists() or target.is_dir() and not any(target.iterdir())),
            "Refusing to overwrite the paired export tree")
    target.mkdir(parents=True, exist_ok=True)
    for rel in inventory["directories"]:
        (target / rel).mkdir()
    for rel in inventory["files"]:
        shutil.copyfile(source / rel, target / rel)
    require(_tree(target) == inventory and _tree(source) == inventory, "Genesis export copy differs")


def _collections(db):
    for name in sorted(db.list_collection_names()):
        require(re.fullmatch(r"[a-z][a-z0-9_]*", name) is not None,
                f"Unsupported native collection name: {name}")
        collection = db[name]
        require(collection.options() == {}, f"Unsupported native collection options: {name}")
        yield name, collection


def _index_rows(collection):
    return [{k: v for k, v in row.items() if k not in {"v", "ns"}}
            for row in sorted(collection.list_indexes(), key=lambda row: row["name"])]


def _document_bytes(collection):
    rows = collection.find({}).sort("$natural", 1)
    return "".join(_canonical_bson(row) + "\n" for row in rows).encode()


def _simulation_state(simulation):
    return {
        "state": simulation.state.model_dump(mode="json"),
        "social_graph": nx.node_link_data(simulation.social_graph, edges="edges"),
        "stress": simulation.graph_dynamics._stress,
    }


def capture_genesis(memory, exports: Path, destination: Path, simulation) -> dict:
    """Seal one completed native genesis before any simulated business day."""
    db = memory._db
    _db_stage(db, "genesis")
    require(memory._current_day == 0 and simulation.state.day == 1 and
            db["checkpoints"].count_documents({}) == 0, "Genesis contains simulated business work")
    export_inventory = _tree(exports)
    require(bool(export_inventory["files"]), "Native genesis has no initial exports")
    destination.mkdir(parents=True, exist_ok=False)
    documents = destination / "collections"
    documents.mkdir()
    collections = {}
    for name, collection in _collections(db):
        contents = _document_bytes(collection)
        (documents / f"{name}.ejsonl").write_bytes(contents)
        collections[name] = {
            "rows": contents.count(b"\n"),
            "indices": json.loads(_canonical_bson(_index_rows(collection))),
        }
    require(collections.get("sim_config", {}).get("rows", 0) > 0
            and collections.get("events", {}).get("rows", 0) > 0
            and memory._event_log, "Native genesis evidence or in-memory history is empty")
    _write(destination / "event-history.ejson", _canonical_bson([asdict(event) for event in memory._event_log]).encode())
    _write(destination / "simulation.json", _plain(_simulation_state(simulation)))
    _write(destination / "rng.json", _plain(random.getstate()))
    _copy_tree(exports, destination / "exports", export_inventory)
    require(all(_document_bytes(db[name]) == (documents / f"{name}.ejsonl").read_bytes()
                and _index_rows(db[name]) == _read_bson(_canonical_bson(meta["indices"]))
                for name, meta in collections.items()), "Genesis changed during capture")
    inventory = _tree(destination)
    manifest = {"format": FORMAT, "database": db.name, "collections": collections,
                "exports": export_inventory, "inventory": inventory}
    _write(destination / "manifest.json", _plain(manifest))
    return {"snapshot_sha256": _file_sha(destination / "manifest.json"),
            "database": db.name, "collection_rows": {key: item["rows"] for key, item in collections.items()},
            "event_history_rows": len(memory._event_log), "export_files": len(export_inventory["files"]),
            "initial_graph_sha256": _sha(_plain(_simulation_state(simulation)["social_graph"]))}


def _snapshot(root, expected_sha256):
    manifest_path = root / "manifest.json"
    require(isinstance(expected_sha256, str) and HEX.fullmatch(expected_sha256) is not None
            and _file_sha(manifest_path) == expected_sha256, "Genesis manifest digest differs")
    manifest = _json(manifest_path)
    actual = _tree(root)
    del actual["files"]["manifest.json"]
    require(manifest["format"] == FORMAT and actual == manifest["inventory"]
            and _tree(root / "exports") == manifest["exports"], "Frozen genesis tree differs")
    return manifest


def restore_genesis(memory, exports: Path, snapshot: Path, expected_sha256: str, *, event_type=None,
                    verification_tag=None, run_id=None) -> dict:
    """Restore the sealed evidence into an unused native simulation arm."""
    db = memory._db
    stage = _db_stage(db, "baseline", "relate_pass")
    require(memory._current_day == 0 and not memory._event_log, "Paired memory already has event history")
    manifest = _snapshot(snapshot, expected_sha256)
    expected_stem = manifest["database"].removesuffix("_genesis")
    require(run_id is None or verification_tag is None, "Native verification and live run stages are distinct")
    if verification_tag is not None:
        require(isinstance(verification_tag, str) and re.fullmatch(r"[a-z][a-z0-9]{0,11}", verification_tag),
                "Invalid Genesis verification namespace")
        expected_stem += "_verify_" + verification_tag
    if run_id is not None:
        expected_stem = live_database(expected_stem + "_" + stage, run_id).removesuffix("_" + stage)
    require(db.name.removesuffix("_" + stage) == expected_stem,
            "Genesis and arm belong to different pairs")
    names = set(db.list_collection_names())
    require(names <= set(manifest["collections"]) and all(db[name].count_documents({}) == 0 for name in names),
            "Paired database has existing records or unexpected collections")
    require(not exports.is_symlink() and (not exports.exists() or exports.is_dir() and not any(exports.iterdir())),
            "Paired export destination contains prior data")
    if event_type is None:
        from memory import SimEvent

        event_type = SimEvent
    events = [event_type(**row) for row in _read_bson((snapshot / "event-history.ejson").read_bytes())]
    for name, meta in manifest["collections"].items():
        body = (snapshot / "collections" / f"{name}.ejsonl").read_bytes()
        rows = [_read_bson(line) for line in body.splitlines()]
        require(len(rows) == meta["rows"], f"Genesis row count differs for {name}")
        if name not in names:
            db.create_collection(name)
        collection = db[name]
        source_indices = _read_bson(_canonical_bson(meta["indices"]))
        target_indices = {row["name"]: row for row in _index_rows(collection)}
        require(set(target_indices) <= {row["name"] for row in source_indices},
                f"Unexpected target index in {name}")
        for index in source_indices:
            if index["name"] in target_indices:
                require(index == target_indices[index["name"]], f"Index binding differs for {name}")
                continue
            collection.create_index(list(index["key"].items()), **{k: v for k, v in index.items() if k != "key"})
        if rows:
            collection.insert_many(rows, ordered=True)
        require(_document_bytes(collection) == body and _index_rows(collection) == source_indices,
                f"Native genesis restore differs for {name}")
    _copy_tree(snapshot / "exports", exports, manifest["exports"])
    require(_snapshot(snapshot, expected_sha256) == manifest, "Genesis changed during restore")
    memory._event_log = events
    memory._paired_genesis_sha256 = expected_sha256
    return {"snapshot_sha256": expected_sha256, "database": db.name,
            "collection_rows": {key: item["rows"] for key, item in manifest["collections"].items()},
            "event_history_rows": len(events), "export_files": len(manifest["exports"]["files"])}


def verify_initial_world(simulation, snapshot: Path, expected_sha256: str) -> dict:
    """Restore Genesis side effects in place and verify every other initial field."""
    manifest = _snapshot(snapshot, expected_sha256)
    require(getattr(simulation._mem, "_paired_genesis_sha256", None) == expected_sha256,
            "Native simulation was not constructed from the sealed genesis")
    observed = _simulation_state(simulation)
    frozen = _json(snapshot / "simulation.json")
    fields = {"actor_cursors", "daily_artifacts_created"}
    require(observed["social_graph"] == frozen["social_graph"] and observed["stress"] == frozen["stress"]
            and {key: value for key, value in observed["state"].items() if key not in fields}
            == {key: value for key, value in frozen["state"].items() if key not in fields},
            "Native initial social graph, stress, or simulator state differs")

    # Native Confluence finalization is the only Genesis stage that increments
    # the artifact counter. Priming the native clock also sets its system cursor.
    state = simulation.state
    frozen_state = frozen["state"]
    frozen_cursors = frozen_state["actor_cursors"]
    expected_count = manifest["collections"].get("confluence_pages", {}).get("rows", 0)
    require(frozen_state["daily_artifacts_created"] == expected_count
            and state.daily_artifacts_created in (0, expected_count),
            "Genesis artifact count disagrees with the sealed Confluence population")
    scheduled_start = state.current_date.replace(hour=9, minute=0, second=0, microsecond=0)
    require(frozen_cursors in ({}, {"system": scheduled_start.isoformat()})
            and observed["state"]["actor_cursors"] in ({}, frozen_cursors),
            "Unexpected native cursor work at the Genesis boundary")

    # The native registry seeds from generic artifacts. Confluence writes go
    # directly to their own collection, so an arm must seed their consumed IDs.
    registry = simulation._registry
    pages = snapshot / "collections" / "confluence_pages.ejsonl"
    expected_pages = {}
    if pages.is_file():
        for line in pages.read_bytes().splitlines():
            page = _read_bson(line)
            expected_pages[page["_id"]] = page["title"]
    require(len(expected_pages) == expected_count
            and all(expected_pages.get(key) == title for key, title in registry._confluence.items()),
            "Native Confluence registry disagrees with the sealed pages")
    for key, title in expected_pages.items():
        if key not in registry._confluence:
            registry.register_confluence(key, title)
    state.actor_cursors.update({key: datetime.fromisoformat(value) for key, value in frozen_cursors.items()})
    state.daily_artifacts_created = expected_count
    observed = _simulation_state(simulation)
    require(observed == frozen and registry._confluence == expected_pages,
            "Native initial state or registry restore differs from the sealed sources")

    version, vector, cache = _json(snapshot / "rng.json")
    random.setstate((version, tuple(vector), cache))
    simulation._mem._paired_verified_genesis = expected_sha256
    return {"snapshot_sha256": expected_sha256,
            "initial_graph_sha256": _sha(_plain(observed["social_graph"])),
            "initial_state_sha256": _sha(_plain(observed["state"])),
            "confluence_registry_ids": sorted(expected_pages),
            "rng_sha256": _file_sha(snapshot / "rng.json")}


def validate_schedule(schedule):
    """Check the complete 20-day intervention-independent input population."""
    require(isinstance(schedule, dict) and set(schedule) == {"dates", "cutoffs", "disruptions", "staffing"},
            "Unexpected paired schedule fields")
    days = [date.fromisoformat(value) for value in schedule["dates"]]
    cutoffs = [stamp(value) for value in schedule["cutoffs"]]
    require(len(days) == len(cutoffs) == 20 and days == sorted(set(days))
            and all(day.weekday() < 5 for day in days)
            and [x.astimezone(SANTIAGO).date() for x in cutoffs] == days,
            "Expected one exact cutoff for each of 20 business dates")
    base_keys = {"id", "day", "recorded_at", "channel", "case_id", "title", "text", "audience"}
    known = set()
    require(bool(schedule["disruptions"]), "The paired schedule has no exogenous records")
    for entry in schedule["disruptions"]:
        require(set(entry) in (base_keys, base_keys | {"native_fault"}), "Unsupported disruption shape")
        day = entry["day"]
        require(type(day) is int and 1 <= day <= len(days), "Invalid disruption day")
        recorded_at = stamp(entry["recorded_at"])
        require(recorded_at.astimezone(SANTIAGO).date() == days[day - 1]
                and recorded_at <= cutoffs[day - 1], "Disruption falls outside its declared business cutoff")
        require(isinstance(entry["id"], str) and entry["id"] not in known
                and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,120}", entry["id"]) is not None,
                "Missing or duplicate disruption ID")
        known.add(entry["id"])
        for field in ("case_id", "channel", "title", "text"):
            require(isinstance(entry[field], str) and bool(entry[field].strip()), f"Missing disruption {field}")
        audience = entry["audience"]
        require(isinstance(audience, list) and audience
                and all(isinstance(subject, str) and subject.strip() for subject in audience)
                and len(set(audience)) == len(audience), "Missing or duplicate disruption audience")
        if "native_fault" in entry:
            require(isinstance(entry["native_fault"], str) and bool(entry["native_fault"].strip()),
                    "Missing frozen native fault description")
    staffing = schedule["staffing"]
    for entry in staffing:
        require(set(entry) == {"day", "name", "kind"} and type(entry["day"]) is int
                and 1 <= entry["day"] <= len(days) and entry["kind"] in STAGES
                and isinstance(entry["name"], str) and bool(entry["name"].strip()), "Invalid staffing slot")
    require(Counter(row["kind"] for row in staffing) == {"employee_hired": 2, "employee_departed": 2}
            and len({row["name"] for row in staffing}) == 4, "Expected four distinct roster changes")
    return schedule


def _replace_once(text, needle, replacement):
    require(text.count(needle) == 1, f"Native overlay anchor drift: {needle.splitlines()[0]}")
    return text.replace(needle, replacement, 1)


def patch_flow(source_file: Path, expected_sha256: str) -> str:
    """Patch only a pinned staged flow file and return the executed source digest."""
    require(source_file.name == "flow.py" and not source_file.is_symlink()
            and _file_sha(source_file) == expected_sha256, "Native flow bytes differ")
    text = source_file.read_text(encoding="utf-8")
    tree = ast.parse(text)
    sim, = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "OrgForgeSimulation"]
    daily, = [node for node in sim.body if isinstance(node, ast.FunctionDef) and node.name == "daily_cycle"]
    loop, = [node for node in daily.body if isinstance(node, ast.While)]
    require(isinstance(loop.body[1], ast.If) and loop.body[2].lineno > loop.body[1].end_lineno,
            "Native weekend/day loop shape differs")
    lines = text.splitlines(keepends=True)
    day_begin = loop.body[2].lineno - 1
    day_end = loop.end_lineno
    day_work = "".join(lines[day_begin:day_end])
    day_work = _replace_once(day_work, "            self.state.ticket_actors_today = {}",
                             "            self._mem._current_day = self.state.day\n"
                             "            self.state.ticket_actors_today = {}")
    day_work = _replace_once(day_work,
                             "            vendor_signals = self._email_ingestor.generate_pre_standup(state=self.state)",
                             "            _paired_world.publish(self)\n            vendor_signals = []")
    branch, = [node for node in loop.body if isinstance(node, ast.If) and
               ast.unparse(node.test) == "org_plan is None"]
    original = "".join(lines[branch.lineno - 1:branch.end_lineno])
    day_work = _replace_once(day_work, original,
                             '            if org_plan is None:\n'
                             '                raise RuntimeError("Native planner returned no admitted business day")\n')
    incident_start = day_work.index("            _base_prob = CONFIG")
    incident_end = day_work.index("            self._normal_day.handle", incident_start)
    require("self._handle_incident()" in day_work[incident_start:incident_end], "Native incident overlay drift")
    day_work = (day_work[:incident_start] + "            _paired_world.fire_incidents(self)\n\n"
                + day_work[incident_end:])
    start = day_work.index("            serialized_incidents = []")
    end = day_work.index("            for _sec_event in", start)
    checkpoint = day_work[start:end]
    require("self._mem.save_checkpoint(" in checkpoint, "Native checkpoint overlay drift")
    day_work = day_work[:start] + day_work[end:]
    day_work = _replace_once(day_work, "            self._end_of_day()\n",
                             "            self._end_of_day()\n" + checkpoint
                             + "            _paired_world.close(self)\n")
    day_work = "            with _paired_world.day_scope(self):\n" + "".join(
        "    " + line if line.strip() else line for line in day_work.splitlines(keepends=True))
    text = "".join(lines[:day_begin]) + day_work + "".join(lines[day_end:])
    text = _replace_once(text, "    def daily_cycle(self):\n",
                         "    def daily_cycle(self):\n        _paired_world.require_fresh(self)\n")
    text = _replace_once(text,
                         "        self._print_final_report()\n        run_post_sim(export_dir=Path(BASE), use_llm=True)",
                         "        with _paired_world.export_scope(self):\n"
                         "            self._print_final_report()\n"
                         "            run_post_sim(export_dir=Path(BASE), use_llm=True)")
    text = _replace_once(text, "    def _handle_incident(self):",
                         "    def _handle_incident(self, frozen_fault):")
    text = _replace_once(text, "        system_fault = self._generate_root_cause()",
                         "        system_fault = frozen_fault")
    compile(text, str(source_file), "exec")
    source_file.write_text(text, encoding="utf-8")
    return _file_sha(source_file)


def _native_record(entry):
    return {"_id": entry["id"], **entry, "version": _sha(_plain(entry))}


class NativeSchedule:
    """Apply the frozen schedule through the staged OrgForge day loop."""

    def __init__(self, flow, schedule, after_disruption, after_close, before_day, day_scope, post_export_scope):
        self.event_type = flow.SimEvent
        self.schedule = validate_schedule(schedule)
        self.after_disruption = after_disruption
        self.after_close = after_close
        self.before_day = before_day
        self.start_scope = day_scope
        self.post_export_scope = post_export_scope

    def require_fresh(self, simulation):
        db = simulation._mem._db
        _db_stage(db, "baseline", "relate_pass")
        require(simulation.state.day == 1 and getattr(simulation._mem, "_paired_genesis_sha256", None)
                and simulation._mem._paired_genesis_sha256 == getattr(simulation._mem, "_paired_verified_genesis", None)
                and not any(db[name].count_documents({}) for name in ("checkpoints", DISRUPTIONS, CLOSES, INCIDENTS)),
                "Paired native runs must start from sealed genesis and cannot resume")

    def day_scope(self, simulation):
        day = simulation.state.day
        value = simulation.state.current_date.date().isoformat()
        require(1 <= day <= len(self.schedule["dates"]) and self.schedule["dates"][day - 1] == value,
                "Native simulation diverged from the frozen business calendar")
        return self.start_scope(simulation, day, value) if self.start_scope else nullcontext()

    def export_scope(self, simulation):
        day = len(self.schedule["dates"])
        require(simulation.state.day == day + 1, "Native exports require all paired days")
        return (self.post_export_scope(simulation, day, self.schedule["cutoffs"][-1])
                if self.post_export_scope else nullcontext())

    def publish(self, simulation):
        day = simulation.state.day
        value = self.schedule["dates"][day - 1]
        memory = simulation._mem
        for entry in self.schedule["disruptions"]:
            if entry["day"] != day:
                continue
            record = _native_record(entry)
            memory._db[DISRUPTIONS].insert_one(record)
            memory.log_event(self.event_type(
                type="paired_disruption", day=day, date=value,
                timestamp=stamp(entry["recorded_at"]).astimezone(SANTIAGO).replace(tzinfo=None).isoformat(),
                actors=[], artifact_ids={}, facts={"id": entry["id"], "version": record["version"]},
                summary="A frozen Aster Harbor source record entered the simulator.",
                tags=["paired_disruption"],
            ))
            if self.after_disruption:
                self.after_disruption(simulation, dict(entry))
        if self.before_day:
            self.before_day(simulation, day, value)

    def fire_incidents(self, simulation):
        day = simulation.state.day
        db = simulation._mem._db
        for entry in self.schedule["disruptions"]:
            if entry["day"] != day or "native_fault" not in entry:
                continue
            initial_tickets = {row["artifact_ids"]["jira"] for row in db["events"].find({"type": "incident_opened"})}
            simulation.state.last_incident_day = day
            simulation._handle_incident(entry["native_fault"])
            final_tickets = {row["artifact_ids"]["jira"] for row in db["events"].find({"type": "incident_opened"})}
            created = final_tickets - initial_tickets
            require(len(created) == 1, f"No uniquely witnessed native incident for {entry['id']}")
            db[INCIDENTS].insert_one({"_id": entry["id"], "day": day, "jira": created.pop()})

    def close(self, simulation):
        day = simulation.state.day
        value, cutoff = self.schedule["dates"][day - 1], self.schedule["cutoffs"][day - 1]
        db = simulation._mem._db
        checkpoint = db["checkpoints"].find_one({"day": day})
        summary = db["events"].find_one({"type": "day_summary", "day": day})
        require(checkpoint and summary and checkpoint["state"]["date"] == summary["date"] == value,
                "Native close lacks a same-day checkpoint and summary")
        db[CLOSES].insert_one({
            "_id": day, "date": value, "cutoff": cutoff, "summary_id": summary["_id"],
            "summary_timestamp": summary["timestamp"], "native_checkpoint_id": checkpoint["_id"],
            "checkpoint_sha256": _sha(_canonical_bson(checkpoint).encode()),
        })
        if self.after_close:
            self.after_close(simulation, day, cutoff)


def install_schedule(flow_module, schedule, after_disruption=None, after_close=None, before_day=None,
                     day_scope=None, post_export_scope=None):
    """Bind audited callbacks before the staged native daily cycle starts."""
    require(not hasattr(flow_module, "_paired_world") and
            "_paired_world" in flow_module.OrgForgeSimulation.daily_cycle.__code__.co_names,
            "Native flow overlay is missing or already bound")
    world = NativeSchedule(flow_module, schedule, after_disruption, after_close, before_day, day_scope, post_export_scope)
    flow_module._paired_world = world
    return world


def verify_native(db, schedule):
    """Cross-check native database results against the complete frozen schedule."""
    stage = _db_stage(db, "baseline", "relate_pass")
    validate_schedule(schedule)
    expected = dict(enumerate(schedule["dates"], start=1))
    summaries = list(db["events"].find({"type": "day_summary"}))
    checkpoints = list(db["checkpoints"].find({}))
    closes = list(db[CLOSES].find({}))
    require(len(summaries) == len(checkpoints) == len(closes) == len(expected) and
            {row["day"]: row["date"] for row in summaries} == expected
            and {row["day"]: row["state"]["date"] for row in checkpoints} == expected
            and {row["_id"]: row["date"] for row in closes} == expected,
            "Native summaries, checkpoints or paired closes are incomplete")
    summaries_by_day = {row["day"]: row for row in summaries}
    checkpoints_by_day = {row["day"]: row for row in checkpoints}
    for row in closes:
        day = row["_id"]
        summary, checkpoint = summaries_by_day[day], checkpoints_by_day[day]
        require(row["summary_id"] == summary["_id"] and row["summary_timestamp"] == summary["timestamp"]
                and row["native_checkpoint_id"] == checkpoint["_id"]
                and row["checkpoint_sha256"] == _sha(_canonical_bson(checkpoint).encode())
                and row["cutoff"] == schedule["cutoffs"][day - 1], f"Native close binding differs on day {day}")
    staffing_history = list(db["events"].find({"type": {"$in": sorted(STAGES)}}))
    genesis_staffing = [row for row in staffing_history if row["day"] <= 0]
    require(all(row["type"] == "employee_departed" and row["facts"].get("is_genesis_gap") is True
                and row["date"] < schedule["dates"][0] for row in genesis_staffing),
            "Unexpected staffing event outside the frozen study clock")
    staffing = [row for row in staffing_history if row["day"] > 0]
    found = Counter((row["day"], row["facts"]["name"], row["type"]) for row in staffing)
    planned = Counter((row["day"], row["name"], row["kind"]) for row in schedule["staffing"])
    require(found == planned and all(row["date"] == expected[row["day"]] for row in staffing),
            "Native staffing receipts differ from the frozen roster schedule")
    disruption_ledgers = list(db["events"].find({"type": "paired_disruption"}))
    originals = {row["id"]: row for row in schedule["disruptions"]}
    require(len(disruption_ledgers) == len(originals) and
            {row["facts"]["id"] for row in disruption_ledgers} == set(originals),
            "Native disruption witness population differs")
    for row in disruption_ledgers:
        original = originals[row["facts"]["id"]]
        require(row["day"] == original["day"] and row["date"] == expected[row["day"]]
                and row["facts"]["version"] == _native_record(original)["version"]
                and row["timestamp"] == stamp(original["recorded_at"]).astimezone(SANTIAGO).replace(tzinfo=None).isoformat(),
                "Native disruption witness differs from its frozen source")
    require({row["_id"]: row for row in db[DISRUPTIONS].find({})}
            == {key: _native_record(value) for key, value in originals.items()},
            "Persisted disruption source records differ")
    dispatches = list(db[INCIDENTS].find({}))
    require({row["_id"]: row["day"] for row in dispatches}
            == {row["id"]: row["day"] for row in originals.values() if "native_fault" in row},
            "Native incident dispatch differs from the frozen schedule")
    native_incidents = list(db["events"].find({"type": "incident_opened"}))
    require(len(native_incidents) == len(dispatches) and
            {(row["artifact_ids"]["jira"], row["day"]) for row in native_incidents}
            == {(row["jira"], row["day"]) for row in dispatches},
            "An incident was missing its native frozen-disruption dispatch")
    return {"stage": stage, "database": db.name, "days": expected, "staffing": len(staffing),
            "retained_genesis_departures": len(genesis_staffing),
            "disruptions": len(originals), "native_incidents": len(native_incidents),
            "schedule_sha256": _sha(_plain(schedule)), "closed_cutoffs": schedule["cutoffs"]}
