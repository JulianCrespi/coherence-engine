"""Use an isolated Relate store for the paired Aster Harbor treatment."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import relate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aster-harbor-pbc"))
from agent_bootstrap import BootstrapDenied, Startup, build

SANTIAGO = ZoneInfo("America/Santiago")
CHANNELS = frozenset({
    "meeting", "zoom", "slack", "email", "confluence", "jira", "document", "git",
    "crm", "salesforce", "zendesk", "datadog", "invoices", "nps", "native_event",
})
SOURCE_FIELDS = frozenset({
    "id", "version", "channel", "text", "effective_at", "recorded_at", "audience",
    "source_locator",
})


class TreatmentDenied(ValueError):
    """A source, work scope, candidate, or clock violates the frozen contract."""


class UnsupportedCandidate(TreatmentDenied):
    """An attributable proposal lacks the evidence to become a candidate."""


@dataclass(frozen=True)
class RejectedReview:
    """A model response that did not parse as a scoped review."""

    reason: str


def require(condition, message):
    if not condition:
        raise TreatmentDenied(message)


def stamp(value):
    require(isinstance(value, str), "Time must be an ISO timestamp with an offset")
    try:
        instant = datetime.fromisoformat(value)
    except ValueError as error:
        raise TreatmentDenied("Time must be an ISO timestamp with an offset") from error
    require(instant.utcoffset() is not None, "Time must include an offset")
    return instant


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def digest(value):
    return sha256(encode(value).encode("utf-8")).hexdigest()


def text_value(value, field, maximum=1500):
    require(isinstance(value, str) and bool(value.strip()) and len(value) <= maximum,
            f"Invalid {field}")
    return value


def review_unknowns(proposed):
    if "unknowns" not in proposed:
        return {}
    unknowns = proposed["unknowns"]
    require(isinstance(unknowns, list) and len(unknowns) <= 20, "Invalid review unknowns")
    return {"unknowns": [text_value(item, "review unknown") for item in unknowns]}


def no_change_review(proposed):
    require(isinstance(proposed, dict) and {"disposition", "note"} <= set(proposed)
            <= {"disposition", "note", "unknowns"} and proposed["disposition"] == "no_change",
            "No-change cannot carry findings or authority")
    return {"disposition": "no_change", "note": text_value(proposed["note"], "review note"),
            **review_unknowns(proposed)}


@contextmanager
def changes(graph):
    """Commit a batch together with its receipt and evidence edges."""
    graph.autocommit = False
    try:
        yield
        graph.commit()
    except BaseException:
        graph.rollback()
        raise
    finally:
        graph.autocommit = True


class RelateArm:
    """Project trusted source versions and retain day-close proposals by work scope."""

    def __init__(self, path, roster, *, case_owners):
        self.path = Path(path).absolute()
        require(self.path.suffix == ".rl" and not self.path.is_symlink(),
                "Use a dedicated local .rl treatment file")
        require(roster["company"] == "Aster Harbor Instruments",
                "Treatment roster must represent fictional Aster Harbor")
        self.roster = json.loads(encode(roster))
        calendar = self.roster["calendar"]
        require(len(calendar) == 20 and calendar == sorted(set(calendar)),
                "Treatment requires the frozen 20-day calendar")
        employees = self.roster["employees"]
        self.agent_ids = {employee["name"]: employee["agent"] for employee in employees}
        require(len(self.agent_ids) == len(employees), "Roster has duplicate employee names")
        require(isinstance(case_owners, dict)
                and all(isinstance(key, str) and key.strip() and value in self.agent_ids
                        for key, value in case_owners.items()),
                "Work owners must come from the trusted roster")
        self.case_owners = dict(case_owners)
        self.contract = digest([self.roster, self.case_owners])

    def initialize(self):
        require(not self.path.exists(), "Treatment graph already exists")
        with TemporaryDirectory(dir=self.path.parent, prefix=".relate-init-") as tmp:
            staged = Path(tmp) / "work.rl"
            build(self.roster, staged)
            with relate.connect(str(staged)) as graph:
                for label in ("PairedSource", "PairedSourceVersion", "PairedNight", "PairedCandidate"):
                    graph.execute(
                        f"CREATE CONSTRAINT unique_{label} FOR (n:{label}) REQUIRE n.id IS UNIQUE"
                    ).consume()
                graph.execute(
                    "CREATE (:PairedRelateArm {contract:$contract})", {"contract": self.contract},
                ).consume()
            self.path.hardlink_to(staged)

    @contextmanager
    def graph(self, *, read_only=True):
        require(self.path.is_file() and not self.path.is_symlink(), "Treatment graph is unavailable")
        with relate.connect(str(self.path), read_only=read_only) as graph:
            marker = graph.execute("MATCH (a:PairedRelateArm) RETURN a.contract AS contract").fetchall()
            require(len(marker) == 1 and marker[0]["contract"] == self.contract,
                    "Graph does not match the frozen Aster Harbor treatment")
            yield graph

    @contextmanager
    def writer(self):
        with self.graph():
            pass
        lock = self.path.with_suffix(".writer.lock")
        with lock.open("a") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            yield

    def _identity(self, graph, principal, cutoff):
        require(isinstance(principal, str) and principal in self.agent_ids, "Unknown employee")
        day = stamp(cutoff).astimezone(SANTIAGO).date().isoformat()
        require(day in self.roster["calendar"], "Cutoff is outside the frozen business dates")
        try:
            return Startup(graph).restore(
                bound_agent_id=self.agent_ids[principal],
                simulation_day=self.roster["calendar"].index(day) + 1,
                session_id=f"paired-relate:{cutoff}",
            )["identity"]
        except BootstrapDenied as error:
            raise TreatmentDenied("Employee assignment is unavailable at cutoff") from error

    def _validate_source(self, row):
        require(isinstance(row, dict) and set(row) == SOURCE_FIELDS, "Invalid source record shape")
        text_value(row["id"], "source ID", 200)
        version = row["version"]
        require((type(version) is int and version > 0)
                or (isinstance(version, str) and 0 < len(version.strip()) <= 200),
                "Source requires a nonempty version")
        require(isinstance(row["channel"], str) and row["channel"] in CHANNELS,
                "Source channel is outside the treatment capture policy")
        text_value(row["text"], "source text", 100_000)
        text_value(row["source_locator"], "source locator", 1000)
        audience = row["audience"]
        require(isinstance(audience, list) and audience
                and all(isinstance(name, str) and name in self.agent_ids for name in audience)
                and len(set(audience)) == len(audience), "Source audience must be explicit and known")
        stamp(row["effective_at"])
        stamp(row["recorded_at"])
        return {**row, "audience": sorted(audience)}

    def ingest(self, records):
        """Validate all versions before writing and reject a changed version."""
        validated = [self._validate_source(row) for row in records]
        keys = [digest([row["id"], row["version"]]) for row in validated]
        require(len(keys) == len(set(keys)), "Duplicate versions in one source batch")
        added = 0
        with self.writer(), self.graph(read_only=False) as graph, changes(graph):
            for key, row in zip(keys, validated, strict=True):
                source_hash = digest(row)
                existing = graph.execute(
                    "MATCH (v:PairedSourceVersion {id:$key}) "
                    "OPTIONAL MATCH (v)-[:VISIBLE_TO]->(p:Employee) "
                    "RETURN v.digest AS digest, collect(p.name) AS audience",
                    {"key": key},
                ).fetchall()
                if existing:
                    require(len(existing) == 1 and existing[0]["digest"] == source_hash,
                            "An existing source version has different content or permission")
                    require(sorted(existing[0]["audience"]) == row["audience"],
                            "Native grant paths differ from the admitted version")
                    continue
                grant_rows = graph.execute(
                    "MERGE (r:PairedSource {id:$record}) "
                    "CREATE (r)-[:HAS_VERSION]->(v:PairedSourceVersion {id:$key, "
                    "payload:$payload, digest:$digest}) "
                    "WITH v UNWIND $audience AS name MATCH (p:Employee {name:name}) "
                    "CREATE (v)-[:VISIBLE_TO]->(p) RETURN count(p) AS grants",
                    {"record": row["id"], "key": key, "payload": encode(row),
                     "digest": source_hash, "audience": row["audience"]},
                ).fetchall()
                require(len(grant_rows) == 1 and grant_rows[0]["grants"] == len(row["audience"]),
                        "Native grant paths differ from the admitted version")
                added += 1
        return {"added": added, "unchanged": len(validated) - added}

    def _eligible(self, graph, principal, cutoff, source_ids=None, *, known_by=None):
        """Read versions after the caller restores the current assignment."""
        latest = stamp(cutoff if known_by is None else known_by)
        require(latest <= stamp(cutoff), "Record cutoff exceeds the current assignment clock")
        rows = graph.execute(
            "MATCH (:PairedSource)-[:HAS_VERSION]->(v:PairedSourceVersion)"
            "-[:VISIBLE_TO]->(:Employee {name:$principal}) "
            "RETURN v.payload AS payload, v.digest AS digest",
            {"principal": principal},
        ).fetchall()
        visible = []
        for row in rows:
            source = json.loads(row["payload"])
            require(digest(source) == row["digest"] and principal in source["audience"],
                    "Source readback disagrees with its digest or grant")
            if stamp(source["recorded_at"]) > latest or stamp(source["effective_at"]) > latest:
                continue
            if source_ids is not None and source["id"] not in source_ids:
                continue
            record = {key: value for key, value in source.items() if key != "audience"}
            visible.append({**record, "sha256": row["digest"]})
        return sorted(visible, key=lambda row: (row["id"], str(row["version"])))

    def read(self, principal, cutoff, *, query="", limit=8, known_by=None):
        require(type(limit) is int and 1 <= limit <= 100, "Invalid evidence query limit")
        require(isinstance(query, str) and len(query) <= 1500, "Invalid evidence query")
        with self.graph() as graph:
            self._identity(graph, principal, cutoff)
            records = self._eligible(graph, principal, cutoff, known_by=known_by)
        if not query:
            return records[:limit]
        terms = set(re.findall(r"\w+", query.casefold()))
        scored = []
        for row in records:
            record_terms = set(re.findall(r"\w+", (row["id"] + " " + row["text"]).casefold()))
            overlap = len(terms & record_terms)
            if overlap:
                scored.append((overlap, row))
        scored.sort(key=lambda pair: -pair[0])
        return [row for _, row in scored[:limit]]

    def read_reviews(self, principal, cutoff, *, case_id=None, known_by=None):
        """Read only candidates the current assignment can still use."""
        with self.graph() as graph:
            identity = self._identity(graph, principal, cutoff)
            visible = self._eligible(graph, principal, cutoff, known_by=known_by)
            witnesses = {(row["id"], row["version"], row["sha256"]) for row in visible}
            rows = graph.execute(
                "MATCH (:Employee {name:$principal})-[:OWNS_CANDIDATE]->(n:PairedCandidate) "
                "OPTIONAL MATCH (n)-[:EVIDENCED_BY]->(v:PairedSourceVersion) "
                "RETURN n.payload AS payload, collect(v.digest) AS witnesses",
                {"principal": principal},
            ).fetchall()
        current = stamp(cutoff if known_by is None else known_by)
        results = []
        for row in rows:
            item = json.loads(row["payload"])
            if case_id is not None and item["work"] != case_id:
                continue
            if self.case_owners.get(item["work"]) != principal:
                continue
            if stamp(item["cutoff"]) > current or item["assignment"] != identity["assignment_id"]:
                continue
            if all((span["source_id"], span["version"], span["sha256"]) in witnesses
                   for span in item["spans"]):
                require(sorted(row["witnesses"]) == sorted(span["sha256"] for span in item["spans"]),
                        "Candidate source edges do not match the recorded spans")
                results.append(item)
        return sorted(results, key=lambda item: (stamp(item["cutoff"]), item["id"]))

    def _packets(self, graph, cutoff, scopes):
        packets = []
        seen = set()
        for scope in scopes:
            require(isinstance(scope, dict) and set(scope) == {"case_id", "principal", "source_ids"},
                    "Invalid simulated work scope")
            case, owner, requested = scope["case_id"], scope["principal"], scope["source_ids"]
            text_value(case, "work key", 200)
            text_value(owner, "employee name", 200)
            require(case not in seen and self.case_owners.get(case) == owner,
                    "Duplicate or unauthorized work scope")
            require(isinstance(requested, list) and requested
                    and all(isinstance(source, str) and source.strip() for source in requested)
                    and len(set(requested)) == len(requested), "Scope requires explicit source IDs")
            identity = self._identity(graph, owner, cutoff)
            records = self._eligible(graph, owner, cutoff, requested)
            require({row["id"] for row in records} == set(requested),
                    "Scope includes inaccessible, unknown, or future evidence")
            seen.add(case)
            packets.append({"work": case, "principal": owner, "assignment": identity["assignment_id"],
                            "role": identity["role"], "cutoff": cutoff, "records": records})
        return sorted(packets, key=lambda packet: packet["work"])

    def _candidate(self, packet, proposed):
        require(isinstance(proposed, dict), "Day-close callback must return a disposition")
        disposition = proposed.get("disposition")
        if disposition == "no_change":
            return {**no_change_review(proposed), "spans": []}
        fields = {"disposition", "raw_term", "note", "spans"}
        require(disposition == "candidate" and fields <= set(proposed) <= fields | {"domain", "unknowns"},
                "Day-close callback may only propose a candidate or no change")
        term = text_value(proposed["raw_term"], "raw term", 100)
        left = r"(?<!\w)" if re.match(r"\w", term[0]) else ""
        right = r"(?!\w)" if re.match(r"\w", term[-1]) else ""
        term_pattern = re.compile(left + re.escape(term) + right, re.IGNORECASE)
        raw_spans = proposed["spans"]
        require(isinstance(raw_spans, list) and len(raw_spans) <= 20, "Invalid candidate span list")
        extra = {}
        if "domain" in proposed:
            extra["domain"] = text_value(proposed["domain"], "interpretation domain", 200)
        extra.update(review_unknowns(proposed))
        records = {(row["id"], row["version"]): row for row in packet["records"]}
        matches = {key: tuple(term_pattern.finditer(row["text"])) for key, row in records.items()}
        relevant = {key for key, hits in matches.items() if hits}
        spans, ranges = [], {}
        witness_fields = {"source_id", "version", "quote", "meaning"}
        for proposed_span in raw_spans:
            require(isinstance(proposed_span, dict)
                    and witness_fields <= set(proposed_span) <= witness_fields | {"start"},
                    "Invalid candidate witness")
            source_id = text_value(proposed_span["source_id"], "witness source ID", 200)
            version = proposed_span["version"]
            require(type(version) in {str, int}, "Invalid witness version")
            key = (source_id, version)
            require(key in records, "Unadmitted witness source version")
            row = records[key]
            quote = text_value(proposed_span["quote"], "source quote")
            meaning = text_value(proposed_span["meaning"], "candidate meaning")
            start = proposed_span.get("start", row["text"].find(quote))
            require(type(start) is int and start >= 0 and row["text"][start:start + len(quote)] == quote,
                    "Verbatim quote must occur at the supplied range in the cited source version")
            end = start + len(quote)
            anchored = any(start <= match.start() and match.end() <= end for match in matches[key])
            ranges.setdefault(key, []).append((start, end, anchored))
            spans.append({**proposed_span, "start": start, "end": start + len(quote),
                          "meaning": meaning, "sha256": row["sha256"],
                          "effective_at": row["effective_at"], "recorded_at": row["recorded_at"],
                          "channel": row["channel"], "source_locator": row["source_locator"]})
        note = text_value(proposed["note"], "review note")
        if len({span["meaning"].casefold().strip() for span in spans}) < 2:
            raise UnsupportedCandidate("Candidate must retain two sourced competing meanings")
        if set(ranges) != relevant:
            raise UnsupportedCandidate("Candidate omitted a visible version or cited one without the raw term")
        for key, witnessed in ranges.items():
            source = records[key]["text"]
            ordered = sorted(witnessed)
            if any(first[1] > second[0] for first, second in zip(ordered, ordered[1:])):
                raise UnsupportedCandidate("Repeated or overlapping ranges do not establish separate meanings")
            for start, end, anchored in ordered:
                if not anchored and not any(
                    other_anchored and not re.search(r"[.!?\n]", source[min(end, other_end) - 1:max(start, other_start)])
                    for other_start, other_end, other_anchored in ordered
                ):
                    raise UnsupportedCandidate("A quote without the term needs a distinct anchor in the same sentence")
        return {"disposition": disposition, "raw_term": term,
                "note": note, "spans": spans, **extra}

    def review_disposition(self, packet, proposed, *, record_unsupported=False):
        try:
            if isinstance(proposed, RejectedReview):
                raise UnsupportedCandidate(proposed.reason)
            return self._candidate(packet, proposed)
        except TreatmentDenied as error:
            if not record_unsupported:
                raise
            return {"disposition": "denied", "note": str(error), "spans": []}

    def _receipt(self, graph, key):
        rows = graph.execute(
            "MATCH (n:PairedNight {id:$key}) RETURN n.payload AS payload", {"key": key},
        ).fetchall()
        require(len(rows) <= 1, "Duplicate day-close receipts")
        return json.loads(rows[0]["payload"]) if rows else None

    def day_close(self, day, cutoff, scopes, adjudicate, *, record_unsupported=False):
        """Run one cutoff-bound review and verify the result through a fresh reader."""
        date = stamp(cutoff).astimezone(SANTIAGO).date().isoformat()
        require(type(day) is int and 1 <= day <= 20 and self.roster["calendar"][day - 1] == date,
                "Night slot does not match the business calendar")
        require(isinstance(scopes, list) and callable(adjudicate), "Nightly review requires declared scopes")
        key = str(day)
        with self.writer():
            with self.graph() as graph:
                packets = self._packets(graph, cutoff, scopes)
                existing = self._receipt(graph, key)
            before = digest(packets)
            if existing:
                require(existing["before_sha256"] == before and existing["cutoff"] == cutoff,
                        "Night slot already ran against another scope or cutoff")
                return self._verify(key, cutoff, scopes, existing, repeat=True)
            decisions = []
            for packet in packets:
                disposition = self.review_disposition(
                    packet, adjudicate(json.loads(encode(packet))), record_unsupported=record_unsupported,
                )
                metadata = {name: value for name, value in packet.items() if name != "records"}
                item = {**metadata, **disposition, "authority": (
                    "candidate_only" if disposition["disposition"] == "candidate" else "none"
                ),
                        "id": "review:" + digest([day, packet["work"]]), "version": 1}
                decisions.append(item)
            receipt = {"day": day, "cutoff": cutoff, "before_sha256": before,
                       "after_sha256": before,
                       "evidence": [{"work": packet["work"], "assignment": packet["assignment"],
                                     "records": [{key: row[key] for key in (
                                         "id", "version", "sha256", "recorded_at", "effective_at",
                                         "source_locator",
                                     )} for row in packet["records"]]}
                                    for packet in packets],
                       "dispositions": decisions}
            with self.graph(read_only=False) as graph, changes(graph):
                require(self._receipt(graph, key) is None, "Night slot already exists")
                graph.execute(
                    "CREATE (:PairedNight {id:$key, payload:$payload})",
                    {"key": key, "payload": encode(receipt)},
                ).consume()
                for decision in decisions:
                    if decision["disposition"] != "candidate":
                        continue
                    graph.execute(
                        "MATCH (p:Employee {name:$principal}), (n:PairedNight {id:$key}) "
                        "CREATE (p)-[:OWNS_CANDIDATE]->(c:PairedCandidate {id:$id, payload:$payload}), "
                        "(n)-[:PROPOSED]->(c) "
                        "WITH c UNWIND $witnesses AS witness "
                        "MATCH (v:PairedSourceVersion {id:witness}) CREATE (c)-[:EVIDENCED_BY]->(v)",
                        {"principal": decision["principal"], "key": key, "id": decision["id"],
                         "payload": encode(decision),
                         "witnesses": [digest([span["source_id"], span["version"]])
                                       for span in decision["spans"]]},
                    ).consume()
            return self._verify(key, cutoff, scopes, receipt, repeat=False)

    def _verify(self, key, cutoff, scopes, receipt, *, repeat):
        with self.graph() as graph:
            after = digest(self._packets(graph, cutoff, scopes))
            require(after == receipt["before_sha256"] and self._receipt(graph, key) == receipt,
                    "Independent Relate reader did not recover the same evidence and receipt")
            candidates = [item for item in receipt["dispositions"] if item["disposition"] == "candidate"]
            published = graph.execute(
                "MATCH (:PairedNight {id:$key})-[:PROPOSED]->(c:PairedCandidate) RETURN c.id AS id",
                {"key": key},
            ).fetchall()
            require(sorted(item["id"] for item in published) == sorted(item["id"] for item in candidates),
                    "Native night changed the candidate population")
            for candidate in candidates:
                edges = graph.execute(
                    "MATCH (:PairedNight {id:$key})-[:PROPOSED]->(c:PairedCandidate {id:$id}), "
                    "(c)<-[:OWNS_CANDIDATE]-(:Employee {name:$principal}), "
                    "(c)-[:EVIDENCED_BY]->(v:PairedSourceVersion) "
                    "RETURN c.payload AS payload, v.digest AS witness",
                    {"key": key, "id": candidate["id"], "principal": candidate["principal"]},
                ).fetchall()
                require(all(json.loads(row["payload"]) == candidate for row in edges)
                        and sorted(row["witness"] for row in edges)
                        == sorted(span["sha256"] for span in candidate["spans"]),
                        "Independent Relate reader did not recover candidate source edges")
        return {**receipt, "after_sha256": after, "native_readback": True, "idempotent_retry": repeat}
