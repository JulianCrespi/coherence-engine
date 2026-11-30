"""Read the paired work sources through native records or Relate."""

from datetime import datetime
import json
from pathlib import Path
import re

from native_actor import Principal, aware, canonical, digest as row_version, require
from native_stage import native_schedule
from native_world import DATABASE, DISRUPTIONS, SANTIAGO, _canonical_bson, _native_record, install_schedule, stamp
from paired_journal import PairedJournal
from relate_arm import TreatmentDenied, digest
from scope_check import normalized
from study import file_sha


class OperatingReferences:
    """Read admitted operating versions from the restored native Confluence rows."""

    collection = "confluence_pages"

    def __init__(self, path, expected_sha256, common_sha256, genesis_sha256, roster, work_owners):
        path = Path(path)
        require(path.is_file() and not path.is_symlink() and file_sha(path) == expected_sha256,
                "Operating reference admission differs from the reviewed artifact")
        raw = path.read_bytes()
        require(row_version(raw) == expected_sha256, "Operating reference admission changed while opening")
        self.sha256 = expected_sha256
        packet = json.loads(raw)
        require(set(packet) == {"scope", "common_inputs_sha256", "genesis_inventory_sha256",
                                "source_fingerprints", "sources", "work_anchors"}
                and packet["scope"] == "shared native operating references, independent of evaluator"
                and packet["common_inputs_sha256"] == common_sha256
                and packet["genesis_inventory_sha256"] == genesis_sha256,
                "Operating reference admission disagrees with frozen inputs or genesis")
        audience = sorted(row["name"] for row in roster["employees"])
        self.sources = {row["id"]: row for row in packet["sources"]}
        require(len(self.sources) == len(packet["sources"]) == 4
                and {key: digest(row) for key, row in self.sources.items()} == packet["source_fingerprints"],
                "Operating reference fingerprints changed")
        for key, row in self.sources.items():
            require(set(row) == {"id", "version", "channel", "text", "audience", "source_locator",
                                 "recorded_at", "effective_at"}
                    and row["channel"] == "confluence" and row["audience"] == audience
                    and row["source_locator"] == f"native-genesis:{self.collection}/{key}"
                    and re.fullmatch(r"[a-f0-9]{64}", row["version"])
                    and stamp(row["recorded_at"]) == stamp(row["effective_at"]),
                    "Invalid sealed operating reference")
        anchors = packet["work_anchors"]
        require(set(anchors) == set(work_owners) and sum(len(rows) for rows in anchors.values()) == 15,
                "Operating references do not preserve the reviewed work paths")
        self.by_work = {}
        for work, rows in anchors.items():
            paths = {}
            for span in rows:
                source = self.sources.get(span["id"])
                lower, upper = span["start"], span["end"]
                require(set(span) == {"id", "version", "start", "end", "quote"}
                        and source and span["version"] == source["version"] and span["id"] not in paths
                        and type(lower) is int and type(upper) is int
                        and 0 <= lower < upper <= len(source["text"])
                        and source["text"][lower:upper] == span["quote"],
                        "Operating reference span does not point to its sealed native version")
                paths[span["id"]] = span
            self.by_work[work] = paths
        require(set().union(*(set(paths) for paths in self.by_work.values())) == set(self.sources),
                "Operating reference lacks a reviewed work path")

    def read_native(self, database, ids):
        if not ids:
            return []
        found = list(database[self.collection].find({"_id": {"$in": sorted(ids)}}))
        require(len(found) == len(ids) and {row["_id"] for row in found} == set(ids),
                "A sealed operating reference is missing from native Confluence")
        results = []
        for raw in found:
            # BSON's canonical representation preserves the exact genesis field types.
            key = raw["_id"]
            expected = self.sources[key]
            version = row_version(canonical(json.loads(_canonical_bson(raw))))
            instant = datetime.fromisoformat(raw["timestamp"])
            if instant.utcoffset() is None:
                instant = instant.replace(tzinfo=SANTIAGO)
            materialized = {**expected, "version": version, "text": raw["title"] + "\n" + raw["content"],
                            "recorded_at": instant.isoformat(), "effective_at": instant.isoformat()}
            require(materialized == expected, f"Native operating reference differs from sealed version: {key}")
            results.append(materialized)
        return sorted(results, key=lambda row: row["id"])


class NativeCaseRecords:
    """Bind work retrieval and treatment night hooks to one native arm."""

    def __init__(self, arm, roster, schedule, *, database_name, night=None, verification_tag=None,
                 operating_references=None):
        require(arm in {"baseline", "relate_pass"} and (night is not None) == (arm == "relate_pass"),
                "Native retrieval and night runner must match the assigned arm")
        require(roster["calendar"] == schedule["dates"], "Native case records use a different employee calendar")
        match = DATABASE.fullmatch(database_name)
        valid_namespace = ("_verify_" not in database_name if verification_tag is None
                           else database_name.endswith(f"_verify_{verification_tag}_{arm}"))
        require(match is not None and match[1] == arm and valid_namespace,
                "Work search database is outside the active arm")
        self.arm, self.schedule, self.night = arm, schedule, night
        self.database_name = database_name
        self.roster = {row["name"]: row for row in roster["employees"]}
        self.owners = dict(schedule["work_owners"])
        self.entries = {row["id"]: row for row in schedule["disruptions"]}
        self.references = operating_references
        self.published_records = {key: normalized(row) for key, row in self.entries.items()}
        if self.references is not None:
            require(not set(self.entries) & set(self.references.sources),
                    "Operating reference collides with a frozen disruption ID")
            self.published_records.update(self.references.sources)
        self.grants = {work: {} for work in self.owners}
        for source in self.entries.values():
            for employee in source["audience"]:
                self.grants[source["case_id"]].setdefault(employee, []).append(source["id"])
        if self.references is not None:
            for work, people in self.grants.items():
                for name, ids in people.items():
                    ids.extend(key for key in self.references.by_work[work]
                               if name in self.references.sources[key]["audience"])
        self.journal = None
        if night is not None:
            require(night.schedule == schedule and night.arm.roster == roster,
                    "Native source, treatment graph and night research inputs differ")
            self.journal = PairedJournal(night.arm, self.grants)
            self.journal.initialize()

    def install(self, flow, scheduler, *, post_export_scope, after_source=None, on_open=None):
        require(callable(post_export_scope), "Native exports require a reviewed scheduler scope")

        def day_scope(simulation, day, date):
            require(simulation._mem._db.name == self.database_name, "Native schedule database differs from work search")
            return scheduler.day_scope(simulation, day, date, cutoff=self.schedule["cutoffs"][day - 1])

        def publish(simulation, entry):
            require(simulation._mem._db[DISRUPTIONS].find_one({"_id": entry["id"]}) == _native_record(entry),
                    "Native source was not durably recorded before publication")
            if self.night is not None:
                self.night.after_disruption(simulation, entry)
            if after_source is not None:
                after_source(simulation, entry)

        def before_day(simulation, day, date):
            if self.night is not None:
                self.night.before_day(simulation, day, date)
            if on_open is not None:
                on_open(simulation, day, date)

        return install_schedule(
            flow, native_schedule(self.schedule), after_disruption=publish, day_scope=day_scope,
            before_day=before_day,
            after_close=self.night.after_close if self.night else None, post_export_scope=post_export_scope,
        )

    def _scope(self, principal):
        require(isinstance(principal, Principal) and principal.kind == "employee"
                and principal.phase == "simulation", "Native work search requires an admitted employee session")
        member = self.roster.get(principal.name)
        require(member and principal.principal_id == member["agent"] and principal.owner == member["owner"]
                and principal.assignment == member["assignment"] and principal.team == member["team"]
                and member["from_day"] <= principal.day < member["until_day"]
                and 1 <= principal.day <= len(self.schedule["dates"]),
                "Employee and assignment differ from the approved work calendar")
        cutoff = aware(principal.cutoff, "Native case read cutoff")
        require(cutoff.astimezone(SANTIAGO).date().isoformat() == self.schedule["dates"][principal.day - 1]
                and cutoff <= stamp(self.schedule["cutoffs"][principal.day - 1]),
                "Native work search is outside the simulation cutoff")
        ids = self.grants.get(principal.work_id, {}).get(principal.name)
        require(ids is not None, "No work grant for this employee")
        # A visible named disruption opens the work for this participant.
        published = {key for key in ids if key in self.entries and stamp(self.entries[key]["recorded_at"]) <= cutoff}
        if published and self.references is not None:
            published.update(key for key in ids if key in self.references.sources
                             and stamp(self.published_records[key]["recorded_at"]) <= cutoff
                             and stamp(self.published_records[key]["effective_at"]) <= cutoff)
        return published

    def source_rows(self, database, principal):
        """Return the matched source set with full original versions and digests."""
        expected = self._scope(principal)
        require(database.name == self.database_name,
                "Work search database is outside the active arm")
        if self.night is None:
            disruptions = expected & self.entries.keys()
            found = list(database[DISRUPTIONS].find({"_id": {"$in": sorted(disruptions)}}))
            require({row["_id"] for row in found} == disruptions and len(found) == len(disruptions)
                    and all(row == _native_record(self.entries[row["_id"]]) for row in found),
                    "Baseline source versions or permissions differ from the native work witnesses")
            raw = [normalized(self.entries[row["_id"]]) for row in found]
            if self.references is not None:
                raw.extend(self.references.read_native(database, expected - disruptions))
            rows = [self.project(row) for row in raw]
        else:
            graph_arm = self.night.arm
            with graph_arm.graph() as graph:
                identity = graph_arm._identity(graph, principal.name, principal.cutoff.isoformat())
                require(identity["assignment_id"] == principal.assignment, "Relate assignment differs from PBC")
                rows = graph_arm._eligible(graph, principal.name, principal.cutoff.isoformat(), expected)
            require({row["id"] for row in rows} == expected and len(rows) == len(expected)
                    and all(row == self.project(self.published_records[row["id"]]) for row in rows),
                    "Relate versions differ from the expected work witnesses")
        return sorted(rows, key=lambda row: row["id"])

    @staticmethod
    def project(row):
        return {key: value for key, value in row.items() if key != "audience"} | {
            "sha256": digest({**row, "audience": sorted(row["audience"])})}

    def seed_operating_references(self, database, backend):
        require(self.references is not None and database.name == self.database_name,
                "Operating reference intake is outside the admitted native arm")
        rows = self.references.read_native(database, set(self.references.sources))
        if self.night is None:
            backend.ingest(rows)
        else:
            self.night.arm.ingest(rows)
        return {row["id"]: self.project(row)["sha256"] for row in rows}

    def search(self, database, principal, *, query="", limit=8):
        """Return only the known versions available to the named work session."""
        require(type(query) is str and len(query) <= 500 and type(limit) is int and 1 <= limit <= 20,
                "Invalid native search arguments")
        rows = self.source_rows(database, principal)
        terms = set(re.findall(r"\w+", query.casefold()))
        results = []
        for row in rows:
            tokens = set(re.findall(r"\w+", (row["id"] + " " + row["text"]).casefold()))
            relevance = len(terms & tokens)
            if relevance or not terms:
                results.append((relevance, {key: row[key] for key in (
                    "id", "version", "channel", "text", "source_locator", "recorded_at", "effective_at")}))
        results.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        return [row for _, row in results[:limit]]

    def bind_journal(self, principal):
        visible = self._scope(principal)
        require(self.references is None or visible, "Work lacks a visible originating disruption")
        require(self.journal is not None, "Journal is outside this arm")
        return self.journal.bind(principal.name, principal.cutoff.isoformat(), principal.work_id,
                                 session_id=principal.session_id)

    def prior_reviews(self, principal):
        self._scope(principal)
        if self.night is None:
            return []
        return self.night.prior_reviews(principal.name, principal.cutoff.isoformat(), case_id=principal.work_id)


class NativeCaseBackend:
    """Give the case controller native search and a verified journal citation path."""

    def __init__(self, journal, records, restore, database):
        self.journal, self.mode = journal, journal.mode
        self.records, self.restore, self.database = records, restore, database
        require(self.mode == records.arm and records.references is not None,
                "Native operating reference backend differs from the admitted arm")

    def bind(self, name, cutoff, work, *, session_id):
        bound = self.journal.bind(name, cutoff, work, session_id=session_id)
        self.context(bound)
        return VerifiedCitationSession(bound, self)

    def context(self, bound):
        identity = self.journal.identity(bound)
        boot = self.restore(bound_agent_id=identity["agent_id"], simulation_day=identity["day"],
                            session_id=bound.session_id)
        require(boot["relationship"] == "REPRESENTS" and boot["session_id"] == bound.session_id
                and all(boot["identity"][key] == value for key, value in identity.items()),
                "Native case session identity differs from PBC")
        person = self.records.roster[bound.principal]
        principal = Principal("case:work", "employee", bound.principal, identity["agent_id"], identity["owner_id"],
                              bound.assignment, person["team"], bound.work, identity["day"], "simulation",
                              datetime.fromisoformat(bound.cutoff), bound.session_id)
        require(self.records._scope(principal), "Work lacks a visible originating disruption")
        return identity, principal

    def identity(self, bound):
        return self.context(bound)[0]

    def source_refs(self, bound):
        from case_sessions import source_references

        return source_references(self.rows(bound))

    def rows(self, bound):
        return self.records.source_rows(self.database, self.context(bound)[1])

    def search(self, bound, query):
        from case_sessions import results_for_query

        _, principal = self.context(bound)
        records = self.records.source_rows(self.database, principal)
        # Keep the existing graph reviewer and preserve its exact span authorization.
        reviews = []
        if self.mode == "relate_pass":
            graph = self.records.night.arm
            eligible = {(row["id"], row["version"], row["sha256"]) for row in records}
            reviews = [item for item in graph.read_reviews(bound.principal, bound.cutoff, case_id=bound.work)
                       if all((span["source_id"], span["version"], span["sha256"]) in eligible
                              for span in item["spans"])]
        return results_for_query(records, query, reviews)


class VerifiedCitationSession:
    """Use the arm journal only after checking any cited native source version."""

    def __init__(self, bound, backend):
        self.bound, self.backend = bound, backend

    def __getattr__(self, name):
        return getattr(self.bound, name)

    def _check(self, evidence):
        if (not isinstance(evidence, dict) or set(evidence) != {"id", "version"}
                or type(evidence["version"]) not in (int, str)):
            raise TreatmentDenied("Cite an exact admitted native source ID and version")
        matching = [row for row in self.backend.rows(self.bound)
                    if row["id"] == evidence["id"] and type(row["version"]) is type(evidence["version"])
                    and row["version"] == evidence["version"]]
        if len(matching) != 1:
            raise TreatmentDenied("Citation is outside the native work source versions at this cutoff")

    def observe(self, action_id, subject, evidence, text):
        self._check(evidence)
        return self.bound.observe(action_id, subject, evidence, text)

    def request(self, action_id, evidence, text):
        self._check(evidence)
        return self.bound.request(action_id, evidence, text)

    def reply(self, request_id, action_id, evidence, text):
        self._check(evidence)
        return self.bound.reply(request_id, action_id, evidence, text)
