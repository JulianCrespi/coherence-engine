"""Bind reviewed OrgForge business routes without forwarding their legacy prompts."""

import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import copy_context
from dataclasses import dataclass
from inspect import signature
import json
from pathlib import Path
from threading import RLock
import weakref

from native_actor import (AdmissionDenied, FILES, InstructionPlan, canonical, digest, manifest_sites,
                          require, site_phase)
from scheduler_runtime import SchedulerAbort


@dataclass(frozen=True)
class Route:
    """Describe a source-audited native factory call and its structured task."""

    site: str
    arguments: tuple[str, ...]
    instruction: str
    capture: object
    validate: object = None
    event_clock: int | None = None
    output_schema: object = None

    @property
    def file(self):
        return self.site.split(":", 1)[0]

    @property
    def work(self):
        return "native:" + self.site

    @property
    def plan(self):
        return InstructionPlan(self.site, site_phase(self.site), self.work, self.instruction)


def route_table(routes):
    reviewed = {}
    inventory = manifest_sites()
    for route in routes:
        require(isinstance(route, Route) and route.site not in reviewed
                and route.site in inventory and inventory[route.site][0] in {"employee", "service"}
                and site_phase(route.site) != "genesis",
                "Unknown or repeated business route")
        require(isinstance(route.arguments, tuple) and callable(route.capture)
                and (route.validate is None or callable(route.validate))
                and (route.output_schema is None or (callable(route.output_schema) and callable(route.validate)))
                and isinstance(route.instruction, str) and route.instruction.strip(),
                f"Incomplete reviewed business route: {route.site}")
        require(route.event_clock is None or (route.plan.phase == "simulation"
                and type(route.event_clock) is int and 0 <= route.event_clock < len(route.arguments)),
                f"Invalid reviewed event-clock binding: {route.site}")
        try:
            signature(route.capture).bind(None, *([None] * len(route.arguments)))
        except (TypeError, ValueError) as exc:
            raise AdmissionDenied(f"Factory argument count differs from its scoped reader: {route.site}") from exc
        for expression in route.arguments:
            node = ast.parse(expression, mode="eval")
            require(all(isinstance(part, (ast.Expression, ast.Name, ast.Attribute, ast.Subscript,
                                          ast.Load, ast.Constant, ast.Tuple, ast.UnaryOp, ast.USub))
                        for part in ast.walk(node)),
                    f"Factory arguments must be explicit native state projections: {route.site}")
        reviewed[route.site] = route
    return reviewed


def business_plans(routes):
    return {route.work: route.plan for route in route_table(routes).values()}


class ContextPool(ThreadPoolExecutor):
    def submit(self, fn, /, *args, **kwargs):
        return super().submit(copy_context().run, fn, *args, **kwargs)


def patch_business(src, routes, expected):
    """Attach only frozen business sites on a fresh, already staged tree."""
    src = Path(src).resolve()
    sites = route_table(routes)
    require(src.name == "src" and set(expected) == {route.file for route in sites.values()},
            "Business overlay requires the staged native file population")
    staged = {}
    for filename, pin in expected.items():
        path = src / filename
        require(path.is_file() and not path.is_symlink(), "Business overlay requires a regular staged file")
        raw = path.read_bytes()
        require(digest(raw) == pin, f"Staged business source changed: {filename}")
        tree = ast.parse(raw, filename)
        offsets = [0]
        for line in raw.splitlines(keepends=True):
            offsets.append(offsets[-1] + len(line))
        edits, found = [], set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            function = node.func
            start = offsets[function.lineno - 1] + function.col_offset
            end = offsets[function.end_lineno - 1] + function.end_col_offset
            if function.id == "make_agent":
                site = next((kw.value.value for kw in node.keywords if kw.arg == "_paired_site"
                             and isinstance(kw.value, ast.Constant)), None)
                if site not in sites:
                    continue
                require(site not in found and raw[end:end + 1] == b"(",
                        f"Native factory source shape changed: {site}")
                values = ", ".join(sites[site].arguments)
                values = "(" + values + ("," if values else "") + ")"
                replacement = f"_paired_business.make_agent(make_agent, {values}, "
                edits.append((start, end + 1, replacement.encode()))
                found.add(site)
            elif function.id == "ThreadPoolExecutor":
                edits.append((start, end, b"_paired_business.pool"))
        require(found == {site for site, route in sites.items() if route.file == filename},
                f"Reviewed native business route population differs: {filename}")
        for start, end, replacement in sorted(edits, reverse=True):
            raw = raw[:start] + replacement + raw[end:]
        compile(raw, filename, "exec")
        staged[path] = raw
    for path, raw in staged.items():
        temporary = path.with_suffix(".business-tmp")
        with temporary.open("xb") as stream:
            stream.write(raw)
        temporary.replace(path)
    return {path.name: digest(raw) for path, raw in staged.items()}


class BusinessRuntime:
    """Restore the registered PBC identity before rendering structured facts."""

    pool = ContextPool

    def __init__(self, scheduler, fallback, transport, routes, *, select_sources=None):
        self.scheduler, self.fallback, self.transport = scheduler, fallback, transport
        self.routes = route_table(routes)
        self.select_sources = select_sources
        self.agents, self.pending = {}, {}
        self.lock = RLock()

    def install(self, *modules):
        wanted = {route.file.removesuffix(".py") for route in self.routes.values()}
        actual = {module.__name__ for module in modules}
        require(wanted == actual, "Native business module population differs")
        require(all("_paired_business" not in vars(module) for module in modules),
                "Native business module already has a dispatcher")
        for module in modules:
            module._paired_business = self

    def make_agent(self, factory, arguments, **kwargs):
        try:
            route = self.routes.get(kwargs.get("_paired_site"))
            require(route is not None and type(arguments) is tuple and len(arguments) == len(route.arguments),
                    "Native factory differs from its reviewed business route")
            with self.scheduler.bind_call(route.work):
                agent = factory(**kwargs)
            key = id(agent)
            with self.lock:
                self.agents[key] = (weakref.ref(agent, lambda _: self.agents.pop(key, None)), route, arguments)
            return agent
        except (AdmissionDenied, SchedulerAbort) as exc:
            self.transport.stop(str(exc))
            raise SchedulerAbort(str(exc)) from exc

    def prepare_call(self, messages, agent):
        with self.lock:
            registered = self.agents.get(id(agent))
        if registered is None:
            return self.fallback.prepare_call(messages, agent)
        reference, route, arguments = registered
        require(reference() is agent, "Business factory registration identity changed")
        clock = (self.scheduler.admission.event_clock(arguments[route.event_clock])
                 if route.event_clock is not None else nullcontext())
        with clock, self.scheduler.bind_call(route.work, renderer=self.render, facts=(route, arguments)):
            return self.scheduler.prepare_call(messages, agent)

    def render(self, messages, agent, request, *, plan_id):
        route, arguments = request
        admission = self.scheduler.admission
        require(admission.plans[plan_id] == route.plan, "Business route changed after admission")
        selected = self.select_sources
        principal, packet, receipt = admission.prepare_call(
            messages, agent, plan_id=plan_id,
            select_refs=(None if selected is None else lambda owner, rows: selected(route, owner, rows)),
        )
        require(principal.site == route.site and principal.work_id == route.work,
                "Business caller differs from its worker route")
        try:
            facts = route.capture(principal, *arguments)
        except (ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
            raise AdmissionDenied(f"{route.site}: {exc}") from exc
        require(type(facts) is dict and len(canonical(facts)) <= 30_000,
                f"Business route returned invalid or excessive work facts: {route.site}")
        body = json.loads(packet[1]["content"])
        body["work_state"] = facts
        packet[1]["content"] = canonical(body).decode()
        if route.validate is not None:
            with self.lock:
                require(principal.session_id not in self.pending, "Repeated pending business session")
                self.pending[principal.session_id] = (route, facts)
        return principal, packet, {**receipt, "admitted_prompt_sha256": digest(canonical(packet)),
                                   "native_file_sha256": FILES[route.file]}

    def call_model(self, **kwargs):
        with self.lock:
            pending = self.pending.pop(kwargs["session_id"], None)
        if pending is None:
            return self.transport.call_model(**kwargs)
        route, facts = pending
        try:
            if route.output_schema is not None:
                require(kwargs["schema"] is None, "Native response schema conflicts with the reviewed route")
                kwargs["schema"] = route.output_schema(facts)
            reply = self.transport.call_model(**kwargs)
            rendered = route.validate(reply["output_text"], facts)
            return reply if rendered is None else {**reply, "output_text": rendered}
        except ValueError as exc:
            self.transport.stop(f"{route.site}: {exc}")
            raise SchedulerAbort(f"{route.site}: {exc}") from exc

    def stop(self, reason):
        self.transport.stop(reason)
