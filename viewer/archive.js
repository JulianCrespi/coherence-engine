// Daily excerpts from the published four-week OrgForge corpus.
// Check provenance with docs/hackathon-review/verify_organization_archive.py.
(() => {
  const records = [
    {"title": "Can Sales call this reading current?", "stamp": "2026-11-02T15:14:00", "author": "Teo", "department": "Sales_Marketing", "record": "Slack #sales_marketing", "path": "slack/channels/sales_marketing/2026-11-02.json", "quote": "Can I call it current if it just landed, or does it still have to meet Flint Pier’s data-age clause?"},
    {"title": "A customer asks for an overnight exception report", "stamp": "2026-11-03T15:09:20.926418", "author": "Teo", "department": "Sales_Marketing", "record": "Outbound email", "path": "emails/outbound/2026-11-03/teo.eml", "quote": "Thanks for asking about a daily email that shows which cold rooms went out of range overnight, when each excursion started, and how long it lasted."},
    {"title": "A sensor’s clock can reset during an outage", "stamp": "2026-11-04T16:41:54.110236", "author": "Bram", "department": "Engineering_Mobile", "record": "Slack #engineering_mobile", "path": "slack/channels/engineering_mobile/2026-11-04.json", "quote": "A probe can also reset its clock and repeat a sequence number. I'd leave age unknown until we can trust the clock again, and check dedup against the boot ID where the device sends one."},
    {"title": "A delayed sample can look brand new", "stamp": "2026-11-05T16:07:05", "author": "Bram", "department": "Engineering_Mobile", "record": "Zoom meeting", "path": "zoom/2026-11-05/zoom_2026-11-05_40a73313.md", "quote": "The link drops, the sensor keeps logging, and an old sample arrives as soon as the link comes back. If we use delivery time for age, that sample looks brand new."},
    {"title": "Code review asks for both timestamps", "stamp": "2026-11-06T15:17:27", "author": "Bram", "department": "Engineering_Mobile", "record": "Git review PR-100", "path": "git/prs/PR-100.json", "quote": "The trace needs one buffered reading with both its device time and delivery time. Without that pair, we can’t check whether the console shows an old reading as current when it arrives after reconnect."},
    {"title": "Flint Pier sees old readings marked current", "stamp": "2026-11-09T12:26:00", "author": "Imani", "department": "Engineering_Backend", "record": "Slack #incidents", "path": "slack/channels/incidents/2026-11-09.json", "quote": "Buffered Tideglass readings appeared current after reconnection even though they exceeded Flint Pier’s contractual freshness limit."},
    {"title": "Engineering traces the error to the replay clock", "stamp": "2026-11-10T09:27:39", "author": "Imani", "department": "Engineering_Backend", "record": "Jira ENG-110", "path": "jira/ENG-110.json", "quote": "I traced both timestamps through ingestion and updated the replay mapping so data age uses the original device timestamp while delivery time stays in its own field."},
    {"title": "Design makes the stale label concrete", "stamp": "2026-11-11T11:15:42", "author": "Miro", "department": "Design", "record": "Jira DES-100", "path": "jira/DES-100.json", "quote": "when HarborQueue delivers a buffered Tideglass reading at 10:06 with a device time of 10:00, the operator sees “Stale” beside both times and a data age of 6 minutes against a 5-minute account cutoff."},
    {"title": "What if the device timestamp is missing?", "stamp": "2026-11-12T13:51:44", "author": "Jules", "department": "Engineering_Backend", "record": "Git review PR-101", "path": "git/prs/PR-101.json", "quote": "Can you confirm that a replayed reading with a missing or invalid device timestamp shows unknown age and never falls back to HarborQueue delivery time?"},
    {"title": "Product defines what “current” means in a CSV", "stamp": "2026-11-13T16:17:00", "author": "Lian", "department": "Product", "record": "Zoom meeting", "path": "zoom/2026-11-13/zoom_2026-11-13_48d59188.md", "quote": "Export time for the pilot flag. If someone pulls a CSV at noon, 'current' should mean current when we generated that CSV."},
    {"title": "Validation follows the reading it checked", "stamp": "2026-11-16T13:36:00", "author": "Imani", "department": "Engineering_Backend", "record": "Zoom meeting", "path": "zoom/2026-11-16/zoom_2026-11-16_fd42d15d.md", "quote": "Validation belongs to the reading it checked. If the console selects a newer reading and its validation is pending, it shows pending and leaves the current badge off."},
    {"title": "The pilot gets a second reason to pause", "stamp": "2026-11-17T11:49:00", "author": "Lian", "department": "Product", "record": "Zoom meeting", "path": "zoom/2026-11-17/zoom_2026-11-17_efe3cdad.md", "quote": "I'd also hold if a replayed reading replaces a newer one as the latest reading. That can happen even when both readings are within the age limit."},
    {"title": "A queue receipt proves when the reading arrived", "stamp": "2026-11-18T16:15:38", "author": "Inez", "department": "HR_Ops", "record": "Zoom meeting", "path": "zoom/2026-11-18/zoom_2026-11-18_0c039136.md", "quote": "Device time, if we can trust it. HarborQueue can confirm when we received the reading, but that receipt can't tell us when the sensor took it."},
    {"title": "A reviewer asks about an offline edge case", "stamp": "2026-11-19T15:04:35", "author": "Imani", "department": "Engineering_Backend", "record": "Git review PR-102", "path": "git/prs/PR-102.json", "quote": "What timestamp does the guard compare when an offline receipt has no device timestamp, and can we verify that a later HarborQueue delivery time can’t make that reading appear current again?"},
    {"title": "Sora walks Talia through a clock reset", "stamp": "2026-11-20T14:30:00", "author": "Sora", "department": "Engineering_Mobile", "record": "Slack DM", "path": "slack/channels/dm_sora_talia/2026-11-20.json", "quote": "In the reconnect checks, I’d look for evidence of when the clock reset and when it synced to a trusted time source, then use the sample sequence to place the reading on either side of that sync."},
    {"title": "QA asks to see the operator’s screen", "stamp": "2026-11-23T13:36:31", "author": "Mina", "department": "QA_Support", "record": "Zoom meeting", "path": "zoom/2026-11-23/zoom_2026-11-23_4225e2c3.md", "quote": "Can we capture what the operator actually sees alongside the ingestion trace? A backend check alone won't tell me whether the age on screen belongs to the reading on screen."},
    {"title": "A replay test gets an exact expected result", "stamp": "2026-11-24T13:43:28", "author": "Jules", "department": "Engineering_Backend", "record": "Zoom meeting", "path": "zoom/2026-11-24/zoom_2026-11-24_524da336.md", "quote": "Device time 09:00, delivery time 09:20, age 21 minutes at 09:21. I’ll use a device with a known clock for that run."},
    {"title": "Teo sends the Orchard Span handoff", "stamp": "2026-11-25T00:51:34", "author": "Teo", "department": "Sales_Marketing", "record": "Outbound email", "path": "emails/outbound/2026-11-24/teo_to_orchard_span_produce_SALES-108.eml", "quote": "I’ll verify when replayed readings qualify for the “Current” label under your agreement, including whether readings right at the data-age cutoff qualify."},
    {"title": "A reviewer asks for a regression test", "stamp": "2026-11-26T09:59:09", "author": "Imani", "department": "Engineering_Backend", "record": "Git review PR-103", "path": "git/prs/PR-103.json", "quote": "I don’t see a regression test that verifies the console still shows the reading’s actual age after replay."},
    {"title": "Inez takes temporary escalation coverage", "stamp": "2026-11-27T17:02:44.555252", "author": "Inez", "department": "HR_Ops", "record": "Slack DM", "path": "slack/channels/dm_inez_talia/2026-11-27.json", "quote": "I’ll coordinate Flint Pier operator escalations starting today, Day 20, until the Day 10 freshness check is complete and the incoming owner’s effective date is confirmed."}
  ];

  const archive = document.getElementById("organization-archive");
  const days = archive.querySelector(".org-days");
  const source = archive.querySelector(".org-source");
  const calendarFormat = new Intl.DateTimeFormat("en", {
    weekday: "long", month: "long", day: "numeric", timeZone: "UTC",
  });
  const departments = {
    Engineering_Backend: "Backend Engineering", Engineering_Mobile: "Mobile Engineering",
    Sales_Marketing: "Sales & Marketing", HR_Ops: "HR & Operations", QA_Support: "QA & Support",
  };

  function calendarDate(record) {
    return new Date(record.stamp.slice(0, 10) + "T12:00:00Z");
  }

  const roster = archive.querySelector(".org-roster");
  const rosterStatus = archive.querySelector(".org-roster-status");
  const retry = archive.querySelector(".org-retry");
  let selectedDay = 0;
  let lookup;

  async function loadAssignment(index) {
    lookup?.abort();
    const controller = new AbortController();
    lookup = controller;
    const record = records[index];
    roster.hidden = true;
    roster.replaceChildren();
    retry.hidden = true;
    rosterStatus.textContent = "Reading the assignment from Relate…";
    try {
      const response = await fetch("/api/organization-roster?day=" + (index + 1), {
        signal: controller.signal, cache: "no-store",
      });
      if (!response.ok) throw new Error("Roster lookup failed");
      const result = await response.json();
      if (controller.signal.aborted) return;
      if (result.owner !== record.author || result.day !== index + 1 ||
          result.date !== record.stamp.slice(0, 10) || result.team_id !== "department:" + record.department ||
          ![result.agent_id, result.role, result.assignment_id].every(value => typeof value === "string" && value)) {
        throw new Error("The returned assignment does not match the selected record");
      }
      const fields = [
        ["Assigned agent", result.agent_id, "org-agent"],
        ["Owner and active role", result.owner + " · " + result.role, "org-role"],
      ];
      for (const [label, value, className] of fields) {
        const item = document.createElement("div");
        const term = document.createElement("dt");
        const detail = document.createElement("dd");
        term.textContent = label;
        detail.className = className;
        detail.textContent = value;
        item.append(term, detail);
        roster.append(item);
      }
      rosterStatus.textContent = "Relate assignment for day " + result.day;
      roster.hidden = false;
      source.querySelector("code").textContent += "\n" + result.assignment_id;
    } catch (error) {
      if (controller.signal.aborted) return;
      rosterStatus.textContent = "Relate could not read this day’s assignment.";
      retry.hidden = false;
    }
  }

  function showDay(index) {
    selectedDay = index;
    const from = window.location.hash.match(/\/from\/([1-5])$/);
    history.replaceState(null, "", "#daybook/" + (index + 1) + (from ? from[0] : ""));
    const record = records[index];
    const dateLabel = calendarFormat.format(calendarDate(record));
    archive.querySelector(".org-day-date").textContent = "Day " + (index + 1) + " of 20 · " + dateLabel;
    archive.querySelector(".org-day-title").textContent = record.title;
    archive.querySelector(".org-byline").textContent =
      record.author + " (" + (departments[record.department] || record.department) + ") · " + record.record;
    archive.querySelector(".org-quote").textContent = "“" + record.quote + "”";
    source.open = false;
    source.querySelector("code").textContent = "corpus/" + record.path + " · " + record.stamp;
    loadAssignment(index);
    for (const [i, button] of [...days.children].entries()) {
      button.setAttribute("aria-pressed", String(i === index));
      button.tabIndex = i === index ? 0 : -1;
    }
  }

  records.forEach((record, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = String(calendarDate(record).getUTCDate());
    button.setAttribute("aria-label", "Day " + (index + 1) + ", " + calendarFormat.format(calendarDate(record)));
    button.addEventListener("click", () => showDay(index));
    days.append(button);
  });
  days.addEventListener("keydown", event => {
    const index = [...days.children].indexOf(event.target);
    if (index < 0) return;
    const destinations = {
      ArrowLeft: index - 1, ArrowRight: index + 1, ArrowUp: index - 5, ArrowDown: index + 5,
      Home: 0, End: records.length - 1,
    };
    if (!Object.hasOwn(destinations, event.key)) return;
    event.preventDefault();
    const nextIndex = Math.max(0, Math.min(records.length - 1, destinations[event.key]));
    showDay(nextIndex);
    days.children[nextIndex].focus();
  });

  function between(chapter) {
    const next = chapter.chapters.find(item => item.chapter === chapter.chapter + 1);
    if (!next || next.day <= chapter.day + 1) return null;
    const details = document.createElement("details");
    details.className = "between-days";
    const summary = document.createElement("summary");
    const title = document.createElement("strong");
    title.textContent = "Meanwhile at Aster Harbor";
    const range = document.createElement("span");
    range.textContent = "Days " + (chapter.day + 1) + "–" + (next.day - 1);
    summary.append(title, range);
    const list = document.createElement("ul");
    for (let day = chapter.day + 1; day < next.day; day++) {
      const record = records[day - 1];
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = "#daybook/" + day + "/from/" + chapter.chapter;
      const byline = document.createElement("span");
      byline.textContent = "Day " + day + " · " + record.author + " · " + record.record;
      const headline = document.createElement("strong");
      headline.textContent = record.title;
      link.append(byline, headline);
      row.append(link);
      list.append(row);
    }
    details.append(summary, list);
    return details;
  }

  window.workdayArchive = {
    between,
    show(day) { showDay(day === undefined ? selectedDay : day - 1); },
    leave() { lookup?.abort(); },
  };
  retry.addEventListener("click", () => showDay(selectedDay));
})();
