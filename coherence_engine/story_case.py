"""Read the Flint Pier decision from hash-verified, read-only Relate archive stores."""

from datetime import date
from email import policy
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile
from tempfile import TemporaryDirectory
from threading import Lock

import relate

from coherence_engine.archive_roster import STORE_MEMBER, Startup


CORPUS = "aster-harbor-four-weeks/corpus/"
CHECKPOINTS = "aster-harbor-four-weeks/evaluator/checkpoints.json"
NODE_QUERY = """
UNWIND $ids AS key MATCH (n:KGNode {id:key})
RETURN n.id AS id, n.kind AS kind, n.name AS name, n.day AS day,
       n.recorded_at AS stamp, n.source AS source, n.text AS text
"""
EDGE_QUERY = """
UNWIND $rows AS row
MATCH (a:KGNode {id:row.start})-[r]->(b:KGNode {id:row.end})
WHERE type(r) = row.label
RETURN a.id AS start, type(r) AS label, b.id AS end, r.id AS id, r.day AS day
"""


class UnknownStoryChapter(ValueError):
    """The caller must select a chapter in the published story."""


def read_passage(evidence, payload):
    """Resolve the published passage and its author from the app's native format."""
    app = evidence["app"]
    author = evidence["author"]
    excerpt = evidence["quote"]
    if app == "Slack":
        row = json.loads(payload)[evidence["pointer"]]
        text, observed, speaker = row["text"], row["ts"], row["user"]
    elif app == "Email":
        msg = BytesParser(policy=policy.default).parsebytes(payload)
        body = msg.get_body(preferencelist=("plain",))
        text, observed, speaker = body.get_content(), str(msg["Date"]), msg["From"].addresses[0].display_name
    elif app == "Zoom":
        content = payload.decode().splitlines()
        line = content[int(evidence["pointer"].removeprefix("L")) - 1]
        stamp, speaker, text = re.fullmatch(r"\*\*\[(.*?)\] ([^:]+):\*\* (.+)", line).groups()
        observed = next(x.removeprefix("**Date:** ") for x in content if x.startswith("**Date:** ")) + "T" + stamp
    elif app == "Jira":
        row = json.loads(payload)
        if row["status"] != "To Do" or row["created_at"] != row["updated_at"]:
            raise ValueError("The recorded publication task differs from the admitted final snapshot")
        text, observed, speaker = row[evidence["pointer"]], row["updated_at"], row["assignee"]
    elif app == "Confluence":
        text = payload.decode()
        speaker = re.search(r"^\*\*Author:\*\* (.+)$", text, re.MULTILINE)[1]
        observed = re.search(r"^\*\*Date:\*\* (.+)$", text, re.MULTILINE)[1]
    else:
        raise ValueError("Unknown story source")
    if speaker != author or excerpt not in text:
        raise ValueError(f"Source does not support the excerpt attributed to {author}")
    return observed


class StoryCase:
    def __init__(self, project_root):
        self.root = Path(project_root)
        self.chapters = json.loads((self.root / "fixtures/flint-pier-story.json").read_text())
        self.archive = self.root / "research/archive"
        self.lock = Lock()
        self.temp = None
        self.sources = {}
        self.rosters = {}
        self.visibility = {}

    def _prepare(self):
        """Extract only the two native stores and the allowlisted corpus records."""
        if self.temp is not None:
            return
        manifest = json.loads((self.archive / "archive-manifest.json").read_text())
        rules = json.loads((self.archive / "viewer/archive-policy.json").read_text())
        native = f"aster-harbor-relate/nightly/state/generations/{manifest['generation']}/graph.rl"
        if (rules["generation"] != manifest["generation"] or
                rules["native_sha256"] != manifest["files"][native]["sha256"]):
            raise ValueError("Archived graph does not match its reviewed visibility policy")
        self.visibility = rules["node_visibility"]
        wanted = {CORPUS + item["path"] for chapter in self.chapters for item in chapter["evidence"]}
        wanted.update((native, STORE_MEMBER, CHECKPOINTS))
        temp = TemporaryDirectory(prefix="coherence-story-")
        try:
            with tarfile.open(self.archive / "aster-harbor-archive.tar.gz", mode="r|gz") as bundle:
                for member in bundle:
                    if member.name not in wanted:
                        continue
                    if not member.isfile():
                        raise ValueError("Unexpected archive member type")
                    with bundle.extractfile(member) as stream:
                        if member.name in (native, STORE_MEMBER):
                            target = Path(temp.name) / ("work.rl" if member.name == native else "startup.rl")
                            with target.open("wb") as output:
                                shutil.copyfileobj(stream, output)
                            with target.open("rb") as saved:
                                digest = hashlib.file_digest(saved, "sha256").hexdigest()
                        else:
                            payload = stream.read()
                            digest = hashlib.sha256(payload).hexdigest()
                            self.sources[member.name] = payload
                    if digest != manifest["files"][member.name]["sha256"]:
                        raise ValueError("Archive member differs from the published hash")
                    wanted.remove(member.name)
            if wanted:
                raise ValueError("The archive is missing evidence required by the story")
            checkpoints = json.loads(self.sources.pop(CHECKPOINTS))
            self.rosters = {c["day"]: (c["state"]["date"], {p["id"]: p for p in c["graph"]["nodes"]})
                            for c in checkpoints}
            self.temp = temp
        except Exception:
            self.sources.clear()
            temp.cleanup()
            raise

    def _native_view(self, chapter, cutoff, graph):
        design = chapter["graph"]
        ids = {row["id"] for row in design["nodes"]} | {r["node"] for r in chapter["evidence"]}
        nodes = {n["id"]: n for n in graph.execute(NODE_QUERY, {"ids": sorted(ids)}).data()}
        if nodes.keys() != ids:
            raise ValueError("A selected native node is unavailable")
        for n in nodes.values():
            override = self.visibility.get(n["id"], {})
            stamp = override.get("recorded_at") or n["stamp"]
            if (max(n["day"] or 0, override.get("known_day", 0)) > chapter["day"] or
                    (stamp and date.fromisoformat(stamp[:10]) > cutoff)):
                raise ValueError("Native witness is beyond the chapter cutoff")
        selected = [{"start": a, "label": label, "end": b} for a, label, b in design["edges"]]
        rows = graph.execute(EDGE_QUERY, {"rows": selected}).data()
        edges = {(r["start"], r["label"], r["end"]): r for r in rows}
        if len(rows) != len(selected) or len(edges) != len(selected) or any(r["day"] > chapter["day"] for r in rows):
            raise ValueError("A selected native relationship is unavailable at the chapter cutoff")
        rendered = []
        for selected_node in design["nodes"]:
            native = nodes[selected_node["id"]]
            detail = native["name"]
            if native["source"] == CORPUS + "jira/PROD-116.json" and native["kind"] == "Observation":
                snapshot = json.loads(native["text"])
                detail = f"{snapshot['id']} · {snapshot['status']} · assigned to {snapshot['assignee']}"
            rendered.append({**selected_node, "kind": native["kind"], "detail": detail})
        return nodes, {
            "nodes": rendered,
            "edges": [edges[tuple(e)] for e in design["edges"]],
            "provenance": "Native relationships in the post-run Relate reconstruction, filtered to the chapter cutoff.",
        }

    def read(self, chapter):
        if type(chapter) is not int or not 1 <= chapter <= len(self.chapters):
            raise UnknownStoryChapter("Choose one of the five decision chapters.")
        scene = self.chapters[chapter - 1]
        with self.lock:
            self._prepare()
            root = Path(self.temp.name)
            stamp, roster = self.rosters[scene["day"]]
            with relate.connect(str(root / "work.rl"), read_only=True) as graph:
                nodes, projection = self._native_view(scene, date.fromisoformat(stamp), graph)
            native_edges = {(edge["start"], edge["label"], edge["end"]): edge
                            for edge in projection["edges"]}
            evidence = []
            for item in scene["evidence"]:
                source = CORPUS + item["path"]
                node = nodes[item["node"]]
                observed = read_passage(item, self.sources[source])
                if (node["source"] != source or observed != node["stamp"] or
                        item["quote"] not in (node["text"] or node["name"])):
                    raise ValueError("The native node does not match the attributed source passage")
                edge = native_edges.get(tuple(item["connection"]))
                if edge is None:
                    raise ValueError("The walkthrough connection is absent from the dated graph")
                evidence.append({
                    "app": item["app"], "title": item["title"], "author": item["author"],
                    "attribution": item.get("attribution", "Author"), "excerpt": item["quote"],
                    "id": node["id"], "source": "corpus/" + item["path"], "stamp": observed,
                    "connection_id": edge["id"],
                    "topic_links": [native_edges[tuple(link)]["id"] for link in item["threads"]],
                    "jules_focus": item["jules_focus"], "handoff": item["handoff"],
                })
            people = []
            with relate.connect(str(root / "startup.rl"), read_only=True) as graph:
                startup = Startup(graph)
                for name in scene["people"]:
                    person = roster[name]
                    identity = startup.restore(bound_agent_id="agent:aster-harbor:" + name.casefold(),
                                               simulation_day=scene["day"], session_id="decision-story")["identity"]
                    if (identity["owner"] != name or identity["date"] != stamp
                            or identity["team_id"] != "department:" + person["dept"]):
                        raise ValueError("Employee assignment differs from the checkpoint")
                    people.append({
                        "name": name, "role": identity["role"], "team": identity["team"],
                        "agent": identity["agent_id"], "assignment": identity["assignment_id"],
                        "level": "Team lead" if person["is_lead"] else "Team member",
                    })
        return {
            "chapter": chapter, "chapter_count": len(self.chapters), "day": scene["day"], "date": stamp,
            "title": scene["title"], "summary": scene["summary"], "decision": scene["decision"],
            "record_count": sum(len(item["evidence"]) for item in self.chapters),
            "people": people, "evidence": evidence, "graph": projection,
            "chapters": [{"chapter": index, "day": row["day"], "title": row["title"]}
                         for index, row in enumerate(self.chapters, 1)],
        }

    def native_store(self):
        """Return the verified work graph while the archive reader is open."""
        with self.lock:
            self._prepare()
            return Path(self.temp.name) / "work.rl"

    def close(self):
        with self.lock:
            if self.temp is not None:
                self.temp.cleanup()
                self.temp = None
            self.sources.clear()
            self.rosters.clear()
