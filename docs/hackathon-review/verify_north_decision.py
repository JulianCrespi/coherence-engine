"""Run the judge's three North cases from the Coherence Engine checkout."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from coherence_engine.north_judge_controls import APPROVED, DISCONNECTED, PENDING, run_north_scenario


def main():
    outcomes = {case: run_north_scenario(case) for case in (APPROVED, DISCONNECTED, PENDING)}
    intact, missing, pending = outcomes.values()
    assert intact["sources"] == missing["sources"] == pending["sources"]
    assert {source["source"] for source in intact["sources"]} == {"handoff-note", "scheduler-change"}
    assert [case["rename_connected"] for case in outcomes.values()] == [True, False, True]
    assert [case["target"] for case in outcomes.values()] == ["notify-8", None, "notify-8"]
    assert [case["handoff"]["state"] for case in outcomes.values()] == ["verified", "open", "open"]
    assert [len(case["proposals"]) for case in outcomes.values()] == [1, 0, 1]
    assert [case["status"] for case in outcomes.values()] == ["verified", "unresolved", "approval_pending"]
    assert intact["delivery_approval_denied"] and pending["delivery_approval_denied"]
    assert pending["proposals"][0]["state"] == "proposed"

    original = {"notify-8": 48, "notify-9": 48, "monthly-north": 720, "monthly-south": 720}
    for key, case in outcomes.items():
        simulator = case["simulator"]
        hours = {job["id"]: job["hours"] for job in simulator["jobs"]}
        if key == APPROVED:
            assert hours == {**original, "notify-8": 24}
            assert simulator["effect_count"] == len(case["effects"]) == len(simulator["receipts"]) == 1
            receipt = simulator["receipts"][0]
            assert (receipt["job"], receipt["recipient"], receipt["elapsed"]) == (
                "notify-8", "north-customer-inbox", 24,
            )
        else:
            assert hours == original and simulator["effect_count"] == 0
            assert not case["effects"] and not simulator["receipts"]
    print(json.dumps(outcomes, indent=2))


if __name__ == "__main__":
    main()
