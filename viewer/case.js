/* Chapter reader. Text and graph edges come from the day-bounded Relate projection. */
(() => {
  const panel = document.getElementById("case-story");
  const status = panel.querySelector(".case-status");
  const content = panel.querySelector(".case-content");
  const svgNS = "http://www.w3.org/2000/svg";
  const beats = [
    {step: "Spot the risk", title: "Check before calling the reading current",
      context: "A reading can arrive as soon as the network reconnects and still be too old for Flint Pier to use.",
      image: "jules", alt: "Jules looks at the sensor readings on his workstation.",
      subject: "Jules", role: "Reliability engineer · Aster Harbor", action: "Check how old the reading can be under the customer’s contract before Sales calls it current.",
      next: "See what failed"},
    {step: "Find the error", title: "Trace the stale reading to its cause",
      context: "Imani, Aster Harbor’s telemetry lead, found that the Tideglass sensor console used arrival time to estimate the reading’s age.",
      image: "signal-loss", alt: "A cold-storage temperature sensor and network enclosure at Flint Pier.",
      subject: "Flint Pier depot", role: "Incident reported by Imani · Telemetry lead", action: "Replay an old sample and compare its device time with its delivery time.",
      next: "Find who can respond"},
    {step: "Check coverage", title: "Work out who takes the call",
      context: "Imani checks who covers reports from operators. HarborQueue forwards stored readings when the network reconnects.",
      image: "imani", alt: "Imani points to two traces on her monitor.",
      subject: "Imani", role: "Telemetry platform lead · Aster Harbor", action: "Confirm HarborQueue’s contact coverage while Aster Harbor assigns an owner.",
      next: "See who takes ownership"},
    {step: "Name the owner", title: "Give Support one owner",
      context: "Jules takes ownership of reports from Flint Pier. Imani checks the timestamps and the customer’s contract.",
      image: "jules", alt: "Jules wears a headset while reviewing data.",
      subject: "Jules", role: "Reliability engineer · Aster Harbor", action: "Send suspected misses to Jules. Include both deliveries if the same reading arrives twice.",
      next: "See the Flint Pier outcome"},
    {step: "Case outcome"},
  ];
  const connections = {
    MENTIONS_CONCEPT: "Connects to topic",
    REFERS_TO_RECORD: "Points to",
    NAMED_AS_RECIPIENT: "Receives",
    SAID: "Said in the meeting",
  };
  const portraits = {Jules: "jules", Imani: "imani", Inez: "inez"};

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
      const response = await judgeSite.request("/api/story?chapter=" + chapter, {signal});
      if (!response.ok) throw new Error("Unavailable chapter");
      archive.set(chapter, await response.json());
    }
    return archive.get(chapter);
  }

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
    use.setAttribute("href", "story-icons.svg#" + id);
    svg.append(use);
    return svg;
  }

  function appIcon(name) {
    const app = String(name).toLowerCase();
    if (app.includes("mail")) return "email";
    if (app.includes("meeting")) return "zoom";
    return ["slack", "jira", "zoom", "confluence", "git", "notion", "drive", "crm"].find(key => app.includes(key)) || "document";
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

  function caseSteps(data) {
    const nav = el("nav", "story-beats");
    nav.setAttribute("aria-label", "Flint Pier story chapters");
    for (const chapter of data.chapters) {
      const link = el("a", "story-beat");
      link.href = chapterHref(chapter.chapter);
      link.append(el("span", null, "Day " + chapter.day),
        el("strong", null, beats[chapter.chapter - 1].step));
      if (chapter.chapter === data.chapter) link.setAttribute("aria-current", "step");
      else link.addEventListener("click", event => { animateNextChapter = event.detail > 0; });
      nav.append(link);
    }
    return nav;
  }

  function organizationMark(name, role, mark) {
    const label = el("div", "story-brand");
    const badge = el("span", "story-company-mark");
    badge.dataset.company = mark;
    badge.append(icon(mark));
    const nameplate = el("span", null);
    nameplate.append(el("strong", null, name), el("small", null, role));
    label.append(badge, nameplate);
    return label;
  }

  function actorMark(name) {
    const avatar = el("span", "story-avatar");
    if (portraits[name]) {
      const image = el("img");
      image.src = "scenes/" + portraits[name] + ".webp";
      image.alt = "";
      avatar.append(image);
    } else {
      avatar.append(icon(name === "Operators" ? "people" : name === "Support" ? "agent" : "person"));
    }
    return avatar;
  }

  function fillAction(action, record, next) {
    const [name, role] = record.handoff.person.split(" · ");
    const affiliation = name === "Elias" ? "Vendor contact · HarborQueue" : role ||
      (name === "Operators" ? "Flint Pier" : "Aster Harbor");
    const person = el("div");
    person.append(el("strong", null, name), el("span", null, affiliation));
    const body = el("div");
    body.append(el("p", "story-action-label", "Who acts next"), person, el("p", null, next));
    action.replaceChildren(actorMark(name), body);
  }

  function chapterScene(data) {
    const beat = beats[data.chapter - 1];
    const chapter = el("section", "story-scene");
    const copy = el("div", "story-scene-copy");
    const heading = el("h1", "story-title", beat.title);
    heading.tabIndex = -1;
    copy.append(heading, el("p", "story-decision", beat.context));

    const action = el("div", "story-action");
    action.setAttribute("aria-live", "polite");
    const connection = el("div", "story-connection");
    const brand = el("div", "story-connection-title");
    const app = el("span", "story-source-app");
    brand.append(icon("graph"), el("strong", null, "Neo4j Relate"), app);
    const bridge = el("div", "story-bridge");
    bridge.setAttribute("aria-live", "polite");
    connection.append(brand, bridge);

    const forward = el("a", "case-next story-forward");
    forward.href = chapterHref(data.chapter + 1);
    forward.addEventListener("click", event => { animateNextChapter = event.detail > 0; });
    forward.append(el("span", null, beat.next), icon("arrow-right"));
    const follow = el("div", "story-follow");
    follow.append(action, connection, forward);

    const photo = el("figure", "story-scene-photo");
    const image = el("img");
    image.src = "scenes/" + beat.image + ".webp";
    image.alt = beat.alt;
    image.width = 1200;
    image.height = 800;
    const caption = el("figcaption");
    const credit = el("div", "story-photo-credit");
    credit.append(el("strong", null, beat.subject), el("span", null, beat.role));
    caption.append(credit);
    photo.append(image, caption);
    chapter.append(copy, photo, follow);

    return {
      chapter,
      show(record, animate) {
        fillAction(action, record, record === data.evidence[0] ? beat.action : record.handoff.action);

        app.replaceChildren(icon(appIcon(record.app)), el("span", null, record.app));
        const edge = data.graph.edges.find(edge => edge.id === record.connection_id);
        const source = data.graph.nodes.find(node => node.id === edge.start);
        const target = data.graph.nodes.find(node => node.id === edge.end);
        const endpoint = (node, glyph) => {
          const cell = el("span", "story-bridge-node");
          cell.append(icon(glyph), el("span", null, node.label));
          return cell;
        };
        const relation = el("span", "story-bridge-relation", connections[edge.label] || edge.label);
        relation.append(el("i", "case-edge-arrow"));
        bridge.toggleAttribute("data-reveal", animate);
        bridge.replaceChildren(endpoint(source, source.kind === "Person" || edge.label === "NAMED_AS_RECIPIENT" ?
          "person" : appIcon(record.app)), relation, endpoint(target, nodeIcon(target.kind)));
      },
    };
  }

  function chapterOutcome(openPublicationTask) {
    const chapter = el("section", "story-outcome");
    const heading = el("h1", null, "Flint Pier has someone to call");
    heading.tabIndex = -1;
    chapter.append(heading, el("p", "outcome-context",
      "The outage made old temperature readings look current."));

    const summary = el("div", "outcome-summary");
    const change = el("section", "outcome-part outcome-changed");
    change.append(el("h2", null, "What changed for Flint Pier"));
    const contacts = el("ul", "outcome-contacts");
    for (const [name, responsibility] of [
      ["Inez", "People Operations lead · Temporary operator contact"],
      ["Jules", "Reliability engineer · Owns escalations from Support"],
    ]) {
      const row = el("li");
      const person = el("div");
      person.append(el("strong", null, name), el("p", null, responsibility));
      row.append(actorMark(name), person);
      contacts.append(row);
    }
    change.append(contacts);

    const relate = el("section", "outcome-part outcome-relate");
    const sources = el("ul", "outcome-apps");
    for (const app of ["Zoom", "Slack", "Jira"]) {
      const item = el("li");
      item.append(icon(appIcon(app)), el("span", null, app));
      sources.append(item);
    }
    relate.append(el("h2", null, "What Relate made possible"),
      el("p", null, "Relate links the Zoom decision, Slack coverage, and Jira task."),
      sources, el("p", "outcome-topic", "Escalation ownership"));

    const open = el("section", "outcome-part outcome-open");
    const task = el("button", "outcome-task", "View PROD-116 in Jira evidence");
    task.type = "button";
    task.addEventListener("click", event => openPublicationTask(event.detail > 0));
    open.append(el("h2", null, "Still open"),
      el("p", null, "Product lead Lian still needs to publish the support route."),
      el("p", null, "Imani’s timestamp and contract checks and the handoff date are pending. Customer resolution remains unverified."),
      task);
    summary.append(change, relate, open);

    const forward = el("a", "case-next story-forward",
      judgeSite.hosted ? "Replay the North handoff" : "Test a live handoff at North");
    forward.href = "#respond";
    forward.append(icon("arrow-right"));
    chapter.append(summary, forward);
    return chapter;
  }

  function disclosure(title, iconName, hint) {
    const details = el("details", "story-disclosure");
    const summary = el("summary");
    summary.append(icon(iconName), el("strong", null, title), el("span", null, hint), icon("chevron"));
    const body = el("div", "story-disclosure-body");
    details.append(summary, body);
    return {details, body};
  }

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
      const action = el("div", "story-action case-evidence-action");
      fillAction(action, record, record.handoff.action);
      const focus = el("details", "case-source-details");
      focus.append(el("summary", null, "Reading as Jules"), el("p", null, record.jules_focus));
      sheet.replaceChildren(context, head, byline, passage, action, focus, sourceDetails(record));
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
    let expanded = true;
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
      ctx.strokeStyle = getComputedStyle(section).getPropertyValue("--control").trim();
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

    return {section, show, reveal: followCurrent, close() {
      cancelAnimationFrame(frame);
      observer.disconnect();
    }};
  }

  async function show(step = 1, workday = null) {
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
      releaseGraph?.();
      const graph = graphPanel(data.record_count, () => {
        opened.clear();
        try { sessionStorage.removeItem(progressKey); } catch {}
        if (data.chapter === 1) show(1);
        else window.location.hash = chapterHref(1);
      });
      releaseGraph = graph.close;
      const scene = data.chapter === data.chapter_count ? null : chapterScene(data);
      const evidence = disclosure("See the evidence", "document",
        data.evidence.length + (data.evidence.length === 1 ? " source record" : " source records"));
      evidence.details.open = true;
      const documents = documentPanel(data, (record, animate) => {
        const isNew = saveProgress(data.chapter, record);
        scene?.show(record, isNew && animate);
        graph.show([...earlier, data], record, isNew, animate);
      }, animateFirst);
      const evidenceBody = el("div", "case-body");
      const sourceColumn = el("div", "case-record-column");
      sourceColumn.append(documents.section);
      const people = disclosure("People and agents", "people", "");
      people.details.open = true;
      people.body.append(disposition(data));
      sourceColumn.append(people.details);
      evidenceBody.append(sourceColumn, graph.section);
      evidence.body.append(evidenceBody);
      let evidenceOpen = true;
      evidence.details.addEventListener("toggle", () => {
        const opened = !evidenceOpen && evidence.details.open;
        evidenceOpen = evidence.details.open;
        if (!opened || !evidence.details.isConnected || panel.closest("[hidden]")) return;
        if (evidence.details.getBoundingClientRect().top > innerHeight * .35) {
          evidence.details.scrollIntoView({block: "start", behavior: "instant"});
        }
        graph.reveal();
      });
      const days = disclosure("Explore the 20 workdays", "calendar", "November 2–27");
      const companies = el("div", "story-companies");
      companies.append(organizationMark("Aster Harbor", "Sensor maker", "aster"),
        organizationMark("Flint Pier Logistics", "Cold-storage customer", "flint"));
      if (data.chapter === 3) companies.append(organizationMark("HarborQueue", "Sensor data delivery vendor", "harborqueue"));
      companies.append(el("p", "story-simulated", "Simulation · Day " + data.day + " of 20"));
      const story = scene?.chapter ?? chapterOutcome(animate => {
        const jira = data.evidence.findIndex(record => record.source === "corpus/jira/PROD-116.json");
        evidence.details.open = true;
        documents.openRecord(jira, true, animate);
        evidence.details.scrollIntoView({block: "start", behavior: "instant"});
      });
      content.replaceChildren(companies, caseSteps(data), story, evidence.details, days.details);
      let selectedDay = workday ?? data.day;
      days.details.addEventListener("toggle", () => {
        if (!days.details.isConnected || panel.closest("[hidden]")) return;
        if (days.details.open) {
          window.workdayArchive.embed(days.body, selectedDay);
        } else {
          selectedDay = window.workdayArchive.selected();
          window.workdayArchive.leave();
        }
      });
      if (workday) {
        days.details.open = true;
        requestAnimationFrame(() => days.details.querySelector("summary").focus());
      }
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
