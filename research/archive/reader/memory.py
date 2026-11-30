"""Read-only Aster Harbor evidence retrieval and neighborhood operations."""

from collections import Counter, defaultdict, deque
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from publication import HERE, active_generation, read_json

WORDS = re.compile(r"[\w-]+")
DISPLAY_LOW = {"Evidence", "Observation", "Day", "Month", "Year", "TelemetryRecord",
               "SlackExport", "WeightMeasurement", "SimulationDay", "Checkpoint", "SnapshotCollection"}
SUBJECT_LINKS = {"HAS_OBSERVATION", "PART_OF", "MENTIONS_CONCEPT", "MENTIONS_ACCOUNT",
                 "REFERS_TO_RECORD", "TRANSCRIBED_AS", "AUTHORED", "REFERENCES_ARTIFACT",
                 "TRANSFERRED_FROM", "TRANSFERRED_TO", "HAS_EXPORTED_REPRESENTATION"}
CLUTTER = {"EVIDENCED_BY", "RECORDED_ON", "OCCURRED_ON", "EXPORTED_AS", "EXPORTED_IN",
           "MEASURED_AT", "PART_OF_MONTH", "PART_OF_YEAR", "ASSIGNED_TO_DAY"}


def terms(value):
    return set(WORDS.findall(value.casefold())) - {"the", "a", "to", "in", "what", "of", "on", "is", "for", "did", "how"}


def load(name):
    return json.loads((HERE / name).read_text())


@lru_cache(maxsize=1)
def instance():
    return Memory()


def operator_instance():
    directory = active_generation()
    return _published_memory(directory) if directory else instance()


@lru_cache(maxsize=2)
def _published_memory(directory):
    return Memory(read_json(directory / "patch.json"), generation=directory.name)


class Memory:
    def __init__(self, patch=None, *, generation=None):
        self.generation = generation
        payload = load("graph.json")
        self.dates = payload["dates"]
        self.base_sha256 = sha256((HERE / "graph.json").read_bytes()).hexdigest()
        pulses = load("pulse-replay.json")
        if pulses["graph_sha256"] != self.base_sha256:
            raise ValueError("Pulse replay belongs to a different graph")
        self.nodes = {n["id"]: n for n in payload["nodes"] + pulses["nodes"]}
        self.edges = payload["edges"] + pulses["edges"]
        if patch is not None:
            if patch["graph_sha256"] != self.base_sha256:
                raise ValueError("Operator patch belongs to a different graph")
            removed = set(patch["remove"])
            self.edges = [edge for edge in self.edges if edge["id"] not in removed] + patch["add"]
        self.date_modeled_relationships()
        self.adj = defaultdict(list)
        self.parent = {}
        for edge in self.edges:
            self.adj[edge["source"]].append((edge["target"], edge))
            self.adj[edge["target"]].append((edge["source"], edge))
            if edge["kind"] == "HAS_OBSERVATION":
                self.parent[edge["target"]] = edge["source"]
        self.search_rows = [
            (key, terms(n["name"] + " " + str(n.get("native_id", "")) + " " + n.get("text", "")))
            for key, n in self.nodes.items()
            if n.get("text") and n.get("visibility") == "corpus"
            and n.get("status") != "export_snapshot"
            and ("datadog/metrics" not in key.casefold())
        ]

    def date_modeled_relationships(self):
        """Use the first present measurement as the birth date of each modeled tie."""
        first_day = {}
        for edge in self.edges:
            if edge["kind"] != "HAS_MEASUREMENT":
                continue
            measurement = self.nodes[edge["target"]]
            if measurement["status"] == "present":
                key = edge["source"]
                day = measurement["day"]
                first_day[key] = min(day, first_day.get(key, day))
        for key, node in self.nodes.items():
            if node["kind"] == "ModeledRelationship":
                self.nodes[key] = {**node, "day": first_day[key]}
        self.edges = [
            {**edge, "day": first_day[edge["source"]]}
            if edge["kind"] == "HAS_ENDPOINT" and edge["source"] in first_day else edge
            for edge in self.edges
        ]

    def visible(self, node, day, audience):
        if node["day"] > day:
            return False
        if audience == "operator":
            return True
        if node.get("visibility") != "corpus":
            return False
        recorded = str(node.get("recorded_at") or "")[:10]
        return bool(recorded and recorded <= self.dates[day - 1])

    def observation(self, key, day=20):
        node = self.nodes.get(key)
        if not node or node.get("status") == "export_snapshot" or not node.get("text") or not self.visible(node, day, "corpus"):
            return None
        links = [e for _, e in self.adj[key] if e["kind"] == "EVIDENCED_BY"]
        if len(links) != 1:
            return None
        witness = self.nodes[links[0]["target"]]
        subject = self.nodes.get(self.parent.get(key))
        if (witness.get("visibility") != "corpus" or witness["day"] > day
                or not subject or not self.visible(subject, day, "corpus")):
            return None
        return {**node, "subject": subject["id"], "witness": witness}

    def subjects(self, day, kind="", query="", change="all", limit=100):
        pool = []
        for key, n in self.nodes.items():
            if n["day"] > day or (change == "new" and n["day"] != day):
                continue
            if kind and n["kind"] != kind:
                continue
            if not kind and not query and n["kind"] in DISPLAY_LOW:
                continue
            if query and query.casefold() not in (n["name"] + " " + n.get("native_id", "") + " " + key).casefold():
                continue
            score = (n["day"] == day, n["kind"] not in DISPLAY_LOW, n["day"], key)
            pool.append((score, n))
        pool.sort(reverse=True, key=lambda pair: pair[0])
        return {"total": len(pool), "nodes": [n for _, n in pool[:limit]]}

    def neighborhood(self, key, day, depth=1, limit=55, audience="operator"):
        start = self.nodes.get(key)
        if not start or not self.visible(start, day, audience):
            return {"nodes": [], "edges": []}
        chosen = {key: start}
        selected = {}
        queue = deque([(key, 0)])
        while queue:
            current, distance = queue.popleft()
            if distance >= depth:
                continue
            links = sorted(self.adj[current], key=lambda pair: (
                pair[1]["kind"] in CLUTTER, self.nodes[pair[0]]["kind"] in DISPLAY_LOW,
                -pair[1]["day"], pair[0]))
            for neighbor, edge in links:
                if edge["day"] > day or not self.visible(self.nodes[neighbor], day, audience):
                    continue
                if neighbor not in chosen:
                    if len(chosen) >= limit:
                        continue
                    chosen[neighbor] = self.nodes[neighbor]
                    queue.append((neighbor, distance + 1))
                selected[edge["id"]] = edge
        return {"nodes": list(chosen.values()), "edges": list(selected.values())}

    def lexical(self, query, day=20, limit=10):
        tokens = terms(query)
        if not tokens:
            return []
        allowed = [(key, wordset) for key, wordset in self.search_rows
                   if self.observation(key, day)]
        weighted = Counter(t for _, these in allowed for t in (these & tokens))
        ranked = []
        for key, row_terms in allowed:
            matched = row_terms & tokens
            if matched:
                score = sum(1 / (1 + weighted[t]) ** 0.5 for t in matched)
                ranked.append((score, key))
        ranked.sort(reverse=True)
        return [self.observation(key, day) for _, key in ranked[:limit]
                if self.observation(key, day)]

    def exact_record_evidence(self, query, day):
        """Return a witnessed passage for each eligible identifier the query names."""
        identifiers = dict.fromkeys(re.findall(r"\b[A-Za-z]+(?:-[A-Za-z]+)*-\d+\b", query.casefold()))
        if not identifiers:
            return []
        subjects = {}
        for key, node in self.nodes.items():
            native = str(node.get("native_id") or "").casefold()
            if native in identifiers and self.visible(node, day, "corpus"):
                subjects.setdefault(native, []).append(key)
        anchored = []
        for identifier in identifiers:
            records = subjects.get(identifier, [])
            if len(records) != 1:
                continue
            passages = [self.observation(neighbor, day) for neighbor, edge in self.adj[records[0]]
                        if edge["kind"] == "HAS_OBSERVATION" and edge["day"] <= day]
            eligible = [p for p in passages if p]
            if eligible:
                chosen = min(eligible, key=lambda p: (
                    p.get("selector") != "/description", p["recorded_at"], p["id"]))
                anchored.append(chosen["id"])
        return anchored

    def local_search(self, query, day=20, limit=10, semantic_ids=()):
        ranked = defaultdict(float)
        for i, h in enumerate(self.lexical(query, day, limit * 2), 1):
            ranked[h["id"]] += 1 / (20 + i)
        eligible_semantic = (key for key in semantic_ids if self.observation(key, day))
        for i, key in enumerate(eligible_semantic, 1):
            ranked[key] += 1 / (20 + i)
        anchors = self.exact_record_evidence(query, day)
        combined = sorted(ranked, key=lambda k: (-ranked[k], k))
        keys = list(dict.fromkeys(anchors + combined))
        output = []
        for key in keys[:limit]:
            evidence = self.observation(key, day)
            about = evidence["subject"]
            edges = [rel for neighbor, rel in self.adj[key] + self.adj[about]
                     if rel["kind"] in SUBJECT_LINKS and rel["day"] <= day
                     and self.visible(self.nodes[neighbor], day, "corpus")]
            output.append({"score": ranked[key], "evidence": evidence,
                           "subject": self.nodes[about], "relations": edges[:10],
                           "exact_record_match": key in anchors})
        return output

    def global_search(self, query, day=20, limit=5):
        if day < 20:
            # Full-run membership itself contains future structure.
            return {"status": "unavailable", "reason": "Communities were fit on the full run. Use local search for earlier days."}
        index = load("communities.json")
        if index["graph_sha256"] != self.base_sha256:
            raise ValueError("Community index belongs to a different graph")
        terms_requested = terms(query)
        hits = []
        for group in index["groups"]:
            matches = []
            for key in group["passages"]:
                n = self.nodes[key]
                if not self.visible(n, day, "corpus"):
                    continue
                score = len(terms_requested & terms(n["text"]))
                if score:
                    if self.observation(key, day):
                        matches.append((score, key))
            if matches:
                matches.sort(reverse=True)
                hits.append({"community": group["id"], "terms": group["terms"],
                             "matches": len(matches),
                             "evidence": [self.observation(key, day) for _, key in matches[:4]]})
        hits.sort(key=lambda hit: (-hit["matches"], hit["community"]))
        return {"status": "derived_discovery", "communities": hits[:limit]}

    def daily(self, day):
        active = Counter(n["kind"] for n in self.nodes.values() if n["day"] == day)
        weights = [n for n in self.nodes.values() if n["kind"] == "WeightMeasurement" and n["day"] == day]
        changes = {"new": 0, "strengthened": 0, "weakened": 0, "removed": 0}
        for node in weights:
            delta = node.get("delta", 0)
            if node["status"] == "removed":
                changes["removed"] += 1
            elif node.get("previous") is None:
                changes["new"] += 1
            elif delta:
                changes["strengthened" if delta > 0 else "weakened"] += 1
        return {"day": day, "date": self.dates[day-1], "new_nodes": dict(active),
                "new_edges": sum(e["day"] == day for e in self.edges), "tie_changes": changes}


def main():
    query = " ".join(sys.argv[2:])
    data = instance()
    day = int(sys.argv[1])
    assert 1 <= day <= 20
    print(json.dumps(data.local_search(query, day), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
