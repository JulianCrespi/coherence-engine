"""Freeze common actor inputs and the private evaluator contract for Aster Harbor."""

import argparse
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "orgforge-four-weeks"
PBC = HERE.parent / "aster-harbor-pbc"
COMPANY = "Aster Harbor Instruments"
ZONE = "America/Santiago"
ARMS = ("baseline", "relate_pass")
MODEL = "gpt-6.2-sol"
EFFORT = "low"
COMPARATOR_SHA = "e156edc5355e7970dde532a5b323b69de299e6ce67b99582fff2ddc5f1e96be9"
SOURCE_FIELDS = {"id", "day", "recorded_local_time", "channel", "case_id", "title", "text", "audience"}
CASE_FIELDS = {"id", "layer", "opens_day", "due_day", "effect", "authorized_actors", "rubric"}
ACTOR_SOURCE_IDS = tuple(f"AH-EXT-{i:02d}" for i in range(1, 9))
ELIGIBLE_WORK = tuple(f"AH-WORK-{i:02d}" for i in range(1, 7))
ROLE_HAZARDS = {"grades", "rubric", "deadline", "expected", "authorized_actors", "evaluator",
                "prior_run", "evaluation_design", "run_outcomes"}
SHA_PATTERN = re.compile(r"[0-9a-f]{64}")


class InvalidStudy(ValueError):
    """The study's paired inputs, custody, or readiness evidence do not match."""


def require(condition, message):
    if not condition:
        raise InvalidStudy(message)


def get(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(content):
    return sha256(content).hexdigest()


def file_sha(path):
    require(path.is_file() and not path.is_symlink(), f"Missing or linked input: {path.name}")
    return sha(path.read_bytes())


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def write(path, value):
    with path.open("xb") as stream:
        stream.write(encode(value))


def allowed_tree(source, expected):
    require(source.is_dir() and not source.is_symlink(), "Missing audited native src")
    paths = {path.relative_to(source).as_posix(): path for path in source.rglob("*.py")}
    require(set(paths) == set(expected), "The native source tree differs from the audited census")
    actual = {name: file_sha(path) for name, path in paths.items()}
    require(actual == expected, "Native source bytes differ from the audited version")
    require(not (source.parent / ".env").exists(), "The native source directory contains an environment file")
    return actual


def copy_audited_source(source, destination, expected):
    allowed_tree(source, expected)
    destination.mkdir()
    for name in expected:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((source / name).read_bytes())
    return allowed_tree(destination, expected)


def source_pins(archive_manifest):
    prefix = "source/src/"
    result = {key[len(prefix):]: value for key, value in archive_manifest["files"].items()
              if key.startswith(prefix)}
    require("flow.py" in result and "memory.py" in result, "Archive source pins are incomplete")
    return result


def calendar(scenario):
    expected = {"sol_low": {"provider": "codex_account", "planner": MODEL,
                            "worker": MODEL, "reasoning_effort": EFFORT}}
    sim = scenario["simulation"]
    require(sim["company_name"] == COMPANY and sim["domain"] == "asterharbor.example",
            "Only the Aster Harbor fictional company is admitted")
    require(scenario["quality_preset"] == "sol_low" and scenario["model_presets"] == expected,
            "Both native roles require signed-in GPT-6.2 Sol Low")
    start = date.fromisoformat(sim["start_date"])
    require(start.weekday() == 0 and sim["max_days"] == 20, "Expected four complete business weeks")
    days = [start + timedelta(days=offset) for offset in range(28)]
    return [item.isoformat() for item in days if item.weekday() < 5]


def roster_intervals(scenario):
    initial = [name for members in scenario["org_chart"].values() for name in members]
    require(len(scenario["org_chart"]) == 8 and len(initial) == len(set(initial)) == 12
            and set(initial) == set(scenario["personas"]), "Unexpected initial roster")
    roster = {name: (1, 21) for name in initial}
    events = []
    lifecycle = scenario["org_lifecycle"]
    for key, kind in (("scheduled_departures", "employee_departed"),
                      ("scheduled_hires", "employee_hired")):
        require(len(lifecycle[key]) == 2, "Unexpected staffing event count")
        for row in lifecycle[key]:
            day, name, team = row["day"], row["name"], row["dept"]
            require(type(day) is int and 1 < day <= 20 and team in scenario["org_chart"],
                    "Invalid staffing assignment")
            if kind == "employee_hired":
                require(name not in roster, "A starting employee cannot be rehired in this roster")
                roster[name] = (day, 21)
            else:
                require(name in roster and roster[name][1] == 21
                        and name in scenario["org_chart"][team], "Departure lacks an active assignment")
                roster[name] = (roster[name][0], day)
            events.append({"day": day, "name": name, "kind": kind})
    return roster, sorted(events, key=lambda item: (item["day"], item["name"]))


def is_active(roster, name, day):
    first, stop = roster.get(name, (0, 0))
    return first <= day < stop


def study_roster(scenario, dates, source_sha):
    path = PBC / "agent_bootstrap.py"
    spec = spec_from_file_location("aster_harbor_study_pbc", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.make_roster(scenario, dates, source_sha)


def clock(day, local_time):
    value = time.fromisoformat(local_time)
    require(value.utcoffset() is None, "Time must resolve through the frozen Santiago calendar")
    return datetime.combine(date.fromisoformat(day), value, ZoneInfo(ZONE))


def actor_contract(payload, scenario):
    require(set(payload) == {"version", "company", "zone", "cutoff", "seed", "work_owners", "disruptions",
                             "max_model_sessions_per_arm", "max_shared_genesis_sessions"},
            "Unexpected or evaluator-only actor input field")
    require(payload["version"] == 1 and payload["company"] == COMPANY and payload["zone"] == ZONE,
            "Actor inputs require the fictional Aster Harbor simulation clock")
    require(type(payload["seed"]) is int and payload["seed"] > 0
            and type(payload["max_model_sessions_per_arm"]) is int
            and type(payload["max_shared_genesis_sessions"]) is int
            and 0 < payload["max_shared_genesis_sessions"] < payload["max_model_sessions_per_arm"],
            "Invalid model budgets")
    dates = calendar(scenario)
    cutoffs = [clock(value, payload["cutoff"]) for value in dates]
    roster, staffing = roster_intervals(scenario)
    owners = payload["work_owners"]
    require(set(owners) == set(ELIGIBLE_WORK), "Incomplete work assignment population")
    records = []
    for row in payload["disruptions"]:
        require(set(row) == SOURCE_FIELDS and not ROLE_HAZARDS.intersection(row),
                "Disruption carries an unexpected or evaluator-only field")
        number = row["day"]
        require(type(number) is int and 1 <= number <= len(dates), "Disruption day is outside the study")
        stamp = clock(dates[number - 1], row["recorded_local_time"])
        require(stamp <= cutoffs[number - 1], "Disruption was recorded after the shared cutoff")
        require(row["case_id"] in owners and row["channel"] in {"confluence", "email", "jira", "slack"},
                "Disruption lacks a stable work key or recorded channel")
        require(all(isinstance(row[key], str) and row[key].strip() for key in ("title", "text")),
                "Disruption requires the authored native record")
        audience = row["audience"]
        require(isinstance(audience, list) and audience and len(audience) == len(set(audience))
                and all(is_active(roster, name, number) for name in audience),
                f"Disruption audience contains an ineligible identity: {row['id']}")
        require(owners[row["case_id"]] in audience, f"Disruption omits its work owner: {row['id']}")
        records.append({key: value for key, value in row.items() if key != "recorded_local_time"}
                       | {"recorded_at": stamp.isoformat()})
    require(tuple(row["id"] for row in records) == ACTOR_SOURCE_IDS, "Disruption population changed")
    require([row["recorded_at"] for row in records] == sorted(row["recorded_at"] for row in records),
            "Disruptions must be ordered by simulation time")
    require(set(owners) == {row["case_id"] for row in records}, "Work keys and disruptions disagree")
    return {"company": COMPANY, "dates": dates, "cutoffs": [c.isoformat() for c in cutoffs],
            "staffing": staffing, "disruptions": records, "work_owners": owners,
            "seed": payload["seed"], "max_model_sessions_per_arm": payload["max_model_sessions_per_arm"],
            "max_shared_genesis_sessions": payload["max_shared_genesis_sessions"]}


def evaluator_contract(payload, schedule, scenario, input_sha, pair_id):
    require(set(payload) == {"version", "due_local_time", "cases"} and payload["version"] == 1,
            "Unexpected evaluator contract")
    records = schedule["disruptions"]
    roster, _ = roster_intervals(scenario)
    dates, cutoffs = schedule["dates"], schedule["cutoffs"]
    cases = []
    for case in payload["cases"]:
        require(set(case) == CASE_FIELDS, "Case lacks frozen grading criteria")
        opens, due = case["opens_day"], case["due_day"]
        require(type(opens) is int and type(due) is int and 1 <= opens <= due <= len(dates),
                "Case range is invalid")
        sources = [r for r in records if r["case_id"] == case["id"]]
        require(sources and min(r["day"] for r in sources) == opens,
                "Case opening does not match the first admitted record")
        deadline = clock(dates[due - 1], payload["due_local_time"])
        require(deadline <= datetime.fromisoformat(cutoffs[due - 1]),
                "Case deadline occurs after the frozen due-day checkpoint")
        authority = case["authorized_actors"]
        require(isinstance(authority, list) and authority and len(authority) == len(set(authority))
                and all(is_active(roster, name, due) for name in authority),
                "Case authority has an ineligible actor")
        require(all(isinstance(case[key], str) and case[key].strip() for key in ("effect", "rubric", "layer")),
                "Case requires a business layer, witnessed effect, and rubric")
        cases.append({**case, "deadline": deadline.isoformat()})
    require(tuple(c["id"] for c in cases) == ELIGIBLE_WORK, "Evaluator case population changed")
    return {"pair_id": pair_id, "input_sha256": input_sha, "dates": dates,
            "daily_cutoffs": cutoffs, "cases": cases, "comparator_sha256": COMPARATOR_SHA}


def arm_drafts(common_sha, plan_sha, token, schedule):
    for arm in ARMS:
        yield {"arm": arm, "database": f"orgforge_aster_paired_{token}_{arm}",
               "output": f"runs/{arm}", "common_inputs_sha256": common_sha,
               "evaluator_plan_sha256": plan_sha, "model": MODEL, "reasoning_effort": EFFORT,
               "provider": "signed-in ChatGPT", "max_sessions": schedule["max_model_sessions_per_arm"],
               "mode": "ordinary_record_search" if arm == "baseline" else "relate_with_coherence_pass",
               "genesis_snapshot_sha256": None, "status": "INPUT_DRAFT"}


def freeze(out, source, pair_id, comparator):
    import yaml

    require(re.fullmatch(r"[a-z][a-z0-9_]{2,29}", pair_id) is not None, "Invalid pair identifier")
    require(not out.exists() and not out.is_symlink(), "Refusing to replace a freeze or run")
    archive_manifest = get(ARCHIVE / "manifest.json")
    scenario_path = ARCHIVE / "scenario.yaml"
    require(file_sha(scenario_path) == archive_manifest["files"]["scenario.yaml"],
            "Frozen scenario differs from the audited fiction")
    scenario_data = scenario_path.read_bytes()
    scenario = yaml.safe_load(scenario_data)
    sources = allowed_tree(source, source_pins(archive_manifest))
    require(file_sha(comparator) == COMPARATOR_SHA, "The original comparator bytes changed")
    schedule = actor_contract(get(HERE / "actor-scenario.json"), scenario)
    roster = study_roster(scenario, schedule["dates"], sha(scenario_data))
    common = {"pair_id": pair_id, "source_files": sources, "scenario_sha256": sha(scenario_data),
              "schedule_sha256": sha(encode(schedule)), "audit_sha256": file_sha(HERE / "PREFLIGHT.md"),
              "roster_sha256": sha(encode(roster)), "pbc_sha256": file_sha(PBC / "agent_bootstrap.py"),
              "preparer_sha256": file_sha(Path(__file__))}
    common_sha = sha(encode(common))
    plan = evaluator_contract(get(HERE / "evaluation-design.json"), schedule, scenario, common_sha, pair_id)
    plan_sha = sha(encode(plan))
    drafts = {row["arm"]: row for row in arm_drafts(common_sha, plan_sha, pair_id, schedule)}
    out.mkdir()
    actor, evaluation = out / "actor", out / "evaluator"
    actor.mkdir()
    evaluation.mkdir()
    (actor / "scenario.yaml").write_bytes(scenario_data)
    write(actor / "schedule.json", schedule)
    write(actor / "roster.json", roster)
    write(evaluation / "plan.json", plan)
    write(out / "common.json", common)
    for arm, row in drafts.items():
        write(out / f"{arm}-input-draft.json", row)
    report = {"status": "OFFLINE_INPUTS_FROZEN", "pair_id": pair_id,
              "model_calls": 0, "scoreable_runs": 0, "common_inputs_sha256": common_sha,
              "plan_sha256": plan_sha, "source_files": len(sources),
              "business_days": len(schedule["dates"]), "staffing_events": len(schedule["staffing"]),
              "disruptions": len(schedule["disruptions"]), "eligible_cases": len(plan["cases"])}
    write(out / "input-receipt.json", report)
    verify_frozen_inputs(out)
    return report


def verify_frozen_inputs(out):
    common_file, plan_file = out / "common.json", out / "evaluator" / "plan.json"
    schedule_file = out / "actor" / "schedule.json"
    common = get(common_file)
    report = get(out / "input-receipt.json")
    common_sha, plan_sha = file_sha(common_file), file_sha(plan_file)
    require(common_sha == report["common_inputs_sha256"] and plan_sha == report["plan_sha256"],
            "Common input or evaluator freeze changed")
    require(file_sha(schedule_file) == common["schedule_sha256"]
            and file_sha(out / "actor" / "scenario.yaml") == common["scenario_sha256"]
            and file_sha(out / "actor" / "roster.json") == common["roster_sha256"],
            "Actor instructions or inputs changed")
    require({p.name for p in (out / "actor").iterdir()} == {"scenario.yaml", "schedule.json", "roster.json"},
            "Unexpected or evaluator-only file in actor inputs")
    plan = get(plan_file)
    schedule = get(schedule_file)
    require(plan["input_sha256"] == common_sha and plan["pair_id"] == common["pair_id"]
            and plan["dates"] == schedule["dates"] and plan["daily_cutoffs"] == schedule["cutoffs"],
            "Evaluator freeze does not bind to the shared simulation clock")
    for expected in arm_drafts(common_sha, plan_sha, common["pair_id"], schedule):
        require(get(out / f"{expected['arm']}-input-draft.json") == expected,
                "Arm input changed or attempts to grant launch clearance")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prepare = sub.add_parser("freeze")
    prepare.add_argument("out", type=Path)
    prepare.add_argument("source", type=Path)
    prepare.add_argument("comparator", type=Path)
    prepare.add_argument("--pair-id", required=True)
    verify = sub.add_parser("verify-inputs")
    verify.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        report = (freeze(args.out, args.source, args.pair_id, args.comparator)
                  if args.action == "freeze" else verify_frozen_inputs(args.out))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        raise SystemExit(f"Paired input preparation refused: {exc}") from exc
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
