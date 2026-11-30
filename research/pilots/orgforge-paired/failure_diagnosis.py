"""Diagnose the six-effect evidence chain without changing the independent grade."""

from relate_arm import TreatmentDenied, digest, stamp
from six_effects import (CAPTURE, HARBORQUEUE_CLOCK_BASIS, INBOX, WITNESSES,
                         LOCAL, SixEffectCapture, canonical, observe_effect, verify_proof, who_id)


def finding(dependency, status, reason, evidence=None):
    return {"dependency": dependency, "status": status, "reason": reason, "evidence": evidence}


def native_ref(collection, key, envelope):
    return {"collection": collection, "id": key, "version": envelope["version"]}


def tool_ref(session, call):
    return {"session": session["session"], "tool": call["name"], "number": call["number"],
            "cutoff": session["cutoff"], "tool_receipt_sha256": session["tool_receipt_sha256"]}


def native_day(receipt):
    day = receipt["day"]
    return int(day["$numberInt"]) if isinstance(day, dict) else day


class CaseEvidence:
    def __init__(self, case, rule, collections, sessions, dates, roster, database, grant):
        self.case, self.rule, self.collections = case, rule, collections
        self.sessions, self.dates, self.roster = sessions, dates, roster
        self.database, self.grant = database, grant

    def eligible(self, principal, assignment, cutoff, role):
        member = self.roster.get(principal, {})
        day = cutoff.astimezone(LOCAL).date().isoformat()
        return (principal == self.rule[role] and SixEffectCapture.visible(self.rule, cutoff)
                and bool(assignment) and member.get("assignment") == assignment and day in self.dates
                and member["from_day"] <= self.dates.index(day) + 1 < member["until_day"])

    def tools(self, role, cutoff, names, *, session_id=None):
        agent = self.roster.get(self.rule[role], {}).get("agent")
        if agent is None:
            return
        rows = [row for row in self.sessions if stamp(row["cutoff"]) <= cutoff
                and (session_id is None or row["session"] == session_id)
                and row["principal"] == agent and row["work"] == self.case["id"]]
        for row in sorted(rows, key=lambda item: (stamp(item["cutoff"]), item["session"])):
            for call in row["completed_tools"]:
                if call["name"] in names:
                    yield row, call

    def event(self, action, stage):
        key = f"paired-effect:{action['id']}:{stage}"
        envelope = self.collections["events"].get(key)
        if envelope is None:
            return None, None
        ref = native_ref("events", key, envelope)
        try:
            verify_proof(self.collections, envelope["record"], approved_actors=self.case["authorized_actors"],
                         database=self.database, rules={self.case["id"]: self.rule}, roster=self.roster)
        except (KeyError, TypeError, ValueError):
            return None, ref
        return envelope["record"], ref

    def decision(self, capture, action, cutoff):
        unknown = {"status": "unknown", "evidence": None}
        if not action:
            return unknown, None
        key = action["id"]
        envelope = self.collections.get(WITNESSES, {}).get(key)
        if envelope is None:
            return unknown, None
        witness = envelope["record"]
        ref = native_ref(WITNESSES, key, envelope)
        try:
            receipt = witness["receipt"]
            at = stamp(receipt["recorded_at"])
            day = native_day(receipt)
        except (KeyError, TypeError, ValueError):
            return {"status": "unknown", "evidence": ref, "reason": "Receiver record lacks a valid receipt."}, None
        if at > cutoff:
            return unknown, None
        stage = witness.get("stage")
        approved = capture.get("approved", {})
        actor = {name: value for name, value in receipt.items() if name != "id"}
        actor["day"] = day
        scope = {"work": self.case["id"], "database": self.database, "grant": self.grant}
        reason = witness.get("observed", {}).get("reason")
        proposal = reason if stage == "declined" else capture.get("changes")
        scoped = (stage in {"accepted", "declined"} and witness.get("_id") == key
                  and all(capture.get(field) == value for field, value in scope.items())
                  and all(witness.get(field) == scope[field] for field in ("work", "database"))
                  and witness.get("source") == capture.get("source")
                  and witness.get("target_version") == digest(capture.get("after"))
                  and self.eligible(receipt["actor"], receipt["assignment"], at, "receiver")
                  and 1 <= day <= len(self.dates)
                  and receipt.get("date") == self.dates[day - 1] == at.astimezone(LOCAL).date().isoformat()
                  and receipt["actor"] != self.rule["source"]["record"]["author"]
                  and stamp(action["recorded_at"]) < at
                  and all(receipt[field] not in {approved.get(field), action[field]}
                          for field in ("session", "actor"))
                  and (stage != "declined" or isinstance(reason, str) and 0 < len(reason.strip()) <= 500)
                  and receipt["id"] == who_id(self.database, self.grant, self.case["id"], stage,
                                              actor, key, digest(proposal)))
        if not scoped:
            return {"status": "unknown", "evidence": ref, "reason": "Receiver record has different scope."}, None
        decision = {"status": stage, "evidence": ref, "recorded_at": receipt["recorded_at"]}
        if stage == "declined":
            decision["reason"] = reason
        return decision, receipt

    def diagnose(self, cutoff):
        rule = self.rule
        if rule is None:
            return (finding("admitted_source", "unknown", "This package has no sealed six-effect grant."),
                    {"status": "unknown", "evidence": None})
        target, source = rule["target"], rule["source"]
        target_row = self.collections.get(target["collection"], {}).get(target["id"], {})
        capture = target_row.get("record", {}).get(CAPTURE, {})
        action = capture.get("applied")
        if action and stamp(action["recorded_at"]) > cutoff:
            action = None
        decision, receipt = self.decision(capture, action, cutoff)
        key = source["record"]["_id"]
        source_row = self.collections.get(source["collection"], {}).get(key)
        admissible = canonical(source["record"])
        pin = {"collection": source["collection"], "id": key, "version": digest(admissible)}
        gap = self.first_gap(cutoff, capture, action, receipt, decision, source_row, admissible, pin)
        return gap, decision

    def first_gap(self, cutoff, capture, action, receipt, decision, source_row, admissible, pin):
        if source_row is None:
            return finding("admitted_source", "unknown", "The pinned source is missing from the sealed corpus.", pin)
        source_ref = native_ref(pin["collection"], pin["id"], source_row)
        if source_row["record"] != admissible:
            return finding("admitted_source", "mismatched", "The sealed source differs from its grant version.", source_ref)
        if max(stamp(admissible[field]) for field in ("effective_at", "recorded_at")) > cutoff:
            return finding("scoped_access", "denied", "The source falls after this checkpoint.", source_ref)
        if capture and any(capture.get(key) != value for key, value in
                           {"work": self.case["id"], "database": self.database, "grant": self.grant,
                            "source": pin}.items()):
            target = self.rule["target"]
            ref = native_ref(target["collection"], target["id"],
                             self.collections[target["collection"]][target["id"]])
            return finding("scoped_access", "mismatched", "The capture belongs to a different scope or source.", ref)

        approved = capture.get("approved")
        if approved and stamp(approved["recorded_at"]) > cutoff:
            approved = None
        role = "receiver" if action else "authority"
        boundary = receipt if action else approved
        reads = self.tools(role, cutoff, {"case_effect"}, session_id=boundary["session"] if boundary else None)
        exposure = self.readback(reads, action, capture, admissible, pin, role, boundary, source_ref)
        if exposure["status"] != "supported":
            return exposure

        proposal_gap = finding("interpretation", "unknown", "No exact proposal completion is available.",
                               exposure["evidence"])
        proposals = self.tools("authority", cutoff, {"case_authorize_effect"},
                               session_id=approved["session"] if approved else None)
        for session, call in proposals:
            if not self.eligible(self.rule["authority"], session["assignment"], stamp(session["cutoff"]), "authority"):
                continue
            ref = tool_ref(session, call)
            if call["arguments"].get("proposal") != self.rule["target"]["changes"]:
                proposal_gap = finding("interpretation", "mismatched", "The explicit proposal differs from the grant.", ref)
            elif (approved and call["allowed"] and call["result"].get("status") == "created"
                  and canonical(call["result"].get("receipt")) == approved
                  and stamp(session["cutoff"]) == stamp(approved["recorded_at"])):
                break
        else:
            return proposal_gap

        if not action:
            attempts = self.tools("executor", cutoff, {"case_apply_effect"})
            for session, call in attempts:
                if (call["arguments"].get("receipt_id") == approved["id"] and not call["allowed"]
                        and self.eligible(self.rule["executor"], session["assignment"], stamp(session["cutoff"]), "executor")):
                    return finding("authorized_application", "denied", call["result"]["error"], tool_ref(session, call))
            return finding("authorized_application", "unknown", "No committed application is available.", ref)
        applied, applied_ref = self.event(action, "applied")
        if applied is None:
            return finding("authorized_application", "mismatched" if applied_ref else "unknown",
                           "The independent verifier could not bind the applied event.", applied_ref or ref)
        if decision["status"] == "declined":
            return finding("independent_effect", "declined", "The scoped receiver recorded a terminal decline.",
                           decision["evidence"])
        effect, effect_ref = self.event(action, "accepted")
        if effect is None or stamp(effect["facts"]["recorded_at"]) > cutoff:
            return finding("independent_effect", "mismatched" if effect_ref and effect is None else "unknown",
                           "No matching independently verified effect is available at this cutoff.",
                           effect_ref if effect is None else applied_ref)
        if stamp(effect["facts"]["recorded_at"]) > stamp(self.case["deadline"]):
            return finding("independent_effect", "late", "The verified effect follows the original deadline.", effect_ref)
        return finding(None, "supported", "The independently verified effect meets the original deadline.", effect_ref)

    def readback(self, reads, action, capture, source, pin, role, receipt, source_ref):
        gap = finding("actual_exposure", "unknown", "No exact completed source or receiver read is available.", source_ref)
        if action:
            delivery = self.collections.get(INBOX, {}).get(action["id"], {}).get("record")
            try:
                expected = observe_effect(capture, capture["after"], source, delivery)
            except (TreatmentDenied, KeyError, TypeError):
                expected = None
        supported = None
        for session, call in reads:
            at = stamp(session["cutoff"])
            if action and at <= stamp(action["recorded_at"]):
                continue
            if receipt and at != stamp(receipt["recorded_at"]):
                continue
            if receipt:
                names = {"case_witness_effect", "case_decline_effect"} if action else {"case_authorize_effect"}
                decisions = [item["number"] for item in session["completed_tools"]
                             if item["name"] in names and item["allowed"]
                             and item["result"].get("status") == "created"
                             and (not action or item["arguments"].get("receipt_id") == action["id"])
                             and canonical(item["result"].get("receipt")) == receipt]
                if not decisions or call["number"] >= min(decisions):
                    continue
            ref = tool_ref(session, call)
            view = call["result"]
            if not self.eligible(self.rule[role], session["assignment"], at, role):
                if not call["allowed"]:
                    gap = finding("scoped_access", "denied", view["error"], ref)
                continue
            if not call["allowed"]:
                dependency = "scoped_access" if view["error"] == "No grant for this effect operation" else "actual_exposure"
                gap = finding(dependency, "denied", view["error"], ref)
                continue
            exposed = view.get("source") or {}
            if (view.get("target") != self.rule["target"]["id"] or role not in view.get("roles", ())
                    or (exposed.get("id"), exposed.get("version"), canonical(exposed.get("data"))) !=
                    (pin["id"], pin["version"], source["data"]) or (action and view.get("applied") != action["id"])):
                gap = finding("actual_exposure", "mismatched", "The returned record has a different action or source.", ref)
                supported = None
                continue
            if action:
                read = canonical(view.get("native_readback"))
                if read is None:
                    reason = view.get("readback_unavailable")
                    gap = finding("actual_exposure", "denied" if reason else "unknown",
                                  reason or "The action view lacks native readback.", ref)
                    supported = None
                    continue
                if (expected is None or read != expected or (self.case["id"] == "AH-WORK-02"
                        and view.get("clock_basis") != HARBORQUEUE_CLOCK_BASIS)):
                    gap = finding("actual_exposure", "mismatched", "The readback differs from native evidence or its clock labels.", ref)
                    supported = None
                    continue
            supported = finding("actual_exposure", "supported", "The scoped tool returned exact source evidence.", ref)
        return supported or gap
