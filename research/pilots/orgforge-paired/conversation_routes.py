"""Project native conversations and preserve their attribution limits."""

from business_runtime import Route
from native_actor import canonical, digest
from records_routes import expect, instant, json_reply, text


def roster_voices(handler, names):
    duty = {name for team in handler._org_chart.values() for name in team}
    expect(all(name in duty for name in names), "Native conversation includes an employee outside the live roster")
    personas = getattr(handler, "_live_personas", handler._config.get("personas", {}))
    return {name: {key: text(value, 500) for key, value in personas.get(name, {}).items()
                   if key in {"role", "style", "social_role"} and type(value) is str and value.strip()}
            for name in dict.fromkeys(names)}


def repair_staged(src):
    """Keep native agenda and conversation selection on the current lifecycle roster."""
    path = src / "normal_day.py"
    source = path.read_text(encoding="utf-8")
    expect("_paired_site=" in source and not path.is_symlink(), "Roster repair requires staged native source")
    anchor = "        self._lifecycle = lifecycle\n"
    expect(source.count(anchor) == 1, "Native conversation roster anchor changed")
    source = source.replace(anchor, anchor +
        "        if lifecycle is not None:\n"
        "            self._org_chart = lifecycle._org_chart\n"
        "            self._all_names = lifecycle._all_names\n"
        "            self._live_personas = lifecycle._personas\n", 1)
    neighbors = "        edges = self._graph[target_actor]\n"
    expect(source.count(neighbors) == 1, "Native watercooler neighbor selector changed")
    source = source.replace(neighbors,
        "        if target_actor not in self._all_names:\n"
        "            return\n"
        "        edges = {name: tie for name, tie in self._graph[target_actor].items()\n"
        "                 if name in self._all_names}\n", 1)
    compile(source, str(path), "exec")
    target = path.with_suffix(".roster-tmp")
    with target.open("x", encoding="utf-8") as stream:
        stream.write(source)
    target.replace(path)


def peer_turn(actor, handler, previous, speakers, index, final, meeting, topic):
    expect(type(index) is int and speakers[index] == actor.name and instant(meeting) <= actor.cutoff,
           "Native peer discussion does not match its assigned turn")
    people = roster_voices(handler, speakers)
    prior = None
    if index:
        expect(previous is not None and previous.output is not None,
               "Peer turn has no completed independent predecessor")
        author = speakers[index - 1]
        output = text(previous.output.raw, 2400)
        prior = {"author": author, "version": digest(canonical({"author": author, "output": output})), "text": output}
    return {"subject": topic, "voices": people, "turn": index + 1, "final": final,
            "meeting": instant(meeting).isoformat(), "prior_turn": prior, "speaker": actor.name}


def peer_reply(output, scope):
    if scope["final"]:
        row = json_reply(output)
        expect(type(row) is dict and {"message", "summary"} <= set(row), "Final native turn lacks its summary")
        text(row["message"], 2000)
        summary = row["summary"]
        expect(type(summary) is str or isinstance(summary, dict), "Native turn summary has an unsupported form")
    else:
        raw = text(output, 2000)
        expect(raw.startswith(scope["speaker"] + ":"), "Native peer named a different speaker")


def generated(actor, handler, speakers, topic, event, **detail):
    expect(actor.kind == "service" and type(speakers) in {tuple, list}
           and 1 <= len(speakers) <= 30 and instant(event) <= actor.cutoff,
           "Synthetic conversation is outside its designated service or cutoff")
    return {"scheduled_speakers": list(speakers), "voices": roster_voices(handler, speakers),
            "topic": text(topic, 1800), "scheduled_at": instant(event).isoformat(), **detail}


def async_prompt(actor, handler, speakers, topic, meeting, ticket):
    source = None
    if ticket:
        row = handler._mem.get_ticket(ticket, as_of_time=instant(meeting).replace(tzinfo=None).isoformat())
        if row and row.get("created_at") and instant(row["created_at"]) <= actor.cutoff:
            source = {"id": ticket, "title": row["title"], "status": row.get("status"),
                      "version": digest(canonical({key: row[key] for key in ("title", "created_at")
                                                   if key in row}))}
    return generated(actor, handler, speakers, topic, meeting, ticket=source)


def collision_prompt(actor, handler, speakers, event, meeting, tension):
    expect(tension in {"high", "medium", "low"}, "Native collision has an unreviewed tension")
    return generated(actor, handler, speakers, event.rationale, meeting, tension=tension)


def blocker_prompt(actor, handler, asker, collaborator, ticket, title, blocker, timestamp):
    return generated(actor, handler, [asker, collaborator], title, timestamp, ticket_id=text(ticket, 200),
                     reported_blocker=text(blocker, 1800))


def watercooler_topic(actor, handler, people, interests, stress, weight, hour):
    expect(actor.kind == "service" and 0 <= hour < 24, "Native social observation has an invalid clock")
    return {"participants": roster_voices(handler, people),
            "interests": [text(value, 300) for value in dict.fromkeys(interests)],
            "stress_average": stress, "closeness": weight, "hour": hour}


def watercooler_turns(actor, handler, people, topic, time):
    sequence = [people[index % len(people)] for index in range(len(people) + 1)]
    return generated(actor, handler, sequence, topic, time)


def analyze_thread(actor, handler, messages, topic, asker, thread_id, ticket, event_time):
    expect(actor.kind == "service" and instant(event_time) <= actor.cutoff,
           "Native thread classification requires the service and its final recorded turn")
    witnessed = []
    for message in messages:
        at = message.get("ts")
        if at and instant(at) <= actor.cutoff:
            row = {"author": text(message["user"], 150), "message": text(message["text"], 2000),
                   "recorded_at": instant(at).isoformat()}
            witnessed.append({**row, "version": digest(canonical(row))})
    roster_voices(handler, [asker, *(row["author"] for row in witnessed)])
    return {"thread_id": text(thread_id, 200), "ticket_id": ticket, "opened_by": asker,
            "topic": text(topic, 500), "dated_turns": witnessed, "unavailable_turns": len(messages) - len(witnessed)}


def gap_reply(output, facts):
    response = json_reply(output)
    expect(type(response) is dict and set(response) == {"outcome", "gap_domain", "evidence"}
           and response["outcome"] in {"resolved", "uncertain", "unresolved", "escalated"},
           "Invalid native thread assessment")
    if response["outcome"] == "resolved":
        expect(facts["dated_turns"] and not facts["unavailable_turns"],
               "Incomplete thread cannot establish a resolution")
    text(response["evidence"], 2000)


def design_turns(actor, handler, speakers, topic, at):
    return generated(actor, handler, speakers, topic, at)


def design_meeting(actor, handler, initiator, participants, topic, at):
    expect(initiator in participants, "Native meeting host is outside the participants")
    return generated(actor, handler, [initiator, *[name for name in participants if name != initiator]],
                     topic, at, host=initiator)


def object_schema(fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def turn_keys(facts):
    return [f"turn_{index}" for index in range(1, len(facts["scheduled_speakers"]) + 1)]


def turn_schema(facts):
    return object_schema({key: {"type": "string", "description": f"Message for {speaker}, up to 1,800 characters."}
                          for key, speaker in zip(turn_keys(facts), facts["scheduled_speakers"], strict=True)})


def simulated_turns(output, facts):
    reply = json_reply(output)
    keys = turn_keys(facts)
    expect(type(reply) is dict and set(reply) == set(keys), "Synthetic dialogue omitted or added an assigned turn")
    rows = [{"speaker": speaker, "message": text(reply[key], 1800)}
            for key, speaker in zip(keys, facts["scheduled_speakers"], strict=True)]
    return canonical(rows).decode()


def meeting_schema(facts):
    attendees = list(dict.fromkeys(facts["scheduled_speakers"]))
    message = {"type": "string", "description": "One spoken turn, up to 1,800 characters."}
    return object_schema({
        "opening": {**message, "description": f"Opening words spoken by {facts['host']}."},
        "discussion": {"type": "array", "items": object_schema(
            {"speaker": {"type": "string", "enum": attendees}, "message": message})},
        "closing": {**message, "description": f"Closing words spoken by {facts['host']}."},
    })


def meeting_turns(output, facts):
    reply = json_reply(output)
    expect(type(reply) is dict and set(reply) == {"opening", "discussion", "closing"}
           and type(reply["discussion"]) is list and 0 <= len(reply["discussion"]) <= 38,
           "Invalid synthetic meeting turns")
    host = facts["host"]
    rows = [{"speaker": host, "message": text(reply["opening"], 1800)}]
    for row in reply["discussion"]:
        expect(type(row) is dict and set(row) == {"speaker", "message"}
               and row["speaker"] in facts["scheduled_speakers"], "Synthetic meeting included a non-attendee")
        rows.append({"speaker": row["speaker"], "message": text(row["message"], 1800)})
    rows.append({"speaker": host, "message": text(reply["closing"], 1800)})
    return canonical(rows).decode()


def routes():
    native = "normal_day.py:"
    next_turn = "Write only your next turn in this private conversation. Use your role and exact predecessor. "
    final = "If this is the final turn, return JSON with message and summary. Otherwise return Speaker: message."
    synthetic = ("This is a service-generated simulated record. Write only the message for each assigned turn. "
                 "The first scheduled speaker gets turn_1, and each position gets its corresponding field. ")
    return (
        Route(native + "1404", ("self", "prev_task", "turn_speakers", "i", "is_last", "meeting_time_iso", "'one-on-one'"),
              next_turn + "Discuss a credible workload, sprint decision, or work question. " + final,
              peer_turn, peer_reply, event_clock=5),
        Route(native + "1596", ("self", "turn_speakers", "ticket_title", "meeting_time_iso", "ticket_id"),
              synthetic + "Open with the actual blocker or question. Colleagues can answer, ask for clarification, "
              "or suggest a dated follow-up. Keep unresolved details open.", async_prompt, simulated_turns,
              event_clock=3, output_schema=turn_schema),
        Route(native + "1949", ("self", "prev_task", "speakers", "i", "is_last", "meeting_time_iso", "'mentoring'"),
              next_turn + "Give specific guidance or ask a genuine follow-up in the mentor or mentee role. " + final,
              peer_turn, peer_reply, event_clock=5),
        Route(native + "2138", ("self", "turn_speakers", "event", "thread_start_iso", "tension"),
              synthetic + "Represent a cross-team exchange with the given tension. Let it resolve or remain open.",
              collision_prompt, simulated_turns, event_clock=3, output_schema=turn_schema),
        Route(native + "2236", ("self", "asker", "collaborator", "ticket_id", "ticket_title", "blocker_text", "timestamp"),
              synthetic + "The asker raises the named blocker. The collaborator answers, asks, or routes it.",
              blocker_prompt, simulated_turns, event_clock=6, output_schema=turn_schema),
        Route(native + "2986", ("self", "participants", "participant_interests", "stress_avg", "edge_weight", "hour"),
              "Return one natural short topic for the coworkers' break. Use the time, shared interests and mood.",
              watercooler_topic),
        Route(native + "3019", ("self", "participants", "topic", "thread_start_iso"),
              synthetic + "Keep the short exchange casual and outside work.", watercooler_turns, simulated_turns,
              event_clock=3, output_schema=turn_schema),
        Route(native + "3127", ("self", "messages", "topic", "asker", "thread_id", "ticket_id", 'messages[-1]["ts"]'),
              "Classify the visible dated conversation. Return JSON with outcome (resolved, uncertain, unresolved, "
              "or escalated), gap_domain (empty only when resolved), and one evidence sentence. Missing or future "
              "turns leave the case open.", analyze_thread, gap_reply, event_clock=6),
        Route(native + "3346", ("self", "turn_speakers", "topic", "meeting_time_iso"),
              synthetic + "The initiator frames the technical problem. Others propose or challenge trade-offs.",
              design_turns, simulated_turns, event_clock=3, output_schema=turn_schema),
        Route(native + "3425", ("self", "initiator", "participants", "topic", "meeting_time_iso"),
              "Write a synthetic technical meeting with up to eight discussion turns. Use work_state.host "
              "for the opening and closing words. Use only scheduled speakers for the intervening discussion. "
              "Reach a decision or state an unresolved premise and next action.",
              design_meeting, meeting_turns, event_clock=4, output_schema=meeting_schema),
    )
