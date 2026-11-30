"""Provide exact native archive overviews and bounded read-only Cypher queries."""

from bisect import bisect_left
from datetime import date, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from threading import BoundedSemaphore

WORKER = Path(__file__).with_name("archive_worker.py")
QUERY_SLOTS = BoundedSemaphore(2)


def worker(path, payload, timeout):
    result = subprocess.run([sys.executable, "-B", str(WORKER), str(path)], input=json.dumps(payload),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            check=True, timeout=timeout)
    parsed = json.loads(result.stdout)
    if "error" in parsed:
        raise ValueError(parsed["error"])
    return parsed


@lru_cache(maxsize=2)
def native_graph(path):
    return worker(path, {"mode": "overview"}, timeout=15)


def window(dates, day, scope):
    cutoff = date.fromisoformat(dates[day - 1])
    if scope == "archive":
        return 0, len(dates) + 1, None, None
    if scope == "month":
        start = cutoff.replace(day=1)
    elif scope == "week":
        start = cutoff - timedelta(days=6)
    elif scope == "new":
        start = cutoff
    else:
        return 0, day, None, cutoff.isoformat()
    return bisect_left(dates, start.isoformat()) + 1, day, start.isoformat(), cutoff.isoformat()


@lru_cache(maxsize=2)
def reviewed_policy(path, generation):
    source = Path(__file__).with_name("archive-policy.json")
    raw = json.loads(source.read_bytes())
    if raw["generation"] != generation:
        return raw | {"node_visibility": {}, "business_links": [], "bound": False}
    if sha256(path.read_bytes()).hexdigest() != raw["native_sha256"]:
        raise ValueError("The active archive differs from the audited business projection.")
    return raw | {"bound": True}


def known_day(row, archive, adjustments):
    if row["id"] in adjustments:
        return adjustments[row["id"]]["known_day"]
    kind = row["kind"]
    if kind == "CommunitySummary":
        return len(archive.dates) + 1
    day = row["day"] or 0
    if kind == "ModeledRelationship" and row["id"] in archive.nodes:
        day = archive.nodes[row["id"]]["day"]
    recorded = str(row.get("recorded_at") or "")[:10]
    if len(recorded) == 10 and recorded >= archive.dates[0]:
        return max(day, bisect_left(archive.dates, recorded) + 1)
    return day


def atlas_view(path, archive, day, scope, kind="", query="", perspective="archive", *, detail=False, person=""):
    graph = native_graph(path)
    policy = reviewed_policy(path, archive.generation)
    begin, end, start, cutoff = window(archive.dates, day, scope)
    dated = {row["id"]: (row, known_day(row, archive, policy["node_visibility"])) for row in graph["nodes"]}
    business = perspective == "work"
    eligible = {key for key, (node, recorded) in dated.items() if recorded <= end
                and (not business or node["kind"] in policy["work_types"])}
    if person and (person not in eligible or dated[person][0]["kind"] != "Person"):
        raise LookupError("This person is unavailable at the selected cutoff.")
    term = query.casefold()
    direct = {key for key in eligible if dated[key][1] >= begin
              and (not kind or dated[key][0]["kind"] == kind)
              and (not term or term in (key + " " + (dated[key][0]["name"] or "")).casefold())}
    visible = {person} if person else (set() if business else direct.copy())
    edges = []
    witnessed = []
    reviewed = policy["business_links"] if business else []
    for row in [*graph["edges"], *reviewed]:
        source_id, target_id = row["source"], row["target"]
        if person and person not in (source_id, target_id):
            continue
        if source_id not in eligible or target_id not in eligible:
            continue
        if business and "support" not in row and row["kind"] not in policy["work_links"]:
            continue
        edge_day = row["day"]
        if row["kind"] == "IN_COMMUNITY":
            edge_day = len(archive.dates) + 1
        if edge_day is None:
            continue
        edge_day = max(edge_day, dated[source_id][1], dated[target_id][1])
        if not begin <= edge_day <= end:
            continue
        if (kind or term) and source_id not in direct and target_id not in direct:
            continue
        edges.append((source_id, target_id, row["kind"], edge_day))
        visible.update((source_id, target_id))
        if "support" in row:
            witnessed.append(row)
    kinds = sorted({row["kind"] for row, _ in dated.values()})
    mapping = {name: index for index, name in enumerate(kinds)}
    visible = sorted(visible, key=lambda key: (dated[key][0]["kind"], key))
    index = {key: offset for offset, key in enumerate(visible)}
    nodes = [[key, mapping[dated[key][0]["kind"]], dated[key][0]["name"], dated[key][1], key in direct]
             for key in visible]
    result = {"scope": scope, "from": start, "through": cutoff, "from_day": begin, "through_day": end,
              "nodes": nodes, "edges": [[index[a], index[b]] for a, b, _, _ in edges],
              "kinds": kinds, "direct_nodes": len(direct & index.keys()), "generation": archive.generation,
              "daily": archive.daily(day), "perspective": perspective, "links": witnessed,
              "unlinked_work_records": len(direct - index.keys()) if business else 0,
              "audited_generation": policy["bound"]}
    if detail:
        result["nodes"] = [
            {"id": key, "kind": dated[key][0]["kind"], "name": dated[key][0]["name"] or key,
             "day": dated[key][1], "dimensions": dated[key][0]["embedding_dimensions"]}
            for key in visible
        ]
        result["edges"] = [
            {"source": a, "target": b, "kind": relationship, "day": edge_day}
            for a, b, relationship, edge_day in edges
        ]
        result["people"] = sorted(
            ({"id": key, "name": node["name"] or key} for key, (node, known) in dated.items()
             if known <= end and node["kind"] == "Person"), key=lambda row: (row["name"], row["id"])
        )
        result["passages"] = sorted(
            ({"id": key, "name": node["name"] or key, "kind": node["kind"],
              "dimensions": node["embedding_dimensions"]}
             for key, (node, known) in dated.items() if begin <= known <= end and node["embedding_dimensions"]),
            key=lambda row: (row["kind"], row["name"], row["id"])
        )
    if scope == "archive" and not business and not kind and not term and not person:
        if len(nodes) != len(graph["nodes"]) or len(edges) != len(graph["edges"]):
            raise ValueError("Entire archive view must retain the full native graph.")
    return result


def verified_neighborhood(path, archive, key, day, depth, *, historic):
    if not historic:
        return archive.neighborhood(key, day, depth=depth)
    policy = reviewed_policy(path, archive.generation)
    result = archive.neighborhood(key, day, depth=depth, limit=100)
    visible = {}
    for row in result["nodes"]:
        since = known_day(row, archive, policy["node_visibility"])
        if since <= day and len(visible) < 55:
            fixed = policy["node_visibility"].get(row["id"])
            visible[row["id"]] = ({**row, "day": since, "recorded_at": fixed["recorded_at"]} if fixed else row)
    return {"nodes": list(visible.values()) if key in visible else [],
            "edges": [row for row in result["edges"] if key in visible
                      and row["source"] in visible and row["target"] in visible]}


def archive_query(path, archive, payload):
    if set(payload) != {"query", "day", "scope"} or type(payload["day"]) is not int:
        raise ValueError("Provide a query and a valid archive cutoff.")
    day = max(1, min(len(archive.dates), payload["day"]))
    begin, end, _start, _cutoff = window(archive.dates, day, payload["scope"])
    if not QUERY_SLOTS.acquire(blocking=False):
        raise ValueError("The query worker is busy. Try again in a moment.")
    try:
        return worker(path, {"mode": "query", "query": payload["query"],
                             "from_day": begin, "through_day": end}, timeout=8)
    finally:
        QUERY_SLOTS.release()
