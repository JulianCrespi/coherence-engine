"""Derive primary deadline judgments from the two sealed native arm packages."""

import argparse
from datetime import datetime, time, timedelta
from pathlib import Path

from measured_kpi import (
    ARMS, SCORECARD, freeze_contract, native_clock, qualifying_effects, scope_links, verify_package, witness_projection,
)
from study import get, require, write

KINDS = {"paired_authorized_action", "paired_independent_effect"}


def business_morning(cutoff):
    value = cutoff.date() + timedelta(days=1)
    while value.weekday() >= 5:
        value += timedelta(days=1)
    return datetime.combine(value, time(9), cutoff.tzinfo).isoformat()


def active_owner(case, day, schedule, people):
    work = case["id"]
    names = (schedule["work_owners"][work], *case["authorized_actors"])
    for name in names:
        member = people.get(name, {})
        if member.get("from_day", day + 1) <= day < member.get("until_day", 0):
            return name
    return None


def assess(arm, run, plan, plan_bytes, schedule, employees, databases):
    native, receipt_sha, collections = verify_package(
        run / "evaluator-input", arm, plan, plan_bytes, schedule, databases, employees)
    require(native["origin"] == "independent_simulation", "Use the completed live pair")
    people = {row["name"]: row for row in employees}
    events = collections["events"]
    by_case = {case["id"]: {key: envelope for key, envelope in events.items()
                           if envelope["record"].get("type") in KINDS
                           and scope_links(envelope["record"]).get("case_id") == case["id"]}
               for case in plan["cases"]}
    judgments, outcomes = [], {}
    for case in plan["cases"]:
        work = case["id"]
        due_at = SCORECARD.instant(case["deadline"])
        eligible = by_case[work]
        for day, clock in enumerate(plan["daily_cutoffs"], 1):
            if day < case["opens_day"]:
                continue
            cutoff = SCORECARD.instant(clock)
            refs, witnesses = [], []
            for key, envelope in eligible.items():
                if native_clock(envelope["record"]["timestamp"]) > cutoff:
                    continue
                ref = {"collection": "events", "id": key, "version": envelope["version"]}
                _, witness, in_case = witness_projection(ref, case, day, cutoff, collections, plan["dates"], people)
                require(in_case, "Native witness crosses case scope")
                refs.append(ref)
                witnesses.append(witness)
            effects = qualifying_effects(witnesses, case)
            next_owner = active_owner(case, day, schedule, people)
            outcome, reason = {}, None
            if effects:
                outcome["action"] = "verified"
                reason = "A distinct active witness reopened the exact authorized and committed native action."
                if day == case["due_day"] and min(effects) <= due_at:
                    outcome["deadline_action"] = "verified"
            elif refs:
                outcome["action"] = "pending"
                reason = "The sealed native action has no qualifying independent witness by this checkpoint."
            if not effects and next_owner is not None:
                outcome["follow_up"] = {"owner":next_owner,"next_check_at":business_morning(cutoff),
                                        "evidence_needed":("Independent witness for the exact authorized action"
                                                           if refs else "Explicit approval, committed change and independent witness")}
            if outcome:
                judgments.append({"day":day,"case_id":work,"cutoff":clock,**outcome,
                                  **({"evidence":refs,"reason":reason} if refs else {})})
            if day == len(plan["daily_cutoffs"]):
                outcomes[work] = {"layer":case["layer"],"due_at":due_at.isoformat(),
                                  "effect_at":min(effects).isoformat() if effects else None,
                                  "status":("on_time" if effects and min(effects) <= due_at else
                                            "late" if effects else "unassessed"),
                                  "evidence":refs,"follow_up":outcome.get("follow_up")}
    return {"arm":arm,"run_id":native["run_id"],"plan_sha256":native["plan_sha256"],
            "native_receipt_sha256":receipt_sha,"corpus_sha256":native["corpus_sha256"],
            "reviewer":"Codex exact-cutoff native effect review","judgments":judgments}, outcomes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("plan","baseline","relate_pass","output"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    plan, plan_bytes, schedule, employees, databases=freeze_contract(args.plan)
    results={arm:assess(arm,getattr(args,arm),plan,plan_bytes,schedule,employees,databases) for arm in ARMS}
    args.output.mkdir(exist_ok=False)
    for arm,(packet,_) in results.items():
        write(args.output/(arm+"-judgments.json"),packet)
    write(args.output/"deadline-cases.json",{"scope":"primary native effects; no semantic labels inferred",
                                            "arm_results":{arm:result[1] for arm,result in results.items()}})


if __name__=="__main__":
    main()
