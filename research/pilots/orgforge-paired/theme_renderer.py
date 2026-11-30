"""Render the native CEO theme task from the bound scheduler state."""

import json

from native_actor import FILES, InstructionPlan, canonical, digest, require
from planner_renderers import _keys, _validate_stamp

THEME_SITE = "day_planner.py:1173"
THEME_WORK = "planning:organization:theme"
THEME_GROUPS = frozenset({"history", "signals", "staffing"})
INSTRUCTION = (
    "Set today's dominant organization-wide theme. Use the timestamped system health, team morale, "
    "and admitted records. Name a specific pressure, milestone, or mood that those facts support. "
    "Write exactly one plain sentence with no preamble, label, quotation marks, or explanation."
)


def theme_plan():
    return InstructionPlan(THEME_SITE, "simulation", THEME_WORK,
                           INSTRUCTION + " Native task source SHA-256 " + FILES["day_planner.py"])


class ThemeRenderer:
    def __init__(self, admission, scenario):
        require(scenario["simulation"]["company_name"] == "Aster Harbor Instruments",
                "CEO theme requires the frozen Aster Harbor scenario")
        department = scenario["roles"]["ceo"]
        self.actor = scenario["leads"].get(department) or scenario["org_chart"][department][0]
        self.persona = {key: scenario["personas"][self.actor][key] for key in ("role", "style")
                        if key in scenario["personas"][self.actor]}
        self.company = scenario["simulation"]["company_description"]
        self.admission = admission

    def __call__(self, legacy, agent, facts, *, plan_id):
        from scheduler_runtime import ThemeFacts

        require(type(facts) is ThemeFacts and facts.actor == self.actor and plan_id == THEME_WORK,
                "Missing typed native CEO task")
        refs = _keys(facts.sources, THEME_GROUPS)
        principal, packet, receipt = self.admission.prepare_call(legacy, agent, plan_id=plan_id, refs=refs)
        require(principal.site == THEME_SITE and principal.name == self.actor
                and self.admission.plans[plan_id] == theme_plan(),
                "Native CEO theme contract differs from the frozen plan")
        _validate_stamp(facts.stamp, principal)
        payload = json.loads(packet[1]["content"])
        payload["task"] = INSTRUCTION
        payload["persona"] = {"name": self.actor, "company": self.company, **self.persona}
        payload["scheduler_state"] = {"recorded_at": facts.stamp.recorded_at.isoformat(),
                                      "system_health": facts.stamp.system_health, "morale": facts.stamp.morale}
        payload["source_groups"] = [{"id": ref.source_id, "version": ref.version, "group": ref.group}
                                    for ref in facts.sources]
        packet[1]["content"] = canonical(payload).decode()
        return principal, packet, {**receipt, "admitted_prompt_sha256": digest(canonical(packet)),
                                   "planner_source_sha256": FILES["day_planner.py"]}
