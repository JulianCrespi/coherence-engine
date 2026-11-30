"""Run the judge's three North cases from the Coherence Engine checkout.

Use its Python 3.14 virtual environment. This review targets commit
e8fde4c46b6dc488f479794b295fcd2cc21683d6 and relate-db 1.2.0.
Each case creates a temporary graph and SQLite simulator. No model is called.
"""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))

import relate
import demo
from demo_store import SEED, approval_token, inspect_simulator


def run_case(seed, approve):
    with TemporaryDirectory() as root, patch.object(demo, "SEED", seed):
        work = Path(root).resolve()
        status = demo.run_demo(
            work, demo.ScriptedModel(), demo.Trace("judge-scripted-control"),
            approve, say=lambda message: None,
        )
        with relate.connect(str(work / "handoff.rl"), read_only=True) as graph:
            sources = graph.execute("MATCH (e:Evidence) RETURN e.id AS id ORDER BY id").data()
            proposals = graph.execute("MATCH (p:Proposal) RETURN count(p) AS n").single()["n"]
        state = inspect_simulator(work / "scheduler.sqlite")
        return {
            "status": status,
            "evidence": [source["id"] for source in sources],
            "proposals": proposals,
            "effects": state["effect_count"],
            "hours": {job["id"]: job["hours"] for job in state["jobs"]},
            "receipts": state["receipts"],
        }


def main():
    # Keep both evidence nodes and their original text. Omit one edge only.
    edge = "       (component)-[:REVISED_BY {scope:'delivery'}]->(change),\n"
    assert SEED.count(edge) == 1, "Review the fixture before running this check."
    outcomes = {
        "intact_and_approved": run_case(SEED, approval_token),
        "only_rename_edge_missing": run_case(SEED.replace(edge, ""), approval_token),
        "approval_withheld": run_case(SEED, lambda proposal: ""),
    }
    intact, missing, pending = outcomes.values()
    assert intact["evidence"] == missing["evidence"] == pending["evidence"]
    assert {"handoff-note", "scheduler-change"} <= set(intact["evidence"])
    assert (intact["status"], intact["proposals"], intact["effects"]) == ("verified", 1, 1)
    assert len(intact["receipts"]) == 1
    receipt = intact["receipts"][0]
    assert (receipt["job"], receipt["recipient"], receipt["elapsed"]) == (
        "notify-8", "north-customer-inbox", 24,
    )
    original = {"notify-8": 48, "notify-9": 48, "monthly-north": 720, "monthly-south": 720}
    assert intact["hours"] == {**original, "notify-8": 24}
    assert (missing["status"], missing["proposals"]) == ("unresolved", 0)
    assert (pending["status"], pending["proposals"]) == ("approval_pending", 1)
    for case in (missing, pending):
        assert case["hours"] == original and case["effects"] == 0 and case["receipts"] == []
    print(json.dumps(outcomes, indent=2))


if __name__ == "__main__":
    main()
