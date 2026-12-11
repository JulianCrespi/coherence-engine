"""Replay the recorded Coherence Engine tools against a fresh local store."""

import argparse
from contextlib import contextmanager, nullcontext
from functools import cache
import hashlib
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from mimetypes import guess_type
from pathlib import Path
import re
import signal
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

import relate

from coherence_engine.archive_activity import UnknownWorkdayRecord, WorkdayArchive
from coherence_engine.archive_roster import ArchiveRoster, UnknownArchiveDay
from coherence_engine.browser_export import add_browser_questions, add_startup_status
from coherence_engine.browser_layout import BROWSER_APP, LAYOUT_VERSION, apply_manual_placement
from demo import FIXTURE, Trace, run_demo, run_discovery
from demo_store import Denied, approval_token
from coherence_engine.judge_view import NORTH_ROLES, build_north_view
from coherence_engine.north_judge_controls import (
    APPROVED, DISCONNECTED, PENDING, project_north_preview, run_north_scenario,
)
from coherence_engine.project_summary import read_project_summary
from coherence_engine.story_case import StoryCase, UnknownStoryChapter


ROOT = Path(__file__).resolve().parent
RECORDING = ROOT / "fixtures" / "live-walkthrough.json"
PORT = 8765
SESSION_KEYS = {"session", "prior_session", "author_session", "reader_session"}

VIEWER_ASSETS = {
    "/relate-retrieval.json": ("../fixtures/relate-retrieval.json", "application/json; charset=utf-8"),
    "/": ("index.html", "text/html; charset=utf-8"),
    "/viewer.css": ("viewer.css", "text/css; charset=utf-8"),
    "/home.css": ("home.css", "text/css; charset=utf-8"),
    "/home.js": ("home.js", "text/javascript; charset=utf-8"),
    "/video/coherence-engine.mp4": ("video/coherence-engine.mp4", "video/mp4"),
    "/project-art.webp": ("../docs/assets/coherence-engine-header.webp", "image/webp"),
    "/site-api.js": ("site-api.js", "text/javascript; charset=utf-8"),
    "/viewer.js": ("viewer.js", "text/javascript; charset=utf-8"),
    "/graph.js": ("graph.js", "text/javascript; charset=utf-8"),
    "/graph.css": ("graph.css", "text/css; charset=utf-8"),
    "/decision.js": ("decision.js", "text/javascript; charset=utf-8"),
    "/decision.css": ("decision.css", "text/css; charset=utf-8"),
    "/archive.js": ("archive.js", "text/javascript; charset=utf-8"),
    "/workday-activity.js": ("workday-activity.js", "text/javascript; charset=utf-8"),
    "/archive.css": ("archive.css", "text/css; charset=utf-8"),
    "/instrument-sans.woff2": ("fonts/InstrumentSans-Latin.woff2", "font/woff2"),
    "/instrument-sans-latin-ext.woff2": ("fonts/InstrumentSans-LatinExt.woff2", "font/woff2"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
    "/research-browser.css": ("research-browser.css", "text/css; charset=utf-8"),
    "/archive-questions.js": ("archive-questions.js", "text/javascript; charset=utf-8"),
    "/install-browser-questions.js": ("install-browser-questions.js", "text/javascript; charset=utf-8"),
    "/browser-startup.css": ("browser-startup.css", "text/css; charset=utf-8"),
    "/local-browser-startup.js": ("local-browser-startup.js", "text/javascript; charset=utf-8"),
    "/official-browser.js": ("official-browser.js", "text/javascript; charset=utf-8"),
    "/case.js": ("case.js", "text/javascript; charset=utf-8"),
    "/case.css": ("case.css", "text/css; charset=utf-8"),
    "/north-brief.js": ("north-brief.js", "text/javascript; charset=utf-8"),
    "/north-brief.css": ("north-brief.css", "text/css; charset=utf-8"),
    "/story-icons.svg": ("story-icons.svg", "image/svg+xml"),
    "/harbor-depot.jpg": ("harbor-depot.jpg", "image/jpeg"),
    **{f"/scenes/{name}.webp": (f"scenes/{name}.webp", "image/webp")
       for name in ("signal-loss", "reading-delay", "jules", "imani", "inez", "maya", "maya-handoff")},
    "/company.json": ("company.json", "application/json; charset=utf-8"),
    "/arrival.css": ("arrival.css", "text/css; charset=utf-8"),
    "/arrival.js": ("arrival.js", "text/javascript; charset=utf-8"),
}


class ReplayMismatch(ValueError):
    """The execution could not reproduce the captured walkthrough."""


def comparable(value):
    if isinstance(value, dict):
        return {key: comparable(item) for key, item in value.items() if key not in SESSION_KEYS}
    if isinstance(value, list):
        return [comparable(item) for item in value]
    return value


class RecordedModel:
    """Supply captured native calls in their original actor and session order."""

    def __init__(self, recording):
        self.calls = []
        self.sessions = {}
        self.position = 0
        native = None
        for event in recording["events"]:
            if event["event"] == "model_turn":
                native = event
            elif event["event"] == "tool":
                function = {"name": event["tool"], "arguments": event["arguments"]}
                if (
                    native is None
                    or (native["actor"], native["session"]) != (event["actor"], event["session"])
                    or len(native["tool_calls"]) != 1
                    or any(native["tool_calls"][0]["function"].get(k) != v for k, v in function.items())
                ):
                    raise ReplayMismatch("recorded tool is missing its native model request")
                self.calls.append(event)
                native = None
        if not self.calls:
            raise ReplayMismatch("recording contains no native requests")

    def arguments(self, session, spec, instruction):
        if self.position >= len(self.calls):
            raise ReplayMismatch("walkthrough requested an extra tool")
        call = self.calls[self.position]
        name = spec["function"]["name"]
        actor = session.actor
        if (call["actor"], call["tool"]) != (actor.key, name):
            raise ReplayMismatch(f"tool order changed at {actor.key}.{name}")
        recorded = call["session"]
        if recorded not in self.sessions:
            if actor.session in self.sessions.values():
                raise ReplayMismatch("distinct recorded sessions merged")
            self.sessions[recorded] = actor.session
        if self.sessions[recorded] != actor.session:
            raise ReplayMismatch("recorded session boundaries changed")
        self.position += 1
        return call["arguments"]


def replay(path=RECORDING, say=print):
    data = path.read_bytes()
    recorded = json.loads(data)
    if (
        recorded["fixture"] != FIXTURE or recorded["mode"] != "live-local"
        or recorded["handoff_status"] != "verified" or recorded["status"] != "discovery_proposed"
    ):
        raise ReplayMismatch("expected a complete live handoff and discovery recording")
    model = RecordedModel(recorded)
    approved = [event["approval"] for event in recorded["events"] if event["event"] == "approved"]
    if len(approved) != 1:
        raise ReplayMismatch("expected one recorded Operations approval")

    def approve(proposal):
        for field in ("job", "site", "hours", "revision"):
            if proposal[field] != approved[0][field]:
                raise ReplayMismatch(f"recorded approval differs on {field}")
        if proposal["id"] != approved[0]["proposal"]:
            raise ReplayMismatch("recorded approval targets another proposal")
        say("Reapplying the recorded synthetic Operations approval.")
        return approval_token(proposal)

    trace = Trace("judge-replay", model=recorded["model"])
    trace.record["recording_sha256"] = hashlib.sha256(data).hexdigest()
    say("Judge replay. Recorded model calls, fresh Relate and simulator operations.")
    with TemporaryDirectory(prefix="coherence-judge-") as temp:
        work = Path(temp)
        trace.record["handoff_status"] = run_demo(work, model, trace, approve, say)
        if trace.record["handoff_status"] != recorded["handoff_status"]:
            raise ReplayMismatch("handoff result changed")
        trace.record["status"] = run_discovery(work, model, trace, say)
    if trace.record["status"] != recorded["status"] or model.position != len(model.calls):
        raise ReplayMismatch("discovery result or recorded tool count changed")

    expected = [event for event in recorded["events"] if event["event"] != "model_turn"]
    actual = trace.record["events"]
    if len(expected) != len(actual):
        raise ReplayMismatch("execution event count changed")
    for old, new in zip(expected, actual):
        if comparable(old) != comparable(new):
            raise ReplayMismatch(f"fresh read or effect changed at {old['event']} {old.get('tool', '')}")
    say(f"Verified replay. {model.position} recorded tool calls reproduced.")
    return trace.record


class NorthControls:
    """Keep one completed run and invalidate it before executing a new one."""

    def __init__(self):
        self.run_id = None
        self.result = None

    def rerun(self, scenario, **options):
        self.run_id = uuid4().hex
        self.result = None
        self.result = run_north_scenario(scenario, **options)

    def apply(self, action, role, run_id):
        if self.run_id is None or run_id != self.run_id:
            raise Denied("This run is out of date. Reload the experiment.")
        if action == "reset":
            self.rerun(PENDING)
        elif self.result is None:
            raise Denied("Reset the experiment before choosing another action.")
        elif action == "disconnect" and role == "delivery" and self.result["rename_connected"]:
            self.rerun(DISCONNECTED)
        elif action == "restore" and role == "delivery" and self.result["scenario"] == DISCONNECTED:
            self.rerun(PENDING)
        elif action == "approve" and role == "operations" and self.result["scenario"] == PENDING:
            self.rerun(APPROVED, expected_proposal=self.result["proposals"][0])
        else:
            raise Denied("This action is unavailable in this run or viewpoint.")


class JudgeServer(HTTPServer):
    # Queue simultaneous browser asset requests while keeping replay actions serial.
    request_queue_size = 32

    def __init__(self, address, handler):
        self.roster = ArchiveRoster(ROOT)
        self.activity = WorkdayArchive(ROOT)
        self.story = StoryCase(ROOT)
        self.project_summary = None
        super().__init__(address, handler)

    def server_close(self):
        try:
            super().server_close()
        finally:
            try:
                self.roster.close()
            finally:
                self.story.close()


@contextmanager
def browser_bolt(cli, store, web_port):
    """Serve only the pinned synthetic store via the official Relate CLI."""
    with TemporaryDirectory(prefix="coherence-bolt-") as directory:
        log = Path(directory) / "relate.log"
        with log.open("wb") as output, subprocess.Popen([
            cli, "serve", "--database", str(store), "--host", "127.0.0.1",
            "--bolt", "0", "--bolt-identity", "Neo4j/5.26.0",
            "--read-only", "--auth", "none",
            "--ws-allow-origin", f"http://127.0.0.1:{web_port}",
            "--ws-allow-origin", f"http://localhost:{web_port}",
        ], stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL) as process:
            try:
                deadline = monotonic() + 8
                while monotonic() < deadline and process.poll() is None:
                    match = re.search(r"Bolt enabled on 127\.0\.0\.1:(\d+)\.", log.read_text(errors="replace"))
                    if match and int(match[1]) > 0:
                        yield "bolt://127.0.0.1:" + match[1]
                        return
                    sleep(0.05)
                raise OSError("Relate CLI did not open the Bolt port. Check the CLI version and archive.")
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()


def stop_server(_signum, _frame):
    raise KeyboardInterrupt


def create_server(views, port):
    north = NorthControls()

    @cache
    def north_preview():
        return project_north_preview(run_north_scenario(PENDING), run_north_scenario(DISCONNECTED))

    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            asset = VIEWER_ASSETS.get(urlsplit(self.path).path)
            if asset and asset[1] == "video/mp4":
                self.send_film(ROOT / "viewer" / asset[0])
            else:
                self.send_error(501, "Unsupported method ('HEAD')")

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/api/project-summary":
                try:
                    if self.server.project_summary is None:
                        self.server.project_summary = read_project_summary(
                            self.server.activity, self.server.roster, self.server.story
                        )
                except Exception as error:
                    self.log_error("Project summary lookup failed: %s", error)
                    self.send_json(503, {"error": "Archive counts are unavailable."})
                else:
                    self.send_json(200, self.server.project_summary)
                return
            if url.path == "/api/north-preview":
                try:
                    result = north_preview()
                except Exception as error:
                    self.log_error("North preview lookup failed: %s", error)
                    self.send_json(503, {"error": "The rename preview is unavailable."})
                else:
                    self.send_json(200, result)
                return
            if url.path == "/api/relate-browser":
                bolt = self.server.browser_bolt if getattr(self.server, "browser_bundle", None) else None
                self.send_json(200, {"bolt": bolt})
                return
            if url.path.startswith("/neo4j-browser/"):
                bundle = getattr(self.server, "browser_bundle", None)
                if not bundle:
                    self.send_error(404)
                    return
                name = url.path.removeprefix("/neo4j-browser/") or "index.html"
                try:
                    payload = bundle.read("browser/" + name)
                    if name == BROWSER_APP:
                        payload = apply_manual_placement(payload)
                except ValueError as error:
                    self.send_error(503, str(error))
                    return
                except KeyError:
                    self.send_error(404)
                    return
                if name == "index.html":
                    html = add_browser_questions(payload.decode("utf-8"))
                    html = add_startup_status(html, local=True)
                    payload = html.replace(BROWSER_APP, BROWSER_APP + "?layout=" + LAYOUT_VERSION).encode("utf-8")
                websocket = self.server.browser_bolt.replace("bolt://", "ws://", 1)
                self.send_payload(200, payload, guess_type(name)[0] or "application/octet-stream",
                                  csp="default-src 'self'; script-src 'self' 'unsafe-inline'; "
                                      "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                                      "worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; "
                                      f"connect-src 'self' {websocket}")
                return
            if url.path == "/api/story":
                query = parse_qs(url.query, keep_blank_values=True)
                values = query.get("chapter", [])
                if (set(query) != {"chapter"} or len(values) != 1 or len(values[0]) != 1
                        or not values[0].isascii() or not values[0].isdigit()):
                    self.send_json(400, {"error": "Select a chapter from 1 to 5."})
                    return
                try:
                    chapter = self.server.story.read(int(values[0]))
                except UnknownStoryChapter:
                    self.send_json(400, {"error": "Select a chapter from 1 to 5."})
                except Exception as error:
                    self.log_error("Archived decision lookup failed: %s", error)
                    self.send_json(503, {"error": "The archived decision evidence is unavailable."})
                else:
                    self.send_json(200, chapter)
                return
            if url.path in {"/api/workday", "/api/workday-record"}:
                query = parse_qs(url.query, keep_blank_values=True)
                keys = {"day", "record"} if url.path == "/api/workday-record" else {"day"}
                if (set(query) != keys or any(
                        len(values) != 1 or len(values[0]) > 4
                        or not values[0].isascii() or not values[0].isdigit()
                        for values in query.values())):
                    self.send_json(400, {"error": "Select a workday and, for a source, its record number."})
                    return
                try:
                    day = int(query["day"][0])
                    if "record" in query:
                        result = self.server.activity.record(day, int(query["record"][0]))
                    else:
                        result = self.server.activity.read(day)
                except UnknownArchiveDay as error:
                    self.send_json(400, {"error": str(error)})
                except UnknownWorkdayRecord:
                    self.send_json(404, {"error": "This record is outside the selected workday."})
                except Exception as error:
                    self.log_error("Workday activity lookup failed: %s", error)
                    self.send_json(503, {"error": "The published workday archive is unavailable."})
                else:
                    self.send_json(200, result)
                return
            if url.path == "/api/organization-roster":
                query = parse_qs(url.query, keep_blank_values=True)
                values = query.get("day", [])
                if (set(query) != {"day"} or len(values) != 1 or len(values[0]) > 2
                        or not values[0].isascii() or not values[0].isdigit()):
                    self.send_json(400, {"error": "Select a business day from 1 to 20."})
                    return
                try:
                    assignment = self.server.roster.read(int(values[0]))
                except UnknownArchiveDay:
                    self.send_json(400, {"error": "Select a business day from 1 to 20."})
                except Exception as error:
                    self.log_error("Archive roster lookup failed: %s", error)
                    self.send_json(503, {"error": "The archived Relate roster is unavailable."})
                else:
                    self.send_json(200, assignment)
                return
            if url.path == "/api/north-control":
                role = parse_qs(url.query).get("role", ["delivery"])[0]
                if role not in NORTH_ROLES:
                    self.send_json(400, {"error": "Unknown North viewpoint."})
                    return
                if north.run_id is None:
                    try:
                        north.rerun(PENDING)
                    except Exception as error:
                        self.log_error("Initial North run failed: %s", error)
                self.north_view(role)
                return
            if url.path == "/api/view":
                params = parse_qs(url.query)
                key = (params.get("scene", [""])[0], params.get("role", [""])[0])
                if key not in views:
                    self.send_error(404, "Unknown scene or role")
                    return
                payload = json.dumps(views[key], ensure_ascii=False).encode()
                content_type = "application/json; charset=utf-8"
            elif url.path in VIEWER_ASSETS:
                name, content_type = VIEWER_ASSETS[url.path]
                if content_type == "video/mp4":
                    self.send_film(ROOT / "viewer" / name)
                    return
                try:
                    payload = (ROOT / "viewer" / name).read_bytes()
                except FileNotFoundError:
                    self.send_error(404)
                    return
            else:
                self.send_error(404)
                return
            self.send_payload(200, payload, content_type)

        def do_POST(self):
            if self.path != "/api/north-control":
                self.send_error(404)
                return
            origins = {f"http://127.0.0.1:{self.server.server_port}",
                       f"http://localhost:{self.server.server_port}"}
            origin = self.headers.get("Origin")
            if origin is not None and origin not in origins:
                self.send_json(403, {"error": "North controls require the local viewer."})
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
                if not 0 < length <= 1024 or self.headers.get_content_type() != "application/json":
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                if (not isinstance(data, dict) or set(data) != {"action", "role", "run_id"}
                        or not all(isinstance(value, str) for value in data.values())
                        or data["role"] not in NORTH_ROLES
                        or data["action"] not in ("disconnect", "restore", "approve", "reset")):
                    raise ValueError
            except (ValueError, TypeError):
                self.send_json(400, {"error": "Invalid North control request."})
                return

            previous = north.run_id
            try:
                north.apply(**data)
            except Denied as error:
                if north.run_id == previous:
                    self.send_json(409, {"error": str(error)})
                    return
                self.log_error("North run failed: %s", error)
            except Exception as error:
                self.log_error("North run failed: %s", error)
            self.north_view(data["role"])

        def north_view(self, role):
            if north.result is None:
                self.send_json(500, {"run_id": north.run_id, "error": "North run failed. Reset to retry."})
                return
            self.send_json(200, {"run_id": north.run_id, **build_north_view(north.result, role)})

        def send_json(self, code, value):
            self.send_payload(code, json.dumps(value, ensure_ascii=False).encode(),
                              "application/json; charset=utf-8")

        def send_film(self, path):
            """Serve the initial media probe and seeks without reading the whole film."""
            try:
                source = path.open("rb")
            except FileNotFoundError:
                self.send_error(404)
                return
            with source:
                size = source.seek(0, 2)
                if self.command == "HEAD":
                    self.payload_headers(200, size, "video/mp4")
                    return

                # Ignore unsupported or multipart ranges and send the full representation.
                match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})",
                                     self.headers.get("Range", ""), re.IGNORECASE)
                start, stop = 0, size
                if match and any(match.groups()) and "If-Range" not in self.headers:
                    first, last = match.groups()
                    if first:
                        start = int(first)
                        if last:
                            stop = min(size, int(last) + 1)
                    else:
                        start = max(0, size - int(last))
                    if start >= stop:
                        self.payload_headers(416, 0, "video/mp4", content_range=f"bytes */{size}")
                        return
                    self.payload_headers(206, stop - start, "video/mp4",
                                         content_range=f"bytes {start}-{stop - 1}/{size}")
                else:
                    self.payload_headers(200, size, "video/mp4")

                source.seek(start)
                remaining = stop - start
                try:
                    while remaining:
                        chunk = source.read(min(128 * 1024, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    # Seeking and closing the lightbox cancel an in-flight request.
                    return

        def send_payload(self, code, payload, content_type, **options):
            self.payload_headers(code, len(payload), content_type, **options)
            self.wfile.write(payload)

        def payload_headers(self, code, length, content_type, *, content_range=None,
                            csp="default-src 'self'; object-src 'none'; frame-ancestors 'none'"):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            if content_type == "video/mp4":
                self.send_header("Accept-Ranges", "bytes")
            if content_range:
                self.send_header("Content-Range", content_range)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", csp)
            self.end_headers()

    return JudgeServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recording", type=Path, default=RECORDING)
    parser.add_argument("--trace", type=Path, help="Write a new verified replay trace.")
    parser.add_argument("--serve", action="store_true", help="Open a loopback judge view.")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--relate-cli", help="Serve the full archive read-only for Neo4j Browser using this CLI.")
    parser.add_argument("--browser-jar", type=Path, help="Official Neo4j Browser distribution JAR.")
    args = parser.parse_args()
    if args.relate_cli and not args.serve:
        parser.error("--relate-cli requires --serve")
    if args.browser_jar and not args.relate_cli:
        parser.error("--browser-jar requires --relate-cli")
    try:
        result = replay(args.recording, say=lambda line: print(line, flush=True))
        if args.trace:
            with args.trace.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2)
                stream.write("\n")
        if args.serve:
            from coherence_engine.judge_view import build_views

            signal.signal(signal.SIGTERM, stop_server)
            with create_server(build_views(result), args.port) as server:
                browser = ZipFile(args.browser_jar) if args.browser_jar else nullcontext()
                with browser as bundle:
                    if bundle:
                        bundle.getinfo("browser/index.html")
                    connection = (browser_bolt(args.relate_cli, server.story.native_store(), server.server_port)
                                  if args.relate_cli else nullcontext())
                    with connection as bolt:
                        server.browser_bolt = bolt
                        server.browser_bundle = bundle
                        print(f"Judge view at http://127.0.0.1:{server.server_port}", flush=True)
                        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, KeyError, ValueError, BadZipFile, Denied, relate.Error) as error:
        print(f"Replay stopped. {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
