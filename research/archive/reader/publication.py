"""Locate the verified operator graph generation."""

import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parents[1] / "data" / "aster-harbor-relate"
STATE = HERE / "nightly" / "state"
GENERATION = re.compile(r"\d{8}T\d{12}Z-[0-9a-f]{8}")


def read_json(path):
    return json.loads(path.read_text())


def active_generation(state=STATE):
    try:
        pointer = read_json(state / "current.json")
    except FileNotFoundError:
        return None
    return generation_directory(pointer["generation"], state)


def generation_directory(generation, state=STATE):
    if not GENERATION.fullmatch(generation):
        raise ValueError("Invalid Relate generation")
    directory = state / "generations" / generation
    receipt = read_json(directory / "verification.json")
    if receipt["status"] != "verified" or receipt["generation"] != generation:
        raise ValueError("Relate generation lacks a matching verification receipt")
    return directory


def database_path(generation=None):
    return ((generation_directory(generation) / "graph.rl") if generation
            else HERE / "aster-harbor-search.rl")
