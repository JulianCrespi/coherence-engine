"""Provide exact native planner source versions and grants to the dispatcher."""

from dataclasses import dataclass
from datetime import datetime
import json
from threading import RLock
from zoneinfo import ZoneInfo

from native_actor import Record, canonical, digest, require
from planner_renderers import COORDINATOR_SITE, DEPARTMENT_SITE, SourceRef
from theme_renderer import THEME_SITE

SANTIAGO = ZoneInfo("America/Santiago")
COORDINATOR = "service:orgforge:org_coordinator"


@dataclass(frozen=True)
class Evidence:
    group: str
    record: Record


class PlannerEvidence:
    """Keep native startup records and current planner outputs in separate grants."""

    def __init__(self, roster):
        self.roster = {person["name"]: person for person in roster["employees"]}
        self.calendar = tuple(roster["calendar"])
        self.entries = {}
        self.lock = RLock()

    def recipients(self, names):
        require(set(names) <= self.roster.keys(), "Planner source grant contains an unknown principal")
        return frozenset(self.roster[name]["assignment"] for name in names)

    def append(self, group, row):
        with self.lock:
            key = row.source_id
            evidence = Evidence(group, row)
            if key in self.entries:
                require(self.entries[key] == evidence, "Planner source version changed after publication")
            else:
                self.entries[key] = evidence

    def capture_genesis_pages(self, snapshot, snapshot_sha256):
        """Grant the four sealed internal Confluence pages to Aster Harbor employees."""
        source_file = snapshot / "collections" / "confluence_pages.ejsonl"
        require(source_file.is_file() and not source_file.is_symlink(), "Missing sealed Confluence source")
        manifest_bytes = (snapshot / "manifest.json").read_bytes()
        require(digest(manifest_bytes) == snapshot_sha256, "Sealed Genesis manifest changed")
        manifest = json.loads(manifest_bytes)
        inventory = manifest["inventory"]["files"]["collections/confluence_pages.ejsonl"]
        contents = source_file.read_bytes()
        expected = {"CONF-ENG-001", "CONF-ENG-002", "CONF-MKT-001", "CONF-MKT-002"}
        require(digest(contents) == inventory, "Sealed Confluence source bytes changed")
        pages = [json.loads(line) for line in contents.splitlines() if line]
        require({row["_id"] for row in pages} == expected and len(pages) == len(expected),
                "Unexpected sealed internal Confluence source census")
        grants = self.recipients(self.roster)
        for page in pages:
            require(page["metadata"].get("phase") == "genesis" and isinstance(page["title"], str)
                    and isinstance(page["content"], str) and page["content"].strip()
                    and not page["metadata"].get("is_chunk"),
                    "Malformed sealed native Confluence page")
            stamp = datetime.fromisoformat(page["timestamp"])
            if stamp.utcoffset() is None:
                stamp = stamp.replace(tzinfo=SANTIAGO)
            require(stamp.astimezone(SANTIAGO).date().isoformat() == self.calendar[0],
                    "Sealed Genesis record is outside the shared initial clock")
            version = digest(canonical(page))
            self.append("history", Record(page["_id"], version, page["title"] + "\n" + page["content"],
                                          "work", "shared", stamp, stamp, grants))

    def capture_disruption(self, entry):
        """Use the frozen source audience without promoting records to organization-wide scope."""
        stamp = datetime.fromisoformat(entry["recorded_at"])
        require(stamp.utcoffset() is not None, "Disruption needs a trusted recorded time")
        self.append("signals", Record(entry["id"], digest(canonical(entry)), entry["title"] + "\n" + entry["text"],
                                      "schedule", entry["case_id"], stamp, stamp,
                                      self.recipients(entry["audience"])))

    def publish(self, event):
        """Version a scoped result returned by the real native planner."""
        request = event.request
        context = event.principal
        day, stamp = context.day, request.stamp.recorded_at
        require(stamp <= context.cutoff and request.work_id == context.work_id
                and request.site == context.site and request.stamp.day == day,
                "Planner publication differs from its admitted origin")
        result = json.loads(event.output_json)
        version = digest(canonical({"site": request.site, "day": day,
                                    "session": context.session_id, "result": result}))
        if request.site == THEME_SITE:
            require(set(result) == {"theme"} and type(result["theme"]) is str and result["theme"].strip(),
                    "Missing native CEO theme")
            active = [person["name"] for person in self.roster.values()
                      if person["from_day"] <= day < person["until_day"]]
            row = Record(f"CEO-THEME-{day:02d}", version, result["theme"], "work", "shared",
                         stamp, stamp, self.recipients(active))
            self.append("org_theme", row)
        else:
            require(request.site == DEPARTMENT_SITE and request.department
                    and set(result) == {"theme", "engineer_plans", "proposed_events", "planner_reasoning"},
                    "Unclassified planner result")
            row = Record(f"DEPT-PLAN-{day:02d}-{request.department}", version, canonical(result).decode(),
                         "work", "planning:organization", stamp, stamp, frozenset({COORDINATOR}))
            self.append("department_plan", row)

    def records(self, principal):
        with self.lock:
            return tuple(entry.record for entry in self.entries.values())

    def snapshot(self, request):
        """Select explicit references for one request before NativeAdmission rechecks them."""
        from scheduler_runtime import PlannerSources

        groups = {THEME_SITE: {"history", "signals", "staffing"},
                  DEPARTMENT_SITE: {"org_theme", "history", "signals", "staffing", "incidents"},
                  COORDINATOR_SITE: {"department_plan"}}[request.site]
        refs = []
        with self.lock:
            for evidence in self.entries.values():
                group, row = evidence.group, evidence.record
                if (group not in groups or request.recipient_id not in row.audience
                        or row.work_id not in {request.work_id, "shared"}
                        or row.recorded_at > request.stamp.recorded_at
                        or row.effective_at > request.stamp.recorded_at):
                    continue
                if group == "org_theme" and row.source_id != f"CEO-THEME-{request.stamp.day:02d}":
                    continue
                if group == "department_plan" and row.source_id not in {
                        f"DEPT-PLAN-{request.stamp.day:02d}-{name}" for name in request.completed_departments}:
                    continue
                refs.append(SourceRef(group, row.source_id, row.version))
        return PlannerSources(refs=tuple(sorted(refs, key=lambda ref: ref.reference)))
