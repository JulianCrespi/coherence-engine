(() => {
  "use strict";

  const get = id => document.getElementById(id);
  const graphView = get("graph-view");
  const drawing = get("network-drawing");
  const svg = get("network-svg");
  const slider = get("graph-day");
  const inspector = get("network-changes");
  const locale = new Intl.DateTimeFormat("en", {
    weekday: "short", month: "short", day: "numeric", timeZone: "UTC",
  });
  const HIGHLIGHTS = { added: "New", stronger: "Strengthened", weaker: "Weakened", removed: "Removed" };
  let snapshots = [];
  let selectedIndex = 0;
  let selectedNode = null;
  let followLatest = true;
  let fetching = false;

  function html(tag, text) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    return item;
  }

  function shape(tag, attributes, text) {
    const item = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
    if (text) item.textContent = text;
    return item;
  }

  function indexEdges(edges) {
    return new Map(edges.map(([source, target, weight]) => [
      JSON.stringify([source, target].sort()), { source, target, weight },
    ]));
  }

  function dayDifference(current, previous) {
    const nodes = new Map(current.nodes.map(node => [node.id, node]));
    const oldNodes = new Map((previous?.nodes || []).map(node => [node.id, node]));
    const before = indexEdges(previous?.edges || []);
    const after = indexEdges(current.edges);
    const edges = [];
    for (const [key, edge] of after) {
      const old = before.get(key);
      const delta = old ? edge.weight - old.weight : 0;
      let kind = "steady";
      if (previous && !old) kind = "added";
      else if (delta > 0.000001) kind = "stronger";
      else if (delta < -0.000001) kind = "weaker";
      edges.push({ ...edge, kind, delta, previousWeight: old?.weight });
    }
    for (const [key, edge] of before) {
      if (!after.has(key)) edges.push({ ...edge, kind: "removed", delta: -edge.weight });
    }
    return {
      edges,
      added: previous ? current.nodes.filter(node => !oldNodes.has(node.id)) : [],
      removed: (previous?.nodes || []).filter(node => !nodes.has(node.id)),
    };
  }

  function networkMetrics(snapshot) {
    const people = new Map(snapshot.nodes.filter(node => !node.external).map(node => [node.id, node.team]));
    const crossTeam = snapshot.edges.filter(([a, b]) => people.has(a) && people.has(b) && people.get(a) !== people.get(b));
    const average = crossTeam.length ? crossTeam.reduce((sum, edge) => sum + edge[2], 0) / crossTeam.length : null;
    return { crossTeam: crossTeam.length, average };
  }

  function positions(width, height) {
    const catalog = new Map();
    for (const snapshot of snapshots) {
      for (const node of snapshot.nodes) catalog.set(node.id, node);
    }
    const allNodes = [...catalog.values()].sort((a, b) =>
      Number(a.external) - Number(b.external) || a.team.localeCompare(b.team) || a.label.localeCompare(b.label));
    const horizontal = width / 2 - (width < 480 ? 54 : 106);
    const vertical = height / 2 - 43;
    return new Map(allNodes.map((node, index) => {
      const angle = Math.PI * (2 * index / allNodes.length - 0.5);
      const cosine = Math.cos(angle);
      return [node.id, {
        ...node, x: width / 2 + horizontal * cosine, y: height / 2 + vertical * Math.sin(angle), cosine,
      }];
    }));
  }

  function setSelected(id) {
    selectedNode = selectedNode === id ? null : id;
    renderGraph();
  }

  function draw(current, delta) {
    const width = Math.max(260, Math.floor(drawing.clientWidth));
    const height = width < 480 ? 335 : Math.min(440, Math.round(width * 0.64));
    const nodes = positions(width, height);
    const hasFocus = svg.contains(document.activeElement);
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.replaceChildren();
    const drawOrder = [...delta.edges].sort((a, b) => Number(a.kind !== "steady") - Number(b.kind !== "steady"));
    for (const edge of drawOrder) {
      const a = nodes.get(edge.source);
      const b = nodes.get(edge.target);
      if (!a || !b) continue;
      const muted = selectedNode && ![edge.source, edge.target].includes(selectedNode);
      svg.append(shape("line", {
        x1: a.x, y1: a.y, x2: b.x, y2: b.y,
        class: `network-edge ${edge.kind}${muted ? " muted" : ""}`,
        "stroke-width": 0.65 + Math.min(Math.log1p(edge.weight), 3.4) * 0.8,
      }));
    }
    const fresh = new Set(delta.added.map(node => node.id));
    const departed = new Set(delta.removed.map(node => node.id));
    for (const node of [...current.nodes, ...delta.removed]) {
      const at = nodes.get(node.id);
      const state = departed.has(node.id) ? "departed" : fresh.has(node.id) ? "arrived" :
        node.external ? "external" : "internal";
      const group = shape("g", {
        class: `network-node ${state}${selectedNode === node.id ? " selected" : ""}`,
        transform: `translate(${at.x} ${at.y})`,
        tabindex: 0, role: "button", "aria-pressed": String(selectedNode === node.id),
        "aria-label": `${node.label}, ${node.team}${state === "departed" ? ", removed at this checkpoint" : ""}`,
      });
      group.append(shape("circle", { r: node.lead ? 8 : 6.3 }));
      const sideways = Math.abs(at.cosine) > 0.3;
      const name = width < 480 && node.external ? node.label.split(" ")[0] : node.label;
      const label = name.length > (width < 480 ? 9 : 16)
        ? name.slice(0, width < 480 ? 8 : 15) + "…" : name;
      group.append(shape("text", {
        x: sideways ? Math.sign(at.cosine) * 11 : 0,
        y: sideways ? 4 : at.y < height / 2 ? -13 : 22,
        "text-anchor": !sideways ? "middle" : at.cosine < 0 ? "end" : "start",
      }, label));
      group.append(shape("title", {}, `${node.label} · ${node.team}`));
      group.addEventListener("click", () => setSelected(node.id));
      group.addEventListener("keydown", event => {
        if (!["Enter", " "].includes(event.key)) return;
        event.preventDefault();
        setSelected(node.id);
      });
      svg.append(group);
      if (hasFocus && selectedNode === node.id) group.focus();
    }
  }

  function edgeDescription(edge, nodes) {
    const label = id => nodes.get(id)?.label || id;
    const pair = `${label(edge.source)} ↔ ${label(edge.target)}`;
    const weight = edge.weight.toFixed(4);
    if (edge.kind === "removed") return `${pair} · was ${weight}`;
    if (edge.previousWeight !== undefined && edge.kind !== "steady") {
      return `${pair} · ${edge.previousWeight.toFixed(4)} → ${weight}`;
    }
    return `${pair} · ${weight}`;
  }

  function showChanges(current, delta, previous) {
    const title = get("network-inspector-title");
    const roster = get("graph-roster");
    const allNodes = new Map([...current.nodes, ...delta.removed].map(node => [node.id, node]));
    const focus = allNodes.get(selectedNode);
    const metric = networkMetrics(current);
    const baseline = networkMetrics(snapshots[0]);
    const average = metric.average?.toFixed(2) ?? "—";
    get("graph-metrics").textContent = `${current.nodes.length} participants · ${current.edges.length} ties\n` +
      `${metric.crossTeam} cross-team ties · mean weight ${average}` +
      (previous ? `\nDay 1 had ${baseline.crossTeam} cross-team ties at ${baseline.average?.toFixed(2) ?? "—"}` : "");
    const nodeNotes = [];
    if (delta.added.length) nodeNotes.push(`Appeared: ${delta.added.map(node => node.label).join(", ")}`);
    if (delta.removed.length) nodeNotes.push(`Left the graph: ${delta.removed.map(node => node.label).join(", ")}`);
    roster.textContent = nodeNotes.join("\n");
    roster.hidden = !nodeNotes.length;
    inspector.replaceChildren();

    const visibleEdges = focus
      ? delta.edges.filter(edge => [edge.source, edge.target].includes(focus.id)) : delta.edges;
    const categories = focus ? { ...HIGHLIGHTS, steady: "Unchanged" } : HIGHLIGHTS;
    title.textContent = focus ? focus.label : "What changed";
    if (focus) {
      const clear = html("button", "Show everyone’s changes");
      clear.type = "button";
      clear.className = "clear-focus";
      clear.addEventListener("click", () => setSelected(focus.id));
      inspector.append(html("p", focus.team), clear);
    }
    if (!previous && !focus) {
      inspector.append(html("p", "This is the first saved graph. Move the slider to compare with it."));
      return;
    }
    const gains = visibleEdges.filter(edge => edge.kind === "stronger")
      .sort((a, b) => b.delta - a.delta).slice(0, 3);
    if (gains.length) {
      const preview = html("section");
      preview.className = "top-ties";
      preview.append(html("h4", "Largest gains"));
      const list = html("ul");
      for (const edge of gains) list.append(html("li", edgeDescription(edge, allNodes)));
      preview.append(list);
      inspector.append(preview);
    }
    let groups = 0;
    for (const [kind, label] of Object.entries(categories)) {
      const edges = visibleEdges.filter(edge => edge.kind === kind)
        .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta) || b.weight - a.weight);
      if (!edges.length) continue;
      groups += 1;
      const details = html("details");
      details.open = kind === "added" && edges.length <= 4;
      details.append(html("summary", `${label} · ${edges.length}`));
      const list = html("ul");
      for (const edge of edges) list.append(html("li", edgeDescription(edge, allNodes)));
      details.append(list);
      inspector.append(details);
    }
    if (!groups) inspector.append(html("p", "No relationship changes in these two checkpoints."));
  }

  function renderGraph() {
    if (graphView.hidden || !snapshots.length) return;
    const current = snapshots[selectedIndex];
    const previous = snapshots[selectedIndex - 1];
    const delta = dayDifference(current, previous);
    if (selectedNode && ![...current.nodes, ...delta.removed].some(node => node.id === selectedNode)) selectedNode = null;
    slider.disabled = false;
    slider.max = snapshots.length;
    slider.value = selectedIndex + 1;
    const date = locale.format(new Date(`${current.date}T12:00:00Z`));
    slider.setAttribute("aria-valuetext", `Day ${current.day}, ${date}`);
    get("graph-day-output").textContent = `Day ${current.day} · ${date}`;
    get("graph-date").textContent = previous ? `Compared with Day ${previous.day}` : "First saved checkpoint";
    draw(current, delta);
    showChanges(current, delta, previous);
  }

  async function refresh() {
    if (graphView.hidden || fetching) return;
    const error = get("graph-error");
    fetching = true;
    try {
      const response = await fetch("/network", { cache: "no-store" });
      if (!response.ok) throw new Error("Network unavailable");
      const data = await response.json();
      error.hidden = true;
      if (data.snapshots.length !== snapshots.length) {
        snapshots = data.snapshots;
        if (followLatest) selectedIndex = Math.max(0, snapshots.length - 1);
        renderGraph();
      }
    } catch {
      error.textContent = snapshots.length ? "Live refresh paused. Showing the saved graph already loaded." :
        "The network is unavailable. Retrying automatically.";
      error.hidden = false;
    } finally {
      fetching = false;
    }
  }

  function switchView() {
    const showGraph = window.location.hash === "#graph";
    const showRelate = window.location.hash === "#relate";
    document.body.dataset.view = showGraph ? "graph" : showRelate ? "relate" : "story";
    get("story-view").hidden = showGraph || showRelate;
    graphView.hidden = !showGraph;
    get("relate-view").hidden = !showRelate;
    for (const [id, current] of [["graph-link", showGraph], ["story-link", !showGraph && !showRelate], ["relate-link", showRelate]]) {
      if (current) get(id).setAttribute("aria-current", "page");
      else get(id).removeAttribute("aria-current");
    }
    if (showGraph) {
      renderGraph();
      refresh();
    }
  }

  slider.addEventListener("input", () => {
    selectedIndex = Number(slider.value) - 1;
    followLatest = selectedIndex === snapshots.length - 1;
    renderGraph();
  });
  new ResizeObserver(() => {
    if (!graphView.hidden && snapshots.length) {
      const current = snapshots[selectedIndex];
      draw(current, dayDifference(current, snapshots[selectedIndex - 1]));
    }
  }).observe(drawing);
  window.addEventListener("hashchange", switchView);
  switchView();
  window.setInterval(refresh, 20000);
})();
