"""Project native correspondence, documents, and terminal export inputs."""

from datetime import datetime
import json
import os
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from business_runtime import Route
from native_actor import canonical, digest


ZONE = ZoneInfo("America/Santiago")
KINDS = {"complaint", "question", "feature_request", "positive_feedback", "general_inquiry"}
STAGES = {"Prospecting", "Value Proposition", "Proposal/Price Quote", "Negotiation/Review"}
TERMINAL_STAGES = STAGES | {"Closed Won", "Closed Lost"}


def expect(value, reason):
    if not value:
        raise ValueError(reason)


def text(value, maximum=3000):
    expect(type(value) is str and 0 < len(value.strip()) <= maximum, "Required native source text is absent")
    return value.strip()


def instant(value):
    observed = datetime.fromisoformat(value) if isinstance(value, str) else value
    expect(isinstance(observed, datetime), "Native evidence has no exact recorded time")
    return observed if observed.utcoffset() is not None else observed.replace(tzinfo=ZONE)


def floor_inbound_clock(clock, selected, signal):
    """Keep active native participants from responding before the email arrives."""
    at = instant(signal.timestamp_iso)
    for name in selected:
        current = clock.now(name)
        if instant(current) < at:
            compatible = at if current.utcoffset() is not None else at.astimezone(ZONE).replace(tzinfo=None)
            clock._set_cursor(name, compatible)


def publish_email(directory, document_id, message):
    """Publish one immutable MIME file for each native document ID."""
    key = digest(document_id.encode())
    target = directory / f"message-{key}.eml"
    message.set_boundary(f"orgforge-{key[:40]}")
    content = message.as_bytes()
    with NamedTemporaryFile(dir=directory, prefix=".mail-", delete=False) as temporary:
        temporary.write(content)
    try:
        os.link(temporary.name, target)
    except FileExistsError:
        expect(not target.is_symlink() and target.read_bytes() == content,
               f"Native email document changed: {document_id}")
    finally:
        os.unlink(temporary.name)
    return target


def repair_staged(src):
    """Apply the native delivery floor before the actual response event is stamped."""
    path = src / "external_email_ingest.py"
    value = path.read_text(encoding="utf-8")
    expect("_paired_site=" in value and not path.is_symlink(), "Email clock repair requires staged native source")
    anchor = "from datetime import "
    lines = value.splitlines(keepends=True)
    matches = [index for index, line in enumerate(lines) if line.startswith(anchor)]
    expect(len(matches) == 1, "Native email import anchor changed")
    lines.insert(matches[0] + 1, "from records_routes import floor_inbound_clock as _paired_floor_inbound\n"
                               "from records_routes import publish_email as _paired_publish_email\n")
    value = "".join(lines)
    for name, people in (("ping_time", "participants"), ("jira_time", "[product_lead]"),
                         ("reply_time", "[sales_lead]"), ("ack_time", "[recipient]"), ("fyi_time", "participants")):
        needle = f"        {name}, _ = self._clock.sync_and_advance({people},"
        expect(value.count(needle) == 1, f"Native inbound clock anchor changed: {name}")
        value = value.replace(needle, f"        _paired_floor_inbound(self._clock, {people}, signal)\n{needle}", 1)
    recorded = "            timestamp_iso=email_ts.isoformat(),\n"
    incoming = "            body=body,\n" + recorded + "        )\n"
    expect(value.count(incoming) == 1, "Native inbound email identity anchor changed")
    identity = "            embed_id=embed_id,\n            day=state.day,\n"
    value = value.replace(incoming, incoming.replace(recorded, recorded + identity), 1)
    sender_path = '        safe = from_name.lower().replace(" ", "_").replace("/", "_")\n'
    sender_path += '        path = out_dir / f"{safe}.eml"\n'
    write_legacy = '        with open(path, "w") as fh:\n            fh.write(msg.as_string())\n\n'
    document_id = """        doc_id = embed_id or f"{from_name.lower().replace(' ', '_')}_{timestamp_iso}"\n"""
    expect(value.count(sender_path) == value.count(write_legacy + document_id) == 1,
           "Native email file identity anchor changed")
    value = value.replace(sender_path, "", 1).replace(write_legacy + document_id,
        document_id + "        path = _paired_publish_email(out_dir, doc_id, msg)\n", 1)
    compile(value, str(path), "exec")
    pending = path.with_suffix(".mail-tmp")
    with pending.open("x", encoding="utf-8") as stream:
        stream.write(value)
    pending.replace(path)

    path = src / "confluence_writer.py"
    value = path.read_text(encoding="utf-8")
    roster = '        self._all_names = [n for dept in config["org_chart"].values() for n in dept]\n'
    chart = '        self._org_chart = config["org_chart"]\n'
    active = '            dict.fromkeys(getattr(self._state, "daily_active_actors", []))\n'
    expect("_paired_site=" in value and value.count(roster + chart) == value.count(active) == 1
           and not path.is_symlink(), "Native document author roster anchor changed")
    value = value.replace(roster + chart, roster + chart +
        "        if lifecycle is not None:\n"
        "            self._all_names = lifecycle._all_names\n"
        "            self._org_chart = lifecycle._org_chart\n", 1)
    value = value.replace(active, '            name for name in dict.fromkeys(getattr(self._state, "daily_active_actors", []))\n'
                          '            if name in self._all_names\n', 1)
    compile(value, str(path), "exec")
    pending = path.with_suffix(".author-tmp")
    with pending.open("x", encoding="utf-8") as stream:
        stream.write(value)
    pending.replace(path)


def json_reply(value):
    value = value.strip()
    if value.startswith("```json\n") and value.endswith("\n```"):
        value = value[len("```json\n"):-len("\n```")]
    return json.loads(value)


def scoped_mail(actor, owner, signal, *, receiver=None, priority=None, ticket=None):
    source = owner._mem._db["emails"].find_one({"embed_id": signal.embed_id, "direction": "inbound"}, {"_id": 0})
    event = owner._mem._events.find_one({"type": "inbound_external_email", "artifact_ids.email": signal.embed_id,
                                         "timestamp": signal.timestamp_iso})
    expect(source and event and source["timestamp"] == signal.timestamp_iso and source["subject"] == signal.subject
           and source["body"] == signal.full_body and event["facts"]["org"] == signal.source_org
           and event["facts"]["source"] == signal.source_name,
           "Native inbound email differs from the delivered signal")
    expect(instant(source["timestamp"]) <= actor.cutoff, "Native inbound source has not arrived at the employee cutoff")
    leads = owner._leads
    expect(actor.name in set(leads.values()) and (receiver is None or receiver in set(leads.values())),
           "Native correspondence requires the routed employee assignment")
    row = {"id": signal.embed_id, "version": digest(canonical(source)), "event_id": event["_id"],
           "sender": text(signal.source_name, 150),
           "organization": text(signal.source_org, 200), "subject": text(signal.subject, 500),
           "body": text(signal.full_body, 2500), "recorded_at": instant(source["timestamp"]).isoformat()}
    return {"received_mail": row, "recipient": receiver, "priority": priority, "issue_reference": ticket}


def sales_relay(actor, owner, signal, receiver, event_time):
    expect(actor.name == owner._leads.get("Sales_Marketing") and receiver == owner._leads.get("Product"),
           "Sales relay lacks active Product routing")
    return scoped_mail(actor, owner, signal, receiver=receiver)


def product_ticket(actor, owner, signal, ticket, event_time):
    expect(actor.name == owner._leads.get("Product"), "Customer issue writer lacks Product assignment")
    return scoped_mail(actor, owner, signal, receiver=actor.name, ticket=ticket)


def hr_outreach(actor, hire, days_until, email_type):
    expect(actor.team == "department:HR_Ops" and type(days_until) is int and 1 <= days_until <= 3
           and hire["day"] == actor.day + days_until and email_type in {"offer_letter", "onboarding_prep"},
           "Native HR outreach does not match the scheduled hire")
    return {"hire": text(hire["name"], 150), "role": text(hire.get("role", "team member"), 150),
            "department": text(hire.get("dept", "Engineering"), 150),
            "start_day": hire["day"], "days_until": days_until, "message_type": email_type}


def customer_ack(actor, owner, signal, high, event_time):
    expect(actor.name == owner._leads.get("Sales_Marketing") and type(high) is bool,
           "Customer acknowledgment lacks Sales assignment")
    return scoped_mail(actor, owner, signal, priority="high" if high else "routine")


def vendor_ack(actor, owner, signal, jira, event_time):
    expect(actor.name == owner._leads.get(signal.internal_liaison) and signal.category == "vendor",
           "Vendor acknowledgment lacks the assigned liaison")
    return scoped_mail(actor, owner, signal, ticket=jira)


def external_inbound(actor, source, topic, category, email_type, symptom, liaison):
    expect(actor.kind == "service" and category in {"customer", "vendor"} and email_type in KINDS,
           "Native external message has no reviewed service or category")
    return {"sender": text(source["first_name"] + " " + source["last_name"], 200),
            "organization": text(source.get("org", source["first_name"]), 250),
            "contact_role": text(source.get("contact_role", "representative"), 150),
            "tone": text(source.get("tone", "professional"), 150), "liaison": text(liaison, 150),
            "category": category, "intent": email_type, "topic": text(topic, 500),
            "symptom": text(symptom, 1500) if symptom else None}


def customer_turn(actor, source, contact, account, owner, subject, body, stage, opportunity):
    expect(actor.kind == "service" and stage in STAGES, "Unknown external customer stage")
    row = source._crm._sf_o.find_one({"opportunity_id": opportunity})
    expect(row and row["owner"] == owner and row["account_name"] == account and row["stage"] == stage,
           "External reply does not match its native opportunity")
    touch = row["touchpoints"][-1]
    expect(touch.get("subject", "") == subject, "External reply references a different dialogue")
    prior = None
    if body and touch.get("embed_id"):
        native = source._mem._db["emails"].find_one({"embed_id": touch["embed_id"]}, {"_id": 0})
        expect(native and native["body"] == body, "Prior external reply source version changed")
        recorded = native.get("timestamp") or touch.get("timestamp")
        if recorded and instant(recorded) <= actor.cutoff:
            prior = {"id": touch["embed_id"], "version": digest(canonical(native)),
                     "subject": text(subject, 500) if subject else None, "body": text(body, 2500),
                     "recorded_at": instant(recorded).isoformat()}
    return {"contact": text(contact, 150), "account": text(account, 250), "owner": text(owner, 150),
            "opportunity": text(opportunity, 150), "stage": stage, "previous_outbound_email": prior}


def response_at_stage(output, _, *, external=False):
    response = json_reply(output)
    fields = {"body", "crm_stage", "email_type"} if external else {"body", "crm_stage"}
    expect(type(response) is dict and set(response) == fields
           and response["crm_stage"] in (TERMINAL_STAGES if external else STAGES)
           and (not external or response["email_type"] in KINDS),
           "Native correspondence returned an unsupported stage or message type")
    text(response["body"], 1500)


def validate_inbound(output, facts):
    if facts["category"] == "customer":
        response = json_reply(output)
        expect(type(response) is dict and set(response) == {"subject", "body", "email_type"}
               and response["email_type"] in KINDS, "Invalid simulated customer email")
        text(response["subject"], 500)
        text(response["body"], 1600)
    else:
        heading, separator, body = output.partition("\n---\n")
        expect(separator and heading.startswith("SUBJECT:"), "Invalid simulated vendor email")
        text(heading.removeprefix("SUBJECT:"), 500)
        text(body, 1600)


def document_incident(actor, inc, title, cause, duration, reviewer, qa, infra, timestamp):
    expect(actor.kind == "employee" and instant(timestamp) <= actor.cutoff
           and type(duration) is int and duration >= 0, "Postmortem scope or time differs from the incident")
    return {"incident_id": text(inc, 200), "title": text(title, 500), "reported_root_cause": text(cause, 2000),
            "duration_days": duration, "recorded_at": instant(timestamp).isoformat(),
            "candidate_action_owners": {"engineering": actor.name, "review": reviewer, "qa": qa, "infrastructure": infra}}


def document_design(actor, peers, conversation, topic, conf_id, expertise, timestamp):
    expect(actor.name in peers and instant(timestamp) <= actor.cutoff, "Design record is outside the actor's meeting")
    visible = []
    for index, message in enumerate(conversation):
        author, stamp = message.get("user"), message.get("ts") or message.get("timestamp")
        # The native caller can supply only an unstamped transcript excerpt.
        if author in peers and stamp and instant(stamp) <= actor.cutoff:
            record = {"author": author, "text": text(message["text"], 2000), "recorded_at": instant(stamp).isoformat()}
            visible.append({"position": index, "version": digest(canonical(record)), **record})
    return {"topic": text(topic, 500), "document_id": text(conf_id, 200), "participants": list(peers),
            "expertise": sorted(expertise), "dated_transcript": visible[:20],
            "unassessed_turns": len(conversation) - min(len(visible), 20)}


def document_topic(actor, theme, expertise):
    expect(actor.kind == "employee", "Document topic requires a current employee")
    return {"organization_theme": text(theme, 1200) if theme else None,
            "expertise": [text(item, 150) for item in expertise]}


def document_page(actor, title, conf_id, expertise, timestamp):
    expect(instant(timestamp) <= actor.cutoff, "Document task occurs after the actor cutoff")
    return {"title": text(title, 500), "document_id": text(conf_id, 200),
            "expertise": [text(item, 150) for item in expertise], "recorded_at": instant(timestamp).isoformat()}


def validate_document(output, facts):
    doc = json_reply(output)
    expect(type(doc) is dict and isinstance(doc.get("aliases"), list)
           and all(type(alias) is str and alias.strip() for alias in doc["aliases"]),
           "Native document response lacks a valid alias list")
    text(doc.get("markdown_doc"), 12000)
    if "dated_transcript" in facts:
        expect(isinstance(doc.get("new_tickets"), list) and isinstance(doc.get("self_audit"), dict),
               "Native design document lacks a Jira proposal or self-audit")


def response_batch(actor, rows):
    expect(actor.phase == "post_export", "Native NPS synthesis requires terminal export scope")
    selected = []
    for row in rows:
        detail = row.get("scoring_detail", {})
        selected.append({"id": text(row["response_id"], 200), "organization": text(row["org_name"], 200),
                         "score": row["score"], "classification": row["classification"],
                         "escalated_tickets": detail.get("escalated_tickets", 0),
                         "unresolved_tickets": detail.get("unresolved_tickets", 0),
                         "sla_breach_days": detail.get("sla_breach_days", 0)})
    return {"rows": selected}


def alert_batch(actor, rows):
    expect(actor.phase == "post_export", "Native monitor names require terminal export scope")
    return {"rows": [{"id": key, "root_cause": value.get("root_cause", "")[:120]}
                     for key, value in rows.items()]}


def export_reply(output, facts, field):
    rows = json_reply(output)
    expect(type(rows) is list and all(type(row) is dict and set(row) == {"id", field} for row in rows)
           and [row["id"] for row in rows] == [row["id"] for row in facts["rows"]],
           "Native export response changed order or record IDs")
    for row in rows:
        text(row[field], 1500)


def routes():
    email = "external_email_ingest.py:"
    confluence = "confluence_writer.py:"
    export = "post_sim_artifacts.py:"
    draft = "Return raw JSON with markdown_doc (Markdown with no main title) and aliases (string array). "
    return (
        Route(email + "302", ("self", "signal", "product_lead", "ping_time"),
              "Write one Slack message to Product. Summarize the admitted customer request, "
              "state high, medium, or low urgency, and end with a concrete ask. Stay under 80 words.",
              sales_relay, event_clock=3),
        Route(email + "380", ("self", "signal", "ticket_id", "jira_time"),
              "Write an under-80-word Jira description with the customer issue, urgency, and one acceptance criterion.",
              product_ticket, event_clock=3),
        Route(email + "605", ("hire", "days_until", "email_type"),
              "Write the scheduled offer or onboarding preparation email. Return its body only, under 120 words.",
              hr_outreach),
        Route(email + "736", ("self", "signal", "is_high", "reply_time"),
              "Acknowledge the customer email. Indicate urgency and next accountable step without claiming delivery "
              "or resolution. Return JSON with body and crm_stage (Prospecting, Value Proposition, "
              "Proposal/Price Quote, or Negotiation/Review).", customer_ack, response_at_stage, event_clock=3),
        Route(email + "916", ("self", "signal", "jira_ref", "ack_time"),
              "Acknowledge the vendor message in under 60 words. Confirm investigation and use the provided Jira "
              "reference if present. Return only the email body.", vendor_ack, event_clock=3),
        Route(email + "1099", ("source", "topic", "category", "email_type", "symptom", "liaison_name"),
              "Simulate the fictional sender's perspective using the stated topic and situation. "
              "Do not assume private company systems or commit on the liaison's behalf. For a customer return "
              "raw JSON with subject, body, and email_type (complaint, question, feature_request, "
              "positive_feedback, general_inquiry). For a vendor use SUBJECT: text, newline, --- on its own line, "
              "then the body. Use under 120 words.", external_inbound, validate_inbound),
        Route(email + "1385", ("self", "contact_name", "account_name", "owner", "prior_subject", "prior_body",
                              "current_stage", "opp_id"),
              "Reply as the named fictional outside contact. Reference the prior message only when it is present. "
              "Return JSON with body, email_type (complaint, question, feature_request, positive_feedback, "
              "general_inquiry), and crm_stage. Keep the stage unless the reply warrants a change. Stage choices "
              "are Prospecting, Value Proposition, Proposal/Price Quote, Negotiation/Review, Closed Won, Closed Lost.",
              customer_turn, lambda output, facts: response_at_stage(output, facts, external=True)),
        Route(email + "1806", ("self", "signal", "product_lead", "fyi_time"),
              "Write a Slack FYI for Product about this customer feature request. Keep it under 60 words with "
              "no urgency claim or action request.", sales_relay, event_clock=3),
        Route(confluence + "300", ("incident_id", "incident_title", "root_cause", "days_active", "eng_peer",
                                  "_qa_lead", "_infra_lead", "timestamp"),
              draft + "Include Executive Summary, Timeline, Root Cause, Impact, What Went Wrong, What Went Right, "
              "and Action Items. Preserve unresolved timeline and impact details.", document_incident,
              validate_document, event_clock=7),
        Route(confluence + "417", ("participants", "slack_transcript", "topic", "conf_id", "expertise_tokens", "timestamp"),
              draft + "Start with Problem Statement. Include one new_tickets proposal with title, assignee (the current "
              "author) and story_points. Include self_audit object with string arrays topics_in_doc, "
              "topics_outside_my_expertise, claims_i_approximated, and sections_i_left_thin. "
              "Label any decisions without a dated witness as open.", document_design, validate_document, event_clock=5),
        Route(confluence + "640", ("daily_theme", "expertise_list"),
              "Choose one specific documentation topic within your technical expertise. Use admitted versions to "
              "avoid covering the same gap. Return only a short Confluence title.", document_topic),
        Route(confluence + "690", ("title", "conf_id", "expertise_list", "timestamp"),
              draft + "Draft the named page using the admitted records and your area of expertise. "
              "Keep uncertain details open and do not invent Confluence IDs.", document_page, validate_document,
              event_clock=3),
        Route(export + "819", ("responses",),
              "Generate one simulated NPS comment for every response. Match its recorded score and outcome without "
              "inventing concrete claims. Return a JSON array with id and comment in the same order.",
              response_batch, lambda output, facts: export_reply(output, facts, "comment")),
        Route(export + "884", ("incidents",),
              "Generate one concise monitor name for each supplied incident. Return a JSON array with id and "
              "monitor_name in input order.", alert_batch, lambda output, facts: export_reply(output, facts, "monitor_name")),
    )
