from __future__ import annotations

import ast
from collections import defaultdict
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main, skipUnless
from urllib.parse import urlparse
from uuid import uuid4

from bson import ObjectId
import networkx as nx

import native_world as world


from native_actor import configured_native_source

REPAIRED = configured_native_source()
if REPAIRED is not None:
    REPAIRED = REPAIRED / "flow.py"
FLOW_SHA256 = "e2fe3c55332ad32f1ffdf2309a32bde974316438978a3f9d1ca3932c34c6be2c"


def schedule():
    start = datetime(2026, 11, 2)
    dates = [(start + timedelta(days=i)).date().isoformat() for i in range(28)
             if (start + timedelta(days=i)).weekday() < 5]
    return {
        "dates": dates, "cutoffs": [f"{day}T17:30:00-03:00" for day in dates],
        "disruptions": [
            {"id": "frozen-1", "day": 2, "recorded_at": f"{dates[1]}T09:00:00-03:00",
             "channel": "slack", "case_id": "case-1", "title": "Synthetic service question",
             "text": "Does a replayed packet reflect sample age?", "audience": ["Jules", "Teo"]},
        ],
        "staffing": [
            {"day": 3, "name": "One", "kind": "employee_departed"},
            {"day": 8, "name": "Two", "kind": "employee_hired"},
            {"day": 13, "name": "Three", "kind": "employee_departed"},
            {"day": 15, "name": "Four", "kind": "employee_hired"},
        ],
    }


def matches(item, query):
    for key, value in query.items():
        if isinstance(value, dict) and "$in" in value:
            if item.get(key) not in value["$in"]:
                return False
        elif item.get(key) != value:
            return False
    return True


class Cursor(list):
    def sort(self, key, direction):
        if key == "$natural":
            return self if direction == 1 else Cursor(reversed(self))
        return Cursor(sorted(self, key=lambda row: row.get(key), reverse=direction == -1))


class Collection:
    def __init__(self, db, name):
        self.db, self.name = db, name
        self.rows = []
        self.indexes = {"_id_": {"name": "_id_", "key": {"_id": 1}, "v": 2}}

    def options(self):
        return {}

    def create_index(self, keys, **options):
        name = options["name"]
        self.indexes[name] = {"key": dict(keys), **options}

    def list_indexes(self):
        return self.indexes.values()

    def find(self, query):
        return Cursor(deepcopy(row) for row in self.rows if matches(row, query))

    def find_one(self, query):
        return next(iter(self.find(query)), None)

    def count_documents(self, query):
        return len(self.find(query))

    def insert_one(self, row):
        assert "_id" in row, row
        if any(entry["_id"] == row["_id"] for entry in self.rows):
            raise ValueError("duplicate native key")
        self.db.collections[self.name] = self
        self.rows.append(deepcopy(row))

    def insert_many(self, rows, ordered):
        assert ordered
        for row in rows:
            self.insert_one(row)


class Database:
    def __init__(self, stage, pair="fixture"):
        self.name = f"orgforge_aster_paired_{pair}_{stage}"
        self.collections = {}

    def __getitem__(self, name):
        return self.collections.get(name) or Collection(self, name)

    def create_collection(self, name):
        assert name not in self.collections
        obj = Collection(self, name)
        self.collections[name] = obj
        return obj

    def list_collection_names(self):
        return list(self.collections)


@dataclass
class Event:
    type: str
    day: int
    date: str
    timestamp: str
    actors: list
    artifact_ids: dict
    facts: dict
    summary: str
    tags: list
    mongo_id: str | None = None


class Memory:
    def __init__(self, stage, pair="fixture"):
        self._db = Database(stage, pair)
        self._event_log = []
        self._current_day = 0
        for name in ("events", "checkpoints"):
            self._db.create_collection(name)

    def log_event(self, event):
        self._event_log.append(event)
        self._db["events"].insert_one({"_id": f"event-{len(self._event_log)}", **asdict(event)})

    def load_latest_checkpoint(self):
        return next(iter(self._db["checkpoints"].find({})), None)

    def save_checkpoint(self, day, state_vars, **kwargs):
        self._db["checkpoints"].insert_one({"_id": f"checkpoint-{day}", "day": day,
                                            "state": state_vars, "native": kwargs})


class State(SimpleNamespace):
    def model_dump(self, mode="json"):
        return {"day": self.day, "current_date": self.current_date.isoformat(), "health": self.system_health,
                "actor_cursors": {key: value.isoformat() for key, value in self.actor_cursors.items()},
                "daily_artifacts_created": self.daily_artifacts_created}


class Registry:
    def __init__(self):
        self._confluence = {}

    def register_confluence(self, key, title):
        assert key not in self._confluence
        self._confluence[key] = title


def simulation(memory):
    graph = nx.Graph()
    graph.add_edge("Jules", "Teo", weight=0.5)
    state = State(day=1, max_days=20, current_date=datetime(2026, 11, 2), active_incidents=[],
                  team_morale=0.9, system_health=100, actor_cursors={}, sprint=State(),
                  resolved_incidents=[], morale_history=[], daily_active_actors=[], daily_artifacts_created=0)
    state.sprint.model_dump = lambda: {}
    return SimpleNamespace(_mem=memory, state=state, social_graph=graph, _registry=Registry(),
                           graph_dynamics=SimpleNamespace(_stress={"Jules": 0}))


class Genesis(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.exports = self.root / "genesis-exports"
        (self.exports / "jira").mkdir(parents=True)
        (self.exports / "confluence" / "archives").mkdir(parents=True)
        (self.exports / "confluence" / "archives" / "record.md").write_text("frozen genesis\n")
        self.memory = Memory("genesis")
        self.memory._db["sim_config"].insert_one({
            "_id": "tech_stack", "when": datetime(2026, 11, 2, 8),
            "owner": ObjectId("507f1f77bcf86cd799439011")})
        self.memory._db["sim_config"].create_index([("owner", 1)], name="owner")
        self.memory.log_event(Event("genesis", 0, "2026-11-02", "2026-11-02T08:00:00",
                                    ["Jules"], {}, {}, "Known prior fact", ["genesis"]))
        self.memory._db["confluence_pages"].insert_one({"_id": "CONF-ENG-001", "title": "Frozen page"})
        self.publisher = simulation(self.memory)
        self.publisher.state.actor_cursors["system"] = datetime(2026, 11, 2, 9)
        self.publisher.state.daily_artifacts_created = 1
        self.publisher._registry.register_confluence("CONF-ENG-001", "Frozen page")
        self.snapshot = self.root / "frozen"
        self.receipt = world.capture_genesis(self.memory, self.exports, self.snapshot, self.publisher)

    def restore(self, arm="baseline"):
        memory = Memory(arm)
        exports = self.root / f"{arm}-exports"
        receipt = world.restore_genesis(memory, exports, self.snapshot, self.receipt["snapshot_sha256"],
                                        event_type=Event)
        actor = simulation(memory)
        initial = world.verify_initial_world(actor, self.snapshot, self.receipt["snapshot_sha256"])
        return memory, exports, receipt, actor, initial

    def test_genesis_finalization_effects_keep_native_refs_and_existing_ids(self):
        target = Memory("baseline")
        world.restore_genesis(target, self.root / "restored", self.snapshot, self.receipt["snapshot_sha256"],
                              event_type=Event)
        actor = simulation(target)
        state, cursor_map, registry = actor.state, actor.state.actor_cursors, actor._registry
        self.assertEqual(state.daily_artifacts_created, 0)
        self.assertFalse(cursor_map)
        self.assertFalse(registry._confluence)
        expected = world.verify_initial_world(actor, self.snapshot, self.receipt["snapshot_sha256"])
        self.assertIs(state, actor.state)
        self.assertIs(cursor_map, actor.state.actor_cursors)
        self.assertIs(registry, actor._registry)
        self.assertEqual(state.daily_artifacts_created, 1)
        self.assertEqual(cursor_map, {"system": datetime(2026, 11, 2, 9)})
        self.assertEqual(registry._confluence, {"CONF-ENG-001": "Frozen page"})
        self.assertEqual(expected["confluence_registry_ids"], ["CONF-ENG-001"])
        self.assertEqual(world.verify_initial_world(actor, self.snapshot, self.receipt["snapshot_sha256"]),
                         expected)

    def test_unknown_cursor_or_registry_tamper_is_refused(self):
        _, _, _, actor, _ = self.restore()
        actor.state.actor_cursors["Jules"] = datetime(2026, 11, 2, 10)
        with self.assertRaisesRegex(ValueError, "Unexpected native cursor work"):
            world.verify_initial_world(actor, self.snapshot, self.receipt["snapshot_sha256"])
        del actor.state.actor_cursors["Jules"]
        actor._registry._confluence["CONF-ENG-001"] = "Other title"
        with self.assertRaisesRegex(ValueError, "registry disagrees"):
            world.verify_initial_world(actor, self.snapshot, self.receipt["snapshot_sha256"])

    def test_native_initial_state_is_equal_and_independent(self):
        a, a_files, _, _, a_initial = self.restore()
        b, b_files, _, _, b_initial = self.restore("relate_pass")
        self.assertEqual(a_initial, b_initial)
        self.assertEqual(a_initial["initial_graph_sha256"], self.receipt["initial_graph_sha256"])
        self.assertEqual(a._db["sim_config"].find_one({"_id": "tech_stack"}),
                         b._db["sim_config"].find_one({"_id": "tech_stack"}))
        self.assertEqual(a._event_log, b._event_log)
        a._event_log[0].summary = "arm only"
        (a_files / "confluence" / "archives" / "record.md").write_text("arm edit")
        a._db["sim_config"].insert_one({"_id": "new-arm-record"})
        self.assertEqual(b._event_log[0].summary, "Known prior fact")
        self.assertEqual((b_files / "confluence" / "archives" / "record.md").read_text(), "frozen genesis\n")
        self.assertIsNone(self.memory._db["sim_config"].find_one({"_id": "new-arm-record"}))
        self.assertTrue((b_files / "jira").is_dir())

    def test_snapshot_tamper_and_partial_target_refused(self):
        target = Memory("baseline")
        target._db["events"].insert_one({"_id": "existing"})
        with self.assertRaisesRegex(ValueError, "existing records"):
            world.restore_genesis(target, self.root / "target", self.snapshot, self.receipt["snapshot_sha256"],
                                  event_type=Event)
        frozen_file = self.snapshot / "exports" / "confluence" / "archives" / "record.md"
        frozen_file.write_text("changed after release")
        clean = Memory("baseline")
        with self.assertRaisesRegex(ValueError, "Frozen genesis tree differs"):
            world.restore_genesis(clean, self.root / "target", self.snapshot, self.receipt["snapshot_sha256"],
                                  event_type=Event)
        self.assertEqual(clean._db["sim_config"].count_documents({}), 0)

    def test_verification_retry_uses_a_separate_namespace(self):
        target = Memory("baseline", "fixture_verify_retry")
        export_path = self.root / "verified"
        digest = self.receipt["snapshot_sha256"]
        with self.assertRaisesRegex(ValueError, "different pairs"):
            world.restore_genesis(target, export_path, self.snapshot, digest, event_type=Event)
        with self.assertRaisesRegex(ValueError, "verification namespace"):
            world.restore_genesis(target, export_path, self.snapshot, digest, event_type=Event,
                                  verification_tag="../retry")
        result = world.restore_genesis(target, export_path, self.snapshot, digest, event_type=Event,
                                       verification_tag="retry")
        self.assertEqual(result["snapshot_sha256"], digest)
        self.assertEqual(result["database"], "orgforge_aster_paired_fixture_verify_retry_baseline")

    def test_archive_or_wrong_pair_and_changed_graph_refused(self):
        target = Memory("baseline", "other")
        with self.assertRaisesRegex(ValueError, "different pairs"):
            world.restore_genesis(target, self.root / "bad", self.snapshot, self.receipt["snapshot_sha256"],
                                  event_type=Event)
        target._db.name = "orgforge_aster_harbor_archive"
        with self.assertRaisesRegex(ValueError, "isolated Aster Harbor"):
            world.restore_genesis(target, self.root / "archive", self.snapshot, self.receipt["snapshot_sha256"],
                                  event_type=Event)
        _, _, _, actor, _ = self.restore()
        actor.social_graph["Jules"]["Teo"]["weight"] = 0
        with self.assertRaisesRegex(ValueError, "social graph"):
            world.verify_initial_world(actor, self.snapshot, self.receipt["snapshot_sha256"])


class NativeFlow(TestCase):
    def test_index_ready_status_alone_does_not_admit_empty_search(self):
        class CatchupDatabase(Database):
            def __getitem__(self, name):
                return SimpleNamespace(count_documents=lambda _: 1,
                                       list_search_indexes=lambda _: [{"status": "READY", "queryable": True}],
                                       aggregate=lambda _: [{"count": {"total": 0}}])

        with self.assertRaisesRegex(ValueError, "not caught up"):
            world.require_search_ready(CatchupDatabase("baseline"), timeout=0)

    def setup_loop(self, root, plan):
        overlay = root / "flow.py"
        overlay.write_bytes(REPAIRED.read_bytes())
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            world.patch_flow(overlay, "a" * 64)
        world.patch_flow(overlay, FLOW_SHA256)
        tree = ast.parse(overlay.read_text())
        klass = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                     and node.name == "OrgForgeSimulation")
        method = next(node for node in klass.body if isinstance(node, ast.FunctionDef)
                      and node.name == "daily_cycle")
        export_checks = []
        env = {"timedelta": timedelta, "logger": SimpleNamespace(info=lambda *args: None),
               "ALL_NAMES": ["Jules", "Teo"], "patch_validator_for_lifecycle": lambda *args: None,
               "nx": nx, "BASE": str(root / "fixture-output"), "Path": Path,
               "run_post_sim": lambda **kwargs: export_checks.append(kwargs)}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(overlay), "exec"), env)
        blocked = TypeError("unfrozen call")
        mem = Memory("baseline")
        mem._paired_genesis_sha256 = "a" * 64
        mem._paired_verified_genesis = "a" * 64
        actor = simulation(mem)
        order = defaultdict(list)
        close_stress = []
        def event(kind, day, value, name=None):
            actor._mem.log_event(Event(kind, day, value, value + "T17:31:00", [], {},
                                       {} if name is None else {"name": name}, kind, []))

        def lifecycle(kind, day, value, *_args, **_kwargs):
            order[day].append(kind)
            for row in plan["staffing"]:
                if row["day"] == day and row["kind"] == kind:
                    event(kind, day, value, row["name"])
                    return True
            return False

        def finish():
            day = actor.state.day
            order[day].append("end_of_day")
            actor.graph_dynamics._stress["Jules"] = day
            event("day_summary", day, actor.state.current_date.date().isoformat())

        def record_checkpoint(**kwargs):
            order[actor.state.day].append("checkpoint")
            close_stress.append(kwargs["stress"]["Jules"])
            Memory.save_checkpoint(mem, **kwargs)

        def planner(*_args, **_kwargs):
            order[actor.state.day].append("planner")
            return SimpleNamespace(org_theme="outage incident retries lag")

        @contextmanager
        def day_scope(_actor, day, _date):
            order[day].append("enter_scope")
            yield
            order[day].append("leave_scope")

        @contextmanager
        def export_scope(_actor, day, cutoff):
            export_checks.append((day, cutoff))
            yield

        def disruption(_actor, row):
            assert mem._db[world.DISRUPTIONS].find_one({"_id": row["id"]}) is not None
            assert mem._db["events"].find_one({"type": "paired_disruption"}) is not None
            order[row["day"]].append("persisted_disruption")

        def close(_actor, day, _cutoff):
            assert mem._db[world.CLOSES].find_one({"_id": day}) is not None
            order[day].append("reader")

        def unexpected(*_args, **_kwargs):
            raise blocked

        def blank(*_args, **_kwargs):
            return None

        mem.save_checkpoint = record_checkpoint
        actor._threat = SimpleNamespace(begin_day=blank, active_subject_names=lambda: [],
                                        inject_social_engineering=lambda **kw: [], end_day=lambda **kw: [])
        actor._clock = SimpleNamespace(reset_to_business_start=blank)
        actor._lifecycle = SimpleNamespace(
            process_departures=lambda *args, **kwargs: lifecycle("employee_departed", *args, **kwargs),
            process_hires=lambda *args, **kwargs: lifecycle("employee_hired", *args, **kwargs),
            get_roster_context=blank,
        )
        actor._ticket_assigner = None
        actor._email_ingestor = SimpleNamespace(
            generate_pre_standup=unexpected, generate_business_hours=blank,
            generate_customer_replies=blank, generate_hr_outbound=blank)
        actor._crm = SimpleNamespace(planner_context=blank)
        actor._get_next_on_call = blank
        actor._day_planner = SimpleNamespace(plan=planner, _validator=None)
        actor._print_day_header = blank
        for name in ("_is_sprint_planning_day", "_is_standup_day", "_is_retro_day"):
            setattr(actor, name, lambda: False)
        actor._handle_incident = unexpected
        actor._normal_day = SimpleNamespace(handle=blank)
        actor._se_followup_days = {}
        actor._advance_incidents = blank
        actor._end_of_day = finish
        actor._print_final_report = blank
        flow_module = SimpleNamespace(SimEvent=Event, OrgForgeSimulation=SimpleNamespace(daily_cycle=env["daily_cycle"]))
        env["_paired_world"] = world.install_schedule(flow_module, plan, after_disruption=disruption,
            after_close=close, before_day=lambda _sim, day, date: order[day].append("before_planner"),
            day_scope=day_scope, post_export_scope=export_scope)
        return env["daily_cycle"], actor, order, close_stress, export_checks

    @skipUnless(REPAIRED is not None and REPAIRED.exists(), "Requires pinned OrgForge source")
    def test_real_loop_hooks_20_days_plus_four_staffing(self):
        plan = schedule()
        with TemporaryDirectory() as temp:
            run, actor, order, stress, exports = self.setup_loop(Path(temp), plan)
            run(actor)
            actor._mem.log_event(Event("employee_departed", -1, "2026-10-30", "2026-10-30T12:00:00",
                                       ["Former"], {}, {"name": "Former", "is_genesis_gap": True}, "Frozen history", []))
            result = world.verify_native(actor._mem._db, plan)
            self.assertEqual(list(result["days"].values()), plan["dates"])
            self.assertEqual(result["staffing"], 4)
            self.assertEqual(result["retained_genesis_departures"], 1)
            self.assertEqual(result["disruptions"], 1)
            self.assertEqual(result["native_incidents"], 0)
            self.assertEqual(stress, list(range(1, 21)))
            self.assertEqual(order[2], ["enter_scope", "employee_departed", "employee_hired",
                "persisted_disruption", "before_planner", "planner", "end_of_day", "checkpoint",
                "reader", "leave_scope"])
            self.assertEqual(exports[0], (20, plan["cutoffs"][-1]))
            with self.assertRaisesRegex(ValueError, "cannot resume"):
                run(actor)
            actor._mem._db[world.CLOSES].rows[1]["cutoff"] = plan["cutoffs"][0]
            with self.assertRaisesRegex(ValueError, "Native close binding differs"):
                world.verify_native(actor._mem._db, plan)

    @skipUnless(REPAIRED is not None and REPAIRED.exists(), "Requires pinned OrgForge source")
    def test_missing_plan_stops_before_scored_close(self):
        with TemporaryDirectory() as temp:
            run, actor, _, _, exports = self.setup_loop(Path(temp), schedule())
            actor._day_planner.plan = lambda *a, **kw: None
            with self.assertRaisesRegex(RuntimeError, "no admitted business day"):
                run(actor)
            self.assertFalse(exports)
            self.assertEqual(actor._mem._db[world.CLOSES].count_documents({}), 0)
            self.assertEqual(actor.state.day, 1)

    def test_schedule_rejects_duplicate_late_or_unknown_payload(self):
        plan = schedule()
        plan["disruptions"].append(deepcopy(plan["disruptions"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate disruption"):
            world.validate_schedule(plan)
        plan["disruptions"].pop()
        plan["disruptions"][0]["recorded_at"] = plan["dates"][1] + "T21:45:00+00:00"
        with self.assertRaisesRegex(ValueError, "outside"):
            world.validate_schedule(plan)
        plan["disruptions"][0]["recorded_at"] = plan["cutoffs"][1]
        plan["disruptions"][0]["expected_result"] = "evaluator secret"
        with self.assertRaisesRegex(ValueError, "Unsupported disruption"):
            world.validate_schedule(plan)


@skipUnless(os.environ.get("ASTER_PAIRED_ATLAS_TEST_URI"), "Opt-in isolated Atlas Local fixture")
class AtlasNativeFixture(TestCase):
    @skipUnless(REPAIRED is not None and REPAIRED.exists(), "Requires pinned OrgForge source")
    def test_real_native_memory_roundtrip_and_atlas_query(self):
        from pymongo import MongoClient

        uri = os.environ["ASTER_PAIRED_ATLAS_TEST_URI"]
        endpoint = urlparse(uri)
        self.assertEqual((endpoint.scheme, endpoint.hostname, endpoint.port), ("mongodb", "127.0.0.1", 27031))
        self.assertIsNone(endpoint.username)
        self.assertIsNone(endpoint.password)
        spec = importlib.util.spec_from_file_location("atlas_test_native_memory", REPAIRED.with_name("memory.py"))
        source = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = source
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(source)

        with TemporaryDirectory(prefix="native-atlas-paired-") as directory, MongoClient(uri) as client:
            root = Path(directory)
            pair = "canary_" + uuid4().hex[:10]
            source.DB_NAME = f"orgforge_aster_paired_{pair}_genesis"
            world.require_new_database(client[source.DB_NAME], "genesis")
            self.assertEqual(client.admin.command("ping")["ok"], 1)
            memory = source.Memory(mongo_client=client)
            memory.save_tech_stack({"canary": "frozen"})
            memory._db["sim_config"].insert_one({
                "_id": "bson_canary", "at": datetime(2026, 11, 2, 8),
                "oid": ObjectId("507f1f77bcf86cd799439011")})
            memory.store_confluence_page("fixture-canary", "Asterpacketmatch canary", "a frozen source", 0,
                                         "2026-11-02", "2026-11-02T08:00:00")
            memory.log_event(source.SimEvent("genesis", 0, "2026-11-02", "2026-11-02T08:00:00",
                             ["Jules"], {}, {}, "Frozen source", ["genesis"]))
            genesis_exports = root / "generated"
            genesis_exports.mkdir()
            (genesis_exports / "frozen.md").write_text("A synthetic shared source\n")
            frozen = root / "snapshot"
            publisher = simulation(memory)
            publisher.state.daily_artifacts_created = 1
            publisher.state.actor_cursors["system"] = datetime(2026, 11, 2, 9)
            publisher._registry.register_confluence("fixture-canary", "Asterpacketmatch canary")
            capture = world.capture_genesis(memory, genesis_exports, frozen, publisher)
            arms = []
            for stage in ("baseline", "relate_pass"):
                source.DB_NAME = f"orgforge_aster_paired_{pair}_{stage}"
                world.require_new_database(client[source.DB_NAME], stage)
                target = source.Memory(mongo_client=client)
                exports = root / stage
                receipt = world.restore_genesis(target, exports, frozen, capture["snapshot_sha256"],
                                                event_type=source.SimEvent)
                initial = world.verify_initial_world(simulation(target), frozen, capture["snapshot_sha256"])
                ready = world.require_search_ready(target._db, timeout=90)
                search_result = list(target._db["confluence_pages"].aggregate([
                    {"$search": {"index": "confluence_search",
                                 "text": {"query": "Asterpacketmatch", "path": "title"}}},
                    {"$project": {"_id": 1}},
                ]))
                self.assertEqual(search_result, [{"_id": "fixture-canary"}])
                self.assertEqual(target._db["sim_config"].find_one({"_id": "bson_canary"}),
                                 memory._db["sim_config"].find_one({"_id": "bson_canary"}))
                self.assertEqual(target._event_log, memory._event_log)
                self.assertEqual((exports / "frozen.md").read_bytes(),
                                 (genesis_exports / "frozen.md").read_bytes())
                arms.append({"restored": receipt, "initial": initial, "ready_indexes": ready,
                             "search_hits": search_result})
            self.assertEqual(arms[0]["initial"], arms[1]["initial"])
            report = {"stage": "isolated Atlas Local native genesis fixture",
                      "server_version": client.server_info()["version"], "loopback_port": endpoint.port,
                      "model_calls": 0, "capture": capture, "arms": arms}
            if output := os.environ.get("ASTER_PAIRED_ATLAS_TEST_RECEIPT"):
                with Path(output).open("x") as stream:
                    json.dump(report, stream, indent=2)
                    stream.write("\n")
            print(json.dumps(report))


if __name__ == "__main__":
    main()
