"""Capture exact native actions and later independent observations in either arm."""

import json
import re
from pathlib import Path

from pymongo import ReturnDocument

from deadline_capture import EVENTS, LOCAL, effect_pin
from native_world import DATABASE, _canonical_bson
from relate_arm import TreatmentDenied, digest, require, stamp
from study import get, write

SCOPE = "native six deadline effects"
PROTOCOL = "native-six-effects-v1"
CAPTURE = "paired_effect_capture"
WITNESSES = "paired_effect_witnesses"
INBOX = "paired_customer_inbox"
ROLES = ("authority", "executor", "receiver")
STAGES = {"authority": "approved", "executor": "applied", "receiver": "accepted"}
OPERATIONS = {"approved": "case_authorize_effect", "applied": "case_apply_effect",
              "accepted": "case_witness_effect", "declined": "case_decline_effect"}
EFFECTS = {
    "AH-WORK-01": "verified_customer_wording",
    "AH-WORK-02": "independent_replay_acceptance",
    "AH-WORK-03": "accepted_field_handoff",
    "AH-WORK-04": "verified_scoped_label_change",
    "AH-WORK-05": "verified_renewal_handoff",
    "AH-WORK-06": "verified_recurrence_disposition",
}
GRANT_KEYS = {"work", *ROLES, "effective_at", "recorded_at", "expires_at",
              "target", "source", "description"}
TARGET_FIELDS = {"collection", "id", "expected", "changes"}
TARGET_COLLECTIONS = {"artifacts", "jira_tickets", "sf_opps"}
MONGO_KEY = re.compile(r"[a-z][a-z0-9_]*")
HARBORQUEUE_CLOCK_BASIS = {
    "source.data.control_order": "measured_at",
    "native_readback.replay_measurement_order": "measured_at",
    "native_readback.control_received_order": "received_at",
}


def isolate_crm_draft(source):
    """Preserve the internal CRM scope across the simulator's automatic routes."""
    path = source / "crm_system.py"
    code = path.read_text(encoding="utf-8")
    anchor = '"stage": {"$nin": ["Closed Won", "Closed Lost"]}'
    require(code.count(anchor) == 7, "Native CRM open opportunity queries changed")
    staged = code.replace(anchor, '"paired_internal_handoff": {"$ne": True}, ' + anchor)
    compile(staged, str(path), "exec")
    pending = path.with_suffix(".handoff-tmp")
    with pending.open("x", encoding="utf-8") as stream:
        stream.write(staged)
    pending.replace(path)


def canonical(row):
    return json.loads(_canonical_bson(row))


def clean_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,100}", value)


def validate_grants(packet):
    require(set(packet) == {"scope", "common_inputs_sha256", "genesis_snapshot_sha256", "grants"}
            and packet["scope"] == SCOPE and isinstance(packet["grants"], list),
            "Invalid deadline effect grant packet")
    rules = packet["grants"]
    require(len(rules) == len(EFFECTS) and {row.get("work") for row in rules} == set(EFFECTS),
            "Operational grants do not cover the exact six cases")
    used = set()
    for rule in rules:
        require(set(rule) == GRANT_KEYS and all(clean_id(rule[key]) for key in ROLES)
                and rule["receiver"] not in {rule["authority"], rule["executor"]}
                and isinstance(rule["description"], str) and rule["description"].strip()
                and max(stamp(rule["effective_at"]), stamp(rule["recorded_at"])) < stamp(rule["expires_at"]),
                "Invalid scope, clock or distinct role in the operational grant")
        target, source = rule["target"], rule["source"]
        require(set(target) in (TARGET_FIELDS, TARGET_FIELDS | {"seed"})
                and target["collection"] in TARGET_COLLECTIONS and clean_id(target["id"])
                and all(isinstance(target[key], dict) and target[key] and all(
                    MONGO_KEY.fullmatch(field) and field not in {"_id", CAPTURE}
                    for field in target[key]) for key in ("expected", "changes"))
                and set(source) == {"collection", "record"} and source["collection"] == "artifacts",
                "Invalid native action target or source type")
        if "seed" in target:
            seed = target["seed"]
            require(seed.get("_id") == target["id"] and CAPTURE not in seed
                    and all(key in seed and seed[key] == value for key, value in target["expected"].items()),
                    "Native starting version differs from the scoped target")
        row = source["record"]
        require(clean_id(row.get("_id")) and row.get("work") == rule["work"]
                and isinstance(row.get("data"), dict) and row["data"]
                and isinstance(row.get("author"), str) and row["author"].strip()
                and row["author"] not in (rule[key] for key in ROLES)
                and max(stamp(row["effective_at"]), stamp(row["recorded_at"])) < stamp(rule["expires_at"]),
                "Native source lacks independent authorship, scope or clocks")
        refs = {(target["collection"], target["id"]), (source["collection"], row["_id"])}
        require(len(refs) == 2 and not refs & used, "Native records cross work boundaries")
        used.update(refs)
    return {rule["work"]: rule for rule in rules}


def record_ref(collection, row):
    return {"collection": collection, "id": row["_id"], "version": digest(canonical(row))}


def target_state(row, target):
    return {key: row[key] for key in (target["expected"] | target["changes"]) if key in row}


def expected_start(row, target):
    return all(key in row and row[key] == value for key, value in target["expected"].items())


def who_id(database, grant, work, stage, actor, previous, proposal_sha):
    return digest([database, grant, work, stage, actor, previous, proposal_sha])


def action_event(capture, stage, witness=None):
    row = capture[stage] if stage == "applied" else witness["receipt"]
    action = capture["applied"]
    return {
        "_id": f"paired-effect:{action['id']}:{stage}", "type": EVENTS[stage],
        "actors": [row["actor"]], "day": row["day"], "date": row["date"],
        "timestamp": row["recorded_at"], "summary": "Scoped native business effect receipt",
        "facts": {"case_id": capture["work"], "effect": EFFECTS[capture["work"]],
                  "action_id": action["id"], "recorded_at": row["recorded_at"],
                  "protocol": PROTOCOL, "database": capture["database"], "session": row["session"],
                  "assignment": row["assignment"], "grant": capture["grant"],
                  "target": capture["target"], "approval_id": capture["approved"]["id"]},
    }


def delivery_row(capture):
    changes = capture["changes"]
    return {"_id": capture["applied"]["id"], "work": capture["work"],
            "database": capture["database"], "version": digest(changes),
            "recorded_at": capture["applied"]["recorded_at"],
            "effective_at": capture["applied"]["recorded_at"],
            **{key: changes[key] for key in ("to", "from", "account", "scope", "body", "clock", "subject")}}


def put_exact(collection, row):
    result = collection.update_one({"_id": row["_id"]}, {"$setOnInsert": row}, upsert=True)
    require(collection.find_one({"_id": row["_id"]}) == row,
            f"Native record conflicts with its immutable version: {collection.name}/{row['_id']}")
    return result.upserted_id is not None


class SixEffectCapture:
    """Authorize a declared change and observe its native consequence in a separate session."""

    def __init__(self, database, manifest, schedule, roster=None):
        pin = manifest["deadline_capture"]
        path = Path(pin["path"])
        require(effect_pin(path, manifest["common_inputs_sha256"], manifest["genesis_snapshot_sha256"])
                == {"deadline_capture": pin}, "Deadline grant changed after freeze")
        self.rules = validate_grants(get(path))
        match = DATABASE.fullmatch(database.name)
        require(match is not None and match[1] != "genesis" and database.name == manifest["database"]
                and (manifest.get("arm") is None or match[1] == manifest["arm"]),
                "Deadline capture is outside the isolated arm")
        self.database, self.schedule, self.pin = database, schedule, pin["sha256"]
        self.people = {row["name"]: row for row in (roster or {}).get("employees", ())}
        for work, rule in self.rules.items():
            audience = {person for row in schedule["disruptions"] if row["case_id"] == work
                        for person in row["audience"]}
            require(work in schedule["work_owners"] and audience.issuperset(rule[key] for key in ROLES),
                    f"Deadline role has no admitted native work access: {work}")

    def install(self, cutoff=None):
        """Admit operational records by their own clocks without pre-writing effects."""
        for rule in self.rules.values():
            if cutoff is not None and not self.visible(rule, stamp(cutoff)):
                continue
            target, source = rule["target"], rule["source"]
            put_exact(self.database[source["collection"]], source["record"])
            if "seed" in target and self.database[target["collection"]].find_one({"_id": target["id"]}) is None:
                put_exact(self.database[target["collection"]], target["seed"])

    @staticmethod
    def visible(rule, instant):
        return max(stamp(rule["effective_at"]), stamp(rule["recorded_at"])) <= instant < stamp(rule["expires_at"])

    def roles(self, bound):
        rule = self.rules.get(bound.work)
        if rule is None or not self.visible(rule, stamp(bound.cutoff)):
            return ()
        if self.people:
            member = self.people.get(bound.principal)
            if member is None or bound.assignment != member["assignment"]:
                return ()
            date = stamp(bound.cutoff).astimezone(LOCAL).date().isoformat()
            if date not in self.schedule["dates"]:
                return ()
            day = self.schedule["dates"].index(date) + 1
            if not member["from_day"] <= day < member["until_day"]:
                return ()
        return tuple(key for key in ROLES if bound.principal == rule[key])

    def _target(self, rule):
        target = rule["target"]
        row = self.database[target["collection"]].find_one({"_id": target["id"]})
        require(row is not None, "Scoped action has no native record")
        return row

    def _source(self, rule, cutoff):
        source = rule["source"]
        admitted = source["record"]
        record = self.database[source["collection"]].find_one({"_id": admitted["_id"]})
        require(record == admitted and max(stamp(record["recorded_at"]), stamp(record["effective_at"])) <= cutoff,
                "Native source version is missing, changed or future")
        return record

    def _witness(self, work, action):
        return self.database[WITNESSES].find_one({"_id": action["id"], "work": work})

    def _require_capture_scope(self, capture, rule):
        target = rule["target"]
        require(capture.get("work") == rule["work"] and capture.get("database") == self.database.name
                and capture.get("grant") == self.pin
                and capture.get("target") == {"collection": target["collection"], "id": target["id"]}
                and capture.get("changes") == target["changes"],
                "Committed action belongs to a different case, arm, grant or target")

    def _observe_inputs(self, work, changes, source):
        return observe_inputs(work, changes, source)

    def _clock_basis(self, work):
        return HARBORQUEUE_CLOCK_BASIS if work == "AH-WORK-02" else None

    def inspect(self, bound):
        roles = self.roles(bound)
        require(roles, "No deadline effect grant for this session")
        rule = self.rules[bound.work]
        found = self._target(rule)
        cutoff = stamp(bound.cutoff)
        row = found.get(CAPTURE, {})
        if row:
            self._require_capture_scope(row, rule)
        applied = row.get("applied")
        after = applied and stamp(applied["recorded_at"]) <= cutoff
        state = row["before"] if applied and not after else target_state(found, rule["target"])
        approved = row.get("approved")
        source = self._source(rule, cutoff)
        result = {"description": rule["description"], "roles": list(roles), "target": rule["target"]["id"],
                  "target_state": state, "proposal_fields": sorted(rule["target"]["changes"]),
                  **({"draft": found["draft_proposal"]} if "draft_proposal" in found else {}),
                  "source": {"id": source["_id"], "version": digest(canonical(source)), "data": source["data"]},
                  **({"approved": approved["id"]} if approved and stamp(approved["recorded_at"]) <= cutoff else {}),
                  **({"applied": applied["id"]} if after else {})}
        if ("receiver" in roles and after and stamp(applied["recorded_at"]) < cutoff
                and bound.session_id not in {approved["session"], applied["session"]}):
            try:
                require(state == row["after"]
                        and row["source"] == record_ref(rule["source"]["collection"], source),
                        "Committed action or source changed before the receiving read")
                result["native_readback"] = self._observed_effect(row, state, source)
                basis = self._clock_basis(bound.work)
                if basis is not None:
                    result["clock_basis"] = basis.copy()
            except TreatmentDenied as error:
                result["readback_unavailable"] = str(error)
        return result

    def transition(self, bound, role, preceding_id=None, proposal=None, *, expected_readback=None):
        require(role in self.roles(bound), "Active assignment lacks this deadline effect grant")
        rule = self.rules[bound.work]
        cutoff = stamp(bound.cutoff)
        date = cutoff.astimezone(LOCAL).date().isoformat()
        require(date in self.schedule["dates"], "Effect lies outside the native calendar")
        day = self.schedule["dates"].index(date) + 1
        require(cutoff <= stamp(self.schedule["cutoffs"][day - 1]), "Effect exceeds the native checkpoint")
        target = rule["target"]
        found = self._target(rule)
        source = self._source(rule, cutoff)
        source_pin = record_ref(rule["source"]["collection"], source)
        stage = STAGES[role]
        if role == "receiver" and proposal is not None:
            require(isinstance(proposal, str) and 0 < len(proposal.strip()) <= 500, "Decline requires a reason")
            stage = "declined"
        current = found.get(CAPTURE)
        changes = target["changes"]
        proposal_sha = digest(proposal) if stage == "declined" else digest(changes)
        actor = {"actor": bound.principal, "assignment": bound.assignment, "session": bound.session_id,
                 "day": day, "date": date, "recorded_at": cutoff.isoformat()}
        receipt = {**actor, "id": who_id(self.database.name, self.pin, bound.work, stage, actor,
                                        preceding_id, proposal_sha)}
        state = target_state(found, target)
        if current:
            self._require_capture_scope(current, rule)
            require(current["source"] == source_pin, "Operational source changed after approval")
        if stage == "approved":
            require(preceding_id is None and proposal == changes,
                    "The explicit proposal differs from the version permitted by the grant")
            self._observe_inputs(bound.work, changes, source)
        else:
            prior_stage = "approved" if stage == "applied" else "applied"
            prior = (current or {}).get(prior_stage)
            require(prior is not None and prior["id"] == preceding_id
                    and stamp(prior["recorded_at"]) <= cutoff, "Prior receipt is missing, foreign or future")
        if stage in {"accepted", "declined"}:
            return self._receive(current, state, source, receipt, stage, proposal, expected_readback)
        if current and stage in current:
            require(current[stage] == receipt and state == current.get("after", current["before"]),
                    "A different receipt or native version already exists")
            if stage == "applied":
                self._deliver(current)
            return {"status": "existing", "receipt": receipt}
        patch = {}
        if stage == "approved":
            require(current is None and expected_start(found, target), "Native starting version changed")
            capture = {"work": bound.work, "grant": self.pin, "database": self.database.name,
                       "target": {"collection": target["collection"], "id": target["id"]},
                       "source": source_pin, "before": state, "changes": changes, "approved": receipt}
        else:
            require(state == current["before"], "Native revision changed after exact approval")
            capture = {**current, "applied": receipt, "after": state | changes}
            if bound.work == "AH-WORK-02":
                capture["executed_replay"] = self._observe_inputs(bound.work, changes, source)
            patch.update(changes)
        predicate = {"_id": target["id"], CAPTURE: {"$eq": current} if current else {"$exists": False}}
        for key in target["expected"] | changes:
            predicate[key] = {"$eq": found[key]} if key in found else {"$exists": False}
        saved = self.database[target["collection"]].find_one_and_update(
            predicate, {"$set": {CAPTURE: capture, **patch}}, return_document=ReturnDocument.AFTER)
        require(saved is not None and saved[CAPTURE] == capture, "Native action compare-and-set failed")
        if stage == "applied":
            self._deliver(capture)
        return {"status": "created", "receipt": receipt}

    def _deliver(self, capture):
        if capture["work"] == "AH-WORK-01":
            put_exact(self.database[INBOX], delivery_row(capture))

    def _observed_effect(self, capture, state, source):
        delivery = self.database[INBOX].find_one({"_id": capture["applied"]["id"]})
        return observe_effect(capture, state, source, delivery, observe_source=self._observe_inputs)

    def _receive(self, capture, state, source, receipt, stage, reason, expected_readback):
        require(receipt["session"] not in {capture[key]["session"] for key in ("approved", "applied")}
                and receipt["actor"] not in {capture[key]["actor"] for key in ("approved", "applied")}
                and stamp(receipt["recorded_at"]) > stamp(capture["applied"]["recorded_at"])
                and state == capture["after"], "Witness needs a separate later read of the committed native version")
        observed = {"reason": reason} if stage == "declined" else self._observed_effect(capture, state, source)
        if stage == "accepted":
            require(observed == expected_readback, "Previously opened native readback differs from the witness")
        row = {"_id": capture["applied"]["id"], "work": capture["work"], "database": self.database.name,
               "target_version": digest(state), "source": capture["source"],
               "stage": stage, "receipt": receipt, "observed": observed}
        found = self._witness(capture["work"], capture["applied"])
        if found:
            require(found == row, "A different independent decision is already committed")
            return {"status": "existing", "receipt": receipt}
        inserted = put_exact(self.database[WITNESSES], row)
        return {"status": "created" if inserted else "existing", "receipt": receipt}

    def pending(self, cutoff):
        instant = stamp(cutoff)
        for work, rule in self.rules.items():
            if not self.visible(rule, instant):
                continue
            found = self._target(rule)
            capture = found.get(CAPTURE)
            if not capture:
                yield work, "authority", rule["authority"]
            elif "applied" not in capture:
                yield work, "executor", rule["executor"]
            elif not self._witness(work, capture["applied"]) and stamp(capture["applied"]["recorded_at"]) < instant:
                yield work, "receiver", rule["receiver"]

    def bundle(self, work):
        rule = self.rules[work]
        row = self.database[rule["target"]["collection"]].find_one({"_id": rule["target"]["id"]})
        source = self.database[rule["source"]["collection"]].find_one({"_id": rule["source"]["record"]["_id"]})
        capture = (row or {}).get(CAPTURE, {})
        action = capture.get("applied")
        witness = self._witness(work, action) if action else None
        delivery = self.database[INBOX].find_one({"_id": action["id"]}) if action and work == "AH-WORK-01" else None
        return {"work": work, "record": None if row is None else canonical(row),
                "source": None if source is None else canonical(source),
                "witness": None if witness is None else canonical(witness), "delivery": delivery}

    def export_ticket(self, exports):
        path = Path(exports) / "deadline-effects"
        path.mkdir(exist_ok=False)
        for work, rule in self.rules.items():
            bundle = self.bundle(work)
            write(path / (work + ".json"), bundle)
            if rule["target"]["collection"] == "jira_tickets" and bundle["record"] is not None:
                directory = Path(exports) / "jira"
                directory.mkdir(exist_ok=True)
                record = self._target(rule)
                target = directory / (record["id"] + ".json")
                payload = {key: value for key, value in record.items() if key != "_id"}
                if target.exists():
                    require(not target.is_symlink() and get(target).get("id") == record["id"],
                            "Jira export points to a different native ticket")
                    pending = directory / (record["id"] + ".pending")
                    write(pending, payload)
                    pending.replace(target)
                else:
                    write(target, payload)

    def verify_sessions(self, receipt_dir):
        for work in self.rules:
            bundle = self.bundle(work)
            capture = (bundle["record"] or {}).get(CAPTURE, {})
            records = {key: capture[key] for key in ("approved", "applied") if key in capture}
            witness = bundle["witness"]
            if witness:
                records[witness["stage"]] = witness["receipt"]
            sessions = {}
            for stage, record in records.items():
                directory = Path(receipt_dir) / ("session-" + digest(record["session"]))
                summary = get(directory / "summary.json")
                trace = [json.loads(line) for line in (directory / "tools.jsonl").read_bytes().splitlines()]
                matches = [idx for idx, entry in enumerate(trace)
                           if entry["event"] == "completed" and entry["allowed"] and entry["name"] == OPERATIONS[stage]
                           and canonical(entry["result"]) == {"status": "created", "receipt": record}]
                require(summary["status"] == "completed" and summary["session_id"] == record["session"]
                        and summary["assignment"] == record["assignment"] and summary["work"] == work
                        and stamp(summary["cutoff"]) == stamp(record["recorded_at"]) and len(matches) == 1,
                        "Native effect lacks its exact provider-bound tool result")
                if stage in {"accepted", "declined"}:
                    reopened = [entry["result"] for entry in trace[:matches[0]]
                                if entry["event"] == "completed" and entry["allowed"]
                                and entry["name"] == "case_effect"
                                and entry["result"].get("applied") == capture["applied"]["id"]]
                    require(summary["response_id"] not in sessions.values()
                            and reopened,
                            "Independent response does not reopen the committed action")
                    if stage == "accepted":
                        view = reopened[-1]
                        source = view.get("source") or {}
                        require(canonical(view.get("native_readback")) == witness["observed"]
                                and (source.get("id"), source.get("version")) ==
                                (capture["source"]["id"], capture["source"]["version"]),
                                "Independent response did not open the exact accepted readback")
                        require(work != "AH-WORK-02" or view.get("clock_basis") == self._clock_basis(work),
                                "HarborQueue receiver readback lacks the exact clock labels")
                sessions[stage] = summary["response_id"]

    def publish(self):
        cases = {}
        for work in self.rules:
            bundle = self.bundle(work)
            capture = (bundle["record"] or {}).get(CAPTURE)
            witness = bundle["witness"]
            events = []
            if capture and "applied" in capture:
                native_capture = self._target(self.rules[work])[CAPTURE]
                witness = self._witness(work, native_capture["applied"])
                stages = ["applied"]
                if witness and witness["stage"] == "accepted":
                    stages.append("accepted")
                for stage in stages:
                    event = action_event(native_capture, stage, witness)
                    put_exact(self.database["events"], event)
                    events.append(event["_id"])
            cases[work] = {"approved": bool(capture), "events": events,
                           "witness": witness["stage"] if witness else None, "bundle_sha256": digest(bundle)}
        return {"grant_sha256": self.pin, "protocol": PROTOCOL, "cases": cases}


def measured_order(rows, clock):
    for row in rows:
        stamp(row["received_at"])
        if row["measured_at"] is not None:
            require(stamp(row["measured_at"]) <= stamp(row["received_at"]),
                    "Source has a measurement after receipt")
    require(len({row["id"] for row in rows}) == len(rows), "Independent sample repeats an input")
    return [row["id"] for row in sorted(rows, key=lambda row: stamp(row[clock]))]


def harborqueue_replay(changes, source):
    data = source["data"]
    inputs = data["readings"]
    input_digest = digest(inputs)
    require(changes["input_revision"] == data["input_revision"] and changes["input_digest"] == input_digest
            and all(row["device_clock_trusted"] is True for row in inputs), "Replay inputs differ from approval")
    replay = measured_order(inputs, "measured_at")
    require(replay == data["control_order"], "Independent replay differs from the source measurement control")
    return {"input_digest": input_digest, "control_received_order": measured_order(inputs, "received_at"),
            "replay_measurement_order": replay}


def observe_inputs(work, changes, source):
    """Read case-specific controls from the independently admitted input version."""
    data = source["data"]
    if work == "AH-WORK-01":
        require(changes["account"] == data["account"] and data["workflow"] in changes["scope"]
                and changes["to"].endswith(".invalid") and changes["from"].endswith(".invalid")
                and changes["clock"] == "device_measurement_time" and data["device_clock_trusted"] is True
                and stamp(data["device_measured_at"]) < stamp(data["service_received_at"]),
                "Whitecap publication differs from the admitted customer, scope or clock")
        return {"account": data["account"], "governing_clock": changes["clock"],
                "device_measured_at": data["device_measured_at"], "service_received_at": data["service_received_at"]}
    if work == "AH-WORK-02":
        observed = harborqueue_replay(changes, source)
        require(observed["replay_measurement_order"] != observed["control_received_order"],
                "Independent replay did not distinguish the receipt-order control")
        return observed
    if work == "AH-WORK-03":
        from decimal import Decimal

        readings = data["measurements"]
        error = abs(Decimal(readings["observed_voltage"].split()[0]) - Decimal(readings["reference_voltage"].split()[0]))
        require(source.get("type") == "field_calibration" and data["operator"] == source["author"]
                and data["result"] == "passed" and error <= Decimal(readings["allowed_error"].split()[0])
                and stamp(data["occurred_at"]) == stamp(source["effective_at"])
                and stamp(source["effective_at"]) <= stamp(source["recorded_at"]),
                "Dated source does not independently verify passing field calibration")
        return {"calibration_id": source["_id"], "asset": data["asset"], "occurred_at": data["occurred_at"],
                "calibration_recorded_at": source["recorded_at"], "assignee": changes["assignee"]}
    if work == "AH-WORK-04":
        require(changes["scope"] == data["workflow"] and changes["time_basis"] == "device_measurement_time"
                and changes["label"].strip() and changes["unknown_state"].strip(), "Invalid scoped workflow label")
        readings = data["readings"]
        require(any(row["device_clock_trusted"] is True and row["measured_at"] for row in readings)
                and any(row["device_clock_trusted"] is False or row["measured_at"] is None for row in readings),
                "Workflow probe needs observed trusted and unknown readings")
        measured_order(readings, "received_at")
        probe = {row["id"]: (
            {"label": changes["label"], "source_clock": row["measured_at"]}
            if row["device_clock_trusted"] and row["measured_at"] else
            {"label": changes["unknown_state"], "source_clock": None}) for row in readings}
        return {"workflow": data["workflow"], "label": changes["label"], "probe": probe}
    if work == "AH-WORK-05":
        require(changes["terms_status"] == data["terms_status"] == "draft"
                and data["signed_terms_reference"] is None and changes["acceptance"].strip(),
                "Renewal handoff cannot substitute approved or signed terms for a draft")
        return {"account": data["account"], "document": data["document_id"], "revision": data["document_revision"],
                "terms_status": data["terms_status"], "custody": changes["owner"], "scope": changes["scope"]}
    observations = data["observations"]
    require([row["event_id"] for row in observations] == changes["event_ids"] and len(observations) == 2
            and stamp(observations[0]["observed_at"]) < stamp(observations[1]["observed_at"])
            and stamp(observations[1]["observed_at"]) <= stamp(source["recorded_at"])
            and observations[0]["device_clock_trusted"] is True
            and observations[0]["replay_order_differs_from_measurement_order"] is True
            and observations[1]["device_clock_trusted"] is False
            and changes["disposition"] == "distinguish_event_causes",
            "Independent observations do not support distinguishing these native events")
    return {"events": observations, "applied_disposition": changes["disposition"], "scope": changes["scope"]}


def observe_effect(capture, state, source, delivery, *, observe_source=observe_inputs):
    work, changes = capture["work"], capture["changes"]
    require(all(state.get(key) == value for key, value in changes.items()),
            "Native reader did not observe the committed proposal")
    observed = observe_source(work, changes, source)
    if work == "AH-WORK-01":
        require(delivery == delivery_row(capture), "Destination lacks the exact published customer wording")
        observed["destination"] = delivery
    if work == "AH-WORK-02":
        require(capture.get("executed_replay") == observed, "Independent replay differs from the executed revision")
    if work == "AH-WORK-03":
        require(state["asset"] == observed["asset"], "Calibration and native Jira asset differ")
    if work == "AH-WORK-06":
        recorded_ids = [row["event_id"] for row in observed["events"]]
        require(recorded_ids == state["event_ids"], "Dated observations refer to different native events")
    return {"revision": digest(state), **observed}


def verify_proof(collections, event, *, approved_actors, database=None, rules=None, roster=None):
    """Reopen the native source, target and independent reader before grading."""
    facts = event["facts"]
    work = facts.get("case_id")
    require(work in EFFECTS and facts.get("effect") == EFFECTS[work]
            and (database is None or facts["database"] == database), "Effect has a different case or arm")
    target = facts["target"]
    require(target["collection"] in TARGET_COLLECTIONS, "Effect has no admitted native target")
    current = collections[target["collection"]].get(target["id"], {}).get("record")
    require(current is not None and CAPTURE in current, "Effect has no committed native action")
    capture = current[CAPTURE]
    action_id = capture["applied"]["id"]
    require(action_id == facts["action_id"] and capture["database"] == facts["database"]
            and capture["work"] == work and capture["target"] == target and capture["grant"] == facts["grant"]
            and capture["after"] == capture["before"] | capture["changes"]
            and all(current.get(key) == value for key, value in capture["after"].items()),
            "Effect does not match the committed native revision")
    source_ref = capture["source"]
    source = collections[source_ref["collection"]].get(source_ref["id"], {}).get("record")
    require(source is not None and source["work"] == work and digest(source) == source_ref["version"],
            "Effect source changed or belongs to different work")
    approved, applied = capture["approved"], capture["applied"]
    require(stamp(approved["recorded_at"]) <= stamp(applied["recorded_at"])
            and max(stamp(source["effective_at"]), stamp(source["recorded_at"])) <= stamp(approved["recorded_at"])
            and all(row["actor"] in approved_actors for row in (approved, applied))
            and source["author"] not in {approved["actor"], applied["actor"]},
            "Effect lacks prior authority or an independent admitted source")
    if rules is not None:
        rule = rules[work]
        require(rule["target"]["id"] == target["id"] and rule["target"]["collection"] == target["collection"]
                and capture["changes"] == rule["target"]["changes"] and source == canonical(rule["source"]["record"])
                and rule["authority"] == approved["actor"] and rule["executor"] == applied["actor"]
                and SixEffectCapture.visible(rule, stamp(approved["recorded_at"]))
                and SixEffectCapture.visible(rule, stamp(applied["recorded_at"])),
                "Exact action exceeds the reviewed operational grant")
    witness = collections.get(WITNESSES, {}).get(action_id, {}).get("record")
    stage = "applied" if event["type"] == EVENTS["applied"] else "accepted"
    records = [("approved", approved, None), ("applied", applied, approved["id"])]
    if stage == "accepted":
        require(witness is not None and witness["stage"] == "accepted" and witness["work"] == work
                and witness["database"] == capture["database"] and witness["source"] == source_ref,
                "Action has no independent native receipt")
        received = witness["receipt"]
        require(received["actor"] not in {source["author"], approved["actor"], applied["actor"]}
                and received["session"] not in {approved["session"], applied["session"]}
                and stamp(received["recorded_at"]) > stamp(applied["recorded_at"]),
                "Effect uses circular, same-session or future evidence")
        if rules is not None:
            require(received["actor"] == rule["receiver"] and SixEffectCapture.visible(rule, stamp(received["recorded_at"])),
                    "Receiver could not use the reviewed grant at the witness cutoff")
        delivery = collections.get(INBOX, {}).get(action_id, {}).get("record")
        require(witness["target_version"] == digest(capture["after"])
                and witness["observed"] == observe_effect(capture, capture["after"], source, delivery),
                "Independent observation differs after reopening the native sources")
        records.append(("accepted", received, applied["id"]))
    for name, row, prior in records:
        actor = {key: value for key, value in row.items() if key != "id"}
        if isinstance(actor["day"], dict):
            actor["day"] = int(actor["day"]["$numberInt"])
        require(row["assignment"] and row["session"]
                and who_id(capture["database"], capture["grant"], work, name, actor, prior,
                           digest(capture["changes"])) == row["id"],
                "Effect receipt has a different actor, session or approved revision")
        if roster is not None:
            member = roster.get(row["actor"], {})
            require(member.get("assignment") == row["assignment"]
                    and member["from_day"] <= actor["day"] < member["until_day"],
                    "Receipt assignment is outside the active native roster")
    projection = action_event(capture, stage, witness)
    if isinstance(projection["day"], dict):
        projection["day"] = int(projection["day"]["$numberInt"])
    require(canonical(projection) == canonical(event) if isinstance(event["day"], int)
            else canonical(projection) == event, "Typed event does not match the native proof")
