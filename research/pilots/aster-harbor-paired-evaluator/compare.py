"""Aggregate daily graph-neutral evaluator grades for one matched pair."""

from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("America/Santiago")
ORIGINS = {"independent_simulation", "fixture"}
CERTAINTY = {"resolved", "open", "conflicting", "unassessed"}
ACTIONS = {"pending", "verified", "incorrect", "unassessed"}
METRICS = ("ambiguity", "trace_coherence", "verified_action", "verified_by_deadline")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_plan(plan):
    require(isinstance(plan["pair_id"], str) and bool(plan["pair_id"].strip()), "Missing pair ID")
    require(re.fullmatch(r"[0-9a-f]{64}", plan["input_sha256"]), "Invalid frozen input fingerprint")
    dates = [date.fromisoformat(day) for day in plan["dates"]]
    require(len(dates) == 20 and dates == sorted(set(dates)) and all(d.weekday() < 5 for d in dates),
            "Expected 20 distinct, ordered business days")
    cases = {}
    for case in plan["cases"]:
        key = case["id"]
        require(isinstance(key, str) and bool(key.strip()) and key not in cases, "Missing or duplicate case ID")
        require(isinstance(case["layer"], str) and bool(case["layer"].strip()), f"Missing business layer for {key}")
        opens, due = case["opens_day"], case["due_day"]
        require(type(opens) is int and type(due) is int and 1 <= opens <= due <= len(dates),
                f"Invalid admitted day range for {key}")
        cases[key] = case
    require(bool(cases), "The plan must admit a common case cohort")
    return dates, cases


def validate_arm(plan, digest, dates, cases, arm, role):
    require(arm["arm"] == role and arm["origin"] in ORIGINS, f"{role} is not a qualifying grade file")
    require(arm["pair_id"] == plan["pair_id"] and arm["input_sha256"] == plan["input_sha256"]
            and arm["plan_sha256"] == digest, f"{role} does not match the frozen inputs")
    require(isinstance(arm["run_id"], str) and bool(arm["run_id"].strip()), f"{role} lacks a run ID")
    expected = {(day, key) for key, case in cases.items() for day in range(case["opens_day"], len(dates) + 1)}
    grades = {}
    for row in arm["grades"]:
        day, case = row["day"], row["case_id"]
        key = (day, case)
        require(type(day) is int and key in expected and key not in grades,
                f"{role} has a duplicate or ineligible grade {key}")
        require(row["certainty"] in CERTAINTY and row["action"] in ACTIONS and
                (row["trace"] is None or type(row["trace"]) is bool), f"{role} has an invalid grade {key}")
        require(isinstance(row["evidence"], list), f"{role} has invalid source locators at {key}")
        needs_witness = (row["certainty"] in {"resolved", "conflicting"} or row["trace"] is True
                         or row["action"] in {"verified", "incorrect"})
        require(not needs_witness or len(row["evidence"]) > 0, f"{role} lacks a witness at {key}")
        for evidence in row["evidence"]:
            require(all(isinstance(evidence[field], str) and evidence[field].strip()
                        for field in ("source", "selector", "recorded_at")), f"Invalid source locator at {key}")
            stamp = datetime.fromisoformat(evidence["recorded_at"])
            require(stamp.tzinfo is not None, f"Source witness lacks a timezone at {key}")
            require(stamp.astimezone(LOCAL).date() <= dates[day - 1],
                    f"{role} uses a future witness at {key}")
        grades[key] = row
    require(set(grades) == expected, f"{role} omits {len(expected - grades.keys())} eligible case-days")
    return grades


def bounded_rate(positive, unknown, n):
    return {"count": positive, "unassessed": unknown, "n": n,
            "low": positive / n if n else None, "high": (positive + unknown) / n if n else None}


def daily_scores(day, keys, cases, grades):
    active = [key for key in keys if cases[key]["opens_day"] <= day]
    rows = [grades[day, key] for key in active]
    due = [grades[cases[key]["due_day"], key] for key in active if cases[key]["due_day"] <= day]
    exposed = sum(any(grades[i, key]["action"] == "incorrect" for i in range(cases[key]["opens_day"], day + 1))
                  for key in active)
    return {
        "ambiguity": bounded_rate(sum(r["certainty"] in {"open", "conflicting"} for r in rows),
                                  sum(r["certainty"] == "unassessed" for r in rows), len(rows)),
        "trace_coherence": bounded_rate(sum(r["trace"] is True for r in rows),
                                        sum(r["trace"] is None for r in rows), len(rows)),
        "verified_action": bounded_rate(sum(r["action"] == "verified" for r in rows),
                                         sum(r["action"] == "unassessed" for r in rows), len(rows)),
        "verified_by_deadline": bounded_rate(sum(r["action"] == "verified" for r in due),
                                              sum(r["action"] == "unassessed" for r in due), len(due)),
        "cases_with_incorrect_action_to_date": exposed,
    }


def paired_day(day, keys, cases, base, relate):
    control = daily_scores(day, keys, cases, base)
    treatment = daily_scores(day, keys, cases, relate)
    deltas = {}
    for metric in METRICS:
        a, b = control[metric], treatment[metric]
        deltas[metric] = ({"low": b["low"] - a["high"], "high": b["high"] - a["low"]}
                          if a["n"] else None)
    return {"baseline": control, "relate_pass": treatment, "relate_minus_baseline": deltas}


def compare(plan_bytes, baseline, enhanced):
    plan = json.loads(plan_bytes)
    digest = sha256(plan_bytes).hexdigest()
    dates, cases = validate_plan(plan)
    require(baseline["run_id"] != enhanced["run_id"], "A replay of the same run is not a matched pair")
    require(baseline["origin"] == enhanced["origin"], "Both arms must have the same evidence origin")
    base = validate_arm(plan, digest, dates, cases, baseline, "baseline")
    relate = validate_arm(plan, digest, dates, cases, enhanced, "relate_pass")
    layers = sorted({case["layer"] for case in cases.values()})
    results = []
    for day, record_date in enumerate(dates, 1):
        results.append({"day": day, "date": record_date.isoformat(),
                        "overall": paired_day(day, list(cases), cases, base, relate),
                        "by_layer": {layer: paired_day(day, [key for key, case in cases.items()
                                                            if case["layer"] == layer], cases, base, relate)
                                     for layer in layers}})
    return {"pair_id": plan["pair_id"], "plan_sha256": digest, "origin": baseline["origin"],
            "unit": "one matched pair", "run_ids": [baseline["run_id"], enhanced["run_id"]],
            "daily": results}


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: compare.py PLAN.json BASELINE.json RELATE.json")
    try:
        plan, baseline, treatment = map(Path, sys.argv[1:])
        result = compare(plan.read_bytes(), json.loads(baseline.read_text()), json.loads(treatment.read_text()))
    except (KeyError, TypeError, ValueError, OSError) as error:
        raise SystemExit(f"Comparison refused: {error}") from error
    print(json.dumps(result, indent=2))
