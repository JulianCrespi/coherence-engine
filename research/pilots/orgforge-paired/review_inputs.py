"""Build cutoff-matched evaluator packets from complete live arm receipts."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from relate_arm import digest
from study import ARMS, InvalidStudy, file_sha, get, require, write


def case_receipts(run, native, *, allow_missing=False):
    account = run / "model-ledger.json"
    sealed = run / "case-tool-ledger.json"
    summary_path = run / "native-run-receipt.json"
    if allow_missing and any(not path.exists() for path in (account, sealed, summary_path)):
        return {"case_seal_sha256": None, "by_work": {}}
    summary = get(summary_path)
    cases = get(sealed)
    require(summary["mode"] == "live" and summary["arm"] == cases["arm"] == native["arm"]
            and summary["model_receipt_sha256"] == cases["account_receipt_sha256"]
            == native["model_receipt_sha256"] == file_sha(account)
            and summary["case_tool_receipt_sha256"] == file_sha(sealed)
            and cases["status"] == "verified_cases", "Evaluator case ledger is outside the sealed live arm")
    model = get(account)
    require(model["run_id"] == native["run_id"] and model["arm"] == native["arm"],
            "Evaluator case ledger belongs to a different arm attempt")
    requests = {row["session_id"]: row for row in model["calls"] if "scoped_tools_sha256" in row}
    sessions = run / "runtime" / "case-sessions"
    observed, used = case_session_rows(sessions, requests, allow_missing=allow_missing)
    require(len(requests) == cases["case_sessions"]
            and (allow_missing or used == set(requests)),
            "Evaluator discovered a missing native tool session")
    return {"case_seal_sha256": file_sha(sealed), "model_ledger_sha256": file_sha(account),
            "by_work": dict(observed)}


def case_session_rows(sessions, requests, *, allow_missing=False):
    observed = defaultdict(list)
    used = set()
    for directory in sorted(sessions.glob("session-*")):
        if allow_missing and any(not (directory / name).exists()
                                 for name in ("binding.json", "summary.json", "tools.jsonl")):
            continue
        binding, receipt = get(directory / "binding.json"), get(directory / "summary.json")
        key = receipt["session_id"]
        call = requests.get(key)
        tape = directory / "tools.jsonl"
        require(call and key not in used and directory.name == "session-" + digest(key)
                and receipt["status"] == "completed" and call["response_id"] == receipt["response_id"]
                and receipt["day"] == binding["day"] == call["day"]
                and all(receipt[field] == value for field, value in binding.items())
                and call["scoped_tools_sha256"] == receipt["tool_receipt_sha256"] == file_sha(tape),
                "Evaluator tool trace disagrees with its scoped model session")
        used.add(key)
        tools = [json.loads(line) for line in tape.read_bytes().splitlines()]
        observed[receipt["work"]].append({"work": receipt["work"], "cutoff": receipt["cutoff"], "session": key,
            "principal": receipt["principal"], "assignment": receipt["assignment"],
            "receipt_sha256": file_sha(directory / "summary.json"), "tool_receipt_sha256": file_sha(tape),
            "recipient_dispatches": receipt["recipient_dispatches"],
            "completed_tools": [row for row in tools if row["event"] == "completed"]})
    return observed, used


def native_case_rows(collections, case, day, cutoff, dates, roster):
    from measured_kpi import native_clock, scope_links, witness_projection

    rows = []
    for name, items in collections.items():
        for key, item in items.items():
            record = item["record"]
            if (record.get("case_id") or scope_links(record).get("case_id")) != case["id"]:
                continue
            stamp = record.get("recorded_at") or record.get("timestamp") or record.get("updated_at")
            if stamp is None:
                continue
            recorded = native_clock(stamp)
            if recorded > cutoff:
                continue
            citation = {"collection": name, "id": key, "version": item["version"]}
            entry = {"citation": citation, "record": record, "recorded_at": recorded.isoformat()}
            try:
                _, witness, in_case = witness_projection(citation, case, day, cutoff, collections, dates, roster)
                require(in_case, "Evaluator citation lost its direct case link")
            except InvalidStudy as exc:
                entry["witness_refusal"] = str(exc)
            else:
                entry["witness"] = witness
            rows.append(entry)
    return sorted(rows, key=lambda row: (native_clock(row["recorded_at"]), row["citation"]["id"]))


def prepare(plan_path, baseline, treatment, output):
    from measured_kpi import freeze_contract, native_clock, verify_package

    plan, plan_bytes, schedule, employees, databases = freeze_contract(plan_path)
    roster = {row["name"]: row for row in employees}
    require(not output.exists() and not output.is_symlink(), "Evaluator packet directory already exists")
    evidence = {}
    for arm, run in zip(ARMS, (baseline, treatment), strict=True):
        seal = run / "evaluator-input"
        receipt, digest_value, collections = verify_package(seal, arm, plan, plan_bytes, schedule, databases, employees)
        require(receipt["origin"] == "independent_simulation", "Evaluator packets require independent live arms")
        cases = case_receipts(run, receipt)
        evidence[arm] = (receipt, digest_value, collections, cases)
    output.mkdir()
    checkpoints = {}
    for day, instant in enumerate(plan["daily_cutoffs"], 1):
        cutoff = native_clock(instant)
        payload = {"day": day, "cutoff": instant, "plan_sha256": file_sha(plan_path), "arms": {}}
        for arm, (receipt, digest_value, collections, context) in evidence.items():
            native_close = collections["paired_day_closes"][str(day)]
            cases = []
            for case in plan["cases"]:
                if case["opens_day"] > day:
                    continue
                rows = native_case_rows(collections, case, day, cutoff, plan["dates"], roster)
                tool_context = [row for row in context["by_work"].get(case["id"], ())
                                if native_clock(row["cutoff"]) <= cutoff]
                cases.append({"case": case, "native_witnesses": rows, "case_tool_evidence": tool_context})
            payload["arms"][arm] = {"run_id": receipt["run_id"], "native_receipt_sha256": digest_value,
                "corpus_sha256": receipt["corpus_sha256"], "native_close_version": native_close["version"],
                "case_seal_sha256": context["case_seal_sha256"], "eligible": cases}
        path = output / f"day-{day:02d}.json"
        write(path, payload)
        checkpoints[path.name] = file_sha(path)
    write(output / "manifest.json", {"scope": "independent evaluator read packets",
          "pair_id": plan["pair_id"], "plan_sha256": file_sha(plan_path), "checkpoints": checkpoints})
    return checkpoints


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("treatment", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    proof = prepare(args.plan, args.baseline, args.treatment, args.output)
    print(f"Prepared {len(proof)} matched daily evaluator packets.")


if __name__ == "__main__":
    main()
