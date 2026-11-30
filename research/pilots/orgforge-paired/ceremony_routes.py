"""Scope native ceremonies and the incident sequence to their linked facts."""

from datetime import datetime
from math import isfinite
import re
from zoneinfo import ZoneInfo

from business_runtime import Route
from native_actor import Principal, canonical, digest, require


STANDUP = "flow.py:1484"
RETRO = "flow.py:1647"
DIAGNOSIS = "flow.py:1792"
INCIDENT_JIRA = "flow.py:1933"
LIAISON = "flow.py:2737"
MONITOR = "flow.py:2886"
ZONE = ZoneInfo("America/Santiago")
JIRA = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b")
ROLES = {"Engineering Lead", "Product Manager", "Scrum Master"}
RETRO_SECTIONS = ("What Went Well", "What Didn't", "Action Items")
NO_EXTERNAL_STATEMENT = "No external statement is recorded."


def _text(value, limit=800, *, allow_empty=False):
    require(type(value) is str and len(value) <= limit and (allow_empty or value.strip()),
            "Invalid native ceremony or incident text field")
    return value.strip()


def _jira(value):
    require(isinstance(value, str) and JIRA.fullmatch(value), "Invalid linked native Jira ID")
    return value


def _timestamp(value):
    require(type(value) in {str, datetime}, "Missing native event timestamp")
    try:
        stamp = datetime.fromisoformat(value) if isinstance(value, str) else value
    except ValueError as error:
        raise ValueError("Invalid native event timestamp") from error
    return stamp.replace(tzinfo=ZONE) if stamp.utcoffset() is None else stamp.astimezone(ZONE)


def _bound(actor, site, *, name=None, kind="employee"):
    require(isinstance(actor, Principal) and actor.kind == kind and actor.site == site
            and actor.phase == "simulation" and actor.work_id == "native:" + site
            and (name is None or actor.name == name)
            and isinstance(actor.cutoff, datetime) and actor.cutoff.utcoffset() is not None,
            "Ceremony or incident belongs to another native actor or work scope")


def _time(actor, value):
    stamp = _timestamp(value)
    require(stamp.date() == actor.cutoff.astimezone(ZONE).date() and stamp <= actor.cutoff,
            "Native event is outside the actor's recorded cutoff")
    return stamp


def _health(value):
    require(type(value) is int and 0 <= value <= 100, "Invalid native system health")
    return value


def _sprint(value):
    require(type(value) is int and value >= 1, "Invalid native sprint number")
    return value


def _versioned(locator, facts):
    return {"source_locator": locator, "source_version": digest(canonical(facts)), **facts}


def _ticket(mem, ticket_id, cutoff):
    row = mem.get_ticket(ticket_id, as_of_time=cutoff.isoformat())
    if row is None:
        return None
    require(type(row) is dict and row.get("id") == ticket_id, "Native Jira returned a different ticket")
    timestamps = [row.get(key) for key in ("created_at", "updated_at", "timestamp") if row.get(key)]
    if not timestamps:
        return None
    recorded_at = max(map(_timestamp, timestamps))
    return (row, recorded_at) if recorded_at <= cutoff else None


def _standup(actor, name, dept, owned, meeting, sprint, mem):
    _bound(actor, STANDUP, name=name)
    stamp = _time(actor, meeting)
    require(actor.team == "department:" + dept and type(owned) is list
            and len(set(owned)) == len(owned), "Native standup changed assignment or ticket roster")
    tickets = []
    for item in owned:
        ticket_id = _jira(item)
        linked = _ticket(mem, ticket_id, stamp)
        if linked is None:
            continue
        row, recorded_at = linked
        require(row.get("assignee") == name and row.get("dept") == dept,
                "Native standup ticket belongs to another assignment")
        tickets.append(_versioned("jira/" + ticket_id, {
            "id": ticket_id, "title": _text(row.get("title")), "status": _text(row.get("status"), 100),
            "recorded_at": recorded_at.isoformat(),
        }))
    return {"meeting_at": stamp.isoformat(), "sprint_number": _sprint(sprint), "department": dept,
            "owned_tickets": tickets}


def _retro(actor, name, role, sprint, conf_id, meeting, previous, health, morale):
    from crewai import Task

    _bound(actor, RETRO, name=name)
    meeting_at = _timestamp(meeting)
    require(meeting_at.date() == actor.cutoff.astimezone(ZONE).date()
            and role in ROLES and isinstance(conf_id, str) and re.fullmatch(r"CONF-RETRO-\d{3,}", conf_id)
            and type(morale) in {int, float} and isfinite(morale) and 0 <= morale <= 1,
            "Invalid native retrospective meeting, role or destination")
    require(previous is None or isinstance(previous, Task), "Invalid native retrospective predecessor")
    prior = None
    if previous is not None and meeting_at <= actor.cutoff:
        output = previous.output
        require(output is not None and previous.agent is not None
                and output.agent in ROLES and output.agent == previous.agent.role,
                "Native retrospective predecessor has no attributed output")
        prior = _versioned("native-retrospective:" + conf_id + ":" + str(previous.id), {
            "role": output.agent, "content": _text(output.raw, 4000),
            "simulated_meeting_at": meeting_at.isoformat(),
        })
    return {"scheduled_meeting_at": meeting_at.isoformat(), "role": role, "destination": conf_id,
            "sprint_number": _sprint(sprint), "system_health": _health(health), "team_morale": morale,
            "predecessor": prior,
            "predecessor_status": ("admitted" if prior is not None else
                                   "none" if previous is None else "meeting_after_actor_cutoff")}


def _stack(mem):
    stack = mem.get_tech_stack()
    require(type(stack) is dict and 0 < len(stack) <= 40
            and all(isinstance(key, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,59}", key) for key in stack),
            "Canonical Genesis technology source is missing or malformed")
    return _versioned("sim_config/tech_stack", {"stack": {key: _text(value, 1600) for key, value in stack.items()}})


def _monitor(actor, health, theme, mem):
    _bound(actor, MONITOR, name="monitoring_system", kind="service")
    return {"at": actor.cutoff.astimezone(ZONE).isoformat(), "system_health": _health(health),
            "sprint_theme": _text(theme, allow_empty=True), "technology": _stack(mem)}


def _diagnosis(actor, on_call, ticket_id, opening, fault, health, theme, mem):
    _bound(actor, DIAGNOSIS, name=on_call)
    stamp = _time(actor, opening)
    ticket_id = _jira(ticket_id)
    return {"incident": ticket_id, "opened_at": stamp.isoformat(), "system_health": _health(health),
            "daily_theme": _text(theme, allow_empty=True), "technology": _stack(mem),
            "synthetic_fault": _versioned("native-monitor:" + ticket_id, {
                "content": _text(fault), "authority": "simulated anomaly",
            })}


def _description(actor, on_call, ticket_id, opening, fault, diagnosis, health, gaps, prior, bot_ids):
    _bound(actor, INCIDENT_JIRA, name=on_call)
    stamp = _time(actor, opening)
    ticket_id = _jira(ticket_id)
    gap_facts = []
    for gap in gaps:
        require(gap.triggered_by == ticket_id and gap.triggered_on_day == actor.day
                and type(gap.documented_pct) in {int, float} and 0 <= gap.documented_pct <= 1,
                "Native knowledge gap is unrelated to this incident")
        gap_facts.append({"domain": _text(gap.domain_hit, 200), "documented_fraction": gap.documented_pct})
    recurrence = None
    if prior is not None:
        require(prior.type == "incident_opened" and type(prior.day) is int
                and 1 <= prior.day < actor.day and _timestamp(prior.timestamp) <= stamp,
                "Native recurrence has no prior incident witness")
        prior_id = _jira(prior.artifact_ids.get("jira"))
        recurrence = _versioned("jira/" + prior_id, {
            "id": prior_id, "day": prior.day, "observed_at": _timestamp(prior.timestamp).isoformat(),
        })
    return {"incident": ticket_id, "opened_at": stamp.isoformat(), "system_health": _health(health),
            "simulated_diagnosis": _versioned("native-diagnosis:" + ticket_id, {
                "synthetic_fault": _text(fault), "diagnosis": _text(diagnosis, 2000),
            }), "knowledge_gaps": gap_facts, "possible_recurrence": recurrence,
            "bot_threads": [_text(thread, 200) for thread in bot_ids if thread is not None]}


def _liaison(actor, name, department, contact, ticket_id, opening, mem):
    _bound(actor, LIAISON, name=name)
    stamp = _time(actor, opening)
    require(actor.team == "department:" + department and type(contact) is dict
            and contact.get("internal_liaison", department) == department,
            "Native external contact is outside the internal liaison assignment")
    ticket_id = _jira(ticket_id)
    linked = _ticket(mem, ticket_id, stamp)
    incident_source = None
    if linked is not None:
        ticket, recorded_at = linked
        incident_source = _versioned("jira/" + ticket_id, {
            "id": ticket_id, "status": _text(ticket.get("status"), 100), "recorded_at": recorded_at.isoformat(),
        })
    return {"incident": ticket_id, "at": stamp.isoformat(), "party": _text(contact["name"], 120),
            "organization": _text(contact.get("org", "External party"), 120),
            "incident_source": incident_source, "external_statement": None}


def _plain(text, max_words):
    if (type(text) is not str or not text.strip() or "\n" in text.strip() or "`" in text
            or len(text.split()) > max_words or text.lstrip().startswith(("-", "#", "*", "{", "[{"))
            or re.match(r"\s*(?:thought|final answer|root cause)\s*:", text, re.IGNORECASE)):
        raise ValueError("Expected one brief plain-text native response")


def _sentence_count(text):
    return len(re.split(r"(?<=[.!?])\s+(?=\S)", text.strip()))


def _validate_standup(text, facts):
    _plain(text, 100)
    allowed = {row["id"] for row in facts["owned_tickets"]}
    mentioned = {record.upper() for record in re.findall(JIRA.pattern, text, re.IGNORECASE)}
    if not mentioned <= allowed:
        raise ValueError("Standup names a ticket outside the assigned and visible menu")


def _validate_retro(text, facts):
    if type(text) is not str or not text.strip() or len(text) > 4000 or text.lstrip().startswith("```"):
        raise ValueError("Expected a bounded Markdown retrospective contribution")
    if facts["role"] == "Scrum Master":
        if not all(re.search(r"^#{1,4} " + re.escape(heading) + r"\b", text, re.MULTILINE)
                   for heading in RETRO_SECTIONS):
            raise ValueError("Retrospective synthesis lacks the native sections")
    elif not 3 <= len(re.findall(r"^\s*[-*] \S", text, re.MULTILINE)) <= 5:
        raise ValueError("Retrospective contribution requires three to five bullets")


def _validate_diagnosis(text, facts):
    health = facts["system_health"]
    _plain(text, 25 if health >= 70 else 120)
    minimum, maximum = (1, 1) if health >= 70 else (1, 2) if health >= 40 else (2, 3)
    if not minimum <= _sentence_count(text) <= maximum:
        raise ValueError("Diagnosis differs from the native length for this health band")


def _validate_description(text, _facts):
    if (type(text) is not str or not text.strip() or len(text.split()) >= 100
            or text.lstrip().startswith(("```", "{", "["))):
        raise ValueError("Expected a Jira description under 100 words")


def _validate_liaison(text, _facts):
    _plain(text, 99)
    next_step = text[len(NO_EXTERNAL_STATEMENT):].strip()
    if (not text.startswith(NO_EXTERNAL_STATEMENT) or _sentence_count(text) != 2
            or not re.match(r"I will (?:request|verify|confirm|ask|check|seek|contact|obtain) \S", next_step)):
        raise ValueError("Liaison message must state the missing witness and give a verification step")


def _validate_monitor(text, _facts):
    _plain(text, 50)
    if _sentence_count(text) != 1:
        raise ValueError("The simulated monitor requires one alert cause sentence")


def routes() -> tuple[Route, ...]:
    return (
        Route(STANDUP, ("name", "dept", "owned", "meeting_time_iso", "self.state.sprint.sprint_number", "self._mem"),
              "Write one brief Slack standup paragraph of up to 100 words. Mention only tickets in your visible "
              "assigned menu. Keep uncertainty visible. Return the message without a name or label.",
              _standup, _validate_standup, event_clock=3),
        Route(RETRO, ("name", "role_label", "sprint_num", "conf_id", "meeting_time_iso", "prev_task",
                     "self.state.system_health", "self.state.team_morale"),
              "Contribute to the retrospective in the supplied meeting role. Engineering and Product return "
              "three to five Markdown bullets. Scrum Master returns sections What Went Well, What Didn't, "
              "and Action Items, with an accountable owner and due sprint for each proposed action. Identify "
              "missing testimony and do not invent contributions, decisions, outcomes, or measurements.",
              _retro, _validate_retro),
        Route(DIAGNOSIS, ("on_call", "ticket_id", "incident_start_iso", "system_fault",
                          "self.state.system_health", "self.state.daily_theme", "self._mem"),
              "Diagnose the simulated anomaly for the current incident. Ground the diagnosis in the provided "
              "fault and canonical technology. Use one sentence of up to 25 words at health 70 or higher, "
              "one or two sentences at health 40 through 69, and two or three sentences below 40. "
              "Return diagnosis text without a label.",
              _diagnosis, _validate_diagnosis, event_clock=2),
        Route(INCIDENT_JIRA, ("on_call", "ticket_id", "incident_start_iso", "system_fault", "root_cause",
                               "self.state.system_health", "detected_gaps", "prior",
                               "(datadog_thread, pagerduty_thread)"),
              "Write the Jira description for the simulated incident in under 100 words. Include the "
              "manifestation, affected component, business impact if known, and one resolution criterion. "
              "Use the known gap and possible recurrence if supplied. Indicate uncertainty about any inferred impact.",
              _description, _validate_description, event_clock=2),
        Route(LIAISON, ("liaison_name", "liaison_dept", "contact", "inc.ticket_id",
                        "interaction_start_iso", "self._mem"),
              f"Write one Slack paragraph under 100 words beginning exactly: {NO_EXTERNAL_STATEMENT} "
              "Follow with one sentence beginning I will request, verify, confirm, ask, check, seek, contact, "
              "or obtain. Give a concrete step to obtain a source-backed account. Do not attribute claims or "
              "agreements to the external party.",
              _liaison, _validate_liaison, event_clock=4),
        Route(MONITOR, ("self.state.system_health", "self.state.sprint.sprint_theme", "self._mem"),
              "Generate one plausible synthetic alert cause for the simulator. Use a component from the "
              "canonical technology record. Return one plain sentence without a label.",
              _monitor, _validate_monitor),
    )
