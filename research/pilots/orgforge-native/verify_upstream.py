"""Exercise the selected OrgForge runtime paths in an isolated source copy."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock, patch


def verify_jira(root, confluence, email):
    now = datetime(2026, 11, 13, 9)
    writer = confluence.ConfluenceWriter.__new__(confluence.ConfluenceWriter)
    writer._all_names = ["Chloe"]
    writer._org_chart = {"Engineering_Mobile": ["Chloe"]}
    writer._base = str(root)
    writer._state = SimpleNamespace(day=3, sprint=SimpleNamespace(sprint_number=1), daily_artifacts_created=0)
    writer._registry = Mock()
    writer._registry.next_jira_id.return_value = "ENG-100"
    writer._mem = Mock()
    writer._save_json = lambda path, payload: Path(path).write_text(json.dumps(payload))
    jira_dir = root / "jira"
    jira_dir.mkdir()
    assert writer._spawn_tickets([{"title": "Review result"}], "Chloe", ["Chloe"],
                                now.date().isoformat(), now.isoformat()) == ["ENG-100"]
    writer._mem.upsert_ticket.assert_called_once_with(json.loads((jira_dir / "ENG-100.json").read_text()))

    ingestor = email.ExternalEmailIngestor.__new__(email.ExternalEmailIngestor)
    ingestor._mem = Mock()
    ingestor._registry = Mock()
    ingestor._registry.next_jira_id.side_effect = ["ORG-100", "PROD-100"]
    ingestor._export_dir = root
    ingestor._clock = Mock()
    ingestor._clock.sync_and_advance.return_value = (now, None)
    ingestor._gd = Mock()
    ingestor._personas = {}
    ingestor._worker_llm = Mock()
    signal = SimpleNamespace(source_name="Fictional Client", subject="Request", body_preview="Details",
                             full_body="Details", tone="urgent", embed_id="source-1", causal_chain=Mock())
    signal.causal_chain.snapshot.return_value = ["source-1"]
    state = SimpleNamespace(day=3)
    assert ingestor._engineer_opens_jira(signal, "Chloe", state, "2026-11-13") == "ORG-100"
    with (
        patch.object(email.persona_utils, "get_voice_card", return_value="Fictional profile"),
        patch.object(email, "make_agent"),
        patch.object(email, "Task"),
        patch.object(email, "Crew") as crew,
    ):
        crew.return_value.kickoff.return_value = "Fictional customer request."
        assert ingestor._product_opens_jira(signal, "Sarah", state, "2026-11-13") == "PROD-100"
    for call in ingestor._mem.upsert_ticket.call_args_list:
        record = call.args[0]
        assert json.loads((jira_dir / f"{record['id']}.json").read_text()) == record
    assert ingestor._mem.upsert_ticket.call_count == 2


def verify_slack(root, memory):
    mem = memory.Memory.__new__(memory.Memory)
    mem._slack = Mock()
    day = "2026-11-13"
    channel = "test"
    initial = {"user": "Sarah", "text": "Initial", "date": day, "ts": f"{day}T09:00:00"}
    path, _ = mem.log_slack_messages(channel, [initial], root)
    file = Path(path)
    messages = [
        {"user": "Chloe", "text": f"Message {i}", "date": day, "ts": f"{day}T10:{i:02d}:00"}
        for i in range(12)
    ]

    # The legacy read/modify/write path can read the same history concurrently.
    # Its json.load call is the fault injection point. The fixed path uses a lock.
    read_barrier = Barrier(len(messages))
    original_load = json.load

    def synchronized_load(stream):
        data = original_load(stream)
        read_barrier.wait(timeout=5)
        return data

    with patch.object(memory.json, "load", side_effect=synchronized_load):
        with ThreadPoolExecutor(max_workers=len(messages)) as workers:
            list(workers.map(lambda m: mem.log_slack_messages(channel, [m], root), messages))
    assert {row["text"] for row in json.loads(file.read_text())} == {
        "Initial", *(row["text"] for row in messages),
    }
    assert mem._slack.insert_many.call_count == 1 + len(messages)
    before = file.read_bytes()
    mem._slack.insert_many.side_effect = RuntimeError("Injected database failure")
    try:
        mem.log_slack_messages(channel, [{"user":"Chloe", "text":"Retry", "date":day,
                                          "ts":f"{day}T11:00:00"}], root)
    except RuntimeError:
        pass
    else:
        raise AssertionError("The database failure did not reach the caller.")
    assert file.read_bytes() == before


def verify_metrics(root, post):
    incident = {"open_day": 1, "resolve_day": None}
    index = SimpleNamespace(health_by_day={1: 85, 7: 85}, incidents={"ENG-106": incident})
    writer = post.DatadogWriter(index, root, datetime(2026, 11, 9), sim_end_day=1)
    with patch.object(post.random, "uniform", return_value=0):
        assert writer._health_at(7) == 15
        assert writer._health_at(4, 23 * 60) == 15
        incident["resolve_day"] = 5
        assert writer._health_at(7) == 85
    assert writer.build_metrics() > 0
    rows = [json.loads(line) for line in (root / "datadog" / "metrics.jsonl").read_text().splitlines()]
    assert all(row["provenance"] == "orgforge_post_run_interpolation" for row in rows)


def main():
    source = Path(sys.argv[1]).resolve()
    requested = sys.argv[2:] or ["jira", "slack", "metrics"]
    sys.path.insert(0, str(source / "src"))
    import confluence_writer
    import external_email_ingest
    import memory
    import post_sim_artifacts

    with TemporaryDirectory(prefix="orgforge-compat-") as temp:
        root = Path(temp)
        checks = {
            "jira": lambda: verify_jira(root, confluence_writer, external_email_ingest),
            "slack": lambda: verify_slack(root, memory),
            "metrics": lambda: verify_metrics(root, post_sim_artifacts),
        }
        for name in requested:
            checks[name]()
            print(f"{name} regression passed")


if __name__ == "__main__":
    main()
