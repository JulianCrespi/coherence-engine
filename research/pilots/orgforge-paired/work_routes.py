"""Scoped inputs for native Jira, PR review, and email routes."""

from datetime import datetime
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from business_runtime import Route
from native_actor import Principal, canonical, digest, is_archived_native_source, require


ZONE = ZoneInfo("America/Santiago")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,95}\Z")
TICKET_FIELDS = (
    "id", "assignee", "title", "description", "status", "dept", "dept_type", "completion_artifact",
    "created_at", "updated_at", "timestamp",
)
PR_FIELDS = (
    "pr_id", "ticket_id", "linked_ticket", "title", "description", "author", "reviewers",
    "status", "created_at", "updated_at", "comments",
)
OPP_FIELDS = ("opportunity_id", "account_name", "owner", "stage", "created_at", "updated_at")


def _id(value):
    require(type(value) is str and IDENTIFIER.fullmatch(value), "Missing native work identifier")
    return value


def _text(value, limit=1200):
    require(type(value) is str and 0 < len(value.strip()) <= limit, "Invalid native source text")
    return value.strip()


def _stamp(value):
    if type(value) is str:
        require("T" in value or " " in value, "Native record lacks its recorded time")
        value = datetime.fromisoformat(value)
    require(isinstance(value, datetime), "Native record lacks its recorded time")
    # The pinned simulator writes naive Santiago fixture times. Parse aware
    # times as supplied and never compare textual timestamps across offsets.
    return value.replace(tzinfo=ZONE) if value.utcoffset() is None else value


def _event(actor, native_actor, time):
    require(isinstance(actor, Principal) and actor.kind == "employee" and actor.name == native_actor
            and isinstance(actor.cutoff, datetime) and actor.cutoff.utcoffset() is not None,
            "Native task actor does not match its roster binding")
    stamp = _stamp(time)
    require(stamp <= actor.cutoff
            and stamp.astimezone(ZONE).date() == actor.cutoff.astimezone(ZONE).date(),
            "Native task is outside the bound actor cutoff")
    return stamp


def _source(kind, key, row, cutoff):
    fields = ("created_at", "updated_at", "timestamp")
    clock = [_stamp(row[key]) for key in fields if row.get(key) is not None]
    require(clock, "Native source has no recorded version")
    recorded = max(clock)
    require(recorded <= cutoff, "Native source is later than the task cutoff")
    version = {name: value.isoformat() if isinstance(value, datetime) else value
               for name, value in row.items()}
    return {"kind": kind, "id": _id(key), "recorded_at": recorded.isoformat(),
            "version_sha256": digest(canonical(version))}


def _project(row, keys):
    require(isinstance(row, dict), "Required native record could not be resolved")
    return {key: row[key] for key in keys if key in row}


def _one(collection, match, keys):
    return collection.find_one(match, {**dict.fromkeys(keys, 1), "_id": 0})


def _ticket(actor, identifier, row, cutoff):
    fields = _project(row, TICKET_FIELDS)
    require(fields.get("id") == _id(identifier) and fields.get("assignee") == actor.name,
            "Native ticket is not assigned to the bound employee")
    team = actor.team.removeprefix("department:")
    require(fields.get("dept") == team, "Ticket department is outside the work assignment")
    kind = fields.get("dept_type", "eng")
    completion = fields.get("completion_artifact", "slack")
    require(kind in {"eng", "non_eng"} and completion in {"email", "confluence", "slack"},
            "Unknown native ticket completion mode")
    return {"ticket_id": identifier, "department": team, "work_type": kind,
            "completion_artifact": completion, "title": _text(fields["title"], 250),
            "description": fields.get("description") and _text(fields["description"], 900),
            "status": _text(fields["status"], 40),
            "source": _source("jira", identifier, fields, cutoff)}


def _comment(row, participants, cutoff):
    if not isinstance(row, dict) or row.get("author") not in participants or not row.get("text"):
        return None
    fields = _project(row, ("author", "text", "timestamp", "created", "updated", "verdict"))
    try:
        times = [_stamp(fields[key]) for key in ("timestamp", "created", "updated") if fields.get(key)]
        if not times or max(times) > cutoff:
            return None
        text = _text(fields["text"], 1200)
    except (ValueError, TypeError, RuntimeError):
        return None
    recorded = max(times).isoformat()
    version = {name: value.isoformat() if isinstance(value, datetime) else value
               for name, value in fields.items()}
    return {"author": fields["author"], "recorded_at": recorded,
            "text": text, "version_sha256": digest(canonical(version)),
            "verdict": fields["verdict"] if fields.get("verdict") in {"approved", "changes_requested"} else None}


def _completion(actor, identifier, ticket, comment_text, cutoff):
    facts = _ticket(actor, identifier, ticket, cutoff)
    match = []
    for row in ticket.get("comments", ()):
        admitted = _comment(row, {actor.name}, cutoff)
        if (admitted and _stamp(admitted["recorded_at"]) == cutoff
                and type(comment_text) is str and admitted["text"] in {comment_text, f'"{comment_text}"'}):
            match.append(admitted)
    require(len(match) <= 1, "Ambiguous native completion comment version")
    facts["completion_evidence"] = match[0] if match else None
    return facts


def _progress(actor, assignee, ticket_id, ticket, current_actor_time_iso, task_complete_field,
              completion_artifact, activity, planned_hours):
    cutoff = _event(actor, assignee, current_actor_time_iso)
    facts = _ticket(actor, ticket_id, ticket, cutoff)
    expected = "is_task_complete" if facts["work_type"] == "non_eng" else "is_code_complete"
    require(expected == task_complete_field and facts["completion_artifact"] == completion_artifact,
            "Native completion flag is outside the bound ticket")
    require(activity == "ticket_progress" and type(planned_hours) in {int, float} and 0 < planned_hours <= 8,
            "Invalid planned Jira work")
    facts.update(completion_flag=expected, planned_hours=planned_hours)
    return facts


def _pr_facts(pr, cutoff):
    fields = _project(pr, PR_FIELDS)
    number = _id(fields["pr_id"])
    linked = _id(fields.get("linked_ticket") or fields.get("ticket_id"))
    author = _text(fields["author"], 80)
    reviewers = fields.get("reviewers")
    require(isinstance(reviewers, list) and reviewers and all(
        isinstance(name, str) and name.strip() and name != author for name in reviewers)
        and len(reviewers) == len(set(reviewers)), "Native PR reviewers are unresolved")
    scoped_comments = [comment for row in fields.pop("comments", ()) if (
        comment := _comment(row, {author, *reviewers}, cutoff)) is not None]
    return {"pr_id": number, "ticket_id": linked, "author": author, "reviewers": reviewers,
            "title": _text(fields["title"], 250),
            "description": fields.get("description") and _text(fields["description"], 1200),
            "status": _text(fields["status"], 40), "source": _source("pull_request", number, fields, cutoff)}, scoped_comments


def _review(actor, reviewer, pr, current_actor_time):
    cutoff = _event(actor, reviewer, current_actor_time)
    facts, comments = _pr_facts(pr, cutoff)
    require(reviewer in facts["reviewers"] and facts["author"] != reviewer and facts["status"] == "open",
            "Native PR does not grant review to this employee")
    facts.update(review_round=len(comments) + 1, previous_reviews=comments[-6:])
    return facts


def _internal_email(actor, assignee, ticket_id, ticket, lead, dept, comment_text, timestamp):
    cutoff = _event(actor, assignee, timestamp)
    facts = _completion(actor, ticket_id, ticket, comment_text, cutoff)
    require(dept == facts["department"] and facts["work_type"] == "non_eng",
            "Internal completion email is outside the ticket department")
    facts["recipient"] = _text(lead, 80)
    return facts


def _sales(actor, assignee, ticket_id, ticket, comment_text, timestamp,
           opportunity_id, account_name, contact_name, opportunities):
    cutoff = _event(actor, assignee, timestamp)
    require(actor.team == "department:Sales_Marketing", "Native salesperson does not own the team route")
    # The native selector can fall back to another owner's deal. Only the
    # independent, exact ID + owner + account lookup can authorize context.
    opportunity_id = _id(opportunity_id)
    account = _text(account_name, 100)
    match = {"opportunity_id": opportunity_id, "owner": actor.name, "account_name": account}
    row = _project(_one(opportunities, match, OPP_FIELDS), OPP_FIELDS)
    require(all(row.get(key) == value for key, value in match.items()),
            "Native opportunity is outside the employee assignment")
    stage = _text(row["stage"], 60)
    require(stage not in {"Closed Won", "Closed Lost"}, "Native opportunity is not open")
    identifier = _id(ticket_id)
    if identifier == f"OUTREACH-{actor.day}-{actor.name.split()[0].lower()}":
        # This native trigger is an assigned outreach, not Jira evidence of
        # completed work. Its only business witness is the exact opportunity.
        require(ticket.get("id") == identifier, "Synthetic outreach identity is invalid")
        facts = {"ticket_id": identifier, "work_type": "proactive_outreach", "completion_evidence": None}
    else:
        facts = _completion(actor, identifier, ticket, comment_text, cutoff)
    facts.update(
        account=account, recipient=_text(contact_name, 100), opportunity_stage=stage,
        opportunity=_source("salesforce_opportunity", opportunity_id, row, cutoff),
    )
    return facts


def _reply(actor, author, reviewer, pr_id, review_text, timestamp, prs):
    cutoff = _event(actor, author, timestamp)
    pr_id = _id(pr_id)
    row = _one(prs, {"pr_id": pr_id, "author": actor.name}, PR_FIELDS)
    facts, comments = _pr_facts(row, cutoff)
    require(facts["pr_id"] == pr_id and facts["author"] == actor.name and reviewer in facts["reviewers"],
            "Native PR reply is outside the conversation assignment")
    exact = [comment for comment in comments if comment["author"] == reviewer
             and _stamp(comment["recorded_at"]) == cutoff and comment["text"] == review_text]
    require(len(exact) == 1, "No unique scoped native review comment at reply time")
    facts.update(reviewer=reviewer, review=exact[0])
    return facts


def _create_pr(actor, author, ticket_id, title, timestamp, reviewers, pr_id, tickets):
    cutoff = _event(actor, author, timestamp)
    row = _one(tickets, {"id": _id(ticket_id), "assignee": actor.name}, TICKET_FIELDS)
    facts = _ticket(actor, ticket_id, row, cutoff)
    require(facts["work_type"] == "eng" and isinstance(reviewers, list) and reviewers
            and len(reviewers) == len(set(reviewers)) and actor.name not in reviewers,
            "Native PR requires engineering work and distinct reviewers")
    facts.update(pr_id=_id(pr_id), proposed_title=_text(title, 250),
                 reviewers=[_text(name, 80) for name in reviewers])
    return facts


def _json_object(output, keys):
    result = json.loads(output)
    if type(result) is not dict or result.keys() != set(keys):
        raise ValueError("Native response uses an invalid JSON contract")
    return result


def _valid_string(text, limit):
    return type(text) is str and 0 < len(text.strip()) <= limit


def _progress_output(output, facts):
    flag = facts["completion_flag"]
    result = _json_object(output, {"comment", flag})
    if not _valid_string(result["comment"], 1400) or type(result[flag]) is not bool:
        raise ValueError("Native Jira progress requires a comment and its exact boolean completion field")


def _review_output(output, _facts):
    row = _json_object(output, {"comment", "verdict"})
    if not _valid_string(row["comment"], 1400) or row["verdict"] not in ("approved", "changes_requested"):
        raise ValueError("Native PR review requires an explicit valid verdict")


def _plain_output(output, _facts):
    if not _valid_string(output, 1400) or "\n" in output.strip() or output.lstrip().startswith(("{", "[", "```")):
        raise ValueError("Native review requires one plain comment")


def _internal_output(output, facts):
    row = _json_object(output, {"subject", "body"})
    if (not _valid_string(row["subject"], 200) or "\n" in row["subject"] or "\r" in row["subject"]
            or facts["ticket_id"] not in row["subject"] or not _valid_string(row["body"], 2400)):
        raise ValueError("Native completion email requires the exact ticket in its subject")


def _sales_output(output, facts):
    row = _json_object(output, {"subject", "body"})
    if (not _valid_string(row["subject"], 200) or "\n" in row["subject"] or "\r" in row["subject"]
            or not _valid_string(row["body"], 2600)
            or facts["ticket_id"].casefold() in (row["subject"] + row["body"]).casefold()):
        raise ValueError("Native external email requires clean headers and scoped customer prose")


def _reply_output(output, facts):
    _plain_output(output, facts)
    if not output.startswith(facts["author"] + ": ") or not output.split(": ", 1)[1].strip():
        raise ValueError("Native reply requires the exact registered author prefix")


def _pr_output(output, _facts):
    output = output.strip()
    sections = [line.strip() for line in output.splitlines() if line.lstrip().startswith("#")]
    if (sections != ["## What Changed", "## Why"] or not output.strip().startswith(sections[0])
            or len(output.split()) > 100):
        raise ValueError("Native PR description requires its two exact Markdown sections")
    changed, why = output.split("## Why", 1)
    if not changed.removeprefix("## What Changed").strip() or not why.strip():
        raise ValueError("Native PR description requires scoped text in both sections")


def routes():
    return (
        Route("normal_day.py:346", ("assignee", "ticket_id", "ticket", "current_actor_time_iso",
              "task_complete_field", "completion_artifact", "item.activity_type", "item.estimated_hrs"),
              "Write a Jira progress comment in one to three sentences on the assigned ticket alone. "
              "Separate intended work from verified completion. For nonengineering work, omit code "
              "and use the specified completion artifact. Return one JSON object with keys "
              "comment and the exact boolean completion_flag named in the task facts.",
              _progress, _progress_output, event_clock=3),
        Route("normal_day.py:946", ("reviewer", "pr", "current_actor_time"),
              "Review this assigned PR in one to three sentences. For round one scrutinize correctness, "
              "safety, and design. In later rounds focus on concrete unresolved issues. Use the available "
              "history. Return one JSON object with comment and verdict. Verdict must be approved or "
              "changes_requested. When evidence is insufficient, say what must be checked.",
              _review, _review_output, event_clock=2),
        Route("normal_day.py:1241", ("reviewer", "pr", "current_actor_time"),
              "Write one plain incident PR review comment of one to three sentences. Focus on "
              "correctness, regressions, and an edge case or precise question. Use witnessed "
              "facts and identify an unresolved check when needed. Return only the comment.",
              _review, _plain_output, event_clock=2),
        Route("normal_day.py:2361", ("assignee", "ticket_id", "ticket", "lead", "dept", "comment_text", "timestamp"),
              "Write an internal update to the department lead. Include the ticket ID in the subject. "
              "Use two to three accessible sentences, and sign the message using the bound name. "
              "If completion evidence is absent, say what remains to verify. Return only a JSON "
              "object with subject and body.", _internal_email, _internal_output, event_clock=6),
        Route("normal_day.py:2508", ("assignee", "ticket_id", "ticket", "comment_text", "timestamp",
              "opportunity_id", "account_name", "contact_name", "self._crm._sf_o"),
              "Write a short professional message to the scoped customer. Avoid internal identifiers and tools. "
              "Use three to five sentences and sign with the bound name and title. Describe only supported "
              "work or an open question. Leave price, approval, timelines and contract terms unresolved unless "
              "authorized evidence supplies them. Return only a JSON object with subject and body.",
              _sales, _sales_output, event_clock=4),
        Route("normal_day.py:2794", ("author", "reviewer", "pr_id", "review_text", "timestamp", "self._mem._prs"),
              "Reply to the exact recorded review comment in one or two sentences. Answer the question or "
              "identify the uncertainty. Return one line with the bound author's name, a colon, and "
              "the reply. Do not add an introductory label.", _reply, _reply_output, event_clock=4),
        Route("flow.py:472", ("author", "ticket_id", "title", "timestamp", "reviewers", "pr_id", "self._mem._jira"),
              "Write a Markdown PR description under 100 words using the assigned ticket and witnessed work. "
              "Use exactly two headings, ## What Changed and ## Why, with one or two sentences under "
              "each. Preserve uncertainty when the source lacks implementation or effect evidence.",
              _create_pr, _pr_output, event_clock=3),
    )


def repair_staged(src):
    """Repair native selectors only after actor and business overlay staging."""
    root = Path(src).resolve()
    require(root.name == "src" and not is_archived_native_source(root),
            "Work repair requires an isolated staged native tree")
    path = root / "normal_day.py"
    source = path.read_text(encoding="utf-8")
    require("_paired_site='normal_day.py:946'" in source, "Work repair requires the staged actor overlay")
    replacements = (
        (
            "        pr = self._find_pr(pr_id) or self._find_reviewable_pr(reviewer)\n"
            "        if not pr:\n",
            "        review_cutoff = self._clock.now(reviewer).isoformat()\n"
            "        pr = self._find_pr(pr_id, timestamp=review_cutoff) if pr_id else self._find_reviewable_pr(reviewer)\n"
            "        if not pr or pr.get('status') != 'open' or reviewer not in pr.get('reviewers', ()):\n",
        ),
        ("            author, hours=item.estimated_hrs\n", "            reviewer, hours=item.estimated_hrs\n"),
        (
            "        prs = self._mem.get_reviewable_prs_for(reviewer)\n",
            "        prs = list(self._mem._prs.find({\n"
            "            'reviewers': reviewer, 'status': 'open',\n"
            "            'created_at': {'$lte': self._clock.now(reviewer).isoformat()},\n"
            "        }, {'_id': 0}))\n",
        ),
        (
            "            opp = self._crm.get_best_open_opportunity(owner=assignee)\n"
            "            if opp:\n",
            "            opp = self._crm.get_best_open_opportunity(owner=assignee)\n"
            "            if opp and opp.get('owner') == assignee:\n",
        ),
        (
            "        stage = opportunity_id and self._crm._sf_o.find_one(\n"
            "            {\"opportunity_id\": opportunity_id}, {\"stage\": 1, \"_id\": 0}\n"
            "        )\n",
            "        stage = opportunity_id and self._crm._sf_o.find_one(\n"
            "            {'opportunity_id': opportunity_id, 'owner': assignee, 'account_name': account_name,\n"
            "             'updated_at': {'$lte': timestamp}, 'stage': {'$nin': ['Closed Won', 'Closed Lost']}},\n"
            "            {'stage': 1, '_id': 0},\n"
            "        )\n"
            "        if not stage:\n"
            "            if ticket_id.startswith(f'OUTREACH-{self._state.day}-'):\n"
            "                return None\n"
            "            return self._emit_completion_email(assignee, ticket, comment_text, date_str, timestamp)\n",
        ),
        (
            "            account_name = opp.get(\"account_name\", \"\")\n"
            "            if account_name in already_touched:\n",
            "            if opp.get('owner') != sender:\n"
            "                continue\n"
            "            account_name = opp.get(\"account_name\", \"\")\n"
            "            if account_name in already_touched:\n",
        ),
    )
    for before, after in replacements:
        require(source.count(before) == 1, "Staged native selector differs from the reviewed boundary")
        source = source.replace(before, after, 1)
    compile(source, str(path), "exec")
    temporary = path.with_suffix(".work-repair-tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        stream.write(source)
    temporary.replace(path)
    return {"normal_day.py": digest(source.encode())}
