"use strict";

window.createWorkdayActivity = workdays => {
  const root = workdays.querySelector(".org-activity");
  const status = root.querySelector(".org-activity-status");
  const ready = root.querySelector(".org-activity-ready");
  const theme = root.querySelector(".org-theme");
  const facts = root.querySelector(".org-day-facts");
  const openSource = workdays.querySelector(".org-open-source");
  const logCount = workdays.querySelector(".org-log-count");
  const list = root.querySelector(".org-activity-list");
  const inspector = root.querySelector(".org-inspector");
  const count = root.querySelector(".org-result-count");
  const search = root.querySelector("input");
  const filter = root.querySelector("select");
  const filterLabel = root.querySelector(".org-activity-filter span");
  const switches = [...root.querySelectorAll("[data-mode]")];
  const dayCache = new Map();
  let day = null;
  let view;
  let featuredPath;
  let recordsById;
  let mode = "events";
  let selected;
  let rows = [];
  let sourceLookup;
  let dayLookup;

  const iconNames = {
    Slack: "slack", Jira: "jira", Email: "email", Zoom: "zoom", Confluence: "confluence",
    Git: "git", Salesforce: "crm", Datadog: "graph", Billing: "document", NPS: "document",
  };
  const labels = {
    "1on1": "1:1", "crm_touchpoint": "CRM touchpoint", "dept_plan_created": "Department plan",
    "pr_review": "PR review", "jira_ticket_created": "Jira ticket created",
    "confluence_created": "Confluence page created", "hr_outbound_email": "HR outbound email",
    "deep_work_session": "Deep work", "org_collision": "Unplanned interaction",
  };
  const formatDate = new Intl.DateTimeFormat("en", {
    month: "short", day: "numeric", timeZone: "UTC",
  });

  function el(tag, css, text) {
    const node = document.createElement(tag);
    if (css) node.className = css;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS(svg.namespaceURI, "use");
    use.setAttribute("href", "story-icons.svg#" + (iconNames[name] || "document"));
    svg.append(use);
    return svg;
  }

  function button(css, title, action) {
    const node = el("button", css, title);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
  }

  function dateLabel(date) {
    return formatDate.format(new Date(date + "T12:00:00Z"));
  }

  function label(type) {
    return labels[type] || (type[0].toUpperCase() + type.slice(1)).replaceAll("_", " ");
  }

  function heading(kicker, title) {
    inspector.replaceChildren(el("p", "org-inspect-kicker", kicker), el("h3", null, title));
  }

  function renderSource(result, data) {
    const raw = el("pre", "org-source-content", data.content || "No samples for this date.");
    if (!["Slack", "Jira"].includes(data.app) || !data.content) {
      result.replaceChildren(raw);
      return;
    }
    let record;
    try {
      record = JSON.parse(data.content);
    } catch {
      result.replaceChildren(raw);
      return;
    }
    const body = el("div", "org-native-body");
    if (data.app === "Slack") {
      if (!Array.isArray(record)) {
        result.replaceChildren(raw);
        return;
      }
      for (const message of record) {
        const passage = el("article", "org-message");
        const heading = el("div", "org-message-meta");
        const stamp = el("time", null, message.ts?.replace("T", " · "));
        stamp.dateTime = message.ts || "";
        heading.append(el("strong", null, message.user), stamp);
        passage.append(heading, el("p", null, message.text));
        body.append(passage);
      }
    } else {
      const meta = el("p", "org-jira-meta", [record.id, record.assignee, record.status].filter(Boolean).join(" · "));
      body.append(meta, el("p", "org-jira-description", record.description));
    }
    const details = el("details", "org-event-data");
    details.append(el("summary", null, "Raw app export"), raw);
    result.replaceChildren(body, details);
  }

  function showSource(record, back) {
    sourceLookup?.abort();
    const controller = new AbortController();
    sourceLookup = controller;
    heading(record.app, record.title);
    if (back) {
      inspector.append(button("org-return", "← Back to event", back));
      inspector.focus({preventScroll: true});
    }
    inspector.append(el("p", "org-source-path", record.path));
    if (record.final_export) {
      inspector.append(el("p", "org-source-note", "Final export. Later changes can appear in this file."));
    }
    if (record.derived) {
      inspector.append(el("p", "org-source-note", "These metric samples were generated after the run."));
    }
    const result = el("div", "org-source-body", "Opening archive record…");
    result.setAttribute("aria-live", "polite");
    inspector.append(result);
    judgeSite.request("/api/workday-record?" + new URLSearchParams({day, record: record.id}), {signal: controller.signal})
      .then(response => {
        if (!response.ok) throw new Error("Source unavailable");
        return response.json();
      })
      .then(data => {
        if (!controller.signal.aborted && data.id === record.id) {
          renderSource(result, data);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) result.replaceChildren("Source unavailable. ",
          button("org-return", "Retry", () => showSource(record, back)));
      });
  }

  function showEvent(event) {
    sourceLookup?.abort();
    heading(label(event.type), event.actors.join(", ") || "OrgForge");
    const time = el("time", "org-inspect-time", event.timestamp.replace("T", " · "));
    time.dateTime = event.timestamp;
    inspector.append(time, el("p", "org-inspect-summary", event.summary));
    if (event.records.length) {
      const links = el("div", "org-records");
      links.append(el("h4", null, "Linked app records"));
      for (const key of event.records) {
        const record = recordsById.get(key);
        const link = button("org-record-link", "", () => showSource(record, () => showEvent(event)));
        link.append(icon(record.app), el("span", null, record.app + " · " + record.title));
        links.append(link);
      }
      inspector.append(links);
    }
    const details = el("details", "org-event-data");
    details.append(el("summary", null, "Recorded event data"),
      el("pre", "org-source-content", JSON.stringify({
        id: event._id, assigned_day: event.day, assigned_date: event.date, timestamp: event.timestamp,
        artifacts: event.artifact_ids, facts: event.facts, tags: event.tags,
      }, null, 2)));
    inspector.append(details);
  }

  function select(item, key) {
    selected = key;
    for (const [id, control] of rows) control.setAttribute("aria-pressed", String(id === key));
    if (mode === "events") showEvent(item);
    else showSource(item);
  }

  function renderRows() {
    if (!view) return;
    sourceLookup?.abort();
    const events = mode === "events";
    const all = view[mode];
    const facet = filter.value;
    const query = search.value.trim().toLowerCase();
    const items = all.filter(item => {
      const group = events ? item.type : item.app;
      const searchable = events ?
        [label(item.type), item.summary, ...item.actors, ...Object.values(item.artifact_ids).flat(), JSON.stringify(item.facts)] :
        [item.app, item.title, item.path];
      return (!facet || group === facet) && searchable.join(" ").toLowerCase().includes(query);
    });
    const word = events ? "events" : "source files";
    count.textContent = items.length + " of " + all.length + " " + word;
    const fragment = document.createDocumentFragment();
    rows = [];
    let date;
    for (const item of items) {
      const key = events ? item._id : item.id;
      const li = el("li");
      const control = button("org-activity-row", "", () => {
        select(item, key);
        if (matchMedia("(max-width: 780px)").matches) inspector.scrollIntoView({block: "nearest"});
      });
      if (events) {
        const recorded = item.timestamp.slice(0, 10);
        if (date !== recorded) {
          fragment.append(el("li", "org-time-group",
            dateLabel(recorded) + (recorded === view.date ? "" : " · recorded after the assigned date")));
          date = recorded;
        }
        const time = el("time", "org-row-time", item.timestamp.slice(11, 16));
        time.dateTime = item.timestamp;
        control.append(time);
      } else control.append(icon(item.app));
      const body = el("span", "org-row-body");
      const sourceApps = events ? [...new Set(item.records.map(id => recordsById.get(id).app))] : [];
      const byline = events ? [item.actors.join(", "), sourceApps.join(", ")].filter(Boolean).join(" · ") : item.path;
      body.append(el("span", "org-row-label", events ? label(item.type) : item.app),
        el("strong", null, events ? item.summary : item.title), el("span", "org-row-byline", byline));
      control.append(body);
      rows.push([key, control]);
      li.append(control);
      fragment.append(li);
    }
    list.replaceChildren(fragment);
    const active = items.find(item => (events ? item._id : item.id) === selected) || items[0];
    if (active) select(active, events ? active._id : active.id);
    else inspector.replaceChildren(el("p", null, "No matching " + word + "."));
  }

  function setMode(next) {
    mode = next;
    selected = null;
    search.value = "";
    const events = mode === "events";
    switches.forEach(control => control.setAttribute("aria-pressed", String(control.dataset.mode === next)));
    filterLabel.textContent = events ? "Event type" : "App";
    search.placeholder = events ? "People, topics or source IDs" : "App, title or source path";
    const options = events ? view.events.map(event => event.type) : view.records.map(record => record.app);
    filter.replaceChildren(new Option(events ? "All event types" : "All apps", ""),
      ...[...new Set(options)].sort().map(type => new Option(events ? label(type) : type, type)));
    list.parentElement.scrollTop = 0;
    renderRows();
  }

  function render(data) {
    view = data;
    openSource.disabled = !data.records.some(record => record.path === featuredPath);
    recordsById = new Map(data.records.map(record => [record.id, record]));
    theme.textContent = data.theme || "";
    logCount.textContent = data.events.length + " events · " + data.records.length + " files";
    const planCount = data.events.filter(event => event.type === "dept_plan_created").length;
    const keys = [[data.events.length, "logged events"], [data.records.length, "source files"], [planCount, "team plans"]];
    facts.replaceChildren(...keys.map(([value, title]) => {
      const stat = el("span", "org-stat");
      stat.append(el("strong", null, value), el("span", null, title));
      return stat;
    }));
    const incident = data.events.find(event => event.type === "incident_opened");
    if (incident) {
      const key = incident.artifact_ids.jira;
      facts.append(button("org-spotlight", key ? "Jump to " + key : "Jump to incident", () => {
        setMode("events");
        select(incident, incident._id);
        const target = rows.find(([id]) => id === incident._id)?.[1];
        target?.scrollIntoView({block:"nearest"});
        target?.focus({preventScroll:true});
      }));
    }
    status.textContent = "";
    ready.hidden = false;
    setMode("events");
  }

  openSource.addEventListener("click", () => {
    const record = view?.records.find(item => item.path === featuredPath);
    if (!record) return;
    workdays.querySelector(".org-log").open = true;
    setMode("records");
    select(record, record.id);
    inspector.focus({preventScroll: true});
    inspector.scrollIntoView({block: "start"});
  });

  async function show(number, path) {
    if (path !== undefined) featuredPath = path;
    openSource.disabled = true;
    dayLookup?.abort();
    sourceLookup?.abort();
    const controller = new AbortController();
    dayLookup = controller;
    day = number;
    view = null;
    ready.hidden = true;
    facts.replaceChildren();
    logCount.textContent = "";
    theme.textContent = "";
    status.textContent = "Opening workday activity…";
    try {
      if (!dayCache.has(number)) {
        const response = await judgeSite.request("/api/workday?day=" + number, {signal: controller.signal});
        if (!response.ok) throw new Error("Workday activity unavailable");
        const data = await response.json();
        if (data.day !== number || !Array.isArray(data.events) || !Array.isArray(data.records)) {
          throw new Error("Workday response mismatch");
        }
        dayCache.set(number, data);
      }
      if (!controller.signal.aborted) render(dayCache.get(number));
    } catch (error) {
      if (!controller.signal.aborted) {
        status.replaceChildren("Could not open workday activity. ", button("org-return", "Retry", () => show(number)));
      }
    }
  }

  switches.forEach(control => control.addEventListener("click", () => setMode(control.dataset.mode)));
  search.addEventListener("input", renderRows);
  filter.addEventListener("change", renderRows);
  return {show, leave() {
    dayLookup?.abort();
    sourceLookup?.abort();
  }};
};
