"""Export the judge walkthrough and verified, synthetic snapshots for GitHub Pages."""

import argparse
import json
from pathlib import Path
from shutil import copyfile

from coherence_engine.archive_activity import WorkdayArchive
from coherence_engine.archive_roster import ArchiveRoster
from judge_replay import ROOT, VIEWER_ASSETS, replay
from coherence_engine.judge_view import NORTH_ROLES, build_north_view, build_views
from coherence_engine.north_judge_controls import APPROVED, DISCONNECTED, PENDING, run_north_scenario
from coherence_engine.story_case import StoryCase


def write_snapshot(output, path, data):
    target = output / "snapshots" / (path + ".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                      encoding="utf-8")


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Choose an empty output directory.")
    viewer = ROOT / "viewer"
    for route, (source, _) in VIEWER_ASSETS.items():
        target = output / (route.lstrip("/") or "index.html")
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(viewer / source, target)
    copyfile(viewer / "fonts" / "InstrumentSans-OFL.txt", output / "InstrumentSans-OFL.txt")
    copyfile(ROOT / "LICENSE", output / "LICENSE")
    index = output / "index.html"
    html = index.read_text(encoding="utf-8")
    index.write_text(html.replace("<head>", '<head>\n  <meta name="coherence-mode" content="pages">', 1),
                     encoding="utf-8")
    (output / ".nojekyll").touch()

    story = StoryCase(ROOT)
    roster = ArchiveRoster(ROOT)
    archive = WorkdayArchive(ROOT)
    try:
        for chapter in range(1, 6):
            write_snapshot(output, f"story/{chapter}", story.read(chapter))
        for day in range(1, 21):
            workday = archive.read(day)
            write_snapshot(output, f"workday/{day}", workday)
            write_snapshot(output, f"roster/{day}", roster.read(day))
            for record in workday["records"]:
                key = record["id"]
                write_snapshot(output, f"workday/{day}/{key}", archive.record(day, key))
    finally:
        try:
            roster.close()
        finally:
            story.close()

    for (scene, role), view in build_views(replay()).items():
        write_snapshot(output, f"view/{scene}/{role}", view)
    pending = run_north_scenario(PENDING)
    scenarios = [
        pending, run_north_scenario(DISCONNECTED),
        run_north_scenario(APPROVED, expected_proposal=pending["proposals"][0]),
    ]
    for result in scenarios:
        for role in NORTH_ROLES:
            write_snapshot(output, f"north/{result['scenario']}/{role}",
                           build_north_view(result, role))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Empty output directory.")
    args = parser.parse_args()
    build(args.output)


if __name__ == "__main__":
    main()
