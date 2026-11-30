"""Read cutoff-scoped executive evidence from the published Aster Harbor archive."""

import argparse
from bisect import bisect_left
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

import relate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aster-harbor-pbc"))
from agent_bootstrap import Startup

CEO_AGENT = "agent:aster-harbor:nerea"
AUDIT_MANIFEST = Path(__file__).resolve().parents[2] / "archive-gitkg-evidence.json"
GENERATION = re.compile(r"\d{8}T\d{12}Z-[0-9a-f]{8}")
CORPUS = "aster-harbor-four-weeks/corpus/"
SHARED = (
    "jira/", "confluence/general/", "confluence/retros/", "zoom/",
    "slack/channels/digital-hq/", "slack/channels/standup/",
    "slack/channels/incidents/", "slack/channels/system-alerts/",
    "slack/channels/product/", "slack/channels/sales_marketing/",
    "slack/channels/engineering/", "slack/channels/engineering_backend/",
    "slack/channels/engineering_mobile/", "datadog/alerts.jsonl",
)
STOP_WORDS = set("a an and are as at be can did do does for from has have how i is it of on or our "
                 "should that the this to verify was we were what when which who will with would".split())
AREAS = {
    "product_and_design": ("jira/PROD-", "jira/DES-", "confluence/general/CONF-DESIGN-",
                           "confluence/general/CONF-PROD-", "slack/channels/product/"),
    "engineering_and_quality": ("jira/ENG-", "jira/QA-", "confluence/general/CONF-ENG-",
                                "confluence/retros/", "slack/channels/engineering",
                                "slack/channels/incidents/", "datadog/alerts.jsonl"),
    "commercial_and_customers": ("jira/SALES-", "confluence/general/CONF-MKT-",
                                "slack/channels/sales_marketing/"),
    "people_and_continuity": ("jira/HR-", "jira/ORG-", "confluence/general/CONF-HR-"),
    "budget_and_cost": (),
    "cross_team_coordination": ("zoom/", "slack/channels/digital-hq/", "slack/channels/standup/"),
}
PASSAGES = """
MATCH (s)-[link:HAS_OBSERVATION]->(o)-[proof:EVIDENCED_BY]->(w:Evidence)
WHERE s.visibility = 'corpus' AND o.visibility = 'corpus' AND w.visibility = 'corpus'
  AND s.day <= $day AND o.day <= $day AND w.day <= $day
  AND link.day <= $day AND proof.day <= $day AND o.text IS NOT NULL
RETURN DISTINCT s.id AS subject, s.native_id AS native_id, s.recorded_at AS subject_at,
       o.id AS id, o.kind AS kind, o.status AS status, o.text AS text, o.day AS day,
       o.recorded_at AS recorded_at, w.id AS witness, w.source AS source,
       w.selector AS selector, w.recorded_at AS witness_at, w.sha256 AS sha256
"""


def read_json(path):
    return json.loads(path.read_text())


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def load_generation(state, policy_path):
    generation = read_json(state / "current.json")["generation"]
    if not isinstance(generation, str) or not GENERATION.fullmatch(generation):
        raise ValueError("Invalid published archive generation")
    directory = state / "generations" / generation
    graph = directory / "graph.rl"
    receipt = read_json(directory / "verification.json")
    policy = read_json(policy_path)
    audit = read_json(AUDIT_MANIFEST)
    policy_digest = audit["receipts"]["reviewed-work-policy-with-assignees.json"]["sha256"]
    verified_digest = receipt["native_sha256"]
    if (receipt["generation"] != generation or receipt["status"] != "verified"
            or policy["generation"] != generation or policy["native_sha256"] != verified_digest
            or audit["generation"] != generation or sha256(policy_path) != policy_digest
            or sha256(graph) != verified_digest):
        raise ValueError("A verified archive and its reviewed time policy must match")
    return generation, graph, policy["node_visibility"]


def terms(value):
    return set(re.findall(r"[\w]+(?:-[\w]+)*", value.casefold())) - STOP_WORDS


def scope(source):
    relative = (source or "").removeprefix(CORPUS)
    return relative if relative != source and any(
        relative.startswith(entry) if entry.endswith("/") else relative == entry
        for entry in SHARED
    ) else None


def cutoff_day(row, days, adjustments):
    known = row["day"]
    for identifier, recorded in ((row["id"], row["recorded_at"]),
                                 (row["subject"], row["subject_at"]),
                                 (row["witness"], row["witness_at"])):
        if identifier in adjustments:
            adjusted = adjustments[identifier]
            known = max(known, adjusted["known_day"])
            recorded = adjusted.get("recorded_at")
        if recorded:
            recorded_date = date.fromisoformat(recorded[:10]).isoformat()
            known = max(known, bisect_left(days, recorded_date) + 1)
    return known


def admitted_evidence(graph, days, adjustments, day, after_day):
    for row in graph.execute(PASSAGES, {"day": day}).fetchall():
        relative = scope(row["source"])
        if not relative or not row["recorded_at"] or not row["sha256"] or row["status"] == "export_snapshot":
            continue
        known = cutoff_day(row, days, adjustments)
        if after_day < known <= day:
            yield known, row, relative


def evidence_row(known, row, relative, days, reason):
    return {
        "id": row["id"], "subject": row["subject"], "record_id": row["native_id"],
        "known_day": known, "known_date": days[known - 1], "recorded_at": row["recorded_at"],
        "kind": row["kind"], "retrieval_reason": reason, "statement": row["text"][:1800],
        "witness": {"id": row["witness"], "source": relative, "selector": row["selector"],
                    "sha256": row["sha256"]},
    }


def chronology(entry):
    known, row, _ = entry
    return known, row["recorded_at"], row["witness"]


def evidence(graph, days, adjustments, query, day, limit, after_day=0):
    if not isinstance(query, str) or len(query) > 240 or not terms(query):
        raise ValueError("Enter a business topic, account, or record ID")
    requested = terms(query)
    candidates = []
    updates = {}
    for entry in admitted_evidence(graph, days, adjustments, day, after_day):
        known, row, relative = entry
        subject = row["subject"]
        if relative.startswith("jira/") and (row["selector"] or "").startswith("/comments/"):
            if subject not in updates or chronology(entry) > chronology(updates[subject]):
                updates[subject] = entry
        native_id = (row["native_id"] or "").casefold()
        matched = requested & (terms(row["text"]) | terms(native_id))
        if matched:
            strength = len(matched) + 2 * int(native_id in requested)
            candidates.append((strength, known, row["id"], row["witness"], entry))
    candidates.sort(key=lambda hit: (-hit[0], -hit[1], hit[2], hit[3]))
    selected = []
    witnesses = set()
    subjects = Counter()
    for _, _, _, _, hit in candidates:
        subject = hit[1]["subject"]
        update = updates.get(subject)
        entries = [(hit, "keyword_match")] if update is None else [
            (update, "latest_ticket_update"), (hit, "keyword_match")
        ]
        for (known, row, relative), reason in entries:
            if len(selected) == limit or row["witness"] in witnesses or subjects[subject] >= 2:
                continue
            witnesses.add(row["witness"])
            subjects[subject] += 1
            selected.append(evidence_row(known, row, relative, days, reason))
        if len(selected) == limit:
            break
    return {"through_day": day, "through_date": days[day - 1], "after_day": after_day,
            "matching_passages": len({hit[3] for hit in candidates}), "evidence": selected}


def overview(graph, days, adjustments, day, limit):
    by_area = {area: {} for area in AREAS}
    unclassified = set()
    for entry in admitted_evidence(graph, days, adjustments, day, 0):
        _, row, relative = entry
        if relative.startswith("slack/channels/system-alerts/") and terms(row["text"]) & {
            "budget", "cost", "costs", "spend", "spending"
        }:
            area = "budget_and_cost"
        else:
            area = next((name for name, prefixes in AREAS.items() if relative.startswith(prefixes)), None)
        if area is None:
            unclassified.add(row["witness"])
            continue
        by_area[area][row["witness"]] = entry
    since = max(1, day - 4)
    areas = {}
    for area, passages in by_area.items():
        recent = [entry for entry in passages.values() if entry[0] >= since]
        latest_by_source = {}
        for entry in sorted(recent, key=chronology, reverse=True):
            latest_by_source.setdefault(entry[2], entry)
        chosen = list(latest_by_source.values())[:limit]
        areas[area] = {
            "admitted_passages_to_cutoff": len(passages), "recent_passages": len(recent),
            "recent_source_records": len(latest_by_source),
            "evidence": [evidence_row(known, row, relative, days, "recent_area_evidence")
                         for known, row, relative in chosen],
        }
    return {"through_day": day, "through_date": days[day - 1], "from_day": since,
            "unclassified_passages_to_cutoff": len(unclassified), "areas": areas,
            "coverage": "Selected shared records by source and work type. This is a bounded evidence sample. "
                        "Budget alerts do not establish spend and an area can contain the same program "
                        "as other areas. Empty samples do not establish that an area had no activity."}


def ask(state, policy, startup, agent, request):
    day = request["day"]
    before = request.get("before_day")
    if type(day) is not int or not 1 <= day <= 20:
        raise ValueError("Choose a business day from 1 to 20")
    if before is not None and (type(before) is not int or not 1 <= before < day):
        raise ValueError("Choose an earlier business day for comparison")
    if agent != CEO_AGENT:
        raise ValueError("This connection requires the nominated CEO agent")
    with relate.connect(str(startup), read_only=True) as identity_graph:
        days = [row["date"] for row in identity_graph.execute(
            "MATCH (d:SimulationDay) RETURN d.day AS day, d.date AS date ORDER BY d.day"
        ).fetchall()]
        if len(days) != 20 or days != sorted(set(days)):
            raise ValueError("The archive needs the complete ordered simulation calendar")
        identity = None
        for cutoff in ([day] if before is None else [before, day]):
            identity = Startup(identity_graph).restore(
                bound_agent_id=agent, simulation_day=cutoff, session_id=uuid4().hex,
            )["identity"]
            if (identity["role"], identity["team_id"], identity["owner_id"]) != (
                "CEO", "department:CEO", "person:Nerea"
            ):
                raise ValueError("An active CEO assignment is required at each cutoff")
    generation, path, adjustments = load_generation(state, policy)
    query = request.get("query")
    limit = request.get("limit", 3 if query is None else 10)
    if query is None and ("query" in request or before is not None):
        raise ValueError("A comparison requires a topic")
    maximum = 5 if query is None else 20
    if type(limit) is not int or not 1 <= limit <= maximum:
        raise ValueError(f"Limit must be between 1 and {maximum}")
    with relate.connect(str(path), read_only=True) as graph:
        output = {"generation": generation, "principal": identity["owner"], "role": identity["role"],
                  "scope": "Granted Aster Harbor business sources, through end of recorded business day",
                  "as_of": (overview(graph, days, adjustments, day, limit) if query is None
                            else evidence(graph, days, adjustments, query, day, limit))}
        if before is not None:
            output["earlier"] = evidence(graph, days, adjustments, query, before, limit)
            output["newly_known"] = evidence(graph, days, adjustments, query, day, limit, after_day=before)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--startup", required=True, type=Path)
    parser.add_argument("--agent", required=True)
    args = parser.parse_args()
    try:
        request = json.load(sys.stdin)
        if not isinstance(request, dict) or set(request) - {"query", "day", "before_day", "limit"}:
            raise ValueError("The CEO tool accepts a cutoff and optional topic, comparison and limit")
        print(json.dumps(ask(args.state, args.policy, args.startup, args.agent, request), ensure_ascii=False))
    except (ValueError, KeyError, TypeError, OSError, relate.Error) as error:
        parser.exit(2, f"CEO reader unavailable: {error}\n")


if __name__ == "__main__":
    main()
