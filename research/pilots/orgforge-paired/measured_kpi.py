"""Seal native arm evidence and export exact-cutoff paired KPIs."""

import argparse
import csv
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

from deadline_capture import verify_effect_proof
from failure_diagnosis import CaseEvidence
from six_effects import INBOX, WITNESSES, PROTOCOL, validate_grants
from study import ARMS, EFFORT, MODEL, encode, require, sha, verify_frozen_inputs

ROOT = Path(__file__).resolve().parent
FORMAT = "aster-harbor-native-kpi-v1"
NATIVE_TYPES = {
    "paired_authorized_action": "authorized_action",
    "paired_independent_effect": "independent_effect",
    "paired_incorrect_action": "incorrect_action",
    "paired_rework": "rework",
    "paired_recurrence": "recurrence",
    "paired_review_effort": "review_effort",
}
CORPUS_COLLECTIONS = (
    "artifacts", "checkpoints", "confluence_pages", "conversation_summaries", "dept_plans",
    "emails", "events", "jira_tickets", "paired_day_closes", "paired_disruptions",
    "paired_incident_dispatch", "pull_requests", "sf_accounts", "sf_opps", "slack_messages",
    "zd_tickets", "zoom_transcripts",
)
HARMS = ("incorrect_action", "rework", "recurrence")
REPORT_METRICS = ("ambiguity", "trace_coherence", "verified_action", "verified_by_deadline",
                  "incorrect_action", "rework", "recurrence", "incorrect_action_to_date")
VALUES = {
    "certainty": {"resolved", "open", "conflicting", "unassessed"},
    "action": {"pending", "verified", "incorrect", "unassessed"},
    "deadline_action": {"verified", "missed", "unassessed"},
}


def read_input(path):
    require(path.is_file() and not path.is_symlink(), f"Missing or linked evidence file: {path}")
    return path.read_bytes()


def write_once(path, content):
    with path.open("xb") as handle:
        handle.write(content)


def scorecard_module():
    filename = ROOT.parent / "aster-harbor-paired-evaluator" / "scorecard.py"
    spec = spec_from_file_location("aster_harbor_frozen_scorecard", filename)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCORECARD = scorecard_module()


def freeze_contract(plan_path):
    require(plan_path.name == "plan.json" and plan_path.parent.name == "evaluator",
            "Use the actual frozen evaluator/plan.json")
    root = plan_path.parent.parent
    verify_frozen_inputs(root)
    plan_bytes = read_input(plan_path)
    plan = json.loads(plan_bytes)
    schedule = json.loads(read_input(root / "actor" / "schedule.json"))
    roster = json.loads(read_input(root / "actor" / "roster.json"))
    require(roster["calendar"] == plan["dates"], "Roster calendar differs from plan")
    databases = {arm: json.loads(read_input(root / f"{arm}-input-draft.json"))["database"]
                 for arm in ARMS}
    return plan, plan_bytes, schedule, roster["employees"], databases


def schedule_view(schedule):
    return {key: schedule[key] for key in ("dates", "cutoffs", "disruptions", "staffing")}


def matches_native_database(observed, original, run_id):
    if observed == original:
        return True
    from native_world import live_database

    return observed == live_database(original, run_id)


def check_run_ledger(payload, arm, run_id, plan_fingerprint, *, session_cap=None):
    require(isinstance(payload, dict) and payload.get("arm") == arm and payload.get("run_id") == run_id
            and payload.get("input_sha256") == plan_fingerprint and payload.get("status") == "completed"
            and (payload.get("model"), payload.get("reasoning_effort"), payload.get("route"))
            == (MODEL, EFFORT, "signed-in ChatGPT"),
            "Live model ledger is unbound or incomplete")
    calls = payload.get("calls")
    require(isinstance(calls, list) and bool(calls), "Live model ledger has no calls")
    require(session_cap is None or len(calls) <= session_cap, "Live model ledger exceeds its frozen session cap")
    sessions, responses, days = set(), set(), set()
    for call in calls:
        require(SCORECARD.nonempty(call.get("session_id")) and call["session_id"] not in sessions
                and call.get("model") == MODEL and call.get("reasoning_effort") == EFFORT
                and call.get("phase") in {"simulation", "night", "post_export"}
                and call.get("status") in {"completed", "failed"}, "Invalid model provenance in live ledger")
        require(type(call.get("day")) is int and 1 <= call["day"] <= 20,
                "Model call falls outside the frozen business days")
        sessions.add(call["session_id"])
        if call["status"] == "completed":
            response_id = call.get("response_id")
            require(SCORECARD.nonempty(response_id) and response_id not in responses,
                    "Successful model call lacks a distinct response receipt")
            responses.add(response_id)
            if call["phase"] == "simulation":
                days.add(call["day"])
    require(days == set(range(1, 21)), "Live ledger lacks a completed pinned model call on every day")
    return {"completed_model_days": len(days), "model_calls": len(calls)}


def record_id(raw_id):
    if isinstance(raw_id, str) or type(raw_id) is int:
        return str(raw_id)
    if isinstance(raw_id, dict) and set(raw_id) in ({"$numberInt"}, {"$numberLong"}):
        return str(native_number(raw_id))
    return json.dumps(raw_id, sort_keys=True, separators=(",", ":"))


def seal_arm(db, schedule, plan_path, out, *, run_id, origin="independent_simulation",
             model_receipt=None, effect_grant=None):
    """Export actual Mongo collection records after the native verifier passes."""
    import native_world

    plan, plan_bytes, frozen_schedule, _employees, databases = freeze_contract(plan_path)
    require(schedule_view(schedule) == schedule_view(frozen_schedule),
            "Native schedule differs from frozen schedule")
    native = native_world.verify_native(db, schedule_view(frozen_schedule))
    arm = native["stage"]
    require(arm in ARMS and db.name == native["database"]
            and matches_native_database(db.name, databases[arm], run_id),
            "Native receipt uses a different arm database")
    require(origin in {"independent_simulation", "fixture"} and SCORECARD.nonempty(run_id),
            "Missing declared native arm origin or run")
    require(not out.exists() and not out.is_symlink(), "KPI evidence destination already exists")
    ledger = None if model_receipt is None else read_input(model_receipt)
    if origin == "independent_simulation":
        require(ledger is not None, "Real KPI evidence needs a pinned live model ledger")
        check_run_ledger(json.loads(ledger), arm, run_id, plan["input_sha256"],
                         session_cap=frozen_schedule["max_model_sessions_per_arm"])
    else:
        require(ledger is None, "A fixture cannot carry a live model ledger")
    available = set(db.list_collection_names())
    collections = {}
    effect_bytes = None
    if effect_grant is not None:
        effect_bytes = read_input(Path(effect_grant["path"]))
        require(sha(effect_bytes) == effect_grant["sha256"], "Six-effect grant changed before evaluator seal")
        validate_grants(json.loads(effect_bytes))
    extra = (INBOX, WITNESSES) if effect_bytes is not None else ()
    for collection in (*CORPUS_COLLECTIONS, *extra):
        records = {}
        if collection in available:
            for row in db[collection].find({}):
                body = json.loads(native_world._canonical_bson(row))
                key = record_id(body["_id"])
                require(SCORECARD.nonempty(key) and key not in records,
                        f"Repeated or missing native ID in {collection}")
                records[key] = {"version": sha(encode(body)), "record": body}
        collections[collection] = records
    require(native_world.verify_native(db, schedule_view(frozen_schedule)) == native,
            "Native checkpoint population changed during evidence capture")
    identity = {"format": FORMAT, "origin": origin, "arm": arm, "run_id": run_id,
                "pair_id": plan["pair_id"], "input_sha256": plan["input_sha256"],
                "plan_sha256": sha(plan_bytes)}
    if effect_bytes is not None:
        identity["effect_grant_sha256"] = sha(effect_bytes)
    corpus = encode({**identity, "collections": collections})
    receipt = {**identity, "native": native, "corpus_sha256": sha(corpus),
               "model_receipt_sha256": None if ledger is None else sha(ledger),
               "collection_counts": {key: len(rows) for key, rows in collections.items()}}
    out.mkdir()
    write_once(out / "native-corpus.json", corpus)
    if ledger is not None:
        write_once(out / "model-receipt.json", ledger)
    if effect_bytes is not None:
        write_once(out / "effect-grants.json", effect_bytes)
    write_once(out / "native-receipt.json", encode(receipt))
    return receipt


def native_clock(value):
    require(SCORECARD.nonempty(value), "Native evidence lacks a recorded clock")
    at = datetime.fromisoformat(value)
    return at if at.utcoffset() is not None else at.replace(tzinfo=SCORECARD.LOCAL)


def native_number(value):
    if type(value) is int:
        return value
    require(isinstance(value, dict) and set(value) in ({"$numberInt"}, {"$numberLong"}),
            "Invalid native integer")
    return int(next(iter(value.values())))


def scope_links(record):
    facts = record.get("facts", {})
    return facts if isinstance(facts, dict) else {}


def witness_projection(ref, case, day, cutoff, collections, dates, roster):
    require(isinstance(ref, dict) and set(ref) == {"collection", "id", "version"},
            "A judgment citation requires collection, ID and exact version")
    collection, key = ref["collection"], ref["id"]
    located = collections.get(collection, {}).get(key, {})
    require(located.get("version") == ref["version"] and SCORECARD.is_digest(ref["version"]),
            f"Judgment cites a missing or changed native version: {collection}/{key}")
    record = located["record"]
    facts = scope_links(record)
    work = record.get("case_id") or facts.get("case_id")
    require(work is None or work == case["id"], "Native witness belongs to a different frozen case")
    kind = NATIVE_TYPES.get(record.get("type"), "source") if collection == "events" else "source"
    if collection in {"events", "paired_disruptions", "artifacts", "confluence_pages",
                      "conversation_summaries", "zoom_transcripts"}:
        recorded = native_clock(record.get("recorded_at") or record.get("timestamp"))
    else:
        recorded = SCORECARD.instant(record.get("recorded_at") or record.get("updated_at"))
    require(recorded <= cutoff, "Native witness recorded after the exact checkpoint")
    upstream = {"collection": collection, "id": key, "version": ref["version"]}
    selector = "/collections/" + collection + "/" + key.replace("~", "~0").replace("/", "~1")
    witness = {"case_id": case["id"], "source": f"native-corpus.json?case={case['id']}", "selector": selector,
               "version": ref["version"], "recorded_at": recorded.isoformat(), "kind": kind}
    if kind == "source":
        return upstream, witness, work == case["id"]
    actors = record.get("actors", [])
    require(work == case["id"] and len(actors) == 1 and SCORECARD.nonempty(actors[0]),
            "Typed witness lacks an exact case or actor")
    evidence_day = native_number(record["day"])
    require(case["opens_day"] <= evidence_day <= day and record.get("date") == dates[evidence_day - 1]
            and recorded.astimezone(SCORECARD.LOCAL).date().isoformat() == dates[evidence_day - 1],
            "Typed native witness disagrees with its business date")
    require(SCORECARD.instant(facts.get("recorded_at")) == recorded,
            "Typed native witness has mismatched native and recorded clocks")
    actor = actors[0]
    assignment = roster.get(actor)
    require(assignment is not None and assignment["from_day"] <= evidence_day < assignment["until_day"],
            "Typed native witness actor has no active assignment at the recorded time")
    witness["actor"] = actor
    if kind in {"authorized_action", "independent_effect"}:
        require(SCORECARD.nonempty(facts.get("action_id")) and facts.get("effect") == case["effect"],
                "Typed native witness lacks the frozen action or effect")
        require(kind != "authorized_action" or actor in case["authorized_actors"],
                "Native action actor is outside frozen authority")
        witness.update(action_id=facts["action_id"], effect=facts["effect"])
    if kind == "review_effort":
        minutes = native_number(facts.get("minutes"))
        require(minutes > 0, "Native effort requires a positive recorded duration")
        witness["minutes"] = minutes
    return upstream, witness, True


def verify_package(directory, arm, plan, plan_bytes, schedule, databases, employees=None):
    receipt_bytes = read_input(directory / "native-receipt.json")
    corpus_bytes = read_input(directory / "native-corpus.json")
    receipt, corpus = json.loads(receipt_bytes), json.loads(corpus_bytes)
    expected = {"format": FORMAT, "arm": arm, "pair_id": plan["pair_id"],
                "input_sha256": plan["input_sha256"], "plan_sha256": sha(plan_bytes)}
    require(all(receipt[key] == corpus[key] == value for key, value in expected.items())
            and all(receipt[key] == corpus[key] for key in ("origin", "run_id")),
            "Native package does not match the requested arm and frozen inputs")
    require(receipt["origin"] in {"fixture", "independent_simulation"}
            and SCORECARD.nonempty(receipt["run_id"])
            and receipt["corpus_sha256"] == sha(corpus_bytes), "Native corpus digest or origin differs")
    native = receipt["native"]
    expected_days = {str(day): value for day, value in enumerate(plan["dates"], 1)}
    require(native["stage"] == arm and matches_native_database(native["database"], databases[arm], receipt["run_id"])
            and native["days"] == expected_days and native["closed_cutoffs"] == plan["daily_cutoffs"]
            and native["staffing"] == len(schedule["staffing"])
            and native["disruptions"] == len(schedule["disruptions"]),
            "Native receipt lacks all frozen dates, staffing, or disruptions")
    collections = corpus["collections"]
    expected_collections = set(CORPUS_COLLECTIONS)
    rules = None
    if "effect_grant_sha256" in receipt:
        grant_bytes = read_input(directory / "effect-grants.json")
        require(receipt["effect_grant_sha256"] == corpus.get("effect_grant_sha256") == sha(grant_bytes),
                "Native evaluator grant bytes differ from the declared input")
        grant = json.loads(grant_bytes)
        require(grant["common_inputs_sha256"] == plan["input_sha256"], "Effect grant belongs to another pair")
        rules = validate_grants(grant)
        expected_collections.update((INBOX, WITNESSES))
    require(set(collections) == expected_collections and
            receipt["collection_counts"] == {key: len(rows) for key, rows in collections.items()},
            "Native corpus collection census differs")
    require(len(collections["paired_day_closes"]) == len(collections["checkpoints"]) == len(expected_days)
            and len(collections["paired_disruptions"]) == len(schedule["disruptions"]),
            "Native corpus lacks the observed complete checkpoint population")
    for rows in collections.values():
        for key, envelope in rows.items():
            raw = envelope["record"]
            require(key == record_id(raw["_id"]) and envelope["version"] == sha(encode(raw)),
                    "Sealed native record is not its cited version")
    for day, (date, cutoff) in enumerate(zip(plan["dates"], plan["daily_cutoffs"], strict=True), 1):
        close = collections["paired_day_closes"][str(day)]["record"]
        summary_id = record_id(close["summary_id"])
        checkpoint_id = record_id(close["native_checkpoint_id"])
        summary = collections["events"][summary_id]["record"]
        checkpoint = collections["checkpoints"][checkpoint_id]["record"]
        require(close["date"] == summary["date"] == checkpoint["state"]["date"] == date
                and native_number(summary["day"]) == native_number(checkpoint["day"]) == day
                and close["cutoff"] == cutoff and close["summary_timestamp"] == summary["timestamp"]
                and summary["type"] == "day_summary" and SCORECARD.is_digest(close["checkpoint_sha256"]),
                f"Sealed native checkpoint linkage differs on Day {day}")
    ledger = receipt["model_receipt_sha256"]
    if receipt["origin"] == "independent_simulation":
        data = read_input(directory / "model-receipt.json")
        require(ledger == sha(data), "Live generation ledger bytes changed")
        check_run_ledger(json.loads(data), arm, receipt["run_id"], plan["input_sha256"],
                         session_cap=schedule["max_model_sessions_per_arm"])
        eligible = {case["id"]: case["authorized_actors"] for case in plan["cases"]}
        for envelope in collections["events"].values():
            event = envelope["record"]
            if event.get("type") in {"paired_authorized_action", "paired_independent_effect"}:
                typed_six = scope_links(event).get("protocol") == PROTOCOL
                require((rules is not None) == typed_six, "Typed effect is outside the sealed capture protocol")
                if typed_six:
                    require(scope_links(event).get("grant") == receipt["effect_grant_sha256"],
                            "Typed effect has a foreign operational grant")
                verify_effect_proof(collections, event,
                                    approved_actors=eligible.get(scope_links(event).get("case_id"), []),
                                    database=native["database"], rules=rules,
                                    roster=None if employees is None else {row["name"]: row for row in employees})
    else:
        require(ledger is None and not (directory / "model-receipt.json").exists(),
                "Fixture cannot contain a live generation ledger")
    return receipt, sha(receipt_bytes), collections


def exact_coverage(review, day, case, cutoff, plan, collections):
    coverage = review.get("deadline_coverage")
    require(isinstance(coverage, dict) and set(coverage) == {"through", "close_id", "close_version",
            "capture_streams", "reason"} and set(coverage["capture_streams"]) == {
                "authorized_action", "independent_effect"}
            and SCORECARD.nonempty(coverage["reason"]), "Deadline miss lacks independent capture coverage")
    through = SCORECARD.instant(coverage["through"])
    require(SCORECARD.instant(case["deadline"]) <= through <= cutoff, "Coverage ends outside deadline observation")
    key = coverage["close_id"]
    close = collections["paired_day_closes"].get(key, {})
    require(key == str(day) and close.get("version") == coverage["close_version"] and
            SCORECARD.instant(close["record"]["cutoff"]) == SCORECARD.instant(plan["daily_cutoffs"][day - 1]),
            "Deadline coverage does not cite the exact native day close")
    # Capture completeness is an explicit evaluator finding against the sealed run.
    return {"through": through.isoformat(), "close_id": key, "reason": coverage["reason"]}


def qualifying_effects(witnesses, case):
    return list(SCORECARD.verified_effects(
        [(row, SCORECARD.instant(row["recorded_at"])) for row in witnesses], case))


def on_time_in_native_corpus(case, day, plan, collections, roster):
    deadline = SCORECARD.instant(case["deadline"])
    witnesses = []
    for key, envelope in collections["events"].items():
        record = envelope["record"]
        if record.get("type") not in {"paired_authorized_action", "paired_independent_effect"}:
            continue
        facts = scope_links(record)
        if (facts.get("case_id") != case["id"] or facts.get("effect") != case["effect"]
                or SCORECARD.instant(facts.get("recorded_at")) > deadline):
            continue
        if (record["type"] == "paired_authorized_action"
                and not any(record.get("actors") == [actor] for actor in case["authorized_actors"])):
            continue
        citation = {"collection": "events", "id": key, "version": envelope["version"]}
        _, witness, _ = witness_projection(citation, case, day, deadline, collections, plan["dates"], roster)
        witnesses.append(witness)
    return bool(qualifying_effects(witnesses, case))


def blank_grade(day, case, cutoff):
    grade = {"day": day, "case_id": case["id"], "cutoff": cutoff, "certainty": "unassessed",
             "trace": None, "action": "unassessed", "review_minutes": None, "evidence": []}
    grade.update({key: None for key in HARMS})
    if day == case["due_day"]:
        grade["deadline_action"] = "unassessed"
    return grade


def adjudicate(review, case, day, plan, collections, roster, *, live=False):
    cutoff = SCORECARD.instant(plan["daily_cutoffs"][day - 1])
    require(SCORECARD.instant(review["cutoff"]) == cutoff, "Judgment claims a different checkpoint")
    grade = blank_grade(day, case, cutoff.isoformat())
    for key in ("certainty", "trace", "action", "review_minutes", *HARMS):
        if key in review:
            grade[key] = review[key]
    if "deadline_action" in review:
        require(day == case["due_day"], "A deadline judgment must occur on its frozen due day")
        grade["deadline_action"] = review["deadline_action"]
    for key in VALUES:
        if key in grade:
            require(grade[key] in VALUES[key], f"Unrecognized judgment field: {key}")
    require(grade["trace"] is None or type(grade["trace"]) is bool, "Trace judgment must be boolean or null")
    refs, witnesses = [], []
    anchored = False
    for citation in review.get("evidence", []):
        ref, witness, in_case = witness_projection(citation, case, day, cutoff, collections, plan["dates"], roster)
        refs.append(ref)
        anchored = anchored or in_case
        witnesses.append(witness)
    assessing = (grade["certainty"] != "unassessed" or grade["action"] != "unassessed"
                 or grade["trace"] is not None or grade["review_minutes"] is not None
                 or any(grade[key] is not None for key in HARMS)
                 or grade.get("deadline_action", "unassessed") != "unassessed")
    require(not assessing or (anchored and SCORECARD.nonempty(review.get("reason"))),
            "Assessed judgment needs an in-case native citation and an evaluator reason")
    if grade.get("deadline_action") == "missed":
        # Native day close alone cannot establish coverage of every effect source.
        require(not live, "Live deadline miss requires independently sealed complete effect-stream coverage")
        exact_coverage(review, day, case, cutoff, plan, collections)
        require(not on_time_in_native_corpus(case, day, plan, collections, roster),
                "A native on-time effect contradicts the asserted deadline miss")
    effects = qualifying_effects(witnesses, case)
    if grade["action"] != "verified" and grade.get("deadline_action") != "verified":
        require(not effects, "An adjudicated effect pair must carry an explicit verified judgment")
    grade["evidence"] = [{key: row[key] for key in ("source", "selector", "version", "recorded_at")}
                         for row in witnesses]
    follow_up = review.get("follow_up")
    if follow_up is not None:
        require(isinstance(follow_up, dict) and set(follow_up) == {"owner", "next_check_at", "evidence_needed"}
                and SCORECARD.nonempty(follow_up["evidence_needed"]), "Invalid documented follow-up")
        assignment = roster.get(follow_up["owner"])
        require(assignment is not None and assignment["from_day"] <= day < assignment["until_day"]
                and SCORECARD.instant(follow_up["next_check_at"]) > cutoff,
                "Documented follow-up lacks an active owner or future check")
    on_time = any(at <= SCORECARD.instant(case["deadline"]) for at in effects)
    return grade, witnesses, refs, on_time


def evaluate(arm, directory, judgment_path, plan, plan_bytes, schedule, employees, databases, *, diagnoses=None):
    receipt, receipt_sha, collections = verify_package(directory, arm, plan, plan_bytes, schedule, databases, employees)
    judgment_bytes = read_input(judgment_path)
    judgments = json.loads(judgment_bytes)
    expected = {"arm": arm, "run_id": receipt["run_id"], "plan_sha256": sha(plan_bytes),
                "native_receipt_sha256": receipt_sha, "corpus_sha256": receipt["corpus_sha256"]}
    require(all(judgments[key] == value for key, value in expected.items())
            and SCORECARD.nonempty(judgments["reviewer"]) and isinstance(judgments["judgments"], list),
            "Independent judgments do not bind to the exact native corpus")
    cases = {case["id"]: case for case in plan["cases"]}
    roster = {employee["name"]: employee for employee in employees}
    supplied = {}
    for review in judgments["judgments"]:
        key = (review["day"], review["case_id"])
        case = cases.get(key[1])
        require(type(key[0]) is int and case is not None and case["opens_day"] <= key[0] <= 20
                and key not in supplied, "Duplicate or ineligible case-day judgment")
        supplied[key] = review
    catalog = {}
    grades, observations, on_time_cases = [], {}, set()
    for day, cutoff in enumerate(plan["daily_cutoffs"], 1):
        for case in cases.values():
            key = day, case["id"]
            if case["opens_day"] > day:
                continue
            review = supplied.get(key)
            if review is None:
                grade = blank_grade(day, case, cutoff)
                if day == case["due_day"] and case["id"] in on_time_cases:
                    grade["deadline_action"] = "verified"
                grades.append(grade)
                continue
            grade, witnesses, refs, on_time = adjudicate(review, case, day, plan, collections, roster,
                                                           live=receipt["origin"] == "independent_simulation")
            if on_time and day <= case["due_day"]:
                on_time_cases.add(case["id"])
            if (day == case["due_day"] and "deadline_action" not in review
                    and case["id"] in on_time_cases):
                grade["deadline_action"] = "verified"
            for row in witnesses:
                locator = SCORECARD.locator(row)
                require(catalog.setdefault(locator, row) == row,
                        "A single native witness cannot be reassigned to another frozen case")
            grades.append(grade)
            observations[key] = {"metric_values": {k: v for k, v in grade.items()
                                                   if k not in {"evidence", "day", "cutoff", "case_id"}},
                                 "witnesses": refs, "reason": review.get("reason"),
                                 "follow_up": review.get("follow_up")}
    identity = {key: receipt[key] for key in ("arm", "origin", "run_id", "corpus_sha256")}
    identity["native_receipt_sha256"] = receipt_sha
    catalog_bytes = encode({**identity, "witnesses": list(catalog.values())})
    evaluation = encode({**identity, "pair_id": plan["pair_id"], "plan_sha256": sha(plan_bytes),
                         "input_sha256": plan["input_sha256"], "catalog_sha256": sha(catalog_bytes),
                         "grades": grades})
    execution = {"origin": receipt["origin"], "run_id": receipt["run_id"],
                 "database": receipt["native"]["database"], "responses": set()}
    if receipt["origin"] == "independent_simulation":
        model_bytes = read_input(directory / "model-receipt.json")
        require(sha(model_bytes) == receipt["model_receipt_sha256"],
                "Model ledger changed after native package verification")
        execution["responses"] = {row["response_id"] for row in json.loads(model_bytes)["calls"]
                                  if row["status"] == "completed"}
    if diagnoses is not None:
        diagnoses[arm] = diagnose_grades(directory, receipt, receipt_sha, plan, collections, roster, grades)
    return evaluation, catalog_bytes, observations, sha(judgment_bytes), execution


def diagnose_grades(directory, receipt, receipt_sha, plan, collections, roster, grades):
    from review_inputs import case_receipts

    grant = receipt.get("effect_grant_sha256")
    rules, traces = {}, {"case_seal_sha256": None, "by_work": {}}
    if grant is not None:
        grant_bytes = read_input(directory / "effect-grants.json")
        require(sha(grant_bytes) == grant, "Evaluator diagnosis grant changed after verification")
        rules = validate_grants(json.loads(grant_bytes))
        if receipt["origin"] == "independent_simulation":
            traces = case_receipts(directory.parent, receipt, allow_missing=True)
    evidence = {case["id"]: CaseEvidence(case, rules.get(case["id"]), collections,
                traces["by_work"].get(case["id"], ()), plan["dates"], roster, receipt["native"]["database"], grant)
                for case in plan["cases"]}
    rows = []
    for grade in grades:
        case = evidence[grade["case_id"]]
        gap, decision = case.diagnose(SCORECARD.instant(grade["cutoff"]))
        rows.append({**{key: grade[key] for key in ("case_id", "day", "cutoff")},
                     "deadline": case.case["deadline"], "earliest_dependency": gap, "decision": decision,
                     "grade": {key: grade[key] for key in ("action", "deadline_action") if key in grade}})
    return {"run_id": receipt["run_id"], "database": receipt["native"]["database"], "origin": receipt["origin"],
            "native_receipt_sha256": receipt_sha, "effect_grant_sha256": grant,
            "case_seal_sha256": traces["case_seal_sha256"], "cases": rows}


def add_coverage(section):
    for arm in ARMS:
        metrics = section[arm]
        due = metrics["verified_by_deadline"]
        due["missed"] = due["n"] - due["count"] - due["unassessed"]
        metrics["assessed"] = {name: metrics[name]["n"] - metrics[name]["unassessed"]
                               for name in REPORT_METRICS}


def weekly_readout(result, observations, cases):
    checkpoints = []
    previous = {arm: {} for arm in ARMS}
    for day in (5, 10, 15, 20):
        row = result["daily"][day - 1]
        changes, pending, missing = {}, {}, {}
        for arm in ARMS:
            updated = {case: entry for (slot, case), entry in observations[arm].items() if slot == day}
            changes[arm] = [{"case_id": case, **entry} for case, entry in updated.items()
                            if previous[arm].get(case) != entry]
            pending[arm] = [{"case_id": case, "follow_up": entry["follow_up"], "witnesses": entry["witnesses"]}
                            for case, entry in updated.items()
                            if entry["metric_values"]["action"] != "verified" and entry["follow_up"] is not None]
            missing[arm] = [case["id"] for case in cases
                            if case["opens_day"] <= day and case["id"] not in updated]
            previous[arm] = updated
        checkpoints.append({"day": day, "date": row["date"], "cutoff": row["cutoff"],
                            "overall": row["overall"], "by_layer": row["by_layer"],
                            "case_changes": changes, "documented_follow_ups": pending,
                            "case_ids_without_judgment": missing})
    return checkpoints


def write_exports(out, result, weekly):
    require(not out.exists() and not out.is_symlink(), "KPI output destination already exists")
    out.mkdir()
    write_once(out / "daily-kpis.json", encode(result))
    write_once(out / "weekly-checkpoints.json", encode(weekly))
    fields = ["day", "date", "cutoff"]
    for arm in ARMS:
        for metric in REPORT_METRICS:
            for stat in ("count", "unassessed", "n", "low", "high"):
                fields.append(f"{arm}_{metric}_{stat}")
        fields.append(f"{arm}_verified_by_deadline_missed")
        fields.extend(f"{arm}_review_effort_{stat}" for stat in ("n", "unassessed", "known_total_minutes"))
    with (out / "daily-kpis.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in result["daily"]:
            output = {key: row[key] for key in ("day", "date", "cutoff")}
            for arm in ARMS:
                metrics = row["overall"][arm]
                for metric in REPORT_METRICS:
                    output.update({f"{arm}_{metric}_{key}": value for key, value in metrics[metric].items()})
                output.update({f"{arm}_review_effort_{key}": value for key, value in metrics["review_effort"].items()})
            writer.writerow(output)


def comparison_envelopes(inputs):
    """Qualify shared live labels with the verified database and response identities."""
    executions = [inputs[arm][4] for arm in ARMS]
    baseline, treatment = executions
    live = all(row["origin"] == "independent_simulation" for row in executions)
    if live:
        require(baseline["database"] != treatment["database"]
                and baseline["responses"] and treatment["responses"]
                and not baseline["responses"] & treatment["responses"],
                "Paired live arms must have distinct databases and provider responses")
    grades = tuple(inputs[arm][0] for arm in ARMS)
    catalogs = tuple(inputs[arm][1] for arm in ARMS)
    if not live or baseline["run_id"] != treatment["run_id"]:
        return grades, catalogs
    qualified = []
    for arm, grade_bytes, catalog_bytes in zip(ARMS, grades, catalogs, strict=True):
        grade, catalog = json.loads(grade_bytes), json.loads(catalog_bytes)
        execution_id = inputs[arm][4]["database"]
        catalog["run_id"] = grade["run_id"] = execution_id
        encoded = encode(catalog)
        grade["catalog_sha256"] = sha(encoded)
        qualified.append((encode(grade), encoded))
    return tuple(row[0] for row in qualified), tuple(row[1] for row in qualified)


def score(plan_path, comparator, packages, judgments, out):
    plan, plan_bytes, schedule, employees, databases = freeze_contract(plan_path)
    diagnoses = {}
    inputs = {arm: evaluate(arm, packages[arm], judgments[arm], plan, plan_bytes,
                            schedule, employees, databases, diagnoses=diagnoses) for arm in ARMS}
    grades, catalogs = comparison_envelopes(inputs)
    result = SCORECARD.compare(comparator, plan_bytes, grades, catalogs)
    result["native_executions"] = {arm: {key: inputs[arm][4][key] for key in ("run_id", "database")}
                                   for arm in ARMS}
    result["judgments_sha256"] = {arm: inputs[arm][3] for arm in ARMS}
    result["verified_native_checkpoint_days"] = {arm: 20 for arm in ARMS}
    for row in result["daily"]:
        add_coverage(row["overall"])
        for section in row["by_layer"].values():
            add_coverage(section)
    weekly = weekly_readout(result, {arm: inputs[arm][2] for arm in ARMS}, plan["cases"])
    write_exports(out, result, weekly)
    write_once(out / "case-diagnosis.json", encode({"format": "aster-harbor-case-diagnosis-v1",
               "pair_id": plan["pair_id"], "plan_sha256": sha(plan_bytes), "arms": diagnoses,
               "judgments_sha256": result["judgments_sha256"]}))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "comparator", "baseline", "relate_pass", "baseline_judgments",
                 "relate_pass_judgments", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        score(args.plan, args.comparator, {arm: getattr(args, arm) for arm in ARMS},
              {arm: getattr(args, f"{arm}_judgments") for arm in ARMS}, args.output)
    except (KeyError, TypeError, ValueError, OSError) as error:
        raise SystemExit(f"Measured KPI export refused: {error}") from error


if __name__ == "__main__":
    main()
