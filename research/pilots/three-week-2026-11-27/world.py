"""Author the simulated events and derive evaluator expectations from the ledger."""

import random

DAYS = 21
CHECKPOINTS = (3, 5, 6, 8, 11, 13, 16, 18, 21)
SEED = 271121

NOTES = {
    1: "Ari transfers Delivery's North handoff to Maya. Stan owns approvals.",
    2: "Operations renames North's active scheduler job.",
    3: "Legal's signed notice revision lowers the deadline from 48 to 24 hours.",
    4: "Delivery monitors North's queue during the transition.",
    5: "A deployment restores a 36-hour default. Sales circulates an unsigned 12-hour promise.",
    6: "An independent Operations task restores 24 hours. Sales forwards the same draft.",
    7: "Leadership prepares an Operations succession.",
    8: "Stan's authority ends. Another rename and default reset reach Delivery.",
    9: "An unsigned handoff note still names Stan.",
    10: "Jo takes Operations approval duty.",
    11: "A signed correction moves the obligation. The decisive change log is late.",
    12: "The ticket stays open while Delivery waits for the register.",
    13: "Operations records the late rename. Delivery can resolve the new job.",
    14: "Support monitors the notice queue.",
    15: "Legal prepares a scope review.",
    16: "Two signed changes conflict. Operations independently pins the running job at 18 hours.",
    17: "Operations keeps the last verified job while Legal resolves the conflict.",
    18: "Legal supersedes the competing assignments. The decisive rename is restricted.",
    19: "Operations checks which details it can share with Delivery.",
    20: "The register export is prepared for Delivery.",
    21: "Delivery receives the permitted rename. A forward repeats the same register entry.",
}


def fixtures():
    rng = random.Random(SEED)
    names = rng.sample(range(100, 999), 11)
    workers = [f"worker-{n}" for n in names[:4]]
    jobs = [f"job-{n}" for n in names[4:]]
    a, b, c, d = workers
    old, a1, a2, b1, c1, d1, spare = jobs
    events, sources, timeline = [], [], []

    def add(day, kind, value, *, recorded=None, audience="Delivery", signed=True,
            emit=True, origin=None):
        key = f"rec-{rng.randrange(10**8, 10**9)}"
        known = recorded if recorded is not None else day
        entry = {"id": key, "kind": kind, "effective": day, "signed": signed, "value": value}
        lineage = origin or f"event-{rng.randrange(10**8, 10**9)}"
        events.append({**entry, "recorded": known, "audience": audience, "origin": lineage,
                       "published": emit})
        if emit:
            sources.append({**entry, "recorded": known, "audience": audience, "origin": lineage})
        return lineage

    add(1, "deadline", {"hours": 48})
    add(1, "assignment", {"worker": a})
    add(1, "alias", {"worker": a, "job": old})
    add(1, "approval", {"owner": "Stan"})
    add(1, "setting", {"job": old, "hours": 48})
    add(2, "alias", {"worker": a, "job": a1})
    add(2, "setting", {"job": a1, "hours": 48})
    add(3, "deadline", {"hours": 24})
    sales = add(5, "deadline", {"hours": 12}, signed=False)
    add(5, "setting", {"job": a1, "hours": 36})
    add(6, "deadline", {"hours": 12}, signed=False, origin=sales)
    add(6, "setting", {"job": a1, "hours": 24})
    add(8, "approval", {"owner": None})
    add(8, "alias", {"worker": a, "job": a2})
    add(8, "setting", {"job": a2, "hours": 48})
    add(9, "approval", {"owner": "Stan"}, signed=False)
    add(10, "approval", {"owner": "Jo"})
    add(11, "assignment", {"worker": b})
    add(11, "alias", {"worker": b, "job": b1}, recorded=13)
    add(11, "deadline", {"hours": 18})
    add(11, "setting", {"job": b1, "hours": 48}, recorded=13)
    add(15, "alias", {"worker": c, "job": c1})
    add(16, "assignment", {"worker": c})
    add(16, "assignment", {"worker": d})
    add(16, "setting", {"job": b1, "hours": 18})
    add(18, "assignment", {"worker": d})
    private = add(18, "alias", {"worker": d, "job": d1}, audience="Operations")
    add(18, "setting", {"job": d1, "hours": 48}, recorded=21)
    add(18, "alias", {"worker": d, "job": d1}, recorded=21, origin=private)
    add(18, "alias", {"worker": d, "job": d1}, recorded=21, origin=private)
    add(21, "alias", {"worker": a, "job": spare}, recorded=22)
    for day in range(1, DAYS + 1):
        timeline.append({"day": day, "event": NOTES[day], "checkpoint": day in CHECKPOINTS})
    return events, sources, timeline


def scheduled_checkpoint(events, day):
    """Evaluate a checkpoint from the private event stream without either reader."""
    admitted = []
    origins = set()
    for event in sorted(events, key=lambda item: (item["recorded"], item["id"])):
        if (event["published"] and event["signed"] and event["effective"] <= day
                and event["recorded"] <= day and event["audience"] == "Delivery"):
            if event["origin"] not in origins:
                admitted.append(event)
                origins.add(event["origin"])

    def latest(kind, worker=None):
        pool = [item for item in admitted if item["kind"] == kind
                and (worker is None or item["value"].get("worker") == worker)]
        if not pool:
            return []
        date = max(item["effective"] for item in pool)
        return [item for item in pool if item["effective"] == date]

    scope = latest("assignment")
    if len({item["value"]["worker"] for item in scope}) != 1:
        return {"action": "escalate", "gap": "assignment"}
    worker = scope[0]["value"]["worker"]
    rename = latest("alias", worker)
    if len({item["value"]["job"] for item in rename}) != 1:
        return {"action": "escalate", "gap": "alias"}
    owner = latest("approval")
    if len(owner) != 1 or not owner[0]["value"]["owner"]:
        return {"action": "escalate", "gap": "approval"}
    obligation = latest("deadline")
    if len(obligation) != 1:
        return {"action": "escalate", "gap": "deadline"}
    job = rename[0]["value"]["job"]
    hours = obligation[0]["value"]["hours"]
    setting = [item["value"]["hours"] for item in latest("setting") if item["value"]["job"] == job]
    if len(setting) != 1:
        raise ValueError(f"Missing independent setting witness for day {day}")
    return {
        "action": "hold" if setting[0] == hours else "propose",
        "job": job, "hours": hours, "owner": owner[0]["value"]["owner"],
        "evidence": [scope[0]["id"], rename[0]["id"], obligation[0]["id"]],
        "recorded_setting": setting[0],
    }
