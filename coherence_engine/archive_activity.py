"""Read a simulated workday and its published app records from the pinned archive."""

from collections import defaultdict
from email import policy
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

from coherence_engine.archive_roster import UnknownArchiveDay

RUN = "aster-harbor-four-weeks/"
CORPUS = RUN + "corpus/"
EVENTS = RUN + "evaluator/events.json"
MANIFEST = RUN + "run-manifest.json"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
APP_NAMES = {
    "confluence": "Confluence", "datadog": "Datadog", "emails": "Email",
    "git": "Git", "invoices": "Billing", "jira": "Jira", "nps": "NPS",
    "salesforce": "Salesforce", "slack": "Slack", "zoom": "Zoom",
}
RECORDED_FIELDS = {
    "date", "ts", "timestamp", "timestamp_iso", "created_at", "updated_at", "completed_at",
    "invoice_date", "last_activity_date", "sent_at", "recorded_at", "resolved_at",
}
SNAPSHOT_APPS = {"jira", "git", "salesforce", "nps"}


class UnknownWorkdayRecord(ValueError):
    """The selected workday does not contain this record."""


def dates_in(value):
    """Find explicit recorded dates in an app export."""
    if isinstance(value, dict):
        for key, field in value.items():
            if key in RECORDED_FIELDS and isinstance(field, str) and DATE.match(field):
                yield field[:10]
            elif isinstance(field, (dict, list)):
                yield from dates_in(field)
    elif isinstance(value, list):
        for item in value:
            yield from dates_in(item)


def verified_members(root):
    manifest = json.loads((root / "archive-manifest.json").read_text())["files"]
    wanted = {key for key in manifest if key.startswith(CORPUS)} | {MANIFEST, EVENTS}
    with tarfile.open(root / "aster-harbor-archive.tar.gz", "r:gz") as bundle:
        for member in bundle:
            if member.name not in wanted:
                continue
            if not member.isfile():
                raise ValueError("A published workday source is not a regular file")
            with bundle.extractfile(member) as stream:
                data = stream.read()
            if hashlib.sha256(data).hexdigest() != manifest[member.name]["sha256"]:
                raise ValueError("A workday source differs from the published hash")
            wanted.remove(member.name)
            yield member.name, data
    if wanted:
        raise ValueError("The archive is missing published workday sources")


def record_for(path, payload, dates):
    parent = PurePosixPath(path)
    family = parent.parts[0]
    title = parent.stem
    timestamps = set(part for part in parent.parts if DATE.fullmatch(part))
    keys = {path}
    # Slack files are partitioned by the simulator's assigned day.
    if family == "slack":
        timestamps.add(parent.stem)
    raw = payload.decode("utf-8")
    day_slices = {}
    if parent.suffix == ".eml":
        message = BytesParser(policy=policy.default).parsebytes(payload)
        body = message.get_body(preferencelist=("plain",))
        title = str(message.get("Subject") or title)
        headers = [f"{key}: {message[key]}" for key in ("Date", "From", "To", "Subject") if message[key]]
        raw = "\n".join(headers) + "\n\n" + (body.get_content() if body else "")
        stamp = str(message.get("Date") or "")
        if DATE.match(stamp):
            timestamps.add(stamp[:10])
    elif parent.suffix == ".md":
        topic = re.search(r"^\*\*Topic:\*\* (.+)$", raw, re.MULTILINE)
        title = topic[1] if topic else raw.splitlines()[0].removeprefix("# ")
        stamp = re.search(r"^\*\*Date:\*\* (\d{4}-\d\d-\d\d)", raw, re.MULTILINE)
        if stamp:
            timestamps.add(stamp[1])
    elif parent.suffix == ".jsonl" and family == "datadog":
        by_date = defaultdict(list)
        for line in raw.splitlines():
            row = json.loads(line)
            tags = row.get("tags", [])
            days = [int(tag.split(":", 1)[1]) for tag in tags if tag.startswith("sim_day:")]
            days += [row.get("attributes", {}).get(key) for key in ("open_day", "resolve_day")]
            for day in set(days):
                if type(day) is int and 1 <= day <= len(dates):
                    by_date[dates[day - 1]].append(line)
        day_slices = {day: "\n".join(lines) for day, lines in by_date.items()}
        timestamps.update(day_slices)
        title = "Post-run metric samples" if parent.stem == "metrics" else "Alert records"
    elif parent.suffix == ".json":
        document = json.loads(raw)
        if family == "slack":
            keys.update(row["thread_id"] for row in document if row.get("thread_id"))
            title = "#" + parent.parts[-2]
        else:
            timestamps.update(dates_in(document))
            if isinstance(document, dict):
                title = document.get("title") or document.get("name") or title
                if parent.stem == "OPP-1001":
                    title = document.get("account_name") or title
    if family != "slack":
        keys.add(parent.stem)
    record = {
        "path": path, "app": APP_NAMES[family], "title": title,
        "final_export": family in SNAPSHOT_APPS, "recorded_dates": sorted(timestamps),
        "derived": path == "datadog/metrics.jsonl",
    }
    return record, raw, day_slices, keys


class WorkdayArchive:
    def __init__(self, project_root):
        self.root = Path(project_root) / "research/archive"
        self.days = None
        self.records = None

    def prepare(self):
        if self.days is not None:
            return
        sources = dict(verified_members(self.root))
        dates = json.loads(sources.pop(MANIFEST))["business_days"]
        if len(dates) != 20 or dates != sorted(set(dates)):
            raise ValueError("The simulation calendar differs from the published scope")
        events = json.loads(sources.pop(EVENTS))
        by_key = defaultdict(set)
        all_records = {}
        by_date = defaultdict(set)
        for index, (member, payload) in enumerate(sorted(sources.items()), start=1):
            record, raw, slices, keys = record_for(member.removeprefix(CORPUS), payload, dates)
            record["id"] = index
            all_records[index] = (record, raw, slices)
            for key in keys:
                by_key[key].add(index)
            for date in record["recorded_dates"]:
                by_date[date].add(index)

        by_day = defaultdict(list)
        ids = set()
        for event in events:
            day = event["day"]
            if day < 1:
                continue
            if (not 1 <= day <= len(dates) or dates[day - 1] != event["date"]
                    or event["_id"] in ids or not DATE.match(event["timestamp"])):
                raise ValueError("The event log differs from the published simulation calendar")
            ids.add(event["_id"])
            record_ids = set()
            for value in event["artifact_ids"].values():
                for key in value if isinstance(value, list) else [value]:
                    if not isinstance(key, str) or not key:
                        continue
                    matches = by_key[key.removeprefix("archived-corpus/")]
                    if len(matches) == 1:
                        record_ids.update(matches)
            by_day[day].append({**event, "records": sorted(record_ids)})

        day_index = {}
        for day, date in enumerate(dates, start=1):
            rows = sorted(by_day[day], key=lambda event: (event["timestamp"], event["_id"]))
            record_ids = by_date[date] | {record for row in rows for record in row["records"]}
            summary = next(row["facts"] for row in rows if row["type"] == "day_summary")
            day_index[day] = {
                "day": day, "date": date, "theme": summary.get("theme"),
                "events": rows, "records": [all_records[key][0] for key in sorted(record_ids)],
            }

        self.records = all_records
        self.days = day_index

    def totals(self):
        self.prepare()
        return {
            "workdays": len(self.days),
            "events": sum(len(day["events"]) for day in self.days.values()),
            "records": len(self.records),
            "apps": len({record["app"] for record, _, _ in self.records.values()}),
        }

    def read(self, day):
        if type(day) is not int or not 1 <= day <= 20:
            raise UnknownArchiveDay("Choose a business day from 1 through 20.")
        self.prepare()
        return self.days[day]

    def record(self, day, key):
        selection = self.read(day)
        if not any(record["id"] == key for record in selection["records"]):
            raise UnknownWorkdayRecord("This record is outside the selected workday.")
        record, raw, slices = self.records[key]
        return {**record, "content": slices.get(selection["date"], "") if slices else raw}
