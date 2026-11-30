"""Verify the local CEO tools against the published Aster Harbor archive."""

import argparse
import asyncio
import json
from hashlib import file_digest
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HOLD = "source:corpus/zoom/2026-11-24/zoom_2026-11-24_524da336.md#L28"
BLOCKER = "source:corpus/slack/channels/standup/2026-11-27.json#0"
LATEST_TEST = "source:corpus/jira/ENG-124.json#/comments/2"
PRECEDING_TEST = "source:corpus/jira/ENG-124.json#/comments/1"
HERE = Path(__file__).resolve().parent


def verify(condition, message):
    if not condition:
        raise ValueError(message)


async def check_mcp(command, expected_generation):
    spec = StdioServerParameters(command=sys.executable, args=["-B", str(HERE / "mcp_server.py"), *command])
    async with stdio_client(spec) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()
            verify({item.name for item in tools.tools} == {"ceo_search", "ceo_compare", "ceo_overview"}, "Unexpected tool population")

            async def call(tool, arguments, *, error=False):
                result = await session.call_tool(tool, arguments)
                verify(result.isError == error, f"Unexpected tool outcome for {tool}: {result.content}")
                return result.structuredContent

            trace = await call("ceo_compare", {"topic": "Tideglass replay acceptance ENG-124",
                                              "before_day": 1, "after_day": 20, "limit": 20})
            verify(trace["principal"] == "Nerea" and trace["role"] == "CEO", "Unexpected principal")
            verify(trace["generation"] == expected_generation, "Unexpected graph generation")
            verify(trace["earlier"]["through_date"] == "2026-11-02", "Unexpected early cutoff")
            verify(trace["as_of"]["through_date"] == "2026-11-27", "Unexpected late cutoff")
            early = {row["witness"]["id"]: row for row in trace["earlier"]["evidence"]}
            verify(early and all(row["known_day"] == 1 for row in early.values()),
                   "A Day 1 answer must have Day 1 evidence")
            verify(HOLD not in early and BLOCKER not in early, "Later hold reached Day 1")
            changes = {row["witness"]["id"]: row for row in trace["newly_known"]["evidence"]}
            verify(HOLD in changes, "The archive did not surface the witnessed release hold")
            verify("Jules owns the run" in changes[HOLD]["statement"]
                   and "Imani owns sign-off" in changes[HOLD]["statement"], "The hold lost accountable owners")
            blocker = await call("ceo_search", {"topic": "ENG-124 blocked pending test results", "day": 20})
            verify(any(row["witness"]["id"] == BLOCKER for row in blocker["as_of"]["evidence"]),
                   "Expected final blocker missing")
            incident_topic = "ENG-117 ENG-124 HarborQueue incident replay fix closed release accepted throughput exposure monitoring"
            updates = await call("ceo_compare", {"topic": incident_topic, "before_day": 5, "after_day": 20})
            final = {row["witness"]["id"]: row for row in updates["newly_known"]["evidence"]}
            verify(LATEST_TEST in final and final[LATEST_TEST]["retrieval_reason"] == "latest_ticket_update",
                   "Older keyword hits displaced the November 27 test")
            day18 = await call("ceo_search", {"topic": incident_topic, "day": 18})
            earlier = {row["witness"]["id"]: row for row in day18["as_of"]["evidence"]}
            verify(PRECEDING_TEST in earlier and LATEST_TEST not in earlier,
                   "The earlier cutoff must return the then-latest test and exclude Day 20")
            overview1 = (await call("ceo_overview", {"day": 1}))["as_of"]
            overview20 = (await call("ceo_overview", {"day": 20}))["as_of"]
            area1, area20 = overview1["areas"], overview20["areas"]
            verify(set(area1) == set(area20) and len(area20) == 6, "A business area disappeared")
            verify(area1["budget_and_cost"]["admitted_passages_to_cutoff"] == 0
                   and area20["budget_and_cost"]["admitted_passages_to_cutoff"] == 3,
                   "The overview missed new spend alerts or admitted a future alert")
            for snapshot in (overview1, overview20):
                for area in snapshot["areas"].values():
                    verify(len(area["evidence"]) <= 3 and area["recent_passages"] <= area["admitted_passages_to_cutoff"],
                           "Area exceeded its evidence budget or counted a passage twice")
                    verify(all(snapshot["from_day"] <= row["known_day"] <= snapshot["through_day"]
                               and "/dm_" not in row["witness"]["source"]
                               for row in area["evidence"]), "Overview crossed its time or source scope")
            costs = await call("ceo_compare", {"topic": "HarborQueue daily budget threshold exceeded",
                                              "before_day": 1, "after_day": 20})
            alerts = [row for row in costs["newly_known"]["evidence"]
                      if row["witness"]["source"].startswith("slack/channels/system-alerts/")]
            verify(len(alerts) == 3, "Expected three independently dated cost alerts")
            scope = await call("ceo_search", {"topic": "Flint Pier outgoing owner incoming owner",
                                             "day": 20, "limit": 20})
            verify(scope["as_of"]["evidence"] and all(
                "/dm_" not in row["witness"]["source"] and "evaluator/" not in row["witness"]["source"]
                for row in scope["as_of"]["evidence"]), "Private or evaluator source crossed the grant")
            await call("ceo_compare", {"topic": "Tideglass", "before_day": 20, "after_day": 1}, error=True)
            verify(all("agent" not in item.inputSchema["properties"] for item in tools.tools),
                   "Agent identity must be bound outside tool arguments")
            print(json.dumps({"generation": expected_generation, "principal": trace["principal"],
                              "early_tideglass_passages": trace["earlier"]["matching_passages"],
                              "late_tideglass_passages": trace["as_of"]["matching_passages"],
                              "hold": changes[HOLD], "latest_test": final[LATEST_TEST]["witness"]["id"],
                              "overview_areas": list(area20), "budget_alert_days": sorted(r["known_day"] for r in alerts)},
                             indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--relate-python", required=True)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--startup", required=True, type=Path)
    args = parser.parse_args()
    flags = ["--state", str(args.state), "--policy", str(args.policy), "--startup", str(args.startup)]
    pointer = args.state / "current.json"
    generation = json.loads(pointer.read_text())["generation"]
    graph = args.state / "generations" / generation / "graph.rl"
    with graph.open("rb") as handle:
        initial_digest = file_digest(handle, "sha256").hexdigest()
    asyncio.run(check_mcp(["--relate-python", args.relate_python, *flags,
                           "--agent", "agent:aster-harbor:nerea"], generation))
    command = [args.relate_python, "-B", str(HERE / "ceo_reader.py"), *flags]
    request = json.dumps({"query": "Tideglass", "day": 20})
    refused = subprocess.run([*command, "--agent", "agent:aster-harbor:teo"],
                             input=request, capture_output=True, text=True)
    verify(refused.returncode == 2 and not refused.stdout, "Non-CEO agent reached the graph")
    with TemporaryDirectory() as folder:
        policy = Path(folder) / "unbound.json"
        policy.write_text(json.dumps(json.loads(args.policy.read_text()) | {"node_visibility": {}}))
        local = command.copy()
        local[local.index("--policy") + 1] = str(policy)
        refused = subprocess.run([*local, "--agent", "agent:aster-harbor:nerea"],
                                 input=request, capture_output=True, text=True)
        verify(refused.returncode == 2 and not refused.stdout, "Mismatched policy reached the graph")
    verify(json.loads(pointer.read_text())["generation"] == generation,
           "Archive generation changed while controls ran. Rerun against the new generation.")
    with graph.open("rb") as handle:
        verify(file_digest(handle, "sha256").hexdigest() == initial_digest, "Published graph was modified")
    print("Passed CEO MCP, temporal and access controls, policy integrity, and read-only graph checks.")


if __name__ == "__main__":
    main()
