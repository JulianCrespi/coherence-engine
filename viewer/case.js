/* Chapter reader. Text and graph edges come from the day-bounded Relate projection. */
(() => {
  const panel = document.getElementById("case-story");
  const status = panel.querySelector(".case-status");
  const content = panel.querySelector(".case-content");
  const svgNS = "http://www.w3.org/2000/svg";
  const nextAction = ["Follow the incident", "Follow the investigation", "Find the escalation owner", "Follow the next shift"];
  const topics = ["Operator freshness", "Buffered replay", "Escalation ownership"];
  const progressKey = "coherence.flint-pier.opened.v1";
  const opened = readProgress();
  const archive = new Map();

  function readProgress() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(progressKey) || "[]");
      return new Map(saved.map(([day, records]) => [Number(day), new Set(records)]));
    } catch {
      return new Map();
    }
  }

  function saveProgress(chapter, record) {
    if (!opened.has(chapter)) opened.set(chapter, new Set());
    const isNew = !opened.get(chapter).delete(record.id);
    opened.get(chapter).add(record.id);
    try {
      sessionStorage.setItem(progressKey, JSON.stringify(
        [...opened].map(([index, ids]) => [index, [...ids]])));
    } catch { /* The walkthrough also works with storage disabled. */ }
    return isNew;
  }

  async function readChapter(chapter, signal) {
    if (!archive.has(chapter)) {
      const response = await fetch("/api/story?chapter=" + chapter, {signal});
      if (!response.ok) throw new Error("Unavailable chapter");
      archive.set(chapter, await response.json());
    }
    return archive.get(chapter);
  }

  const scenePlates = {
    1: ["reading-delay", "A hand points at a cable between a sensor unit and a rugged handheld display.",
      "A reading can arrive after the time it describes."],
    6: ["signal-loss", "A sensor and network enclosure beside a refrigerated loading area.",
      "A lost connection allows old readings to accumulate."],
    14: ["imani", "Imani points to two signal traces on a workstation monitor.",
      "Imani checks the replay timing and the proposed escalation route."],
    19: ["jules", "Jules wears a headset while looking at signal traces on a monitor.",
      "Jules takes ownership of Flint Pier escalations for Support."],
    20: ["inez", "Inez uses a desk phone beside a monitor overlooking the loading area.",
      "Inez provides temporary coverage for Flint Pier operators."],
  };
  const wideChapter = window.matchMedia("(min-width: 820px)");
  let request = 0;
  let controller;
  let releaseGraph;
  let animateNextChapter = false;

  function el(tag, cls, value) {
    const result = document.createElement(tag);
    if (cls) result.className = cls;
    if (value !== undefined && value !== null) result.textContent = String(value);
    return result;
  }

  function icon(id) {
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "case-icon");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS(svgNS, "use");
    use.setAttribute("href", "/story-icons.svg#" + id);
    svg.append(use);
    return svg;
  }

  function appIcon(name) {
    const app = String(name).toLowerCase();
    if (app.includes("mail")) return "email";
    if (app.includes("meeting")) return "zoom";
    return ["slack", "jira", "zoom", "confluence", "git", "notion", "drive", "crm"].find(key => app.includes(key)) || "document";
  }

  function prettyDate(iso) {
    const date = new Date(String(iso).slice(0, 10) + "T12:00:00Z");
    if (Number.isNaN(date.getTime())) return String(iso);
    return date.toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric", timeZone: "UTC"});
  }

  function chapterHref(chapter) {
    return "#story/" + chapter;
  }

  function choice(label, options, selected, onChange, caption) {
    const wrap = el("label", "case-choice");
    wrap.append(el("span", "case-sr", label));
    const select = el("select", "case-select");
    options.forEach(([value, title]) => {
      const option = el("option", null, title);
      option.value = value;
      option.selected = String(value) === String(selected);
      select.append(option);
    });
    const visible = el("span", "case-choice-text", caption(selected));
    visible.setAttribute("aria-hidden", "true");
    select.addEventListener("change", () => {
      visible.textContent = caption(select.value);
      onChange(select.value);
    });
    wrap.append(visible, select);
    return wrap;
  }

  function timeline(data) {
    const timeline = el("nav", "case-timeline");
    timeline.setAttribute("aria-label", "Milestones across 20 working days");
    for (let week = 0; week < 4; week++) {
      const group = el("div", "case-week");
      const label = el("span", "case-week-label", "Week " + (week + 1));
      const days = el("div", "case-days");
      for (let i = 1; i <= 5; i++) {
        const day = week * 5 + i;
        const milestone = data.chapters.find(item => item.day === day);
        const tick = el("a", "case-day", day);
        if (milestone) {
          tick.classList.add("case-milestone");
          tick.href = chapterHref(milestone.chapter);
          tick.title = "Day " + day + " · " + milestone.title;
          tick.setAttribute("aria-label", tick.title);
          if (milestone.chapter === data.chapter) tick.setAttribute("aria-current", "step");
          else tick.addEventListener("click", event => { animateNextChapter = event.detail > 0; });
        } else {
          tick.href = "#daybook/" + day + "/from/" + data.chapter;
          tick.title = "Day " + day + " · Open workday archive";
          tick.setAttribute("aria-label", tick.title);
        }
        if (day < data.day) tick.classList.add("case-past-day");
        days.append(tick);
      }
      group.append(label, days);
      timeline.append(group);
    }
    timeline.append(el("p", "case-timeline-note", "Marked days follow the case. Open any other day to read the company’s work."));
    return timeline;
  }

  function navigation(data, openRecord) {
    const nav = el("nav", "case-navigation");
    nav.setAttribute("aria-label", "Case chapters");
    const prev = el("a", "case-prev");
    prev.href = data.chapter > 1 ? chapterHref(data.chapter - 1) : "#story";
    prev.append(icon("arrow-right"), el("span", null, data.chapter > 1 ? "Previous chapter" : "Meet the company"));
    const next = el("a", "case-next");
    next.href = chapterHref(data.chapter + 1);
    next.addEventListener("click", event => { animateNextChapter = event.detail > 0; });
    next.append(el("span", null, nextAction[data.chapter - 1]), icon("arrow-right"));
    const record = el("button", "case-next case-next-record");
    record.type = "button";
    record.append(el("span", null, "Open the next record"), icon("arrow-right"));
    let unread;
    record.addEventListener("click", event => openRecord(unread, event.detail > 0));
    nav.append(prev, next, record);
    return {
      nav,
      update() {
        unread = data.evidence.findIndex(item => !opened.get(data.chapter)?.has(item.id));
        record.hidden = unread === -1;
        next.hidden = unread !== -1 || data.chapter === data.chapter_count;
      },
    };
  }

  function chapterHeader(data) {
    const header = el("header", "case-header");
    const band = el("div", "case-band");
    const date = el("span", "case-date");
    date.append(icon("calendar"), el("strong", null, "Day " + data.day), el("span", null, prettyDate(data.date)));
    band.append(date, choice("Jump to chapter", data.chapters.map(ch =>
      [ch.chapter, "Chapter " + ch.chapter + " of " + data.chapter_count + " · " + ch.title]), data.chapter,
      value => { window.location.hash = chapterHref(value); }, value => "Chapter " + value + " of " + data.chapter_count));
    const h1 = el("h1", "case-title", data.title);
    h1.tabIndex = -1;
    const intro = el("div", "case-intro");
    const copy = el("div", "case-intro-copy");
    copy.append(h1, el("p", "case-summary", data.summary));
    if (data.chapter === 1) copy.append(el("p", "case-lens-note",
      "Read from Jules’s perspective. The guiding notes interpret the archive, and the quoted records show what people actually said."));
    intro.append(copy);
    header.append(band, intro, timeline(data));
    return header;
  }

  function chapterPlate(day) {
    const scene = scenePlates[day];
    if (!scene) return null;
    const [file, description, caption] = scene;
    const figure = el("figure", "case-plate");
    const image = el("img");
    image.alt = description;
    image.width = 640;
    image.height = 360;
    image.loading = "lazy";
    image.decoding = "async";
    image.fetchPriority = "low";
    image.addEventListener("error", () => figure.remove(), {once: true});
    image.src = "/scenes/" + file + ".webp";
    const legend = el("figcaption");
    legend.append(el("strong", null, "Illustrated scene"), el("span", null, caption));
    figure.append(image, legend);
    return figure;
  }

  // Keep one accessible figure. A narrow screen puts the archived quote first.
  function placeChapterPlate(figure = content.querySelector(".case-plate")) {
    if (!figure) return;
    const slot = content.querySelector(wideChapter.matches ? ".case-intro" : ".case-context-column");
    slot?.append(figure);
  }
  wideChapter.addEventListener("change", () => placeChapterPlate());

  function sourceDetails(record) {
    const details = el("details", "case-source-details");
    const summary = el("summary", null, "Source details");
    const dl = el("dl");
    for (const [label, value] of [["Archive file", record.source], ["Record ID", record.id], ["Recorded", record.stamp]]) {
      if (!value) continue;
      const entry = el("div");
      entry.append(el("dt", null, label), el("dd", null, value));
      dl.append(entry);
    }
    details.append(summary, dl);
    return details;
  }

  function appContext(record, graph) {
    const type = appIcon(record.app);
    const filename = record.source.split("/").at(-1);
    const time = /T(\d\d:\d\d)/.exec(record.stamp)?.[1];
    const parts = [];
    if (type === "slack") {
      const channel = /\/channels\/([^/]+)\//.exec(record.source)?.[1];
      if (channel) parts.push(channel.startsWith("dm_") ? "Direct message" : "#" + channel);
      if (time) parts.push(time);
    } else if (type === "confluence") {
      const space = /\/confluence\/([^/]+)\//.exec(record.source)?.[1];
      if (space) parts.push("Space · " + space);
      parts.push("Page " + filename.replace(/\.md$/, ""));
    } else if (type === "email") {
      const messageId = "record:" + record.source.replace(/^corpus\//, "");
      const message = graph.edges.find(edge => edge.label === "SENT" && edge.end === messageId);
      const recipientEdge = graph.edges.find(edge => edge.label === "NAMED_AS_RECIPIENT" && edge.end === message?.end);
      const recipient = graph.nodes.find(node => node.id === recipientEdge?.start);
      parts.push("From " + record.author);
      if (recipient) parts.push("To " + recipient.label);
      if (time) parts.push(time);
    } else if (type === "zoom") {
      parts.push("Speaker transcript");
      if (time) parts.push(time);
    } else if (type === "jira") {
      parts.push("Issue " + filename.replace(/\.json$/, ""));
      const state = record.title.split(" · ")[1];
      if (state) parts.push("Status · " + state);
    }
    const context = el("div", "case-native-context");
    context.dataset.app = type;
    parts.forEach(value => context.append(el("span", null, value)));
    return context;
  }

  function documentPanel(data, selectConnection, animateFirst) {
    const evidence = data.evidence;
    const section = el("section", "case-document");
    section.setAttribute("aria-label", "Evidence from daily work");
    const bar = el("div", "case-filebar");
    const app = el("div", "case-app");
    const sheet = el("div", "case-sheet");
    sheet.setAttribute("aria-live", "polite");
    const recordButtons = [];
    function show(index, moveFocus = false, animate = false) {
      const record = evidence[index];
      const mark = el("span", "case-app-mark");
      mark.dataset.app = appIcon(record.app);
      mark.append(icon(mark.dataset.app));
      app.replaceChildren(mark, el("strong", null, record.app));
      const head = el("h2", "case-doc-title", record.title);
      head.tabIndex = -1;
      const byline = el("p", "case-byline");
      if (record.author) byline.append(icon("person"), el("span", null, record.attribution === "Assignee" ? "Assigned to " + record.author : record.author));
      const passage = el("blockquote", "case-quote", record.excerpt);
      const context = appContext(record, data.graph);
      sheet.dataset.app = mark.dataset.app;
      if (mark.dataset.app === "email") byline.hidden = true;
      const focus = el("div", "case-jules-focus");
      focus.append(el("strong", null, "Reading as Jules"),
        el("p", null, record.jules_focus));
      sheet.replaceChildren(context, head, byline, passage, sourceDetails(record), focus);
      recordButtons.forEach((button, current) =>
        button.setAttribute("aria-pressed", String(index === current)));
      selectConnection(record, animate);
      if (moveFocus) head.focus({preventScroll: true});
    }
    bar.append(app);
    section.append(bar);
    if (evidence.length > 1) {
      const records = el("div", "case-record-switch");
      records.setAttribute("role", "group");
      records.setAttribute("aria-label", "Open a work record");
      evidence.forEach((record, index) => {
        const button = el("button", "case-record-choice");
        button.type = "button";
        button.append(icon(appIcon(record.app)), el("span", null, record.title));
        button.addEventListener("click", event => show(index, false, event.detail > 0));
        recordButtons.push(button);
        records.append(button);
      });
      section.append(records);
    }
    section.append(sheet);
    const lastSeen = [...(opened.get(data.chapter) || [])].at(-1);
    show(Math.max(0, evidence.findIndex(record => record.id === lastSeen)), false, animateFirst);
    return {section, openRecord: show};
  }

  function recordHandoff() {
    const panel = el("section", "case-record-handoff");
    panel.setAttribute("aria-label", "Who can act next");
    panel.setAttribute("aria-live", "polite");
    const actor = el("strong", "case-next-actor");
    const action = el("p", "case-next-action");
    panel.append(el("h2", null, "Who can act next"), actor, action);
    return {
      panel,
      show(record) {
        actor.textContent = record.handoff.person;
        action.textContent = record.handoff.action;
      },
    };
  }

  function disposition(data) {
    const aside = el("aside", "case-margin");
    aside.append(el("h2", null, data.chapter === data.chapter_count ? "Where things stand" : "What changes"),
      el("p", "case-decision", data.decision));
    if (data.uncertainty) aside.append(el("p", "case-open", data.uncertainty));
    const people = el("div", "case-people");
    people.append(el("h3", null, "People and agents"));
    const ul = el("ul");
    data.people.forEach(person => {
      const li = el("li");
      const text = el("div");
      text.append(el("strong", null, person.name));
      const work = [person.role, person.team].filter(Boolean).join(" · ").replaceAll("_", " ");
      if (work) text.append(el("span", "case-job", work));
      if (person.agent) {
        const agent = el("details", "case-agent");
        const summary = el("summary");
        summary.append(icon("agent"), el("span", null, "Assigned agent"));
        agent.append(summary, el("code", null, person.agent));
        if (person.level) agent.append(el("small", null, person.level + " on Day " + data.day));
        text.append(agent);
      }
      li.append(icon("person"), text);
      ul.append(li);
    });
    people.append(ul);
    aside.append(people);
    return aside;
  }

  function nodeIcon(kind) {
    const type = String(kind).toLowerCase();
    if (type.includes("person") || type.includes("employee")) return "person";
    if (type.includes("agent")) return "agent";
    if (type.includes("concept")) return "graph";
    if (type.includes("party")) return "person";
    if (type.includes("team") || type.includes("department")) return "organization";
    if (type.includes("observation") || type.includes("passage")) return "evidence";
    return appIcon(type);
  }

  function graphPanel(total, reset) {
    const section = el("section", "case-relate case-build");
    const heading = el("h2", "case-relate-title");
    heading.append(icon("graph"), el("span", null, "Decision graph"));
    heading.tabIndex = -1;
    const top = el("div", "case-relate-top");
    const restart = el("button", "case-restart", "Restart buildup");
    restart.type = "button";
    restart.addEventListener("click", reset);
    const toggle = el("button", "case-graph-toggle");
    toggle.type = "button";
    toggle.setAttribute("aria-controls", "case-graph-history");
    toggle.setAttribute("aria-expanded", "false");
    top.append(heading, toggle);
    const count = el("p", "case-build-count");
    count.setAttribute("role", "status");
    const board = el("div", "case-build-board");
    const rails = el("canvas", "case-build-rails");
    rails.setAttribute("aria-hidden", "true");
    board.setAttribute("aria-label", "Opened records and their shared graph topics");
    const caption = el("p", "case-trace-caption",
      "Relate reconstructed these links from dated work records. Follow a shared topic to see how one record connects to earlier evidence.");
    const stateLabel = el("p", "case-edge-state");
    const line = el("div", "case-edge");
    line.setAttribute("aria-live", "polite");
    line.setAttribute("aria-atomic", "true");
    const details = el("details", "case-stored");
    const note = el("div", "case-node-detail");
    note.hidden = true;
    note.setAttribute("aria-live", "polite");
    const extra = el("details", "case-other-links");
    const history = el("div", "case-graph-history");
    history.id = "case-graph-history";
    const viewport = el("div", "case-build-viewport");
    viewport.setAttribute("role", "region");
    viewport.setAttribute("aria-label", "Opened relationships");
    viewport.tabIndex = 0;
    viewport.append(board);
    const actions = el("div", "case-graph-actions");
    actions.append(details, extra, restart);
    history.append(viewport, caption, actions);
    section.append(top, count, stateLabel, line, note, history);
    let expanded = false;
    let countText = "";
    let frame;
    function updateToggle() {
      toggle.textContent = expanded ? "Hide history" : "View links · " + countText;
      toggle.setAttribute("aria-expanded", String(expanded));
      section.toggleAttribute("data-expanded", expanded);
    }
    toggle.addEventListener("click", () => {
      expanded = !expanded;
      updateToggle();
      if (expanded) followCurrent();
    });
    function followCurrent() {
      cancelAnimationFrame(frame);
      function align() {
        const row = board.querySelector(".case-build-current");
        if (!row || !viewport.clientHeight) return;
        const bounds = viewport.getBoundingClientRect();
        const rect = row.getBoundingClientRect();
        if (rect.bottom > bounds.bottom) viewport.scrollTop += rect.bottom - bounds.bottom + 2;
        else if (rect.top < bounds.top) {
          const header = board.querySelector(".case-build-head");
          viewport.scrollTop += rect.top - bounds.top - header.offsetHeight;
        }
      }
      if (section.isConnected) align();
      else frame = requestAnimationFrame(align);
    }

    const edges = new Map();
    const links = [];

    function drawRails() {
      const box = board.getBoundingClientRect();
      if (!box.width || !box.height || !rails.clientWidth) return;
      const scale = window.devicePixelRatio || 1;
      rails.width = Math.round(box.width * scale);
      rails.height = Math.round(box.height * scale);
      const ctx = rails.getContext("2d");
      ctx.scale(scale, scale);
      ctx.strokeStyle = "#95b3a2";
      ctx.lineWidth = 1;
      const header = board.querySelector(".case-build-head");
      const columns = [...header.children].slice(1).map((column, index) => {
        const rect = column.getBoundingClientRect();
        const selectors = ".case-build-topic:nth-child(" + (index + 2) + ") button";
        const last = [...board.querySelectorAll(selectors)].at(-1);
        const end = last?.getBoundingClientRect();
        return {
          x: rect.left + rect.width / 2 - box.left,
          start: header.offsetHeight,
          end: end ? end.top + end.height / 2 - box.top : 0,
        };
      });
      for (const column of columns) {
        if (!column.end) continue;
        ctx.beginPath();
        ctx.moveTo(column.x, column.start);
        ctx.lineTo(column.x, column.end);
        ctx.stroke();
      }
      for (const row of board.querySelectorAll(".case-build-row")) {
        const lastLink = [...row.querySelectorAll(".case-build-mention")].at(-1);
        if (!lastLink) continue;
        const source = row.querySelector(".case-build-record").getBoundingClientRect();
        const target = lastLink.getBoundingClientRect();
        const y = target.top + target.height / 2 - box.top;
        const end = target.left - box.left;
        ctx.beginPath();
        ctx.moveTo(source.right - box.left, y);
        // Join a topic only at its visible Mentions control. Leave gaps at crossings.
        columns.forEach((column, i) => {
          if (column.x >= end || column.end < y || row.children[i + 1].childElementCount) return;
          ctx.lineTo(column.x - 4, y);
          ctx.moveTo(column.x + 4, y);
        });
        ctx.lineTo(end, y);
        ctx.stroke();
      }
    }

    const observer = new ResizeObserver(drawRails);
    observer.observe(board);

    function inspect(id, fromHistory = false, isNew = false, animate = false) {
      const item = edges.get(id);
      if (!item) return;
      const {edge, from, to, record, people} = item;
      for (const button of links) button.setAttribute("aria-pressed", String(button.dataset.edge === id));
      stateLabel.textContent = fromHistory ? "Inspecting connection" : isNew ? "Connection added" : "Current connection";
      line.toggleAttribute("data-added", isNew);
      line.toggleAttribute("data-reveal", isNew && animate);
      details.open = false;
      const facts = el("dl");
      for (const [label, value] of [["Native relationship", edge.id], ["From", from.id], ["To", to.id], ["Recorded", "Day " + edge.day]]) {
        const pair = el("div");
        pair.append(el("dt", null, label), el("dd", null, value));
        facts.append(pair);
      }
      details.replaceChildren(el("summary", null, "Inspect the stored link"), facts);
      function endpoint(node) {
        const button = el("button", "case-node");
        button.type = "button";
        button.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-label", "Inspect " + node.label);
        const label = el("span");
        label.append(el("small", null, node.kind.replace(/([a-z])([A-Z])/g, "$1 $2")),
          el("strong", null, node.label));
        button.append(icon(nodeIcon(node.kind)), label);
        button.addEventListener("click", () => {
          const open = button.getAttribute("aria-pressed") !== "true";
          for (const other of line.querySelectorAll(".case-node")) other.setAttribute("aria-pressed", "false");
          button.setAttribute("aria-pressed", String(open));
          note.replaceChildren();
          note.hidden = !open;
          if (open) {
            const person = people.find(person => node.kind === "Person" && person.name === node.label);
            const text = person ? person.role + " · " + person.team :
              node.id === record.id ? record.excerpt : node.detail;
            note.append(el("strong", null, node.label));
            if (text && text !== node.label) note.append(el("p", null, text));
            note.append(el("code", null, node.id));
          }
        });
        return button;
      }
      const relation = el("div", "case-predicate");
      const type = el("code");
      edge.label.split("_").forEach((token, index) => {
        if (index) type.append("_", document.createElement("wbr"));
        type.append(token);
      });
      relation.append(type, el("span", "case-edge-arrow"));
      line.replaceChildren(endpoint(from), relation, endpoint(to));
      note.hidden = true;

    }

    function linkFor(id, cls, title) {
      const {edge, from, to} = edges.get(id);
      const link = el("button", cls);
      link.type = "button";
      link.dataset.edge = id;
      link.setAttribute("aria-label", "Inspect " + from.label + " · " + edge.label + " · " + to.label);
      link.append(el("span", null, title));
      link.addEventListener("click", () => inspect(id, true));
      links.push(link);
      return link;
    }

    function show(chapters, activeRecord, isNew, animate) {
      const records = chapters.flatMap(data => data.evidence
        .filter(record => opened.get(data.chapter)?.has(record.id))
        .map(record => ({data, record})));
      edges.clear();
      links.length = 0;
      for (const {data, record} of records) {
        for (const id of new Set([record.connection_id, ...record.topic_links])) {
          const edge = data.graph.edges.find(edge => edge.id === id);
          edges.set(id, {edge, record, people: data.people,
            from: data.graph.nodes.find(node => node.id === edge.start),
            to: data.graph.nodes.find(node => node.id === edge.end)});
        }
      }
      const current = chapters.at(-1);
      extra.replaceChildren(el("summary", null, "Other links in this chapter"));
      extra.open = false;
      extra.hidden = !current.evidence.every(record => opened.get(current.chapter)?.has(record.id));
      if (!extra.hidden) {
        for (const edge of current.graph.edges) {
          if (edges.has(edge.id)) continue;
          const from = current.graph.nodes.find(node => node.id === edge.start);
          const to = current.graph.nodes.find(node => node.id === edge.end);
          const record = current.evidence.find(record => [edge.start, edge.end].includes(record.id)) || activeRecord;
          edges.set(edge.id, {edge, from, to, record, people: current.people});
          extra.append(linkFor(edge.id, "case-build-primary", from.label + " · " + edge.label + " · " + to.label));
        }
        extra.hidden = extra.children.length === 1;
      }
      const header = el("div", "case-build-head");
      header.append(el("span", null, "Opened work records"));
      for (const topic of topics) {
        const column = el("strong", null, topic);
        column.toggleAttribute("data-empty", !records.some(({record}) =>
          record.topic_links.some(id => edges.get(id).to.label === topic)));
        header.append(column);
      }
      const rows = records.map(({data, record}) => {
        const row = el("div", "case-build-row");
        const current = record.id === activeRecord.id;
        row.classList.toggle("case-build-current", current);
        row.toggleAttribute("data-reveal", current && isNew && animate);
        const card = el("div", "case-build-record");
        const meta = el("span", "case-build-meta");
        meta.append(icon(appIcon(record.app)), el("span", null, "Day " + data.day + " · " + record.app));
        const title = el("strong", "case-build-source", record.title);
        card.append(meta, title);
        if (!record.topic_links.includes(record.connection_id)) {
          const {edge, from, to} = edges.get(record.connection_id);
          card.append(linkFor(edge.id, "case-build-primary", from.label + " → " + to.label));
        }
        row.append(card);
        for (const topic of topics) {
          const slot = el("div", "case-build-topic");
          const id = record.topic_links.find(key => edges.get(key).to.label === topic);
          if (id) slot.append(linkFor(id, "case-build-mention", topic));
          row.append(slot);
        }
        return row;
      });
      board.replaceChildren(rails, header, ...rows);
      drawRails();
      countText = records.length + "/" + total;
      count.textContent = records.length + " of " + total + " records opened through Day " + chapters.at(-1).day;
      updateToggle();
      followCurrent();
      restart.hidden = records.length === 1 && chapters.at(-1).chapter === 1;
      inspect(activeRecord.connection_id, false, isNew, animate);
    }

    return {section, show, close() {
      cancelAnimationFrame(frame);
      observer.disconnect();
    }};
  }

  function northCta() {
    const aside = el("aside", "case-finish");
    const copy = el("div");
    copy.append(el("h2", null, "Try a decision yourself"),
      el("p", null, "Switch to a separate case at the North customer site. Disconnect one relationship, review the repair as Operations, and check the inbox."));
    const link = el("a", "case-next");
    link.href = "#respond";
    link.append(el("span", null, "Open the North experiment"), icon("arrow-right"));
    aside.append(copy, link);
    return aside;
  }

  async function show(step = 1) {
    const chapter = Number(step);
    const animateFirst = animateNextChapter;
    animateNextChapter = false;
    const id = ++request;
    controller?.abort();
    controller = new AbortController();
    const signal = controller.signal;
    content.hidden = true;
    status.hidden = false;
    status.replaceChildren("Opening the archive…");
    panel.setAttribute("aria-busy", "true");
    try {
      const data = await readChapter(chapter, signal);
      const prior = data.chapters.filter(item => item.chapter < chapter && opened.has(item.chapter));
      const earlier = await Promise.all(prior.map(item => readChapter(item.chapter, signal)));
      if (id !== request) return;
      const body = el("div", "case-body");
      const column = el("div", "case-record-column");
      const context = el("div", "case-context-column");
      releaseGraph?.();
      const graph = graphPanel(data.record_count, () => {
        opened.clear();
        try { sessionStorage.removeItem(progressKey); } catch {}
        if (data.chapter === 1) show(1);
        else window.location.hash = chapterHref(1);
      });
      releaseGraph = graph.close;
      const handoff = recordHandoff();
      const finish = data.chapter === data.chapter_count ? northCta() : null;
      const controls = navigation(data, (index, animate) => documents.openRecord(index, true, animate));
      const documents = documentPanel(data, (record, animate) => {
        const isNew = saveProgress(data.chapter, record);
        graph.show([...earlier, data], record, isNew, animate);
        handoff.show(record);
        controls.update();
        if (finish) finish.hidden = data.evidence.some(item => !opened.get(data.chapter).has(item.id));
      }, animateFirst);
      context.append(handoff.panel, disposition(data));
      column.append(controls.nav, documents.section, context);
      body.append(column, graph.section);
      content.replaceChildren(chapterHeader(data), body);
      placeChapterPlate(chapterPlate(data.day));
      if (finish) content.append(finish);
      const workdays = window.workdayArchive?.between(data);
      if (workdays) content.append(workdays);
      content.hidden = false;
      status.hidden = true;
    } catch (error) {
      if (id !== request) return;
      const retry = el("button", "case-retry", "Try again");
      retry.type = "button";
      retry.addEventListener("click", () => show(step));
      const first = el("a", null, "Open chapter one");
      first.href = chapterHref(1);
      status.replaceChildren(el("span", null, "The chapter could not be opened from the local archive."), retry, first);
    } finally {
      if (id === request) panel.removeAttribute("aria-busy");
    }
  }

  window.caseStory = {show, leave() {
    ++request;
    controller?.abort();
    releaseGraph?.();
  }};
})();
