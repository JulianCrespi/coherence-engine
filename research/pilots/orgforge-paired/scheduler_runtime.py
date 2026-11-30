"""Bind staged OrgForge scheduler methods to the paired admission controller."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from dataclasses import asdict, dataclass, field
from datetime import datetime
from functools import wraps
from inspect import signature
from threading import Lock

from native_actor import InstructionPlan, Principal, aware, canonical, require
from planner_renderers import (
    COORDINATOR_SITE, DEPARTMENT_SITE, SIMULATION_ZONE, CoordinatorFacts, CoordinatorTeam,
    PlannerStamp, ReviewAssignment, SourceRef, planner_plan,
)


THEME_SITE = "day_planner.py:1173"
THEME_WORK = "planning:organization:theme"
COORDINATOR_WORK = "planning:organization"
COORDINATOR_ID = "service:orgforge:org_coordinator"


class SchedulerAbort(BaseException):
    """Stop scored execution through the native scheduler's recovery handlers."""


class _DayFailure:
    def __init__(self):
        self._lock = Lock()
        self._reason = None

    def record(self, reason):
        with self._lock:
            if self._reason is None:
                self._reason = reason

    def check(self):
        with self._lock:
            if self._reason is not None:
                raise SchedulerAbort(self._reason)


class _ContextPool(ThreadPoolExecutor):
    def submit(self, fn, /, *args, **kwargs):
        return super().submit(copy_context().run, fn, *args, **kwargs)


@dataclass(frozen=True)
class PlannerSourceRequest:
    site: str
    work_id: str
    actor: str
    recipient_id: str
    stamp: PlannerStamp
    department: str | None = None
    review_ticket_ids: tuple[str, ...] = ()
    completed_departments: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlannerSources:
    refs: tuple[SourceRef, ...] = ()
    reviews: tuple[ReviewAssignment, ...] = ()


@dataclass(frozen=True)
class ThemeFacts:
    stamp: PlannerStamp
    actor: str
    sources: tuple[SourceRef, ...]


@dataclass(frozen=True)
class PlannerPublication:
    request: PlannerSourceRequest
    principal: Principal
    admitted_prompt_sha256: str
    output_json: str


@dataclass(frozen=True)
class _Day:
    number: int
    date: str
    cutoff: datetime
    clock: object
    phase: str
    failure: _DayFailure = field(default_factory=_DayFailure)


@dataclass(frozen=True)
class _Call:
    plan_id: str
    renderer: object
    facts: object
    refs: tuple
    dispatches: list = field(default_factory=list)


def department_work(department):
    return "planning:department:" + department


def reviewed_plans(templates, scenario):
    plans = {department_work(department): planner_plan(
        templates, DEPARTMENT_SITE, department_work(department)) for department in scenario["leads"]}
    plans[COORDINATOR_WORK] = planner_plan(templates, COORDINATOR_SITE, COORDINATOR_WORK)
    return plans


class SchedulerRuntime:
    """Carry scheduler state and admit only an explicitly bound native model call."""

    def __init__(self, admission, planner_dispatch, *, source_snapshot, theme_renderer=None, publish=None):
        require(planner_dispatch.admission is admission, "Planner renderer and scheduler admission differ")
        require(callable(source_snapshot), "Native planning requires a scoped source snapshot callback")
        require(theme_renderer is None or callable(theme_renderer), "Invalid CEO theme renderer")
        require(publish is None or callable(publish), "Invalid planner publication callback")
        self.admission = admission
        self.dispatch = planner_dispatch
        self.source_snapshot = source_snapshot
        self.theme_renderer = theme_renderer
        self.publish = publish
        self._day = ContextVar("paired_scheduler_day", default=None)
        self._call = ContextVar("paired_scheduler_call", default=None)

    @contextmanager
    def day_scope(self, simulation, day, date, *, cutoff, phase="simulation"):
        """Activate the same trusted day and actor clock before scheduler entry."""
        require(self._day.get() is None and self._call.get() is None, "Nested native day scope")
        require(type(day) is int and 1 <= day <= len(self.admission.calendar)
                and date == self.admission.calendar[day - 1], "Scheduler day differs from the frozen calendar")
        if isinstance(cutoff, str):
            cutoff = datetime.fromisoformat(cutoff)
        cutoff = aware(cutoff, "Scheduler cutoff")
        clock = simulation._clock.now if phase == "simulation" else None
        with self.admission.activation(), self.admission.simulation_clock(
                day, cutoff, phase=phase, actor_clock=clock):
            active = _Day(day, date, cutoff, clock, phase)
            token = self._day.set(active)
            try:
                yield
                active.failure.check()
            finally:
                self._day.reset(token)

    @contextmanager
    def bind_call(self, work_id, *, plan_id=None, renderer=None, facts=None, refs=()):
        """Bind one explicit reviewed route before its native agent is created."""
        day = self._day.get()
        require(day is not None and self._call.get() is None, "Invalid native scheduler call scope")
        day.failure.check()
        plan_id = work_id if plan_id is None else plan_id
        plan = self.admission.plans.get(plan_id)
        require(isinstance(plan, InstructionPlan) and plan.work_id == work_id and plan.phase == day.phase,
                "Native scheduler call is missing its frozen work plan")
        require((callable(renderer) and facts is not None and not refs)
                or (renderer is None and facts is None), "Invalid native scheduled renderer or exact references")
        token = self._call.set(_Call(plan_id, renderer, facts, tuple(refs)))
        try:
            with self.admission.work_scope(work_id):
                yield
        finally:
            self._call.reset(token)

    def prepare_call(self, messages, from_agent):
        """Produce the scoped payload consumed by the model transport."""
        day = self._day.get()
        try:
            if day is not None:
                day.failure.check()
            binding = self._call.get()
            require(binding is not None, "No reviewed scheduler binding for this native model call")
            if binding.renderer is not None:
                result = binding.renderer(messages, from_agent, binding.facts, plan_id=binding.plan_id)
            else:
                result = self.admission.prepare_call(messages, from_agent, plan_id=binding.plan_id, refs=binding.refs)
            principal, _, receipt = result
            binding.dispatches.append((principal, receipt["admitted_prompt_sha256"]))
            return result
        except Exception as error:
            if day is not None:
                day.failure.record(str(error))
            raise SchedulerAbort(str(error)) from error

    def _request(self, *, site, work_id, actor, state, day, date, department=None,
                 review_ticket_ids=(), completed_departments=()):
        active = self._day.get()
        require(active is not None and active.phase == "simulation"
                and (day, date) == (active.number, active.date) and day == state.day,
                "Native planner arguments differ from the active scheduler day")
        if site == COORDINATOR_SITE:
            recipient = COORDINATOR_ID
            clock_actor = "system"
        else:
            person = self.admission.roster.get(actor)
            require(person is not None and person["from_day"] <= day < person["until_day"],
                    "Native planner lacks an active roster assignment")
            recipient = person["assignment"]
            clock_actor = actor
        cursor = active.clock(clock_actor)
        require(isinstance(cursor, datetime), "Native planner clock has no cursor")
        if cursor.utcoffset() is None:
            cursor = cursor.replace(tzinfo=SIMULATION_ZONE)
        require(cursor.astimezone(SIMULATION_ZONE).date().isoformat() == date,
                "Native planner cursor belongs to another day")
        stamp = PlannerStamp(day, date, min(cursor, active.cutoff), state.system_health, state.team_morale)
        return PlannerSourceRequest(site, work_id, actor, recipient, stamp, department,
                                    review_ticket_ids, completed_departments)

    def _sources(self, request):
        sources = self.source_snapshot(request)
        require(isinstance(sources, PlannerSources) and isinstance(sources.refs, tuple)
                and isinstance(sources.reviews, tuple), "Scheduler source snapshot is missing or untyped")
        require(request.site == DEPARTMENT_SITE or not sources.reviews,
                "Pull-request reviewers require a department scope")
        return sources

    @contextmanager
    def _department_scope(self, planner, arguments):
        department = planner.dept
        work_id = department_work(department)
        lead = self.dispatch.leads.get(department)
        from planner_models import SprintContext

        sprint = arguments.get("sprint_context")
        require(isinstance(sprint, SprintContext), "Native scheduler did not supply the sprint menu")
        request = self._request(site=DEPARTMENT_SITE, work_id=work_id, actor=lead,
                                day=arguments["day"], date=arguments["date"], state=arguments["state"],
                                department=department, review_ticket_ids=tuple(sprint.in_review))
        sources = self._sources(request)
        graph = arguments["graph_dynamics"]
        members = tuple(planner.members)
        facts = self.dispatch.department_facts(
            stamp=request.stamp, department=department, active_members=members,
            stress={name: graph._stress.get(name, 30) for name in members},
            sprint_context=sprint, reviews=sources.reviews, sources=sources.refs)
        with self.bind_call(work_id, renderer=self.dispatch.prepare_call, facts=facts):
            yield request

    @contextmanager
    def _coordinator_scope(self, coordinator, arguments):
        state = arguments["state"]
        plans = arguments["dept_plans"]
        request = self._request(site=COORDINATOR_SITE, work_id=COORDINATOR_WORK, actor="org_coordinator",
                                day=arguments["day"], date=arguments["date"], state=state,
                                completed_departments=tuple(plans))
        teams = {}
        day = request.stamp.day
        for name, employee in self.admission.roster.items():
            if employee["from_day"] <= day < employee["until_day"]:
                teams.setdefault(employee["team"].removeprefix("department:"), []).append(name)
        require(plans.keys() <= teams.keys(), "Native coordination includes a department without an active roster")
        facts = []
        for department, members in teams.items():
            lead = self.dispatch.leads.get(department)
            if lead is None:
                require(len(members) == 1, "Coordinator team has no frozen lead")
                lead = members[0]
            stress = {name: state.persona_stress.get(name, 30) for name in members}
            avg = plans[department].avg_stress if department in plans else round(sum(stress.values()) / len(stress))
            facts.append(CoordinatorTeam(department, lead, tuple(members), stress.get(lead, 30), avg))
        sources = self._sources(request)
        with self.bind_call(COORDINATOR_WORK, renderer=self.dispatch.prepare_call,
                            facts=CoordinatorFacts(request.stamp, tuple(facts), sources.refs)):
            yield

    @contextmanager
    def _theme_scope(self, orchestrator, arguments):
        require(self.theme_renderer is not None, "Native CEO theme has no reviewed renderer")
        state = arguments["state"]
        actor = orchestrator._config["org_chart"]["CEO"][0]
        request = self._request(site=THEME_SITE, work_id=THEME_WORK, actor=actor,
                                day=state.day, date=state.current_date.date().isoformat(), state=state)
        sources = self._sources(request)
        with self.bind_call(THEME_WORK, renderer=self.theme_renderer,
                            facts=ThemeFacts(request.stamp, actor, sources.refs)):
            yield request

    def _publish(self, request, result):
        binding = self._call.get()
        require(binding is not None and bool(binding.dispatches),
                "Native planner returned before an admitted dispatch")
        principal, prompt_digest = binding.dispatches[-1]
        require(isinstance(principal, Principal) and (principal.site, principal.work_id, principal.day)
                == (request.site, request.work_id, request.stamp.day)
                and principal.assignment == request.recipient_id
                and principal.cutoff >= request.stamp.recorded_at,
                "Native planner output differs from its admitted source scope")
        if request.site == THEME_SITE:
            require(isinstance(result, str) and bool(result.strip()), "Native CEO returned an empty theme")
            payload = {"theme": result}
        else:
            from planner_models import DepartmentDayPlan

            require(isinstance(result, DepartmentDayPlan) and (result.dept, result.day, result.date)
                    == (request.department, request.stamp.day, request.stamp.date),
                    "Native department output differs from its scheduled work")
            payload = {"theme": result.theme, "planner_reasoning": result.planner_reasoning,
                       "engineer_plans": [asdict(plan) for plan in result.engineer_plans],
                       "proposed_events": [asdict(event) for event in result.proposed_events]}
        self.publish(PlannerPublication(request, principal, prompt_digest, canonical(payload).decode()))

    def _wrap(self, method, scope):
        parameters = signature(method)

        @wraps(method)
        def bound(instance, *args, **kwargs):
            day = self._day.get()
            try:
                if day is not None:
                    day.failure.check()
                arguments = parameters.bind(instance, *args, **kwargs).arguments
                with scope(instance, arguments) as request:
                    result = method(instance, *args, **kwargs)
                    if request is not None and self.publish is not None:
                        self._publish(request, result)
                    return result
            except SchedulerAbort as error:
                if day is not None:
                    day.failure.record(str(error))
                raise
            except Exception as error:
                reason = f"{method.__qualname__}: {error}"
                if day is not None:
                    day.failure.record(reason)
                raise SchedulerAbort(reason) from error

        return bound

    def _wrap_department_fallback(self, method):
        @wraps(method)
        def fallback(instance, *args, **kwargs):
            day = self._day.get()
            if day is not None:
                day.failure.record(f"Native {instance.dept} planner reached its invalid-output fallback")
                day.failure.check()
            return method(instance, *args, **kwargs)

        return fallback

    def install(self, module):
        """Install the dispatch bindings in one isolated staged native module."""
        require(module.__name__ == "day_planner" and not hasattr(module, "_paired_scheduler_runtime"),
                "Native planner module must be staged and unbound")
        department = module.DepartmentPlanner
        coordinator = module.OrgCoordinator
        orchestrator = module.DayPlannerOrchestrator
        method_sites = ((department.plan, DEPARTMENT_SITE), (coordinator.coordinate, COORDINATOR_SITE),
                        (orchestrator._generate_org_theme, THEME_SITE))
        require(all(method.__module__ == module.__name__ and site in method.__code__.co_consts
                    for method, site in method_sites)
                and module.ThreadPoolExecutor is ThreadPoolExecutor
                and "ThreadPoolExecutor" in orchestrator.plan.__code__.co_names,
                "Staged native planner factory or worker pool differs from the reviewed boundary")
        department.plan = self._wrap(department.plan, self._department_scope)
        department._fallback_plan = self._wrap_department_fallback(department._fallback_plan)
        coordinator.coordinate = self._wrap(coordinator.coordinate, self._coordinator_scope)
        orchestrator._generate_org_theme = self._wrap(orchestrator._generate_org_theme, self._theme_scope)
        module.ThreadPoolExecutor = _ContextPool
        module._paired_scheduler_runtime = self
