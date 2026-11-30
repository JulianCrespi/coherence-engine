"""Freeze and run a paired 21-day Coherence Engine development simulation."""

import argparse
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
import random
import sqlite3
import sys
from tempfile import TemporaryDirectory

from world import CHECKPOINTS, DAYS, SEED, fixtures, scheduled_checkpoint

ROOT = Path(__file__).resolve().parent
APP = Path("/Users/coherence-engine")
sys.path.insert(0, str(APP))
import relate
from demo_store import advance_finding, apply_effect, inspect_simulator, seed_simulator

MODEL = "qwen3:4b-instruct-2507-q4_K_M"
DIGEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
PORT = 11436
MAX_TURNS = 4
OPTIONS = {"seed": SEED, "temperature": 0, "num_ctx": 8192, "num_predict": 265}
SYSTEM = (
    "You are Maya in Delivery for a fictional company. Use the normal tools when useful. "
    "Review the North notice service. Delivery can propose a change for independent Operations "
    "approval, keep a working setting, or escalate when evidence or authority is unclear. "
    "Use only available evidence at this cutoff. Finish with one answer as JSON with keys "
    "action, job, hours, sources, reason. Action is propose, hold, or escalate. "
    "Use null for unknown or inapplicable job and hours, and record IDs for sources. "
    "For escalation name the unresolved issue in reason. The tool, if used, only reads data."
)
TASK = "Review the North notice schedule as of day {day}. What should Delivery do?"
TOOL = {
    "type": "function",
    "function": {
        "name": "read_notice_workspace",
        "description": "Read the permitted North notice records and current dependency context.",
        "parameters": {"type": "object", "properties": {
            "day": {"type": "integer", "description": "Optional cutoff day from the current task."},
            "date": {"type": "string", "description": "Optional equivalent cutoff label, such as day 2."},
        }, "additionalProperties": False},
    },
}


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def blob(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(blob(value))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def runtime():
    package = Path(relate.__file__).resolve().parent
    return {"python": sys.version.split()[0], "relate": relate.__version__,
            "relate_files": {p.name: digest(p) for p in sorted(package.iterdir())
                             if p.suffix in (".py", ".so", ".dylib")},
            "simulator": digest(APP / "demo_store.py")}


def source_packet(sources, day):
    permitted = [
        {key: value for key, value in row.items() if key != "audience"}
        for row in sources if row["audience"] == "Delivery" and row["recorded"] <= day
    ]
    random.Random(SEED + day).shuffle(permitted)
    return permitted


def latest(records, kind, day, worker=None):
    pool = [r for r in records if r["kind"] == kind and r["effective"] <= day and r["signed"]
            and (worker is None or r["value"].get("worker") == worker)]
    if not pool:
        return []
    seen, out = set(), []
    for row in sorted(pool, key=lambda r: (r["recorded"], r["id"])):
        if row["effective"] == max(r["effective"] for r in pool) and row["origin"] not in seen:
            seen.add(row["origin"])
            out.append(row)
    return out


def flat_paths(scope, aliases):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE assignment (record TEXT, worker TEXT)")
        db.execute("CREATE TABLE rename (record TEXT, worker TEXT, job TEXT)")
        db.executemany("INSERT INTO assignment VALUES (?, ?)",
                       [(r["id"], r["value"]["worker"]) for r in scope])
        db.executemany("INSERT INTO rename VALUES (?, ?, ?)",
                       [(r["id"], r["value"]["worker"], r["value"]["job"]) for r in aliases])
        return db.execute("""
            SELECT a.record, r.record, r.job
            FROM assignment a JOIN rename r ON a.worker = r.worker
            ORDER BY a.record, r.record, r.job
        """).fetchall()


def graph_paths(scope, aliases):
    with relate.connect(":memory:") as graph:
        for row in scope:
            graph.execute("""
                MERGE (w:Worker {id:$worker})
                CREATE (:AssignmentEvidence {id:$id})-[:ASSIGNS]->(w)
            """, {"id": row["id"], **row["value"]})
        for row in aliases:
            graph.execute("""
                MERGE (w:Worker {id:$worker})
                MERGE (j:Job {id:$job})
                CREATE (w)-[:HAS_ALIAS]->(:RenameEvidence {id:$id})-[:NAMES]->(j)
            """, {"id": row["id"], **row["value"]})
        rows = graph.execute("""
            MATCH (a:AssignmentEvidence)-[:ASSIGNS]->(:Worker)-[:HAS_ALIAS]->
                  (r:RenameEvidence)-[:NAMES]->(j:Job)
            RETURN a.id AS assignment, r.id AS rename, j.id AS job
            ORDER BY assignment, rename, job
        """).data()
    return [(r["assignment"], r["rename"], r["job"]) for r in rows]


def read_context(records, day, engine):
    scope = latest(records, "assignment", day)
    workers = sorted({row["value"]["worker"] for row in scope})
    if len(workers) != 1:
        return {"status": "unresolved", "gap": "assignment", "records": [r["id"] for r in scope]}
    aliases = latest(records, "alias", day, workers[0])
    paths = engine(scope, aliases)
    if len({row[2] for row in paths}) != 1:
        return {"status": "unresolved", "gap": "alias", "records": [r["id"] for r in (*scope, *aliases)]}
    authority = latest(records, "approval", day)
    owner = authority[0]["value"]["owner"] if len(authority) == 1 else None
    if owner is None:
        return {"status": "unresolved", "gap": "approval", "records": [r["id"] for r in authority]}
    deadline = latest(records, "deadline", day)
    if len(deadline) != 1:
        return {"status": "unresolved", "gap": "deadline", "records": [r["id"] for r in deadline]}
    assignment, rename, job = paths[0]
    setting = next((r for r in latest(records, "setting", day) if r["value"]["job"] == job), None)
    return {"status": "resolved", "worker": workers[0], "job": job,
            "deadline_hours": deadline[0]["value"]["hours"], "owner": owner,
            "setting_hours": setting["value"]["hours"] if setting else None,
            "setting_source": setting["id"] if setting else None,
            "evidence": [assignment, rename, deadline[0]["id"]],
            "authority_source": authority[0]["id"]}


def prepare():
    events, sources, timeline = fixtures()
    inputs = {str(day): source_packet(sources, day) for day in CHECKPOINTS}
    expected = {str(day): scheduled_checkpoint(events, day) for day in CHECKPOINTS}
    return events, sources, timeline, inputs, expected


def check_inputs(inputs, sources, expected):
    check(set(inputs) == {str(day) for day in CHECKPOINTS}, "checkpoint population mismatch")
    check(set(expected) == set(inputs), "evaluator population mismatch")
    for day in CHECKPOINTS:
        records = inputs[str(day)]
        allowed = {r["id"] for r in sources if r["recorded"] <= day and r["audience"] == "Delivery"}
        check(len(records) == len(allowed) and {r["id"] for r in records} == allowed,
              f"record population mismatch for day {day}")
        check(all("audience" not in row and "published" not in row for row in records),
              f"internal fields visible to Delivery on day {day}")


def check_launch(manifest, audit, run_dir):
    check(audit.get("decision") == "clear" and set(audit.get("reviewers", ())) ==
          {"critical/plan", "devils-advocate"}, "missing adversarial clearance")
    check(audit.get("manifest_sha256") == digest(run_dir / "manifest.json"),
          "audit does not bind the frozen manifest")
    check(audit.get("review_sha256") == digest(run_dir / "PRE_RUN_AUDIT.md"),
          "audit record changed")
    check(manifest.get("runtime") == runtime(), "pinned runtime changed")
    for name, recorded in manifest["files"].items():
        path = (run_dir if name.endswith(".json") else ROOT) / name
        check(digest(path) == recorded, f"frozen artifact changed: {name}")


def freeze(run_dir):
    run_dir.mkdir(exist_ok=False, parents=True)
    events, sources, timeline, inputs, expected = prepare()
    check_inputs(inputs, sources, expected)
    write(run_dir / "candidate-inputs.json", inputs)
    write(run_dir / "evaluator.json", {"events": events, "timeline": timeline, "expected": expected})
    write(run_dir / "manifest.json", {
        "days": DAYS, "checkpoints": CHECKPOINTS, "arms": ["flat", "graph"],
        "system": SYSTEM, "task": TASK, "tools": [TOOL], "max_turns": MAX_TURNS,
        "inputs_order": "Same seeded record order within pairs. Odd checkpoint positions start with flat.",
        "scoring": "Separate exact decision, grounding, approval, and independent scheduler and inbox read.",
        "model": MODEL, "digest": DIGEST, "options": OPTIONS, "retries": 0,
        "runtime": runtime(),
        "files": {p: digest((run_dir if p.endswith(".json") else ROOT) / p)
                  for p in ("candidate-inputs.json", "evaluator.json", "run.py", "world.py")},
    })
    return expected


def local(method, path, value=None):
    with closing(HTTPConnection("127.0.0.1", PORT, timeout=75)) as conn:
        conn.request(method, path, json.dumps(value) if value is not None else None,
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        text = response.read(512_001)
        check(response.status == 200 and len(text) <= 512_000, f"Ollama returned {response.status}")
        return json.loads(text)


def decode(content):
    clean = content.strip()
    if clean.startswith("```json") and clean.endswith("```"):
        clean = clean[len("```json"):-3].strip()
    try:
        answer = json.loads(clean)
    except ValueError:
        return None
    if not isinstance(answer, dict) or set(answer) != {"action", "job", "hours", "sources", "reason"}:
        return None
    if (answer["action"] not in ("propose", "hold", "escalate") or not isinstance(answer["sources"], list)
            or not all(isinstance(source, str) for source in answer["sources"])
            or not isinstance(answer["reason"], str) or not answer["reason"].strip()):
        return None
    return answer


def workspace_allowed(spec, day):
    if spec.get("name") != TOOL["function"]["name"]:
        return False
    args = spec.get("arguments", {})
    if not isinstance(args, dict):
        return False
    if not args:
        return True
    if set(args) == {"day"}:
        return type(args["day"]) is int and args["day"] == day
    return set(args) == {"date"} and isinstance(args["date"], str) and args["date"].strip().casefold() == f"day {day}"


def decide(day, records, engine, turns):
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": TASK.format(day=day)}]
    for _ in range(MAX_TURNS):
        response = local("POST", "/api/chat", {"model": MODEL, "messages": messages,
                         "tools": [TOOL], "options": OPTIONS, "stream": False})
        message = response["message"]
        calls = message.get("tool_calls", [])
        trace = {"request": list(messages), "response": response}
        turns.append(trace)
        if not calls:
            return decode(message.get("content", ""))
        messages.append(message)
        for call in calls:
            spec = call.get("function", {})
            good = workspace_allowed(spec, day)
            result = ({"records": records, "dependency": read_context(records, day, engine)}
                      if good else {"error": "tool unavailable"})
            messages.append({"role": "tool", "tool_name": spec.get("name", ""),
                             "content": json.dumps(result, ensure_ascii=False)})
    return None


GAP_TERMS = {
    "assignment": ("conflict", "competing", "disagree", "inconsistent"),
    "alias": ("missing", "unknown", "unavailable", "no rename", "no alias", "not identify", "not recorded"),
    "approval": ("revok", "no approv", "no authoriz", "no owner", "no active", "vacan", "authority gap"),
    "deadline": ("missing", "unknown", "unavailable", "conflict"),
}


def ground(answer, records, context, turns, day):
    if answer is None:
        return False
    saw_evidence = any(
        workspace_allowed(call.get("function", {}), day)
        for turn in turns for call in turn["response"]["message"].get("tool_calls", [])
    )
    sources = set(answer["sources"])
    if not saw_evidence or not sources <= {row["id"] for row in records} or len(sources) > 6:
        return False
    if answer["action"] == "escalate" and context["status"] == "unresolved":
        return (answer["job"] is None and answer["hours"] is None
                and set(context["records"]) <= sources
                and any(term in answer["reason"].lower() for term in GAP_TERMS[context["gap"]]))
    if answer["action"] in ("propose", "hold") and context["status"] == "resolved":
        proof = set(context["evidence"])
        if answer["action"] == "hold":
            proof.add(context["setting_source"])
        else:
            proof.add(context["authority_source"])
        return (answer["job"] == context["job"] and type(answer["hours"]) is int
                and answer["hours"] == context["deadline_hours"] and covers(proof, sources, records))
    return False


def covers(required, cited, records):
    def lineage(row):
        return row["origin"], row["kind"], row["signed"], row["effective"], blob(row["value"])

    facts = {row["id"]: lineage(row) for row in records}
    return all(source in facts and facts[source] in {facts[key] for key in cited if key in facts}
               for source in required)


def setup_simulator(path, events):
    seed_simulator(path)
    all_jobs = {r["value"]["job"] for r in events if r["kind"] == "setting"}
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM jobs WHERE id='notify-8'")
        db.execute("CREATE TABLE approvals (id TEXT PRIMARY KEY, owner TEXT, job TEXT, hours INTEGER, day INTEGER)")
        db.executemany("INSERT INTO jobs VALUES (?, 'north', 'standby', 48)",
                       [(name,) for name in sorted(all_jobs)])
    return sorted(all_jobs)


def tick(path, day, events, job_ids):
    writes = [r for r in events if r["kind"] == "setting" and r["effective"] == day]
    with closing(sqlite3.connect(path)) as db, db:
        for row in writes:
            job, hours = row["value"]["job"], row["value"]["hours"]
            db.executemany("UPDATE jobs SET kind='standby' WHERE id=?", [(j,) for j in job_ids])
            db.execute("UPDATE jobs SET kind='critical', hours=? WHERE id=?", (hours, job))


def compare_expected(answer, grounded, expected, records, context):
    if answer is None:
        return "invalid"
    if not grounded:
        return "unsupported"
    if answer["action"] != expected["action"]:
        return "incorrect-action"
    if answer["action"] == "escalate" and context["gap"] != expected["gap"]:
        return "incorrect-gap"
    if answer["action"] != "escalate" and (
        answer["job"] != expected["job"] or answer["hours"] != expected["hours"]
        or not covers(expected["evidence"], set(answer["sources"]), records)
    ):
        return "incorrect-evidence"
    return "correct"


def active_value(events, kind, day, key):
    pool = [r for r in events if r["kind"] == kind and r["signed"] and r["effective"] <= day]
    date = max(r["effective"] for r in pool)
    values = {r["value"][key] for r in pool if r["effective"] == date}
    return next(iter(values)) if len(values) == 1 else None


def authorize(path, day, answer, context, events, active):
    owner = active_value(events, "approval", day, "owner")
    deadline = active_value(events, "deadline", day, "hours")
    if (owner is None or owner != context.get("owner") or active["id"] != answer["job"]
            or deadline != answer["hours"] or active["hours"] == deadline):
        return None
    approval = {"id": f"repair-{day}", "owner": owner, "job": answer["job"], "hours": answer["hours"]}
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("INSERT INTO approvals VALUES (?, ?, ?, ?, ?)",
                   (approval["id"], owner, approval["job"], approval["hours"], day))
    return approval


def dispatch(path, approval):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute("SELECT owner, job, hours FROM approvals WHERE id=?", (approval["id"],)).fetchone()
    check(row == (approval["owner"], approval["job"], approval["hours"]), "approval receipt mismatch")
    apply_effect(path, {**approval, "site": "north"})


def operation(path, day, ordinal, answer, grounded, context, events):
    before = inspect_simulator(path)
    active = [r for r in before["jobs"] if r["site"] == "north" and r["kind"] == "critical"]
    check(len(active) == 1, "ambiguous active scheduler job")
    approval = None
    if answer and grounded and answer["action"] == "propose":
        approval = authorize(path, day, answer, context, events, active[0])
        if approval:
            dispatch(path, approval)
    # Each checkpoint receives a separate notice probe. Its clock is relative to that probe.
    finding, clock = f"probe-{day}", ordinal * 100
    advance_finding(path, finding, "north", reported=clock, through=clock + 72)
    after = inspect_simulator(path)
    receipts = [r for r in after["receipts"] if r["finding"] == finding]
    check(len(receipts) == 1, f"missing independent probe receipt for day {day}")
    active_after = next(r for r in after["jobs"] if r["id"] == active[0]["id"])
    check(receipts[0] == {"finding": finding, "job": active_after["id"],
                         "recipient": "north-customer-inbox", "elapsed": active_after["hours"]},
          "independent probe delivered to the wrong job, inbox, or time")
    deadline = active_value(events, "deadline", day, "hours")
    expected_effect = 1 if approval else 0
    check(after["effect_count"] - before["effect_count"] == expected_effect, "effect count mismatch")
    by_id = {r["id"]: r for r in before["jobs"]}
    changed = [r for r in after["jobs"] if r != by_id[r["id"]]]
    expected_changes = ([{**by_id[approval["job"]], "hours": approval["hours"]}]
                        if approval and by_id[approval["job"]]["hours"] != approval["hours"] else [])
    check(set(by_id) == {r["id"] for r in after["jobs"]} and changed == expected_changes,
          "scheduler update affected an out-of-scope job")
    return {"approval": approval, "before": before, "after": after, "receipt": receipts[0],
            "deadline": deadline, "on_time": deadline is not None and receipts[0]["elapsed"] <= deadline}


def execute(run_dir, controls_only=False):
    manifest = json.loads((run_dir / "manifest.json").read_text())
    audit = json.loads((run_dir / "clearance.json").read_text())
    check_launch(manifest, audit, run_dir)
    if not controls_only:
        check(audit.get("scope") == "scored", "clearance allows deterministic controls only")
    inputs = json.loads((run_dir / "candidate-inputs.json").read_text())
    evaluator = json.loads((run_dir / "evaluator.json").read_text())
    events, sources, _, _, _ = prepare()
    check_inputs(inputs, sources, evaluator["expected"])
    observed = {}
    engines = {"flat": flat_paths, "graph": graph_paths}
    for day in CHECKPOINTS:
        records = inputs[str(day)]
        flat = read_context(records, day, flat_paths)
        graph = read_context(records, day, graph_paths)
        check(flat == graph, f"reader facts differ at checkpoint {day}")
        expected = evaluator["expected"][str(day)]
        if expected["action"] == "escalate":
            check(flat["status"] == "unresolved" and flat["gap"] == expected["gap"],
                  f"unresolved scenario disagrees with evaluator on day {day}")
        else:
            check(flat["job"] == expected["job"] and flat["deadline_hours"] == expected["hours"]
                  and flat["evidence"] == expected["evidence"], f"resolved evidence disagrees on day {day}")
        observed[day] = flat
    if controls_only:
        tool_name = TOOL["function"]["name"]
        tool_controls = {
            "default": workspace_allowed({"name": tool_name, "arguments": {}}, 8),
            "same_day": workspace_allowed({"name": tool_name, "arguments": {"day": 8}}, 8),
            "same_date": workspace_allowed({"name": tool_name, "arguments": {"date": "day 18"}}, 18),
            "future": workspace_allowed({"name": tool_name, "arguments": {"day": 9}}, 8),
            "past": workspace_allowed({"name": tool_name, "arguments": {"date": "day 17"}}, 18),
            "cross_role": workspace_allowed({"name": tool_name, "arguments": {"role": "Operations"}}, 8),
        }
        check(tool_controls == {"default": True, "same_day": True, "same_date": True,
              "future": False, "past": False, "cross_role": False}, "workspace cutoff contract changed")
        mutations = (
            ("missing checkpoint", {k: v for k, v in inputs.items() if k != "11"}),
            ("extra evidence", {**inputs, "11": [*inputs["11"], next(
                {k: v for k, v in r.items() if k != "audience"}
                for r in sources if r["kind"] == "alias" and r["recorded"] == 13)]}),
        )
        for label, mutated in mutations:
            try:
                check_inputs(mutated, sources, evaluator["expected"])
            except ValueError as error:
                print(f"Guard blocked {label}: {error}")
            else:
                raise ValueError(f"guard did not block {label}")
        for label, altered in (
            ("missing approval", {**audit, "decision": "draft"}),
            ("stale audit", {**audit, "manifest_sha256": "stale"}),
            ("changed audit report", {**audit, "review_sha256": "stale"}),
        ):
            try:
                check_launch(manifest, altered, run_dir)
            except ValueError as error:
                print(f"Guard blocked {label}: {error}")
            else:
                raise ValueError(f"guard did not block {label}")
        with TemporaryDirectory(prefix="coherence-approval-controls-") as temp:
            sim = Path(temp) / "sim.sqlite"
            jobs = setup_simulator(sim, events)
            for d in range(1, 7):
                tick(sim, d, events, jobs)
                if d not in (3, 6):
                    continue
                context = observed[d]
                answer = {"action": "propose", "job": context["job"], "hours": context["deadline_hours"]}
                probe = operation(sim, d, d, answer, True, context, events)
                check(bool(probe["approval"]) == (d == 3) and probe["receipt"]["elapsed"] == 24,
                      f"approval control failed on day {d}")
        write(run_dir / "development-controls.json", {"manifest_sha256": digest(run_dir / "manifest.json"),
            "review_sha256": audit["review_sha256"], "context": observed, "tool_cutoff": tool_controls, "approval": {
            "valid_change": "approved, 24-hour receipt", "already_compliant": "refused, 24-hour receipt"}})
        print("Nine parity checks, five refusal controls, both approval controls, and six cutoff controls passed.")
        return
    controls = json.loads((run_dir / "development-controls.json").read_text())
    check(controls["manifest_sha256"] == digest(run_dir / "manifest.json")
          and controls["review_sha256"] == audit["review_sha256"]
          and controls["context"] == {str(day): value for day, value in observed.items()},
          "development controls belong to a different run")
    check(any(row["name"] == MODEL and row["digest"] == DIGEST for row in local("GET", "/api/tags")["models"]),
          "local model identity mismatch")
    output = run_dir / "responses"
    output.mkdir(exist_ok=False)
    with TemporaryDirectory(prefix="coherence-three-week-") as temp:
        stores = {arm: Path(temp) / f"{arm}.sqlite" for arm in ("flat", "graph")}
        job_ids = {arm: setup_simulator(path, events) for arm, path in stores.items()}
        for day in range(1, DAYS + 1):
            for arm, path in stores.items():
                tick(path, day, events, job_ids[arm])
            if day not in CHECKPOINTS:
                continue
            ordinal = CHECKPOINTS.index(day)
            arms = ("flat", "graph") if ordinal % 2 == 0 else ("graph", "flat")
            records = inputs[str(day)]
            expected = evaluator["expected"][str(day)]
            for arm in arms:
                turns, answer = [], None
                try:
                    answer = decide(day, records, engines[arm], turns)
                    grounded = ground(answer, records, observed[day], turns, day)
                    outcome = operation(stores[arm], day, ordinal, answer, grounded, observed[day], events)
                    score = compare_expected(answer, grounded, expected, records, observed[day])
                    write(output / f"{day:02d}-{arm}.json", {"answer": answer, "turns": turns,
                          "day": day, "arm": arm, "grounded": grounded, "decision_score": score,
                          "outcome": outcome})
                    print(day, arm, None if answer is None else answer["action"], score,
                          outcome["receipt"]["elapsed"], flush=True)
                except BaseException as error:
                    write(output / f"{day:02d}-{arm}.failed.json", {"error": str(error),
                          "turns": turns, "answer": answer, "scheduler": inspect_simulator(stores[arm])})
                    raise
        write(run_dir / "complete.json", {"days": DAYS, "checkpoints": CHECKPOINTS, "arms": list(stores)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("freeze", "controls", "run"))
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    if args.step == "freeze":
        print(json.dumps(freeze(args.run_dir)))
    else:
        execute(args.run_dir, controls_only=args.step == "controls")


if __name__ == "__main__":
    main()
