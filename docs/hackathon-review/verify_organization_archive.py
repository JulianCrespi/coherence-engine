"""Check the 20 viewer excerpts against their recorded time and daily roster.

An archive folder or a Jira comment's assigned day can precede the recorded
timestamp. For example, the email in the November 24 folder was recorded
on November 25. The viewer shows that email on business day 18.
"""

import argparse
import hashlib
import json
import re
import sys
import tarfile
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory

import relate


def viewer_data(source, name):
    marker = f"const {name} = "
    start = source.index(marker) + len(marker)
    return json.JSONDecoder().raw_decode(source[start:])[0]


def read_witnesses(path, payload):
    """Return source timestamps, named speakers, and passages in native records."""
    family = path.split("/")[0]
    if family == "slack":
        return [(row["ts"], row["user"], row["text"]) for row in json.loads(payload)]
    if family in {"jira", "git"}:
        field = "created" if family == "jira" else "timestamp"
        return [(row[field], row["author"], row["text"]) for row in json.loads(payload)["comments"]]
    if family == "zoom":
        text = payload.decode()
        day = re.search(r"^\*\*Date:\*\* (\d{4}-\d{2}-\d{2})$", text, re.MULTILINE)[1]
        rows = re.findall(r"^\*\*\[(.*?)\] ([^:]+):\*\* (.+)$", text, re.MULTILINE)
        return [(day + "T" + clock, actor, words) for clock, actor, words in rows]
    if family == "emails":
        msg = BytesParser(policy=policy.default).parsebytes(payload)
        return [(str(msg["Date"]), msg["From"].addresses[0].display_name,
                 msg.get_body(preferencelist=("plain",)).get_content())]
    raise ValueError(f"Unexpected source family in {path}")


def verify(project_root, viewer):
    source = viewer.read_text()
    records = viewer_data(source, "records")
    archive_dir = project_root / "research/archive"
    manifest = json.loads((archive_dir / "archive-manifest.json").read_text())
    package = archive_dir / "aster-harbor-archive.tar.gz"
    with package.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["archive_sha256"]:
            raise ValueError("Archive bundle differs from its published manifest")

    with tarfile.open(package) as bundle, TemporaryDirectory() as tmp:
        def read_verified(key):
            payload = bundle.extractfile(key).read()
            if hashlib.sha256(payload).hexdigest() != manifest["files"][key]["sha256"]:
                raise ValueError(f"Archive hash mismatch for {key}")
            return payload

        checkpoints = json.loads(read_verified("aster-harbor-four-weeks/evaluator/checkpoints.json"))
        dates = json.loads(read_verified("aster-harbor-four-weeks/run-manifest.json"))["business_days"]
        if len(records) != 20 or len(checkpoints) != 20 or len(dates) != 20:
            raise ValueError("Expected 20 excerpts, daily rosters, and business dates")

        # Compare the judge lookup with the source store and the historical day roster.
        sys.path.insert(0, str(project_root.resolve()))
        from coherence_engine.archive_roster import ArchiveRoster
        sys.path.insert(0, str(project_root / "research/pilots/aster-harbor-pbc"))
        from agent_bootstrap import Startup

        store = Path(tmp) / "startup.rl"
        store.write_bytes(read_verified("aster-harbor-relate/aster-harbor-pbc.rl"))
        roster = ArchiveRoster(project_root)
        try:
            with relate.connect(str(store), read_only=True) as graph:
                startup = Startup(graph)
                for day, row in enumerate(records, 1):
                    result = roster.read(day)
                    expected = startup.restore(bound_agent_id="agent:aster-harbor:" + row["author"].casefold(),
                                               simulation_day=day, session_id="archive-excerpt-check")["identity"]
                    if (result["owner"] != row["author"] or result["date"] != dates[day - 1]
                            or result["team_id"] != "department:" + row["department"]
                            or any(expected[key] != result[key] for key in result)):
                        raise ValueError(f"Day {day}: viewer lookup differs from the Relate startup store")
        finally:
            roster.close()

        for day, (row, checkpoint, date) in enumerate(zip(records, checkpoints, dates), 1):
            if checkpoint["day"] != day or checkpoint["state"]["date"] != date:
                raise ValueError(f"Day {day}: checkpoint date mismatch")
            if row["stamp"].split("T")[0] != date:
                raise ValueError(f"Day {day}: displayed record belongs to another date")
            team = {person["id"]: person["dept"] for person in checkpoint["graph"]["nodes"]}
            if row["author"] not in team or team[row["author"]] != row["department"]:
                raise ValueError(f"Day {day}: active author or department mismatch")
            payload = read_verified("aster-harbor-four-weeks/corpus/" + row["path"])
            matches = [text for stamp, author, text in read_witnesses(row["path"], payload)
                       if stamp == row["stamp"] and author == row["author"]]
            if len(matches) != 1 or not row["quote"] or row["quote"] not in matches[0]:
                raise ValueError(f"Day {day}: excerpt has no exact, unique attributed source")

    print("Verified all 20 dates, source timestamps, attributed excerpts, and Relate agent assignments.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--viewer", type=Path, help="Default: viewer/archive.js in the project")
    options = parser.parse_args()
    verify(options.project_root, options.viewer or options.project_root / "viewer/archive.js")
