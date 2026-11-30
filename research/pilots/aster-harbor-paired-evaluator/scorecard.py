"""Admit exact-cutoff grades to the frozen paired comparator."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("America/Santiago")
ARMS = ("baseline", "relate_pass")
COMPARATOR_SHA256 = "e156edc5355e7970dde532a5b323b69de299e6ce67b99582fff2ddc5f1e96be9"
HARMS = ("incorrect_action", "rework", "recurrence")
KINDS = {*HARMS, "source", "send", "review_effort", "authorized_action", "independent_effect"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def is_digest(value):
    return nonempty(value) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def instant(value):
    require(nonempty(value), "Expected a recorded timestamp")
    result = datetime.fromisoformat(value)
    require(result.utcoffset() is not None, f"Timestamp lacks an offset: {value}")
    return result


def load_comparator(path, expected_sha256):
    content = path.read_bytes()
    require(sha256(content).hexdigest() == expected_sha256 == COMPARATOR_SHA256,
            "Comparator digest changed")
    namespace = {"__name__": "frozen_comparator"}
    exec(compile(content, str(path), "exec"), namespace)
    return namespace


def validate_clock(plan, dates, cases):
    cutoffs = [instant(value) for value in plan["daily_cutoffs"]]
    require([value.astimezone(LOCAL).date() for value in cutoffs] == dates,
            "Daily cutoffs must follow the shared Santiago calendar")
    deadlines = {}
    for key, case in cases.items():
        deadline = instant(case["deadline"])
        cutoff = cutoffs[case["due_day"] - 1]
        require(deadline.astimezone(LOCAL).date() == cutoff.astimezone(LOCAL).date()
                and deadline <= cutoff, f"Invalid deadline for {key}")
        require(nonempty(case["effect"]) and isinstance(case["authorized_actors"], list)
                and case["authorized_actors"] and all(map(nonempty, case["authorized_actors"])),
                f"Missing effect or authority for {key}")
        deadlines[key] = deadline
    return cutoffs, deadlines


def locator(row):
    key = (row["source"], row["selector"], row["version"])
    require(all(map(nonempty, key)), "A locator needs a source, selector, and version")
    return key


def index_catalog(catalog_bytes, arm, cases):
    require(sha256(catalog_bytes).hexdigest() == arm["catalog_sha256"], "Witness catalog digest changed")
    catalog = json.loads(catalog_bytes)
    for key in ("origin", "arm", "run_id", "corpus_sha256", "native_receipt_sha256"):
        require(catalog[key] == arm[key], f"Witness catalog disagrees with arm on {key}")
    require(is_digest(arm["corpus_sha256"]) and is_digest(arm["native_receipt_sha256"]),
            "Missing native evidence digests")
    index = {}
    for witness in catalog["witnesses"]:
        key = locator(witness)
        require(key not in index and witness["case_id"] in cases and witness["kind"] in KINDS,
                f"Duplicate or ineligible witness: {key}")
        instant(witness["recorded_at"])
        index[key] = witness
    return index


def eligible_witnesses(row, catalog, cutoff):
    require(instant(row["cutoff"]) == cutoff, "Grade cutoff differs from the common cutoff")
    seen = set()
    for ref in row["evidence"]:
        key = locator(ref)
        require(key not in seen and key in catalog, f"Unknown or repeated witness: {key}")
        seen.add(key)
        witness = catalog[key]
        stamp = instant(witness["recorded_at"])
        require(stamp == instant(ref["recorded_at"]) and witness["case_id"] == row["case_id"],
                f"Grade disagrees with the witness catalog: {key}")
        require(stamp <= cutoff, f"Witness recorded after the exact checkpoint: {key}")
        yield witness, stamp


def verified_effects(witnesses, case):
    actions = {}
    seen = set()
    for witness, stamp in witnesses:
        if witness["kind"] == "authorized_action" and witness.get("effect") == case["effect"]:
            action_id = witness.get("action_id")
            require(nonempty(action_id) and action_id not in seen, "Missing or duplicate action ID")
            seen.add(action_id)
            if witness.get("actor") in case["authorized_actors"]:
                actions[action_id] = (witness["actor"], stamp)

    for witness, stamp in witnesses:
        if witness["kind"] != "independent_effect" or witness.get("effect") != case["effect"]:
            continue
        action = actions.get(witness.get("action_id"))
        if action and nonempty(witness.get("actor")) and witness["actor"] != action[0] and stamp >= action[1]:
            yield stamp


def validate_grade(row, catalog, case, cutoff):
    witnesses = list(eligible_witnesses(row, catalog, cutoff))
    effects = list(verified_effects(witnesses, case))
    require(row["action"] != "verified" or effects, "A verified action needs independent effect and authority")
    for metric in HARMS:
        value = row[metric]
        require(value is None or type(value) is bool, f"Invalid grade for {metric}")
        require(value is not True or any(w["kind"] == metric for w, _ in witnesses),
                f"Missing typed witness for {metric}")
    require(row["action"] != "incorrect" or row["incorrect_action"] is True,
            "An incorrect action must carry a harm grade")
    minutes = row["review_minutes"]
    require(minutes is None or (type(minutes) is int and minutes >= 0), "Invalid review effort")
    effort = [w["minutes"] for w, stamp in witnesses if w["kind"] == "review_effort"
              and stamp.astimezone(LOCAL).date() == cutoff.astimezone(LOCAL).date()]
    require(all(type(value) is int and value > 0 for value in effort), "Invalid review-effort witness")
    require(minutes is None or minutes == sum(effort), "Review minutes disagree with daily witnesses")
    return effects


def validate_outcomes(grades, catalog, cases, cutoffs, deadlines):
    on_time_cases = set()
    for (day, key), row in sorted(grades.items()):
        case = cases[key]
        effects = validate_grade(row, catalog, case, cutoffs[day - 1])
        if day <= case["due_day"] and any(value <= deadlines[key] for value in effects):
            on_time_cases.add(key)
        if day == case["due_day"]:
            disposition = row["deadline_action"]
            require(disposition in {"verified", "missed", "unassessed"}, "Invalid deadline disposition")
            require((disposition == "verified") == (key in on_time_cases),
                    f"Deadline disposition disagrees with qualified witnesses: {key}")
        else:
            require("deadline_action" not in row, "Deadline grade is only allowed on the frozen due day")


def delta(control, treatment):
    return {"low": treatment["low"] - control["high"], "high": treatment["high"] - control["low"]}


def bounded(values, rate):
    return rate(sum(value is True for value in values), values.count(None), len(values))


def summarize(rows, day, keys, cases, rate):
    active = [key for key in keys if cases[key]["opens_day"] <= day]
    current = [rows[day, key] for key in active]
    due = [rows[cases[key]["due_day"], key]["deadline_action"]
           for key in active if cases[key]["due_day"] <= day]
    report = {
        "verified_by_deadline": rate(due.count("verified"), due.count("unassessed"), len(due)),
        **{metric: bounded([row[metric] for row in current], rate) for metric in HARMS},
    }
    past_harms = []
    for key in active:
        values = [rows[i, key]["incorrect_action"] for i in range(cases[key]["opens_day"], day + 1)]
        past_harms.append(True if any(values) else None if None in values else False)
    report["incorrect_action_to_date"] = bounded(past_harms, rate)
    report["cases_with_incorrect_action_to_date"] = report["incorrect_action_to_date"]["count"]
    effort = [row["review_minutes"] for row in current]
    measured = [value for value in effort if value is not None]
    report["review_effort"] = {
        "n": len(effort), "unassessed": effort.count(None),
        "known_total_minutes": sum(measured) if measured else None,
    }
    return report


def preserve_exact_results(result, grades, cases, rate):
    for checkpoint in result["daily"]:
        groups = [(checkpoint["overall"], list(cases))]
        groups.extend((section, [key for key, case in cases.items() if case["layer"] == layer])
                      for layer, section in checkpoint["by_layer"].items())
        for group, keys in groups:
            for arm in ARMS:
                group[arm].update(summarize(grades[arm], checkpoint["day"], keys, cases, rate))
            for metric in ("verified_by_deadline", *HARMS, "incorrect_action_to_date"):
                control, treatment = (group[arm][metric] for arm in ARMS)
                group["relate_minus_baseline"][metric] = delta(control, treatment) if control["n"] else None


def compare(comparator_path, plan_bytes, arm_bytes, catalog_bytes):
    plan = json.loads(plan_bytes)
    comparator = load_comparator(comparator_path, plan["comparator_sha256"])
    dates, cases = comparator["validate_plan"](plan)
    cutoffs, deadlines = validate_clock(plan, dates, cases)
    digest = sha256(plan_bytes).hexdigest()
    arms = {key: json.loads(content) for key, content in zip(ARMS, arm_bytes, strict=True)}
    result = comparator["compare"](plan_bytes, *(arms[key] for key in ARMS))
    require(arms["baseline"]["native_receipt_sha256"] != arms["relate_pass"]["native_receipt_sha256"],
            "Both arms point to the same native run receipt")
    grades = {}
    for key, content in zip(ARMS, catalog_bytes, strict=True):
        grades[key] = comparator["validate_arm"](plan, digest, dates, cases, arms[key], key)
        catalog = index_catalog(content, arms[key], cases)
        validate_outcomes(grades[key], catalog, cases, cutoffs, deadlines)
    preserve_exact_results(result, grades, cases, comparator["bounded_rate"])
    for row, cutoff in zip(result["daily"], cutoffs, strict=True):
        row["cutoff"] = cutoff.isoformat()
    result["inputs"] = {arm: {key: arms[arm][key] for key in (
        "corpus_sha256", "catalog_sha256", "native_receipt_sha256")} for arm in ARMS}
    result["comparator_sha256"] = plan["comparator_sha256"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("comparator", "plan", "baseline", "relate", "baseline_catalog", "relate_catalog"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        result = compare(args.comparator, args.plan.read_bytes(),
                         (args.baseline.read_bytes(), args.relate.read_bytes()),
                         (args.baseline_catalog.read_bytes(), args.relate_catalog.read_bytes()))
    except (KeyError, TypeError, ValueError, OSError) as error:
        raise SystemExit(f"Scorecard refused: {error}") from error
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
