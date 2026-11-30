"""Serve the Aster Harbor run story on the local computer."""

import argparse
from collections import defaultdict
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sys
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from archive_detail import read_detail
from archive_graph import archive_query, atlas_view, native_graph, verified_neighborhood


HERE = Path(__file__).resolve().parent
ARCHIVED = HERE.parent / "data" / "aster-harbor-four-weeks"
RELATE = HERE.parent / "reader"
sys.path.insert(0, str(RELATE))
ARTIFACT_FOLDERS = {
    "confluence", "datadog", "emails", "git", "invoices", "jira", "nps",
    "salesforce", "slack", "zendesk", "zoom",
}
ARTIFACT_TYPES = {".csv", ".eml", ".json", ".jsonl", ".md", ".txt"}
EVENT_TYPES = {
    "employee_departed": ("Staffing", "Someone left", 0),
    "employee_hired": ("Staffing", "Someone joined", 0),
    "incident_opened": ("Operations", "Incident opened", 1),
    "incident_detected": ("Operations", "Incident detected", 1),
    "incident_resolved": ("Operations", "Incident resolved", 1),
    "incident_stalled": ("Operations", "Incident stalled", 1),
    "knowledge_gap_detected": ("Knowledge", "Knowledge gap", 2),
    "knowledge_gap_surfaced": ("Knowledge", "Knowledge gap", 2),
    "domain_ownership_claimed": ("Knowledge", "Ownership accepted", 2),
    "org_collision": ("Coordination", "Plans collided", 3),
    "escalation_chain": ("Coordination", "Issue escalated", 3),
    "design_discussion": ("Coordination", "Design discussion", 4),
    "retrospective": ("Coordination", "Sprint retrospective", 4),
    "confluence_created": ("Documentation", "Team documented its work", 5),
    "jira_ticket_created": ("Documentation", "Work ticket opened", 6),
    "crm_touchpoint": ("Customers", "Customer contact", 4),
    "customer_reply_sent": ("Customers", "Customer reply", 4),
    "zd_ticket_opened": ("Customers", "Support ticket opened", 4),
    "sf_ownership_lapsed": ("Customers", "Account ownership lapsed", 1),
}
DEPARTMENTS = {
    "Engineering_Backend": "Backend engineering", "Engineering_Mobile": "Field engineering",
    "Sales_Marketing": "Sales and marketing", "QA_Support": "QA and support",
    "HR_Ops": "People operations",
}
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/story.css": ("story.css", "text/css; charset=utf-8"),
    "/story.js": ("story.js", "text/javascript; charset=utf-8"),
    "/graph-detail": ("graph-detail.html", "text/html; charset=utf-8"),
    "/graph-detail.js": ("graph-detail.js", "text/javascript; charset=utf-8"),
    "/graph-detail.css": ("graph-detail.css", "text/css; charset=utf-8"),
    "/relate.js": ("relate.js", "text/javascript; charset=utf-8"),
    "/relate.css": ("relate.css", "text/css; charset=utf-8"),
    "/network.js": ("network.js", "text/javascript; charset=utf-8"),
}


def archived_run_ready():
    receipt = ARCHIVED / "verification.json"
    return (receipt.is_file() and json.loads(receipt.read_text()).get("run_completed") is True
            and (ARCHIVED / "evaluator/events.json").is_file()
            and (ARCHIVED / "evaluator/checkpoints.json").is_file())


def allowed_file(root, relative):
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or relative.parts[0] not in ARTIFACT_FOLDERS
            or relative.suffix not in ARTIFACT_TYPES):
        return None
    absolute = (root / relative).resolve()
    return absolute if absolute.is_relative_to(root.resolve()) and absolute.is_file() else None


def record_links(event, root, by_stem):
    result = []
    for item in (event.get("artifact_ids") or {}).values():
        values = item if isinstance(item, list) else [item]
        for value in values:
            if not isinstance(value, str):
                continue
            path = Path(value)
            if path.parts and path.parts[0] == "archived-corpus":
                relative = Path(*path.parts[1:])
            else:
                relative = by_stem.get(value)
            if relative and allowed_file(root, relative):
                href = "/record?" + urlencode({"path": relative.as_posix()})
                if all(link["href"] != href for link in result):
                    result.append({"label": relative.stem, "href": href})
    return result[:4]


def highlight_events(events, root, by_stem):
    choices = []
    for position, event in enumerate(events):
        details = EVENT_TYPES.get(event["type"])
        if not details or not event.get("summary"):
            continue
        category, label, priority = details
        links = record_links(event, root, by_stem)
        choices.append((priority, not links, position, category, label, event, links))
    chosen = []
    counts = defaultdict(int)
    for _, _, ordinal, category, label, event, links in sorted(choices):
        if counts[category] and category not in {"Staffing", "Operations"}:
            continue
        chosen.append((ordinal, {
            "category": category,
            "label": label,
            "summary": event["summary"],
            "timestamp": event.get("timestamp"),
            "records": links,
        }))
        counts[category] += 1
        if len(chosen) == 5:
            break
    return [item for _, item in sorted(chosen)]


def story():
    dates = json.loads((ARCHIVED / "run-manifest.json").read_text())["business_days"]
    events = json.loads((ARCHIVED / "evaluator/events.json").read_text())
    checkpoints = json.loads((ARCHIVED / "evaluator/checkpoints.json").read_text())
    checkpoint_dates = {row["day"]: row["state"]["date"] for row in checkpoints}
    by_day = defaultdict(list)
    for event in events:
        if 1 <= event["day"] <= len(dates):
            by_day[event["day"]].append(event)
    root = ARCHIVED / "corpus"
    by_stem = {
        path.stem: path.relative_to(root) for path in sorted(root.rglob("*"))
        if path.is_file() and allowed_file(root, path.relative_to(root))
    }
    days = []
    for number, date in enumerate(dates, 1):
        day_events = by_day[number]
        summary = next((row for row in day_events if row["type"] == "day_summary"), {})
        facts = summary.get("facts", {})
        days.append({
            "number": number, "date": date, "available": bool(day_events),
            "verified": checkpoint_dates.get(number) == summary.get("date") == date,
            "theme": facts.get("theme"),
            "artifacts": facts.get("artifacts_created"),
            "teams": [DEPARTMENTS.get(dept, dept.replace("_", " "))
                      for dept in facts.get("departments_involved", [])],
            "events": highlight_events(day_events, root, by_stem),
        })
    return {"status": "Complete", "days": days, "verified": sum(day["verified"] for day in days)}


def network():
    rows = json.loads((ARCHIVED / "evaluator/checkpoints.json").read_text())
    snapshots = []
    for row in rows:
        graph = row["graph"]
        nodes = [{
            "id": node["id"],
            "label": node.get("display_name") or node["id"],
            "team": DEPARTMENTS.get(node["dept"], node["dept"].replace("_", " ")),
            "lead": bool(node.get("is_lead")),
            "external": bool(node.get("external")),
        } for node in graph["nodes"]]
        edges = [[edge["source"], edge["target"], edge["weight"]]
                 for edge in graph.get("edges", graph.get("links", []))]
        snapshots.append({"day": row["day"], "date": row["state"]["date"], "nodes": nodes, "edges": edges})
    return {"snapshots": snapshots}


class Viewer(BaseHTTPRequestHandler):
    def send_body(self, content, media_type, status=200, *, csp=None):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", csp or "default-src 'self'; frame-ancestors 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        port = self.server.server_port
        if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            self.send_error(403)
            return
        route = urlsplit(self.path)
        if route.path in STATIC:
            name, media_type = STATIC[route.path]
            self.send_body((HERE / name).read_bytes(), media_type)
        elif route.path in {"/story", "/network"}:
            try:
                view = story if route.path == "/story" else network
                self.send_body(json.dumps(view()).encode(), "application/json")
            except Exception as error:
                self.log_error("Viewer data unavailable (%s)", type(error).__name__)
                self.send_body(b'{"message":"Run data is temporarily unavailable."}', "application/json", 503)
        elif route.path == "/relate-overview":
            from memory import operator_instance
            from publication import database_path
            args = parse_qs(route.query)
            option = lambda name, default="": args.get(name, [default])[0]
            try:
                day = min(20, max(1, int(option("day", "20"))))
                scope = option("change", "archive")
                if scope not in {"archive", "all", "month", "week", "new"}:
                    raise ValueError("Unknown archive time scope.")
                perspective = option("view", "archive")
                if perspective not in {"archive", "work"}:
                    raise ValueError("Unknown archive perspective.")
                view = operator_instance()
                result = atlas_view(database_path(view.generation), view, day, scope,
                                    option("kind")[:120], option("q")[:200], perspective)
                self.send_body(json.dumps(result, separators=(",", ":")).encode(), "application/json")
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                self.send_body(json.dumps({"error": str(error)[:250]}).encode(), "application/json", 503)
        elif route.path in {"/graph-detail-data", "/graph-detail-vector"}:
            from memory import operator_instance
            from publication import database_path
            args = parse_qs(route.query)
            option = lambda name, default="": args.get(name, [default])[0]
            try:
                view = operator_instance()
                result = read_detail(database_path(view.generation), view, option,
                                     vector=route.path == "/graph-detail-vector")
                self.send_body(json.dumps(result, separators=(",", ":"), allow_nan=False).encode(), "application/json")
            except LookupError as error:
                self.send_body(json.dumps({"error": str(error)}).encode(), "application/json", 404)
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                self.send_body(json.dumps({"error": str(error)[:250]}).encode(), "application/json", 400)
        elif route.path == "/relate-native":
            from memory import operator_instance
            from publication import database_path
            args = parse_qs(route.query)
            get = lambda key, default="": args.get(key, [default])[0]
            try:
                day = min(20, max(1, int(get("day", "20"))))
                depth = min(2, max(1, int(get("depth", "1"))))
                view = operator_instance()
                active_path = database_path(view.generation)
                panel = verified_neighborhood(active_path, view, get("id"), day, depth,
                                              historic=get("scope", "all") != "archive")
                if not panel["nodes"]:
                    self.send_error(404)
                    return
                selection = {"generation": view.generation, "nodes": [n["id"] for n in panel["nodes"]],
                             "edges": [e["id"] for e in panel["edges"]],
                             "tie_days": {n["id"]: n["day"] for n in panel["nodes"]
                                          if n["kind"] == "ModeledRelationship"},
                             "endpoint_days": {e["id"]: e["day"] for e in panel["edges"]
                                               if e["kind"] == "HAS_ENDPOINT"}}
                output = subprocess.run(
                    [sys.executable, "-B", str(RELATE / "native_view.py")],
                    input=json.dumps(selection), text=True, capture_output=True, timeout=12, check=True,
                )
                params = escape(urlencode({"day": day, "scope": get("scope", "all"), "node": get("id")}), quote=True)
                dimensions = next((n["embedding_dimensions"] for n in native_graph(active_path)["nodes"]
                                   if n["id"] == get("id")), None)
                embedding = f"Jina v3 · {dimensions} dimensions" if dimensions else "Selected node has no stored Jina vector"
                tools = (
                    "<nav id='archive-detail-links' hidden style='font:14px system-ui;padding:10px'>"
                    f"<a href='/graph-detail?{params}'>Open detailed graph</a> · "
                    f"<a href='/graph-detail?{params}&amp;mode=person'>Filter by person</a> · "
                    f"<a href='/graph-detail?{params}&amp;mode=passages'>Embedded passages</a>"
                    f"<p>{embedding}</p></nav>"
                    "<script>if (window === window.top) document.getElementById('archive-detail-links').hidden = false;</script>"
                )
                html = output.stdout.replace("<body>", "<body>" + tools, 1)
                self.send_body(
                    html.encode(), "text/html; charset=utf-8",
                    csp="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                        "img-src data: blob:; worker-src blob:; frame-ancestors 'self'; sandbox allow-scripts",
                )
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                self.log_error("Native Relate view unavailable (%s)", type(error).__name__)
                self.send_error(503)
        elif route.path == "/relate-graph":
            from memory import operator_instance
            from publication import database_path
            args = parse_qs(route.query)
            get = lambda key, default="": args.get(key, [default])[0]
            try:
                day = min(20, max(1, int(get("day", "20"))))
                view = operator_instance()
                key = get("id")
                if key:
                    result = verified_neighborhood(database_path(view.generation), view, key, day,
                                                   min(2, max(1, int(get("depth", "1")))),
                                                   historic=get("scope", "all") != "archive")
                else:
                    result = view.subjects(day, get("kind"), get("q"), get("change"))
                    result["daily"] = view.daily(day)
                    result["kinds"] = sorted({n["kind"] for n in view.nodes.values()})
                result["generation"] = view.generation
                self.send_body(json.dumps(result).encode(), "application/json")
            except (ValueError, OSError) as error:
                self.log_error("Knowledge graph unavailable (%s)", type(error).__name__)
                self.send_error(400)
        elif route.path == "/record":
            relative = Path(parse_qs(route.query).get("path", [""])[0])
            path = allowed_file(ARCHIVED / "corpus", relative)
            if path is None:
                self.send_error(404)
                return
            self.send_body(path.read_bytes(), "text/plain; charset=utf-8")
        else:
            self.send_error(404)


    def do_POST(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host") not in hosts or self.headers.get("Origin") not in {
            f"http://{host}" for host in hosts
        }:
            self.send_error(403)
            return
        if urlsplit(self.path).path != "/relate-cypher":
            self.send_error(404)
            return
        from memory import operator_instance
        from publication import database_path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 24576 or self.headers.get_content_type() != "application/json":
                raise ValueError("Send a bounded JSON query request.")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or payload.get("scope") not in {"archive", "all", "month", "week", "new"}:
                raise ValueError("Provide a valid archive time scope.")
            view = operator_instance()
            result = archive_query(database_path(view.generation), view, payload)
            self.send_body(json.dumps(result).encode(), "application/json")
        except (ValueError, TypeError, RecursionError) as error:
            self.send_body(json.dumps({"error": str(error)[:500]}).encode(), "application/json", 400)
        except subprocess.TimeoutExpired:
            self.send_body(b'{"error":"Query exceeded the local time limit."}', "application/json", 408)
        except (OSError, subprocess.SubprocessError):
            self.send_body(b'{"error":"Native archive query is temporarily unavailable."}', "application/json", 503)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8768, type=int)
    args = parser.parse_args()
    if not archived_run_ready():
        parser.error("Extract the verified archive bundle before starting the viewer.")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Viewer) as server:
        print(f"OrgForge story ready at http://127.0.0.1:{args.port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
