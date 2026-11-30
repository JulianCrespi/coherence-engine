"""Render two pinned OrgForge planner routes from typed inputs."""

import ast
from dataclasses import dataclass
from datetime import datetime
import json
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

from native_actor import AdmissionDenied, FILES, InstructionPlan, aware, canonical, digest, require


DEPARTMENT_SITE = "day_planner.py:331"
COORDINATOR_SITE = "day_planner.py:860"
DEPARTMENT_GROUPS = frozenset(
    {"org_theme", "sprint_theme", "history", "signals", "staffing", "incidents", "review"}
)
COORDINATOR_GROUPS = frozenset({"department_plan", "crm"})
SIMULATION_ZONE = ZoneInfo("America/Santiago")


@dataclass(frozen=True)
class SourceRef:
    """Identify a versioned record and the native context it supplies."""

    group: str
    source_id: str
    version: str

    @property
    def reference(self):
        return self.source_id, self.version


@dataclass(frozen=True)
class PlannerStamp:
    day: int
    date: str
    recorded_at: datetime
    system_health: int
    morale: float


@dataclass(frozen=True)
class TeamMember:
    name: str
    role: str
    expertise: tuple[str, ...]
    stress: int
    capacity_hours: float

    def validate(self):
        require(isinstance(self.name, str) and bool(self.name.strip())
                and isinstance(self.role, str) and bool(self.role.strip())
                and isinstance(self.expertise, tuple) and self.expertise
                and all(isinstance(tag, str) and tag.strip() for tag in self.expertise),
                "Malformed scheduler roster or persona")
        require(type(self.stress) is int and 0 <= self.stress <= 100,
                "Malformed scheduler stress")
        require(type(self.capacity_hours) in {int, float} and isfinite(self.capacity_hours)
                and 0 <= self.capacity_hours <= 6,
                "Malformed native member capacity")


@dataclass(frozen=True)
class ReviewAssignment:
    ticket: str
    pull_request: str
    reviewers: tuple[str, ...]
    source: SourceRef


@dataclass(frozen=True)
class DepartmentFacts:
    stamp: PlannerStamp
    department: str
    lead: str
    members: tuple[TeamMember, ...]
    is_primary: bool
    owned_tickets: tuple[tuple[str, str], ...]
    available_tickets: tuple[str, ...]
    in_review: tuple[ReviewAssignment, ...]
    sources: tuple[SourceRef, ...] = ()


@dataclass(frozen=True)
class CoordinatorTeam:
    department: str
    lead: str
    members: tuple[str, ...]
    lead_stress: int
    avg_stress: int


@dataclass(frozen=True)
class CoordinatorFacts:
    stamp: PlannerStamp
    teams: tuple[CoordinatorTeam, ...]
    sources: tuple[SourceRef, ...] = ()


@dataclass(frozen=True)
class PlannerTemplates:
    department: str
    non_engineering: str
    coordinator: str
    template_sha256: str


def load_planner_templates(src):
    """Read exact task templates without running the source module."""
    content = (Path(src) / "day_planner.py").read_bytes()
    require(digest(content) == FILES["day_planner.py"], "Native planner template source changed")
    module = ast.parse(content)
    fields = {}
    for node in module.body:
        if isinstance(node, ast.ClassDef) and node.name in {"DepartmentPlanner", "OrgCoordinator"}:
            for assignment in node.body:
                if isinstance(assignment, ast.Assign):
                    for name in assignment.targets:
                        if isinstance(name, ast.Name) and name.id in {"_PLAN_PROMPT", "_NON_ENG_RULES", "_COORD_PROMPT"}:
                            fields[(node.name, name.id)] = ast.literal_eval(assignment.value)
    require(len(fields) == 3 and all(isinstance(value, str) for value in fields.values()),
            "Native task templates are incomplete")
    order = (("DepartmentPlanner", "_PLAN_PROMPT"), ("DepartmentPlanner", "_NON_ENG_RULES"),
             ("OrgCoordinator", "_COORD_PROMPT"))
    values = [fields[key] for key in order]
    return PlannerTemplates(*values, digest(canonical(values)))


def planner_plan(templates, site, work_id):
    require(site in {DEPARTMENT_SITE, COORDINATOR_SITE}, "Unreviewed native planner renderer")
    require(isinstance(templates, PlannerTemplates)
            and digest(canonical([templates.department, templates.non_engineering, templates.coordinator]))
            == templates.template_sha256, "Native planner rules differ from their reviewed digest")
    # The admission fingerprint includes the exact native rules used after
    # structured input validation. The plan expands no work or source grants.
    return InstructionPlan(site, "simulation", work_id,
                           "Use the scoped native planner template " + templates.template_sha256)


def _valid_points(value):
    return type(value) is int and 0 <= value <= 100


def _validate_stamp(stamp, principal):
    require(isinstance(stamp, PlannerStamp) and type(stamp.day) is int
            and stamp.day == principal.day
            and stamp.date == principal.cutoff.astimezone(SIMULATION_ZONE).date().isoformat(),
            "Scheduler snapshot is outside the bound planner clock")
    recorded = aware(stamp.recorded_at, "Scheduler snapshot time")
    require(recorded <= principal.cutoff
            and recorded.astimezone(SIMULATION_ZONE).date().isoformat() == stamp.date,
            "Scheduler snapshot is outside the bound planner clock")
    require(_valid_points(stamp.system_health) and type(stamp.morale) in {float, int}
            and isfinite(stamp.morale) and 0 <= stamp.morale <= 1,
            "Invalid scheduler health or morale")


def _keys(refs, groups):
    require(isinstance(refs, tuple) and all(isinstance(row, SourceRef) and row.group in groups
            and isinstance(row.source_id, str) and row.source_id.strip()
            and isinstance(row.version, str) and row.version.strip() for row in refs),
            "Unclassified planner source reference")
    return tuple(dict.fromkeys(row.reference for row in refs))


def _sections(refs, group):
    identifiers = [f"{ref.source_id}@{ref.version}" for ref in refs if ref.group == group]
    return "See admitted records: " + ", ".join(identifiers) if identifiers else "(no scoped sources)"


def _department(facts, principal, templates, company_description, roster):
    require(principal.kind == "employee" and facts.lead == principal.name
            and principal.team == "department:" + facts.department,
            "Department lead or team differs from the bound scheduler")
    require(type(facts.is_primary) is bool and facts.is_primary == ("eng" in facts.department.lower()),
            "Department planning rules differ from native routing")
    members = {member.name: member for member in facts.members if isinstance(member, TeamMember)}
    active = {name for name, owner in roster.items()
              if owner["team"] == principal.team and owner["from_day"] <= principal.day < owner["until_day"]}
    require(set(members) == active and len(facts.members) == len(active) and facts.lead in active,
            "Department roster differs from the active roster")
    for member in members.values():
        member.validate()
        require(member.role == roster[member.name]["role"],
                "Native persona role differs from its frozen assignment")
    owned = dict(facts.owned_tickets)
    require(len(owned) == len(facts.owned_tickets) and all(owner in members for owner in owned.values()),
            "Invalid native ticket ownership menu")
    available = set(facts.available_tickets)
    require(len(available) == len(facts.available_tickets) and not (available & owned.keys())
            and all(isinstance(ticket, str) and ticket.strip() for ticket in available | owned.keys()),
            "Invalid native available ticket menu")
    review_lines = []
    review_tickets = set()
    review_prs = set()
    for review in facts.in_review:
        require(isinstance(review, ReviewAssignment) and review.ticket in owned
                and review.ticket not in review_tickets and isinstance(review.pull_request, str)
                and review.pull_request.strip() and review.pull_request not in review_prs
                and isinstance(review.source, SourceRef) and review.source.group == "review"
                and review.source in facts.sources
                and review.reviewers and all(name in roster
                    and roster[name]["from_day"] <= principal.day < roster[name]["until_day"]
                    and name != owned[review.ticket] for name in review.reviewers),
                "Invalid native PR reviewer assignment")
        review_tickets.add(review.ticket)
        review_prs.add(review.pull_request)
        review_lines.append(
            f"  - [{review.ticket}] → {review.pull_request} | reviewers: {', '.join(review.reviewers)} | "
            f"{review.source.source_id}@{review.source.version}"
        )
    stamp = facts.stamp
    morale = "low" if stamp.morale < 0.45 else "moderate" if stamp.morale < 0.7 else "healthy"
    return templates.department.format(
        non_eng_rules="" if facts.is_primary else templates.non_engineering.format(dept=facts.department),
        dept=facts.department, company="Aster Harbor Instruments",
        company_description=company_description, day=stamp.day, date=stamp.date,
        org_theme=_sections(facts.sources, "org_theme"),
        sprint_theme=_sections(facts.sources, "sprint_theme"),
        system_health=stamp.system_health, morale_label=morale,
        roster="\n".join(f"  - {m.name} ({m.role}, Expertise: [{', '.join(m.expertise)}]): stress={m.stress}/100"
                         for m in facts.members),
        owned_tickets_section="\n".join(f"  - [{ticket}] → {owner}" for ticket, owner in owned.items()) or "  (none)",
        available_tickets_section="\n".join(f"  - [{ticket}]" for ticket in facts.available_tickets) or "  (none)",
        capacity_section="\n".join(f"  - {m.name}: {m.capacity_hours:.1f}h" for m in facts.members),
        in_review_section="\n".join(review_lines) or "  (none)",
        dept_history=_sections(facts.sources, "history"),
        cross_signals=_sections(facts.sources, "signals"),
        lifecycle_context=_sections(facts.sources, "staffing"),
        open_chains_str=_sections(facts.sources, "incidents"),
    )


def _coordinator(facts, principal, templates, company_description, roster):
    require(principal.kind == "service" and principal.principal_id == "service:orgforge:org_coordinator",
            "Coordinator requires its scoped service identity")
    active = {name: owner["team"].removeprefix("department:") for name, owner in roster.items()
              if owner["from_day"] <= principal.day < owner["until_day"]}
    members = {}
    teams = set()
    plan_lines = []
    for team in facts.teams:
        require(isinstance(team, CoordinatorTeam) and team.department not in teams
                and team.lead in team.members and _valid_points(team.lead_stress)
                and _valid_points(team.avg_stress), "Invalid coordinator team snapshot")
        teams.add(team.department)
        for member in team.members:
            require(member not in members and active.get(member) == team.department,
                    "Coordinator team includes an unbound member")
            members[member] = team.department
        plan_lines.append(f"- {team.department}: Lead={team.lead} (Stress: {team.lead_stress}/100). "
                          f"Team avg stress: {team.avg_stress}/100. Members: {', '.join(team.members)}.")
    require(members == active, "Coordinator snapshot omits active employees")
    plan_lines.append(_sections(facts.sources, "department_plan"))
    return templates.coordinator.format(
        company="Aster Harbor Instruments", company_description=company_description,
        day=facts.stamp.day, health=facts.stamp.system_health,
        morale_label="low" if facts.stamp.morale < 0.45 else "healthy",
        all_names="\n".join(f"  {team.department}: {', '.join(team.members)}" for team in facts.teams),
        other_plans_with_stress="\n".join(plan_lines),
        crm_context=_sections(facts.sources, "crm"),
    )


class PlannerDispatch:
    """Admit native facts and output the scoped provider payload."""

    def __init__(self, admission, templates, scenario):
        simulation = scenario["simulation"]
        require(simulation["company_name"] == "Aster Harbor Instruments"
                and isinstance(simulation["company_description"], str), "Wrong planner scenario")
        self.admission = admission
        self.templates = templates
        self.company_description = simulation["company_description"]
        self.leads = dict(scenario["leads"])
        self.personas = dict(scenario["personas"])
        self.personas.update({row["name"]: row for row in scenario["org_lifecycle"]["scheduled_hires"]})

    def department_facts(self, *, stamp, department, active_members, stress, sprint_context,
                         reviews=(), sources=()):
        """Take the native sprint menu and the frozen persona fields."""
        from planner_models import SprintContext

        require(isinstance(sprint_context, SprintContext) and department in self.leads,
                "Native department route requires a trusted sprint menu")
        require(set(sprint_context.capacity_by_member) == set(active_members)
                and set(active_members) <= stress.keys() & self.personas.keys(),
                "Native sprint menu omits active capacity or persona data")
        require(all(isinstance(review, ReviewAssignment) for review in reviews)
                and {review.ticket for review in reviews} == set(sprint_context.in_review),
                "Native sprint menu lacks scoped review assignments")
        members = tuple(
            TeamMember(name, self.personas[name]["role"], tuple(self.personas[name]["expertise"]),
                       stress[name], sprint_context.capacity_by_member[name])
            for name in active_members
        )
        return DepartmentFacts(
            stamp, department, self.leads[department], members, "eng" in department.lower(),
            tuple(sprint_context.owned_tickets.items()), tuple(sprint_context.available_tickets),
            tuple(reviews), tuple(sources),
        )

    def prepare_call(self, opaque_messages, from_agent, facts, *, plan_id):
        if isinstance(facts, DepartmentFacts):
            site, groups, render = DEPARTMENT_SITE, DEPARTMENT_GROUPS, _department
            require(self.leads.get(facts.department) == facts.lead,
                    "Department lead differs from the frozen scenario")
        else:
            require(isinstance(facts, CoordinatorFacts), "Missing typed native planner facts")
            site, groups, render = COORDINATOR_SITE, COORDINATOR_GROUPS, _coordinator
            require(all(isinstance(team, CoordinatorTeam) and self.leads.get(team.department, team.lead) == team.lead
                        for team in facts.teams), "Coordinator lead differs from the frozen scenario")
        refs = _keys(facts.sources, groups)
        principal, scoped, receipt = self.admission.prepare_call(
            opaque_messages, from_agent, plan_id=plan_id, refs=refs)
        plan = self.admission.plans[plan_id]
        require(principal.site == site and plan == planner_plan(self.templates, site, principal.work_id),
                "Native planner contract differs from the reviewed plan")
        _validate_stamp(facts.stamp, principal)
        payload = json.loads(scoped[1]["content"])
        payload["task"] = render(facts, principal, self.templates, self.company_description, self.admission.roster)
        if isinstance(facts, DepartmentFacts):
            evidence = {(row["id"], row["version"]): row["content"] for row in payload["evidence"]}
            for review in facts.in_review:
                try:
                    record = json.loads(evidence[review.source.reference])
                except (KeyError, ValueError) as error:
                    raise AdmissionDenied(f"Missing typed native review source: {review.pull_request}") from error
                require(record == {"ticket_id": review.ticket, "pr_id": review.pull_request,
                                   "reviewers": list(review.reviewers)},
                        "Native review fact differs from the scoped source")
            persona = self.personas[facts.lead]
            payload["persona"] = {key: persona[key] for key in (
                "role", "social_role", "tenure", "style", "typing_quirks") if key in persona}
        payload["source_groups"] = [{"id": ref.source_id, "version": ref.version, "group": ref.group}
                                    for ref in facts.sources]
        scoped[1]["content"] = canonical(payload).decode()
        receipt["admitted_prompt_sha256"] = digest(canonical(scoped))
        receipt["planner_template_sha256"] = self.templates.template_sha256
        return principal, scoped, receipt
