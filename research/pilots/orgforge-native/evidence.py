"""Keep the actor clock and OrgForge evidence provenance explicit."""

from datetime import datetime

INTERPOLATION = "orgforge_post_run_interpolation"


def slack_as_of(messages: list[dict], cutoff: datetime) -> list[dict]:
    """Use each message timestamp, including messages in a rolled-over thread."""
    return [message for message in messages if datetime.fromisoformat(message["ts"]) <= cutoff]


def projected_health(row: dict, *, archived: bool = False) -> dict:
    """Identify the simulator's interpolated series with its original sample."""
    provenance = row.get("provenance")
    if row["metric"] != "system.health" or (
        provenance != INTERPOLATION and (not archived or provenance is not None)
    ):
        raise ValueError("Expected a health sample from the OrgForge interpolation export.")
    return {
        "kind": "interpolated_health_sample",
        "provenance": INTERPOLATION,
        "recovery_receipt": False,
        "sample": row,
    }
