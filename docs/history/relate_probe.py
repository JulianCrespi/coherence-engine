"""Exercise a synthetic contract amendment in an embedded Relate store.

Install the pinned wheel with `python3 -m pip install relate-db==1.2.0`.
Run `python3 relate_probe.py`. Each run creates a fresh temporary store.
"""

import json
import multiprocessing
import os
import platform
import tempfile
from pathlib import Path

import relate


SEED = """
CREATE (v:Version {start: 0, stop: 999, hours: 48, evidence: 'V1', scope: 'delivery'}),
       (o:Obligation {id: 'critical-notice', scope: 'delivery'}),
       (p:Process {id: 'notify', scope: 'delivery'}),
       (owner:Role {id: 'operator', scope: 'delivery'}),
       (hidden:Process {id: 'restricted-process', scope: 'restricted'}),
       (second:Role {id: 'second-owner', scope: 'delivery'}),
       (v)-[:VERSION_OF {scope: 'delivery'}]->(o),
       (o)-[:GOVERNS {scope: 'delivery'}]->(p),
       (p)-[:OWNED_BY {scope: 'delivery'}]->(owner),
       (o)-[:GOVERNS {scope: 'delivery'}]->(hidden),
       (hidden)-[:OWNED_BY {scope: 'delivery'}]->(second)
"""

VISIBLE_PATHS = """
MATCH (v:Version)-[e:VERSION_OF]->(o:Obligation)-[g:GOVERNS]->(p:Process)-[r:OWNED_BY]->(owner:Role)
WHERE o.id = $id AND v.start <= $day AND $day < v.stop
  AND v.scope = $scope AND e.scope = $scope AND o.scope = $scope
  AND g.scope = $scope AND p.scope = $scope AND r.scope = $scope AND owner.scope = $scope
RETURN v.hours AS hours, v.evidence AS evidence, p.id AS process, owner.id AS owner
ORDER BY p.id
"""

AMEND = """
MATCH (old:Version {evidence: 'V1'})-[:VERSION_OF]->(o:Obligation {id: 'critical-notice'})
SET old.stop = 10
CREATE (:Version {start: 10, stop: 999, hours: 24, evidence: 'V2', scope: 'delivery'})
       -[:VERSION_OF {scope: 'delivery'}]->(o)
"""

PENDING = {"id": "amendment-notice", "status": "pending"}
ORIGINAL = [{"hours": 48, "evidence": "V1", "process": "notify", "owner": "operator"}]
AMENDED = [{"hours": 24, "evidence": "V2", "process": "notify", "owner": "operator"}]
ABRUPT_EXIT = 23


def check(label, actual, expected):
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")


def visible_paths(conn, day, scope):
    params = {"id": "critical-notice", "day": day, "scope": scope}
    return conn.execute(VISIBLE_PATHS, params).data()


def exit_during_amendment(store, commit):
    conn = relate.connect(str(store))
    conn.autocommit = False
    conn.execute(AMEND)
    conn.execute("CREATE (:Outbox {id: $id, status: $status})", PENDING)
    if commit:
        conn.commit()
    # Skip close(), Python cleanup, and any checkpoint triggered by a clean exit.
    os._exit(ABRUPT_EXIT)


def verify_recovery(store, phase, current, outbox):
    with relate.connect(str(store)) as conn:
        observed = {
            "day_1": visible_paths(conn, 1, "delivery"),
            "day_10": visible_paths(conn, 10, "delivery"),
            "other_scope": visible_paths(conn, 10, "other"),
            "outbox": conn.execute(
                "MATCH (e:Outbox) RETURN e.id AS id, e.status AS status ORDER BY id"
            ).data(),
        }
    check(phase, observed, {
        "day_1": ORIGINAL, "day_10": current, "other_scope": [], "outbox": outbox,
    })
    print(f"{phase} {json.dumps(observed, sort_keys=True)}")


def main():
    check("relate-db version", relate.__version__, "1.2.0")
    print(f"relate-db {relate.__version__}, Python {platform.python_version()}, "
          f"{platform.system()} {platform.machine()}")
    with tempfile.TemporaryDirectory(prefix="relate-probe-") as work:
        store = Path(work) / "synthetic.rl"
        with relate.connect(str(store)) as conn:
            conn.execute(SEED)
            total = conn.execute("""
                MATCH (:Version)-[:VERSION_OF]->(:Obligation)-[:GOVERNS]->(:Process)-[:OWNED_BY]->(:Role)
                RETURN count(*) AS total
            """).single()["total"]
            check("fixture paths", total, 2)
            check("visible path", visible_paths(conn, 1, "delivery"), ORIGINAL)
        print("Seed contains two paths. The delivery query returns one.")

        ctx = multiprocessing.get_context("spawn")
        for commit, phase, current, outbox in (
            (False, "Exit before commit", ORIGINAL, []),
            (True, "Exit after commit", AMENDED, [PENDING]),
        ):
            child = ctx.Process(target=exit_during_amendment, args=(store, commit))
            child.start()
            child.join()
            check("writer exit status", child.exitcode, ABRUPT_EXIT)
            verify_recovery(store, phase, current, outbox)
    print("PASS. One scoped query and two process-exit boundaries passed.")
    print("Untested: principal authentication, policy revocation, power loss, message delivery, "
          "duplicate effects, and agent decisions.")


if __name__ == "__main__":
    main()
