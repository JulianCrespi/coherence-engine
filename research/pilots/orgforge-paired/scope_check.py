"""Verify shared actor visibility and isolated Relate day-close operations offline."""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from native_actor import NativeAdmission, Principal, Record
from relate_arm import RelateArm, TreatmentDenied
from study import InvalidStudy, file_sha, get, require, verify_frozen_inputs, write


def normalized(row):
    return {"id": row["id"], "version": 1, "channel": row["channel"],
            "text": row["title"] + "\n" + row["text"], "audience": row["audience"],
            "source_locator": "authored-disruption:" + row["id"], "effective_at": row["recorded_at"],
            "recorded_at": row["recorded_at"]}


def common_source_records(inputs, employees):
    return [
        Record(source_id=row["id"], version="1", content=row["title"] + "\n" + row["text"],
               kind="work", work_id=row["case_id"], recorded_at=datetime.fromisoformat(row["recorded_at"]),
               effective_at=datetime.fromisoformat(row["recorded_at"]),
               audience=frozenset(employees[name]["assignment"] for name in row["audience"]))
        for row in inputs
    ]


def stamp_set(rows):
    return {(r.source_id, r.version, r.content, r.recorded_at, r.effective_at) for r in rows}


def relate_set(rows):
    return {(r["id"], str(r["version"]), r["text"], datetime.fromisoformat(r["recorded_at"]),
             datetime.fromisoformat(r["effective_at"])) for r in rows}


def no_change(packet):
    require("evaluator" not in packet and "rubric" not in packet and bool(packet["records"]),
            "Scripted night received invalid evidence")
    return {"disposition": "no_change", "note": "Scripted control preserves the original sources."}


def _deny_retired(arm, name, cutoff):
    try:
        arm.read(name, cutoff)
    except TreatmentDenied:
        return
    raise InvalidStudy(f"Relate admitted an inactive assignment for {name} at {cutoff}")


def check(prepared, destination):
    prior = verify_frozen_inputs(prepared)
    actor = prepared / "actor"
    roster = get(actor / "roster.json")
    schedule = get(actor / "schedule.json")
    employees = {row["name"]: row for row in roster["employees"]}
    require(not destination.exists(), "Refusing to overwrite a parity receipt or store")
    destination.mkdir()
    arm = RelateArm(destination / "treatment.rl", roster, case_owners=schedule["work_owners"])
    arm.initialize()
    common_records = common_source_records(schedule["disruptions"], employees)
    control = NativeAdmission(roster, pbc_restore=None, source_provider=lambda _: common_records)
    treatments = [normalized(row) for row in schedule["disruptions"]]
    source_receipt = arm.ingest(treatments)
    require(source_receipt["added"] == len(treatments), "Relate source census changed")
    work = tuple(schedule["work_owners"])
    result = []
    totals = Counter()
    for day, end in enumerate(schedule["cutoffs"], 1):
        counts = Counter()
        cutoff = datetime.fromisoformat(end)
        for name, person in employees.items():
            if not person["from_day"] <= day < person["until_day"]:
                _deny_retired(arm, name, end)
                counts["denied_assignments"] += 1
                continue
            principal = Principal(site="offline_control", kind="employee", name=name,
                                  principal_id=person["agent"], owner=person["owner"],
                                  assignment=person["assignment"], team=person["team"], work_id=None, day=day,
                                  phase="simulation", cutoff=cutoff, session_id=f"offline:{day}:{name}")
            ordinary = {row for key in work
                        for row in stamp_set(control.admitted_records(replace(principal, work_id=key), key).values())}
            relate_rows = relate_set(arm.read(name, end, limit=100))
            require(ordinary == relate_rows, f"Actor source versions differ for Day {day} {name}")
            counts["matching_actor_views"] += 1
            counts["admitted_source_versions"] += len(ordinary)
        scopes = []
        for key, owner in schedule["work_owners"].items():
            ids = [row["id"] for row in schedule["disruptions"]
                   if row["case_id"] == key and row["day"] <= day]
            if ids:
                scopes.append({"case_id": key, "principal": owner, "source_ids": ids})
        receipt = arm.day_close(day, end, scopes, no_change)
        require(receipt["native_readback"] and receipt["before_sha256"] == receipt["after_sha256"],
                f"Treatment day-close source set changed on Day {day}")
        repeat = arm.day_close(day, end, scopes, lambda packet: (_ for _ in ()).throw(
            AssertionError("Night retry repeated the adjudication")))
        require(repeat["idempotent_retry"], f"Treatment night slot repeated on Day {day}")
        counts["reviewed_case_slots"] = len(receipt["dispositions"])
        result.append({"day": day, "cutoff": end, "source_parity": dict(counts), "night": receipt})
        totals.update(counts)
    require(totals["matching_actor_views"] == 236 and totals["denied_assignments"] == 44,
            "Unexpected actor-day admission census")
    report = {"status": "PASS_OFFLINE_SOURCE_PARITY", "scope": "authored disruptions and scripted no-change",
              "common_inputs_sha256": prior["common_inputs_sha256"],
              "treatment_store_sha256": file_sha(destination / "treatment.rl"),
              "native_orgforge_started": False, "qualified_live_model_calls": 0, "scoreable_runs": 0,
              "totals": dict(totals), "days": result}
    write(destination / "scope-receipt.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        report = check(args.prepared, args.destination)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        raise SystemExit(f"Source parity check refused: {exc}") from exc
    print(f"Verified {len(report['days'])} authored-source cutoffs, "
          f"{report['totals']['matching_actor_views']} matching views, and "
          f"{report['totals']['denied_assignments']} denied assignments. Zero model calls.")


if __name__ == "__main__":
    main()
