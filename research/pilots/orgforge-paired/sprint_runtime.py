"""Scope the native sprint theme and Jira backlog calls."""

import ast
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from datetime import datetime
import json
from threading import RLock
import weakref

from native_actor import AdmissionDenied, FILES, InstructionPlan, canonical, digest, require
from planner_renderers import SIMULATION_ZONE
from scheduler_runtime import SchedulerAbort

PRODUCT = "flow.py:1160"
ENGINEERING = "flow.py:1186"
TICKETS = "flow.py:1250"
THEME_WORK = "planning:sprint:theme"
THEME_MAX_CHARACTERS = 800
TASKS = {
    PRODUCT: "Propose a specific sprint theme grounded in admitted customer needs, roadmap priorities, "
    f"sales signals, or company state. Return one plain sentence of at most {THEME_MAX_CHARACTERS} characters.",
    ENGINEERING: "Review Product's recorded sprint theme with the admitted technical evidence and "
    f"system state. Return one plain sentence of at most {THEME_MAX_CHARACTERS} characters with the final theme.",
    TICKETS: "Generate the exact requested number of concrete Jira tickets for the final theme. Each "
    "ticket must match at least one active team member's expertise. Use evidence from the admitted "
    "records when available and never invent a known measurement. Return only a JSON array with keys "
    "title, story_points (1, 2, 3, 5 or 8), and description (two sentences).",
}


def reviewed_sprint_plans(scenario):
    return {**{site: _plan(site, THEME_WORK) for site in (PRODUCT, ENGINEERING)},
            **{ticket_work(team): _plan(TICKETS, ticket_work(team)) for team in scenario["leads"]}}


def ticket_work(team):
    return "planning:sprint:tickets:" + team


def _plan(site, work):
    return InstructionPlan(site, "simulation", work, TASKS[site] + " Native task source SHA-256 " + FILES["flow.py"])


class SprintPool(ThreadPoolExecutor):
    def submit(self, fn, /, *args, **kwargs):
        return super().submit(copy_context().run, fn, *args, **kwargs)


def patch_sprint(source, expected_sha256):
    """Replace only the audited factory and pool expressions in the staged sprint method."""
    data = source.read_bytes()
    require(digest(data) == expected_sha256, "Staged native flow changed before sprint overlay")
    tree = ast.parse(data)
    methods = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
               and node.name == "_handle_sprint_planning"]
    require(len(methods) == 1, "Expected one audited sprint planner")
    fields = {
        PRODUCT: "(self.state, sprint_num, meeting_time, product_dept, (), None)",
        ENGINEERING: "(self.state, sprint_num, meeting_time, eng_dept, (), None)",
        TICKETS: "(self.state, sprint_num, meeting_time, dept, tuple(members), tickets_to_generate)",
    }
    lines = data.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    edits, found = [], set()
    for node in ast.walk(methods[0]):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        anchor = node.func
        start = offsets[anchor.lineno - 1] + anchor.col_offset
        if anchor.id == "make_agent":
            site = next((kw.value.value for kw in node.keywords if kw.arg == "_paired_site"
                         and isinstance(kw.value, ast.Constant)), None)
            require(site in fields and site not in found, "Unexpected staged sprint factory")
            end = offsets[anchor.end_lineno - 1] + anchor.end_col_offset
            require(data[end:end + 1] == b"(", "Staged sprint factory layout changed")
            edits.append((start, end + 1, f"_paired_sprint.make_agent(make_agent, {fields[site]}, ".encode()))
            found.add(site)
        elif anchor.id == "ThreadPoolExecutor":
            require("pool" not in found, "Unexpected native sprint executor")
            edits.append((start, start + len(anchor.id), b"_paired_sprint.pool"))
            found.add("pool")
    require(found == set(fields) | {"pool"}, "Staged sprint route inventory differs")
    for start, end, replacement in sorted(edits, reverse=True):
        data = data[:start] + replacement + data[end:]
    compile(data, str(source), "exec")
    stage = source.with_suffix(".sprint-tmp")
    with stage.open("xb") as file:
        file.write(data)
    stage.replace(source)
    return digest(data)


@dataclass(frozen=True)
class SprintTask:
    site: str
    actor: str
    day: int
    number: int
    meeting: datetime
    team: str
    members: tuple
    count: int | None
    health: int
    morale: float

    @property
    def plan_id(self):
        return ticket_work(self.team) if self.site == TICKETS else self.site

    @property
    def work(self):
        return ticket_work(self.team) if self.site == TICKETS else THEME_WORK


def _text(value, limit):
    return type(value) is str and value == value.strip() and 0 < len(value) <= limit


class SprintRuntime:
    """Route native sprint actors, with a versioned theme exchanged at the meeting."""

    pool = SprintPool

    def __init__(self, scheduler, transport, scenario, *, role_records):
        require(callable(role_records), "Sprint planning requires native source retrieval")
        self.scheduler, self.transport, self.scenario = scheduler, transport, scenario
        self.role_records = role_records
        self.agents, self.results = {}, {}
        self.pending = {}
        self.lock = RLock()

    def install(self, flow):
        require("_paired_sprint" not in vars(flow), "Sprint routing was already installed")
        flow._paired_sprint = self

    def make_agent(self, factory, values, **kwargs):
        try:
            state, number, meeting, team, members, count = values
            actor, site = kwargs["_paired_actor"], kwargs["_paired_site"]
            require(site in TASKS and team in self.scenario["leads"]
                    and actor == self.scenario["leads"][team]
                    and isinstance(meeting, datetime) and type(number) is int and number > 0,
                    "Unrecognized sprint actor, assignment or schedule")
            if meeting.utcoffset() is None:
                meeting = meeting.replace(tzinfo=SIMULATION_ZONE)
            if site == TICKETS:
                require(members and type(count) is int
                        and 0 < count <= self.scenario["simulation"].get("sprint_tickets_per_planning", 4),
                        "Invalid native sprint ticket count or roster")
            task = SprintTask(site, actor, state.day, number, meeting, team, members, count,
                              state.system_health, state.team_morale)
            with self.scheduler.bind_call(task.work, plan_id=task.plan_id):
                agent = factory(**kwargs)
            key = id(agent)
            self.agents[key] = (weakref.ref(agent, lambda _: self.agents.pop(key, None)), task)
            return agent
        except AdmissionDenied as exc:
            raise SchedulerAbort(str(exc)) from exc

    def prepare_call(self, messages, agent):
        registered = self.agents.get(id(agent))
        if registered is None:
            return self.scheduler.prepare_call(messages, agent)
        require(registered[0]() is agent, "Sprint registration changed")
        task = registered[1]
        with self.scheduler.bind_call(task.work, plan_id=task.plan_id, renderer=self.render, facts=task):
            return self.scheduler.prepare_call(messages, agent)

    def render(self, messages, agent, task, *, plan_id):
        admission = self.scheduler.admission
        require(admission.plans[plan_id] == _plan(task.site, task.work), "Sprint task differs from the frozen plan")
        def select(principal, records):
            approved = self.role_records(principal, task, records)
            require(all(record.recorded_at <= task.meeting and record.effective_at <= task.meeting
                        for record in approved), "Sprint source exceeds its meeting cutoff")
            return [record.reference for record in approved]
        principal, packet, receipt = admission.prepare_call(messages, agent, plan_id=plan_id, select_refs=select)
        require((principal.site, principal.name, principal.day) == (task.site, task.actor, task.day)
                and task.meeting <= principal.cutoff, "Sprint principal or meeting cutoff differs")
        body = json.loads(packet[1]["content"])
        persona = self.scenario["personas"][task.actor]
        body["task"] = TASKS[task.site]
        body["persona"] = {"name": task.actor, "role": persona["role"], "style": persona["style"]}
        body["sprint"] = {"number": task.number, "department": task.team, "meeting": task.meeting.isoformat(),
                          "health": task.health, "morale": task.morale}
        previous = {ENGINEERING: PRODUCT, TICKETS: ENGINEERING}.get(task.site)
        with self.lock:
            if previous is not None:
                prior = self.results.get((task.day, task.number, previous))
                require(prior is not None, "Sprint handoff has no recorded prior response")
                body["evidence"].append(prior)
            if task.site == TICKETS:
                roster = admission.roster
                require(len(set(task.members)) == len(task.members) and all(
                    name in roster and roster[name]["team"] == f"department:{task.team}"
                    and roster[name]["from_day"] <= task.day < roster[name]["until_day"] for name in task.members
                ), "Native sprint included an inactive or out-of-team employee")
                body["sprint"]["ticket_count"] = task.count
                body["sprint"]["active_expertise"] = {name: self.scenario["personas"].get(name, {}).get("expertise", [])
                                                     for name in task.members}
            require(principal.session_id not in self.pending, "Duplicate sprint session")
            self.pending[principal.session_id] = task
        packet[1]["content"] = canonical(body).decode()
        return principal, packet, {**receipt, "admitted_prompt_sha256": digest(canonical(packet)),
                                   "sprint_theme_version": prior["version"] if previous else None}

    def stop(self, reason):
        self.transport.stop(reason)

    def call_model(self, **kwargs):
        with self.lock:
            task = self.pending.pop(kwargs["session_id"], None)
        response = self.transport.call_model(**kwargs)
        if task is None:
            return response
        try:
            output = response["output_text"].strip()
            if task.site == TICKETS:
                try:
                    proposed = json.loads(output)
                except json.JSONDecodeError as exc:
                    raise AdmissionDenied("Native sprint ticket response failed JSON parsing") from exc
                require(isinstance(proposed, list) and len(proposed) == task.count
                        and all(type(ticket) is dict and set(ticket) == {"title", "description", "story_points"}
                                and _text(ticket["title"], 180) and _text(ticket["description"], 900)
                                and type(ticket["story_points"]) is int and ticket["story_points"] in {1, 2, 3, 5, 8}
                                for ticket in proposed), "Native sprint ticket response failed its contract")
            else:
                require(_text(output, THEME_MAX_CHARACTERS) and len(output.splitlines()) == 1,
                        f"Native sprint theme must occupy one line of at most {THEME_MAX_CHARACTERS} characters")
                row = {"id": f"sprint-{task.day}-{task.number}-{task.site}", "content": output,
                       "recorded_at": task.meeting.isoformat(), "effective_at": task.meeting.isoformat(),
                       "author": task.actor}
                row["version"] = digest(canonical({**row, "response_id": response["response_id"]}))
                with self.lock:
                    key = (task.day, task.number, task.site)
                    require(key not in self.results, "Duplicate published sprint theme")
                    self.results[key] = row
        except AdmissionDenied as exc:
            raise SchedulerAbort(str(exc)) from exc
        return response
