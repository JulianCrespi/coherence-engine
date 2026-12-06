/* Chapter reader. Text and graph edges come from the day-bounded Relate projection. */
(() => {
  const panel = document.getElementById("case-story");
  const status = panel.querySelector(".case-status");
  const content = panel.querySelector(".case-content");
  const svgNS = "http://www.w3.org/2000/svg";
  const nextAction = ["Follow the incident", "Follow the investigation", "Find the escalation owner", "Follow the next shift"];
  const traceQuestion = [
    "Can you trace Jules’s guidance to the passage he wrote?",
    "Which Jira ticket did Imani’s incident report refer to?",
    "Who sent the proposed ownership split, and whom did the message name?",
    "Who actually agreed? Inspect the meeting and the people behind its statements.",
    "What still needs publishing? Follow the shared topic from operator coverage to the open Jira task.",
  ];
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
  let releaseMap;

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

  function navigation(data) {
    const nav = el("nav", "case-navigation");
    nav.setAttribute("aria-label", "Case chapters");
    const prev = el("a", "case-prev");
    prev.href = data.chapter > 1 ? chapterHref(data.chapter - 1) : "#story";
    prev.append(icon("arrow-right"), el("span", null, data.chapter > 1 ? "Previous chapter" : "Meet the company"));
    nav.append(prev);
    if (data.chapter < data.chapter_count) {
      const next = el("a", "case-next");
      next.href = chapterHref(data.chapter + 1);
      next.append(el("span", null, nextAction[data.chapter - 1] || "Next chapter"), icon("arrow-right"));
      nav.append(next);
    }
    return nav;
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

  function documentPanel(data, selectConnection) {
    const evidence = data.evidence;
    const section = el("section", "case-document");
    section.setAttribute("aria-label", "Evidence from daily work");
    const bar = el("div", "case-filebar");
    const app = el("div", "case-app");
    const sheet = el("div", "case-sheet");
    sheet.setAttribute("aria-live", "polite");
    const recordButtons = [];
    function show(index) {
      const record = evidence[index];
      const mark = el("span", "case-app-mark");
      mark.dataset.app = appIcon(record.app);
      mark.append(icon(mark.dataset.app));
      app.replaceChildren(mark, el("strong", null, record.app));
      const head = el("h2", "case-doc-title", record.title);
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
      selectConnection(record);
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
        button.addEventListener("click", () => show(index));
        recordButtons.push(button);
        records.append(button);
      });
      section.append(records);
    }
    section.append(sheet);
    show(0);
    return section;
  }

  function recordHandoff(graph, inspect) {
    const panel = el("section", "case-record-handoff");
    panel.setAttribute("aria-label", "Connection and next action");
    panel.setAttribute("aria-live", "polite");
    const connection = el("h2", null, "Connection in Relate");
    const link = el("button", "case-record-link");
    link.type = "button";
    const next = el("h3", null, "Who can act next");
    const actor = el("strong", "case-next-actor");
    const action = el("p", "case-next-action");
    panel.append(connection, link, next, actor, action);
    let activeEdge;
    link.addEventListener("click", () => inspect(activeEdge, true));
    return {
      panel,
      show(record) {
        activeEdge = record.connection_id;
        const edge = graph.edges.find(edge => edge.id === activeEdge);
        const from = graph.nodes.find(node => node.id === edge.start);
        const to = graph.nodes.find(node => node.id === edge.end);
        link.replaceChildren(el("span", null, from.label),
          el("code", null, edge.label + " →"), el("span", null, to.label));
        link.setAttribute("aria-label", "Inspect " + from.label + " " + edge.label + " " + to.label);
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

  // A chapter is a small connected path, sometimes with a three-way junction.
  // Order by actual incidence. Keep arrow direction from the stored relationship.
  function pathMap(graph, onSelect) {
    const board = el("div", "case-path-map");
    board.setAttribute("role", "group");
    board.setAttribute("aria-label", "All chapter relationships");
    const neighbors = new Map(graph.nodes.map(node => [node.id, []]));
    const labels = new Map(graph.nodes.map(node => [node.id, node.label]));
    for (const edge of graph.edges) {
      neighbors.get(edge.start).push(edge.end);
      neighbors.get(edge.end).push(edge.start);
    }
    const junction = graph.nodes.find(node => neighbors.get(node.id).length === 3);
    board.classList.toggle("case-map-branched", Boolean(junction));
    const branches = junction ? neighbors.get(junction.id).map(first => {
      const branch = [first];
      let parent = junction.id;
      let next = neighbors.get(first).find(id => id !== parent);
      while (next && next !== junction.id && !branch.includes(next)) {
        parent = branch.at(-1);
        branch.push(next);
        next = neighbors.get(next).find(id => id !== parent);
      }
      return branch;
    }) : [];
    const shortTree = branches.length === 3 && graph.edges.length === graph.nodes.length - 1 &&
      branches.every(branch => branch.length <= 2);
    const order = [];
    let id = graph.nodes.find(node => neighbors.get(node.id).length <= 1)?.id;
    while (id && !order.includes(id)) {
      order.push(id);
      id = neighbors.get(id).find(next => !order.includes(next));
    }

    const vertices = new Map(graph.nodes.map(node => {
      const item = el("div", "case-map-vertex");
      item.append(icon(nodeIcon(node.kind)), el("span", null, node.label));
      board.append(item);
      return [node.id, item];
    }));
    const controls = graph.edges.map((edge, index) => {
      const button = el("button", "case-map-link");
      button.type = "button";
      button.setAttribute("aria-label", "Select " + labels.get(edge.start) + " · " + edge.label + " · " + labels.get(edge.end));
      button.setAttribute("aria-pressed", "false");
      const code = el("code");
      // Keep native types legible when a vertical link shares a narrow column.
      const tokens = edge.label.split("_");
      tokens.forEach((word, i) => {
        if (i) code.append("_", document.createElement("wbr"));
        code.append(word);
      });
      button.append(code, el("span", "case-native-arrow"));
      button.addEventListener("click", () => onSelect(index));
      board.append(button);
      return button;
    });

    function arrange(width) {
      if (!width) return;
      const narrow = width < 550;
      const points = new Map();
      let columns;
      if (junction && graph.nodes.length === 4) {
        columns = narrow ? 2 : 3;
        const slots = narrow ? [[0, 0], [1, 1], [0, 2]] : [[0, 0], [1, 1], [2, 0]];
        points.set(junction.id, narrow ? [0, 1] : [1, 0]);
        neighbors.get(junction.id).forEach((id, i) => points.set(id, slots[i]));
      } else if (shortTree) {
        columns = narrow ? 2 : 3;
        points.set(junction.id, narrow ? [0, 2] : [1, 1]);
        const slots = narrow ?
          [[[0, 1], [0, 0]], [[1, 2], [1, 1]], [[0, 3], [0, 4]]] :
          [[[0, 1], [0, 0]], [[1, 2], [1, 3]], [[2, 1], [2, 0]]];
        branches.forEach((branch, i) => branch.forEach((key, j) => points.set(key, slots[i][j])));
      } else if (order.length === graph.nodes.length) {
        columns = narrow ? 1 : Math.min(order.length, width >= 850 && order.length <= 4 ? 4 : 3);
        order.forEach((id, i) => {
          const row = Math.floor(i / columns);
          const col = row % 2 ? columns - 1 - i % columns : i % columns;
          points.set(id, [col, row]);
        });
      } else {
        // A different topology still exposes every real endpoint and relationship.
        board.classList.add("case-map-list");
        for (const vertex of vertices.values()) vertex.hidden = true;
        controls.forEach((button, i) => {
          const edge = graph.edges[i];
          button.replaceChildren(labels.get(edge.start) + " → " + edge.label + " → " + labels.get(edge.end));
        });
        return;
      }
      const tracks = Array.from({length: columns * 2 - 1}, (_, i) => i % 2 === 0 ? "minmax(0, 1.25fr)" : "minmax(0, 1fr)");
      board.style.gridTemplateColumns = tracks.join(" ");
      board.classList.toggle("case-map-portrait", narrow);
      for (const [id, [x, y]] of points) {
        vertices.get(id).style.gridArea = (2 * y + 1) + " / " + (2 * x + 1);
      }
      controls.forEach((button, i) => {
        const edge = graph.edges[i];
        const [x1, y1] = points.get(edge.start);
        const [x2, y2] = points.get(edge.end);
        button.dataset.direction = x1 < x2 ? "right" : x1 > x2 ? "left" : y1 < y2 ? "down" : "up";
        button.style.gridArea = (y1 + y2 + 1) + " / " + (x1 + x2 + 1);
      });
    }
    const observer = new ResizeObserver(entries => arrange(entries[0].contentRect.width));
    observer.observe(board);
    return {
      board,
      stop: () => observer.disconnect(),
      select(index) {
        const focus = graph.edges[index];
        controls.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
        vertices.forEach((node, id) => node.classList.toggle("case-map-endpoint", id === focus.start || id === focus.end));
      },
    };
  }

  function graphPanel(data) {
    const graph = data.graph;
    const section = el("section", "case-relate");
    const heading = el("h2", "case-relate-title");
    heading.append(icon("graph"), el("span", null, "Trace the evidence in Relate"));
    const top = el("div", "case-relate-top");
    top.append(heading);
    const question = el("p", "case-trace-question", traceQuestion[data.chapter - 1]);
    const line = el("div", "case-edge");
    const stored = el("details", "case-stored");
    const detail = el("div", "case-node-detail");
    detail.setAttribute("aria-live", "polite");
    let selector;
    const path = pathMap(graph, render);
    releaseMap = path.stop;
    const linkCaption = index => "Link " + (Number(index) + 1) + " of " + graph.edges.length;
    function render(index) {
      path.select(index);
      if (selector) {
        selector.querySelector("select").value = String(index);
        selector.querySelector(".case-choice-text").textContent = linkCaption(index);
      }
      const edge = graph.edges[index];
      const from = graph.nodes.find(node => node.id === edge.start);
      const to = graph.nodes.find(node => node.id === edge.end);
      stored.open = false;
      const edgeDetails = el("dl");
      for (const [name, value] of [["Native relationship", edge.id], ["From", from.id], ["To", to.id], ["Recorded", "Day " + edge.day]]) {
        const pair = el("div");
        pair.append(el("dt", null, name), el("dd", null, value));
        edgeDetails.append(pair);
      }
      stored.replaceChildren(el("summary", null, "Inspect the stored link"), edgeDetails);
      function nodeButton(node) {
        const button = el("button", "case-node");
        button.type = "button";
        button.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-label", "Inspect " + node.label);
        const label = el("span");
        const kind = node.kind.replace(/([a-z])([A-Z])/g, "$1 $2");
        label.append(el("small", null, kind), el("strong", null, node.label));
        button.append(icon(nodeIcon(node.kind)), label);
        button.addEventListener("click", () => {
          const wasOpen = button.getAttribute("aria-pressed") === "true";
          line.querySelectorAll(".case-node").forEach(other => other.setAttribute("aria-pressed", "false"));
          button.setAttribute("aria-pressed", String(!wasOpen));
          detail.replaceChildren();
          detail.hidden = wasOpen;
          if (!wasOpen) {
            const person = data.people.find(person => node.kind === "Person" && person.name === node.label);
            const record = data.evidence.find(record => record.id === node.id);
            const note = person ? [person.role, person.team].filter(Boolean).join(" · ") : (record?.excerpt || node.detail);
            detail.append(el("strong", null, node.label));
            if (note && note !== node.label) detail.append(el("p", null, note));
            detail.append(el("code", null, node.id));
          }
        });
        return button;
      }
      const relation = el("div", "case-predicate");
      relation.append(el("code", null, edge.label), el("span", "case-edge-arrow"));
      line.replaceChildren(nodeButton(from), relation, nodeButton(to));
      detail.replaceChildren();
      detail.hidden = true;
    }
    if (graph.edges.length) {
      if (graph.edges.length > 1) {
        selector = choice("Choose a graph relationship", graph.edges.map((edge, i) =>
          [i, "Link " + (i + 1) + " · " + edge.label]), 0, value => render(Number(value)), linkCaption);
      }
      render(0);
    } else {
      line.append(el("p", null, "This chapter has no relationship to inspect."));
      detail.hidden = true;
    }
    const caption = el("p", "case-trace-caption", "Relate reconstructed these connections from dated work records after the simulation. The highlighted link belongs to the selected record.");
    const inspector = el("div", "case-inspector-heading");
    inspector.append(el("h3", null, "Selected relationship"));
    if (selector) inspector.append(selector);
    heading.tabIndex = -1;
    section.append(top, question, path.board, caption, inspector, line, detail);
    if (graph.edges.length) section.append(stored);
    return {
      section,
      inspect(id, moveFocus = false) {
        render(graph.edges.findIndex(edge => edge.id === id));
        if (moveFocus) {
          stored.open = true;
          heading.focus();
        }
      },
    };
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
    const id = ++request;
    controller?.abort();
    controller = new AbortController();
    content.hidden = true;
    status.hidden = false;
    status.replaceChildren("Opening the archive…");
    panel.setAttribute("aria-busy", "true");
    try {
      const response = await fetch("/api/story?chapter=" + encodeURIComponent(Number.isInteger(chapter) && chapter > 0 ? chapter : 1),
        {signal: controller.signal});
      if (!response.ok) throw new Error("Unavailable chapter");
      const data = await response.json();
      if (id !== request) return;
      const body = el("div", "case-body");
      const column = el("div", "case-record-column");
      const context = el("div", "case-context-column");
      releaseMap?.();
      const graph = graphPanel(data);
      const handoff = recordHandoff(data.graph, graph.inspect);
      column.append(documentPanel(data, record => {
        handoff.show(record);
        graph.inspect(record.connection_id);
      }));
      context.append(handoff.panel, disposition(data));
      body.append(column, context);
      content.replaceChildren(chapterHeader(data), body, graph.section);
      placeChapterPlate(chapterPlate(data.day));
      if (data.chapter === data.chapter_count) content.append(northCta());
      const workdays = window.workdayArchive?.between(data);
      if (workdays) content.append(workdays);
      content.append(navigation(data));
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

  window.caseStory = {show};
})();
