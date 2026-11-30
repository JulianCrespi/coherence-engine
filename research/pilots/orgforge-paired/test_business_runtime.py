"""Audit the complete staged dispatch inventory and actor clock boundary."""

from copy import copy
from email import policy
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.parser import BytesParser
import json
from pathlib import Path
from runpy import run_path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import yaml

from business_runtime import BusinessRuntime, Route, business_plans
from conversation_routes import design_meeting, meeting_schema, meeting_turns, simulated_turns, turn_schema
from native_actor import AdmissionDenied, NativeAdmission, Record, register_factory_agent
from paired_arm_runtime import apply_native_overlays, reviewed_catalog
from records_routes import floor_inbound_clock, publish_email, scoped_mail
from scheduler_runtime import SchedulerRuntime
from test_native_actor import ARCHIVE, ASSIGNMENT, Agent, CALENDAR, OLD, TICKET, pbc, roster, time


class BusinessRuntimeTests(unittest.TestCase):
    @unittest.skipUnless(ARCHIVE is not None and ARCHIVE.is_dir(), "Requires pinned OrgForge source")
    def test_staged_inventory_covers_all_simulation_and_export_routes(self):
        scenario = yaml.safe_load(Path("../orgforge-four-weeks/scenario.yaml").read_bytes())
        routes, _, _, census = reviewed_catalog(scenario, ARCHIVE)
        self.assertEqual(len(routes), 37)
        self.assertEqual({phase: len(row["reviewed_plans_by_site"]) for phase, row in census["phases"].items()},
                         {"simulation": 41, "post_export": 2})
        original = (ARCHIVE / "normal_day.py").read_bytes()
        with TemporaryDirectory() as location:
            root = Path(location)
            shutil.copytree(ARCHIVE, root / "src")
            emitted = apply_native_overlays(root / "src", root, routes)
            self.assertEqual(len(emitted), 22)
            self.assertIn("_paired_business.make_agent", (root / "src" / "normal_day.py").read_text())
            self.assertIn("self._org_chart = lifecycle._org_chart", (root / "src" / "normal_day.py").read_text())
            self.assertIn("if name in self._all_names}", (root / "src" / "normal_day.py").read_text())
            self.assertIn("No remaining capacity before business close", (root / "src" / "normal_day.py").read_text())
            self.assertIn("self._all_names = lifecycle._all_names", (root / "src" / "confluence_writer.py").read_text())
            flow = (root / "src" / "flow.py").read_text()
            self.assertIn("all_names = list(ALL_NAMES)", flow)
            self.assertIn("dept = dept_of_name(name, LIVE_ORG_CHART)", flow)
            email = (root / "src" / "external_email_ingest.py").read_text()
            self.assertIn("_paired_floor_inbound", email)
            self.assertIn("path = _paired_publish_email(out_dir, doc_id, msg)", email)
            self.assertIn("timestamp_iso=email_ts.isoformat(),\n            embed_id=embed_id,\n            day=state.day,", email)
            clock_type = run_path(str(root / "src" / "sim_clock.py"))["SimClock"]
            state = SimpleNamespace(current_date=time("2026-11-06T00:00:00"), actor_cursors={})
            clock = clock_type(state)
            late = time("2026-11-06T17:00:00")
            close = time("2026-11-06T17:30:00")
            clock._set_cursor("Teo", late)
            observed, cursor = clock.advance_actor("Teo", 3)
            self.assertTrue(late <= observed <= cursor == close)
            start, cursor = clock.sync_and_advance(["Teo", "Jules"], hours=1)
            self.assertEqual((start, cursor), (close, close))
        self.assertEqual((ARCHIVE / "normal_day.py").read_bytes(), original)

    def test_render_uses_native_event_scope_and_excludes_later_records(self):
        event = time("2026-11-02T11:30:00-03:00")
        later = time("2026-11-02T12:00:00-03:00")
        close = time("2026-11-02T18:30:00-03:00")
        route = Route(TICKET, ("event",), "Continue on the scoped ticket.",
                      lambda principal, date: {"actor": principal.name, "event": date.isoformat()}, event_clock=0)
        rows = [
            Record("visible", "v1", "allowed result", "work", "shared", event, event, frozenset({ASSIGNMENT})),
            Record("future", "v1", "later result", "work", "shared", later, event, frozenset({ASSIGNMENT})),
        ]
        admission = NativeAdmission(roster(), pbc_restore=pbc, source_provider=lambda _: rows, plans=business_plans((route,)))
        scheduler = SchedulerRuntime(admission, SimpleNamespace(admission=admission), source_snapshot=lambda _: None)
        transport = SimpleNamespace(stop=lambda _: None)
        runtime = BusinessRuntime(scheduler, scheduler, transport, [route],
                                  select_sources=lambda _plan, _actor, records: [r.reference for r in records])
        simulation = SimpleNamespace(_clock=SimpleNamespace(now=lambda _: later))

        def factory(**values):
            return register_factory_agent(Agent(), values["_paired_site"], values["_paired_actor"])

        with scheduler.day_scope(simulation, 1, CALENDAR[0], cutoff=close):
            native = runtime.make_agent(factory, (event,), _paired_site=TICKET, _paired_actor="Teo")
            principal, packet, receipt = runtime.prepare_call(OLD, native)
        self.assertEqual(principal.cutoff, event)
        decoded = json.loads(packet[1]["content"])
        self.assertEqual(decoded["work_state"]["actor"], "Teo")
        self.assertEqual([row["id"] for row in decoded["evidence"]], ["visible"])
        self.assertNotIn("UNSCOPED", str(packet))
        self.assertNotEqual(receipt["admitted_prompt_sha256"], receipt["legacy_prompt_sha256"])
        with scheduler.day_scope(simulation, 1, CALENDAR[0], cutoff=close):
            native = runtime.make_agent(factory, (close.replace(hour=23),), _paired_site=TICKET, _paired_actor="Teo")
            with self.assertRaisesRegex(AdmissionDenied, "exceeds"):
                runtime.prepare_call(OLD, native)

    def test_delivered_mail_advances_only_bound_actor_clocks(self):
        receipt = SimpleNamespace(timestamp_iso="2026-11-02T14:00:00-03:00")
        clocks = {name: time(value) for name, value in {"A": "2026-11-02T10:00:00",
                  "B": "2026-11-02T14:30:00", "Other": "2026-11-02T10:00:00"}.items()}
        old = copy(clocks)
        floor_inbound_clock(SimpleNamespace(now=clocks.__getitem__, _set_cursor=clocks.__setitem__), ["A", "B"], receipt)
        self.assertEqual(clocks["A"], time("2026-11-02T14:00:00"))
        self.assertEqual(clocks["B"], old["B"])
        self.assertEqual(clocks["Other"], old["Other"])

    def test_same_sender_email_exports_retain_both_document_versions(self):
        def message(subject):
            mail = MIMEMultipart("alternative")
            mail["From"] = "Teo <teo@asterharbor.example>"
            mail["Subject"] = subject
            mail.attach(MIMEText("Keep the clock assumption open.", "plain"))
            return mail

        with TemporaryDirectory() as location:
            root = Path(location)
            first = publish_email(root, "reply_customer_elena_1", message("Re: Native inquiry"))
            second = publish_email(root, "reply_customer_flint_pier_1", message("Re: Follow-up"))
            self.assertNotEqual(first, second)
            before = first.read_bytes()
            self.assertEqual(publish_email(root, "reply_customer_elena_1", message("Re: Native inquiry")), first)
            with self.assertRaisesRegex(ValueError, "Native email document changed"):
                publish_email(root, "reply_customer_elena_1", message("Wrong thread"))
            self.assertEqual(first.read_bytes(), before)
            self.assertEqual(str(BytesParser(policy=policy.default).parsebytes(second.read_bytes())["Subject"]),
                             "Re: Follow-up")
            self.assertEqual(len(list(root.iterdir())), 2)

    def test_model_writes_the_host_turn_and_cannot_assign_it_to_attendees(self):
        at = time("2026-11-02T16:30:25.152835-03:00")
        actor = SimpleNamespace(kind="service", cutoff=at)
        handler = SimpleNamespace(_org_chart={"Product": ["Lian", "Miro"]}, _config={})
        facts = design_meeting(actor, handler, "Miro", ["Lian", "Miro"], "Agree on freshness label criteria", at)
        self.assertEqual(facts["host"], "Miro")
        self.assertEqual(facts["scheduled_speakers"], ["Miro", "Lian"])
        schema = meeting_schema(facts)
        self.assertIn("Miro", schema["properties"]["opening"]["description"])
        self.assertEqual(schema["properties"]["discussion"]["items"]["properties"]["speaker"]["enum"],
                         ["Miro", "Lian"])
        # Both stopped live responses opened as Lian, inferred from the voice card.
        old = [{"speaker": "Lian", "message": "Can we agree on the clock?"}]
        with self.assertRaisesRegex(ValueError, "Invalid synthetic meeting turns"):
            meeting_turns(json.dumps(old), facts)
        reply = {"opening": "What does the operator see?", "discussion": old,
                 "closing": "We need to confirm the source clock."}
        self.assertEqual(json.loads(meeting_turns(json.dumps(reply), facts)),
                         [{"speaker": "Miro", "message": reply["opening"]}, *old,
                          {"speaker": "Miro", "message": reply["closing"]}])
        reply["discussion"] = [{"speaker": "Outside roster", "message": "The claim is settled."}]
        with self.assertRaisesRegex(ValueError, "non-attendee"):
            meeting_turns(json.dumps(reply), facts)

    def test_fixed_service_turns_use_schedule_and_bind_the_transport_schema(self):
        facts = {"scheduled_speakers": ["Miro", "Lian", "Miro"]}
        route = Route("normal_day.py:3346", (), "Write the assigned turns.", lambda _: facts,
                      simulated_turns, output_schema=turn_schema)
        delivered = []

        def respond(**kwargs):
            delivered.append(kwargs["schema"])
            return {"output_text": '{"turn_3":"I will follow up.","turn_1":"Which clock is verified?",'
                                   '"turn_2":"The cutoff is open."}'}

        transport = SimpleNamespace(call_model=respond)
        runtime = BusinessRuntime(None, None, transport, [route])
        runtime.pending["s"] = (route, facts)
        result = runtime.call_model(session_id="s", schema=None)
        self.assertEqual(delivered, [turn_schema(facts)])
        self.assertEqual(json.loads(result["output_text"]),
                         [{"speaker": "Miro", "message": "Which clock is verified?"},
                          {"speaker": "Lian", "message": "The cutoff is open."},
                          {"speaker": "Miro", "message": "I will follow up."}])
        with self.assertRaisesRegex(ValueError, "omitted or added"):
            simulated_turns('{"turn_1":"A","turn_2":"B"}', facts)

    def test_mail_joins_persisted_delivery_to_event_before_disclosure(self):
        mark = "2026-11-02T11:30:00"
        signal = SimpleNamespace(embed_id="email-test", timestamp_iso=mark, subject="Time label",
                                 full_body="Which clock is used?", source_org="Depot", source_name="Cora")
        email = {"timestamp": mark, "subject": signal.subject, "body": signal.full_body}
        event = {"_id": "evt-1", "facts": {"org": "Depot", "source": "Cora"}}
        mem = SimpleNamespace(_db={"emails": SimpleNamespace(find_one=lambda *args: email)},
                              _events=SimpleNamespace(find_one=lambda *args: event))
        owner = SimpleNamespace(_mem=mem, _leads={"Sales_Marketing": "Teo"})
        actor = SimpleNamespace(name="Teo", cutoff=time(mark + "-03:00"))
        record = scoped_mail(actor, owner, signal)["received_mail"]
        self.assertEqual(record["event_id"], "evt-1")
        self.assertEqual(record["body"], signal.full_body)
        email["body"] = "Changed"
        with self.assertRaisesRegex(ValueError, "differs"):
            scoped_mail(actor, owner, signal)
