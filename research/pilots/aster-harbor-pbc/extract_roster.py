"""Project the frozen OrgForge roster into the isolated startup store's input."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import yaml


def main():
    from agent_bootstrap import make_roster

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    raw = (args.archive / "run-config.yaml").read_bytes()
    config = yaml.safe_load(raw)
    dates = json.loads((args.archive / "run-manifest.json").read_text())["business_days"]
    print(json.dumps(make_roster(config, dates, sha256(raw).hexdigest()), indent=2))


if __name__ == "__main__":
    # The extractor uses PyYAML. The native store builder uses Relate.
    main()
