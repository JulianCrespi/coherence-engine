"""Rebuild the ENG-124 search examples from the published archive, or verify with --check."""

import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory

import relate

from coherence_engine.project_summary import RECURRENCE_REPORTS
from coherence_engine.story_case import CORPUS, StoryCase

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "research/archive"
FIXTURE = ROOT / "fixtures/relate-retrieval.json"
QUERY = "ENG-124"

# The research viewer imports its reader as standalone modules.
sys.path.insert(0, str(ARCHIVE / "reader"))
import memory as reader
from publication import active_generation
sys.path.pop(0)


def verified_member(bundle, manifest, name):
    member = bundle.getmember(name)
    if not member.isfile():
        raise ValueError(f"Expected a regular file for {name}")
    with bundle.extractfile(member) as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != manifest["files"][name]["sha256"]:
        raise ValueError(f"Archive hash mismatch for {name}")
    return raw


def neighbors():
    with closing(StoryCase(ROOT)) as story, relate.connect(str(story.native_store()), read_only=True) as graph:
        return graph.execute(
            "MATCH (seed:EmbeddedPassage {id: $seed}) "
            "CALL db.index.vector.queryNodes('aster_jina_v3', 6, seed.jina_vec_v3) "
            "YIELD node, score WHERE node.id <> seed.id "
            "RETURN node.id AS id, score ORDER BY score DESC, id LIMIT 3",
            {"seed": RECURRENCE_REPORTS[0]},
        ).data()


def citation(passage):
    return {"source": passage["source"].removeprefix(CORPUS), "selector": passage["selector"],
            "witness": passage["witness"]["id"]}


def alert_citation(passage, bundle, manifest):
    if passage["source"] != CORPUS + "datadog/alerts.jsonl":
        raise ValueError("Unexpected ungrouped source")
    lines = verified_member(bundle, manifest, passage["source"]).splitlines()
    alert = lines[int(passage["selector"].removeprefix("L")) - 1]
    if sha256(alert).hexdigest() != passage["witness"]["sha256"] or json.loads(alert)["id"] != QUERY:
        raise ValueError("The ungrouped alert differs from its witness")
    return citation(passage)


def public_passage(passage, bundle, manifest):
    """Reopen the selected public channel entry or Jira field and check its evidence hash."""
    source = passage["source"]
    selector = passage["selector"]
    public_channels = (CORPUS + "slack/channels/incidents/", CORPUS + "slack/channels/standup/")
    if not (source.startswith(public_channels) or source == CORPUS + "jira/ENG-124.json"):
        raise ValueError("Expected public Slack channel or ENG-124 evidence")
    raw = verified_member(bundle, manifest, source)
    data = json.loads(raw)
    if selector == "/description":
        text, author = data["description"], None
        if passage["text"] != data["title"] + "\n" + text:
            raise ValueError("Jira description differs from its witnessed passage")
    else:
        if selector.startswith("/comments/"):
            row = data["comments"][int(selector.split("/")[-1])]
            author = row["author"]
        else:
            row = data[int(selector)]
            author = row["user"]
        text = row["text"]
        if text != passage["text"]:
            raise ValueError("Retrieved text differs from the selected record")
        raw = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if sha256(raw).hexdigest() != passage["witness"]["sha256"]:
        raise ValueError("Retrieved passage differs from its source witness")
    return {**citation(passage), "id": passage["id"], "day": passage["day"],
            "recorded_at": passage["recorded_at"], "author": author, "text": text}


def search(memory, bundle, manifest):
    def show(passage):
        return public_passage(passage, bundle, manifest)

    early = memory.local_search(QUERY, day=6)
    if early or memory.lexical(QUERY, day=6):
        raise ValueError("The later issue unexpectedly appears in the day-6 results")
    nearest = neighbors()
    hits = memory.local_search(QUERY, day=20, semantic_ids=[row["id"] for row in nearest])
    exact = hits[0]
    if not exact["exact_record_match"] or exact["evidence"]["selector"] != "/description":
        raise ValueError("The local search did not anchor on the Jira description")
    # The comment is a traversal from the exact record, separate from keyword or vector ranking.
    comments = [
        memory.observation(key, day=20)
        for key, edge in memory.adj[exact["subject"]["id"]]
        if edge["kind"] == "HAS_OBSERVATION" and memory.nodes[key]["kind"] == "Comment"
    ]
    latest = max(filter(None, comments), key=lambda comment: comment["recorded_at"])
    lexical = memory.lexical(QUERY, day=20, limit=len(memory.search_rows))
    groups = reader.load("communities.json")["groups"]
    grouped = {key for group in groups for key in group["passages"]}
    ungrouped = [alert_citation(row, bundle, manifest) for row in lexical if row["id"] not in grouped]
    if any(memory.global_search(QUERY, day=d)["status"] != "unavailable" for d in range(1, 20)):
        raise ValueError("Full-run communities leaked into an earlier cutoff")
    global_result = memory.global_search(QUERY, day=20, limit=len(groups))
    communities = [
        {"id": hit["community"], "name": ", ".join(hit["terms"]), "matches": hit["matches"],
         "example": show(hit["evidence"][0])}
        for hit in global_result["communities"]
    ]
    return {
        "query": QUERY, "generation": memory.generation,
        "local": {
            "day6": {"date": memory.dates[5], "results": len(early)},
            "day20": {"date": memory.dates[19], "lexical_matches": len(lexical), "results": len(hits),
                      "exact": show(exact["evidence"]), "latest_comment": show(latest),
                      "ungrouped": ungrouped},
        },
        "global": {
            "day6": memory.global_search(QUERY, day=6),
            "day20": {"status": global_result["status"], "groups_searched": len(groups),
                      "matches": sum(group["matches"] for group in communities), "communities": communities},
        },
        "vector": {
            "seed": show(memory.observation(RECURRENCE_REPORTS[0], day=6)),
            "neighbors": [{**show(memory.observation(row["id"], day=20)), "score": round(row["score"], 4)}
                          for row in nearest],
        },
    }


def generate():
    manifest = json.loads((ARCHIVE / "archive-manifest.json").read_text())
    state = "nightly/state"
    generation = f"{state}/generations/{manifest['generation']}"
    with TemporaryDirectory() as temp, tarfile.open(ARCHIVE / "aster-harbor-archive.tar.gz") as bundle:
        for name in ("graph.json", "pulse-replay.json", "communities.json", f"{state}/current.json",
                     f"{generation}/patch.json", f"{generation}/verification.json"):
            path = Path(temp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(verified_member(bundle, manifest, "aster-harbor-relate/" + name))
        published = active_generation(Path(temp) / state)
        if not published or published.name != manifest["generation"]:
            raise ValueError("Published reader generation does not match the native store")
        previous = reader.HERE
        try:
            reader.HERE = Path(temp)
            memory = reader.Memory(json.loads((published / "patch.json").read_text()), generation=published.name)
            return search(memory, bundle, manifest)
        finally:
            reader.HERE = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare against the checked-in fixture.")
    args = parser.parse_args()
    rendered = json.dumps(generate(), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if FIXTURE.read_text(encoding="utf-8") != rendered:
            raise SystemExit("Retrieval evidence differs. Run python -m coherence_engine.retrieval_showcase")
        print("Verified the ENG-124 retrieval fixture against the published archive.")
    else:
        FIXTURE.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()
