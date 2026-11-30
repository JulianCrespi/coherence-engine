"use strict";

const el = id => document.getElementById(id);
const url = new URL(location.href);
const modes = new Set(["graph", "person", "passages", "style"]);
const colors = ["#137797", "#854892", "#167959", "#9a4b0d", "#ab3a60", "#3a5caa", "#536c22", "#745b26"];
const defaults = {size: 9, palette: "types", edgeLabels: true, order: []};
const storageKey = "aster-harbor-graph-styling";
let style = {...defaults};
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (saved && Array.isArray(saved.order) && saved.size >= 5 && saved.size <= 18) style = {...defaults, ...saved};
} catch {}
let graph;
let nodes = new Map();
let adjacency = new Map();
let positions = new Map();
let selected;
let mode = modes.has(url.searchParams.get("mode")) ? url.searchParams.get("mode") : "graph";
let graphMode = mode === "person" ? "person" : "graph";
let person = url.searchParams.get("person") || "";
let zoom = 1;
let extent = [0, 0];
let revision = 0;
let drawNodes = new Map();
let drawnEdges = [];

el("day").value = url.searchParams.get("day") || "20";
if ([...el("scope").options].some(option => option.value === url.searchParams.get("scope"))) {
  el("scope").value = url.searchParams.get("scope");
}

function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function svg(tag, attributes = {}, content) {
  const item = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
  if (content !== undefined) item.textContent = content;
  return item;
}

function readParams(extra = {}) {
  return new URLSearchParams({day: el("day").value || "20", scope: el("scope").value, ...extra});
}

async function read(endpoint, params) {
  const response = await fetch(endpoint + "?" + params);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "The archive reader is unavailable.");
  return payload;
}

function save() {
  try { localStorage.setItem(storageKey, JSON.stringify(style)); } catch {}
}

function button(name, activate) {
  const item = element("button", name);
  item.type = "button";
  item.addEventListener("click", activate);
  return item;
}

function dateLabel(day) {
  if (day > 20) return "Final export";
  return day ? "Day " + day : "Initial record";
}

function drawStyle() {
  el("size").value = style.size;
  el("size-value").value = style.size;
  el("palette").value = style.palette;
  el("edge-labels").checked = style.edgeLabels;
  const options = style.order.map((kind, index) => {
    const item = element("li");
    const move = (offset, label) => {
      const control = button(label, () => {
        [style.order[index], style.order[index + offset]] = [style.order[index + offset], style.order[index]];
        applyStyle();
        el("type-order").children[index + offset].querySelector(offset < 0 ? "button" : "button + button").focus();
      });
      control.disabled = index + offset < 0 || index + offset >= style.order.length;
      control.setAttribute("aria-label", "Move " + kind + (offset < 0 ? " earlier" : " later"));
      return control;
    };
    item.append(move(-1, "↑"), move(1, "↓"), element("span", kind));
    return item;
  });
  el("type-order").replaceChildren(...options);
}

function applyStyle() {
  save();
  drawStyle();
  drawGraph();
}

function changeZoom(next, preserveCenter = true) {
  const viewport = el("viewport");
  const centerX = (viewport.scrollLeft + viewport.clientWidth / 2) / zoom;
  const centerY = (viewport.scrollTop + viewport.clientHeight / 2) / zoom;
  zoom = Math.min(3, Math.max(0.08, next));
  el("graph").setAttribute("width", Math.ceil(extent[0] * zoom));
  el("graph").setAttribute("height", Math.ceil(extent[1] * zoom));
  if (preserveCenter) {
    viewport.scrollLeft = centerX * zoom - viewport.clientWidth / 2;
    viewport.scrollTop = centerY * zoom - viewport.clientHeight / 2;
  }
}

function drawGraph() {
  if (!graph) return;
  positions = new Map();
  drawNodes = new Map();
  drawnEdges = [];
  const container = el("graph");
  if (!graph.nodes.length) {
    container.replaceChildren();
    extent = [0, 0];
    changeZoom(1, false);
    return;
  }
  const groups = new Map(style.order.map(kind => [kind, []]));
  for (const node of graph.nodes) groups.get(node.kind).push(node);
  const stepX = 295;
  const stepY = Math.max(39, style.size * 2 + 14);
  const columns = graph.nodes.length > 40 ? 5 : 3;
  const headings = svg("g");
  let y = 40;
  for (const [kind, entries] of groups) {
    if (!entries.length) continue;
    headings.append(svg("text", {x: 20, y, "font-weight": 700, "font-size": 17}, kind + " · " + entries.length));
    y += stepY;
    for (const [index, node] of entries.entries()) {
      positions.set(node.id, [28 + (index % columns) * stepX, y + Math.floor(index / columns) * stepY]);
    }
    y += Math.ceil(entries.length / columns) * stepY + 20;
  }
  const width = columns * stepX + 35;
  extent = [width, y];
  container.setAttribute("viewBox", "0 0 " + extent.join(" "));
  const marker = svg("marker", {id: "arrow", viewBox: "0 0 10 10", refX: 9, refY: 5,
    markerWidth: 6, markerHeight: 6, orient: "auto-start-reverse"});
  marker.append(svg("path", {d: "M 0 0 L 10 5 L 0 10 Z"}));
  const defs = svg("defs");
  defs.append(marker);
  const paths = svg("g");
  const edgeLabels = svg("g", {"font-size": 10, "aria-hidden": "true"});
  const parallel = new Map();
  for (const edge of graph.edges) {
    const [x1, y1] = positions.get(edge.source);
    const [x2, y2] = positions.get(edge.target);
    const pair = JSON.stringify([edge.source, edge.target].sort());
    const index = parallel.get(pair) || 0;
    parallel.set(pair, index + 1);
    const offset = 24 + 14 * index;
    const up = y1 === y2 ? -offset : 0;
    const bend = x1 === x2 ? offset : 0;
    const tx = x2 + (x1 === x2 ? style.size : Math.sign(x1 - x2) * style.size);
    const ty = y2 + (x1 === x2 && y1 === y2 ? -style.size : 0);
    const path = svg("path", {d: `M ${x1} ${y1} Q ${(x1 + x2)/2 + bend} ${(y1 + y2)/2 + up} ${tx} ${ty}`,
      "marker-end": "url(#arrow)"});
    path.append(svg("title", {}, nodes.get(edge.source).name + " → " + edge.kind + " → " + nodes.get(edge.target).name));
    const label = svg("text", {class: "edge-label", x: (x1 + tx)/2 + bend/2, y: (y1 + ty)/2 + up/2},
      edge.kind);
    paths.append(path);
    edgeLabels.append(label);
    drawnEdges.push({edge, path, label});
  }
  const marks = svg("g", {"font-size": 13});
  for (const node of graph.nodes) {
    const [x, top] = positions.get(node.id);
    const group = svg("g", {class: "node", role: "button", tabindex: 0, "aria-label": node.name + ", " + node.kind,
      transform: `translate(${x} ${top})`});
    const color = style.palette === "mono" ? colors[0] : colors[graph.kinds.indexOf(node.kind) % colors.length];
    group.append(svg("title", {}, node.name),
      svg("circle", {r: style.size, fill: color}),
      svg("text", {x: style.size + 7, y: 4}, node.name.length > 36 ? node.name.slice(0, 35) + "…" : node.name));
    group.addEventListener("click", () => select(node));
    group.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        select(node);
      }
    });
    drawNodes.set(node.id, group);
    marks.append(group);
  }
  container.replaceChildren(defs, paths, edgeLabels, headings, marks);
  changeZoom(zoom);
  highlight();
}

function highlight() {
  for (const [id, mark] of drawNodes) mark.classList.toggle("selected", id === selected?.id);
  for (const {edge, path, label} of drawnEdges) {
    const active = selected?.id === edge.source || selected?.id === edge.target;
    path.classList.toggle("active", active);
    label.classList.toggle("active", active);
    label.toggleAttribute("hidden", !style.edgeLabels && !active);
  }
}

function select(node, center = false) {
  selected = node;
  highlight();
  el("node-name").textContent = node?.name || "Select a node";
  el("node-meta").textContent = node ? [node.kind, dateLabel(node.day), node.id].join(" · ") : "";
  el("embedding-note").textContent = node ? (node.dimensions ? "Jina v3 · " + node.dimensions + " dimensions" :
    "This node has no stored Jina vector.") : "";
  el("open-evidence").hidden = !node;
  el("node-person").hidden = node?.kind !== "Person";
  el("read-vector").hidden = !node?.dimensions;
  el("read-vector").disabled = false;
  el("vector").hidden = true;
  el("vector").textContent = "";
  if (node) el("open-evidence").href = "/relate-native?" + readParams({id: node.id});
  const relations = adjacency.get(node?.id) || [];
  el("relationship-heading").hidden = !node || !nodes.has(node.id);
  el("relationship-heading").textContent = "Visible relationships (" + relations.length + ")";
  el("relationship-list").replaceChildren(...relations.map(edge => {
    const item = element("li");
    const outgoing = edge.source === node.id;
    const other = nodes.get(outgoing ? edge.target : edge.source);
    item.append(element("span", (outgoing ? "→ " : "← ") + edge.kind + " · "),
      button(other.name, () => select(other, true)));
    return item;
  }));
  if (center && positions.has(node.id)) {
    const [x, y] = positions.get(node.id);
    const viewport = el("viewport");
    if (zoom < 0.85) changeZoom(0.95, false);
    viewport.scrollTo(x * zoom - viewport.clientWidth / 2, y * zoom - viewport.clientHeight / 2);
    drawNodes.get(node.id)?.focus({preventScroll: true});
  }
}

function showPassages() {
  if (!graph) return;
  const term = el("find-passage").value.trim().toLowerCase();
  const passages = graph.passages.filter(node => (node.kind + " " + node.name + " " + node.id).toLowerCase().includes(term));
  el("passage-count").textContent = passages.length.toLocaleString() + " passages with stored Jina v3 embeddings";
  el("passages").replaceChildren(...passages.map(node => {
    const item = element("li");
    item.append(button(node.name, () => select(node)), " · " + node.kind + " · " + node.dimensions + "D");
    return item;
  }));
}

function indexRelationships() {
  if (!el("relationship-index").open || !graph) return;
  el("relationship-rows").replaceChildren(...graph.edges.map(edge => {
    const row = element("tr");
    for (const key of ["source", "kind", "target", "day"]) {
      const node = nodes.get(edge[key]);
      const cell = element("td");
      if (node) cell.append(button(node.name, () => select(node, true)));
      else cell.textContent = key === "day" ? dateLabel(edge.day) : edge[key];
      row.append(cell);
    }
    return row;
  }));
}

function showingPerson() {
  return mode === "person" || (mode === "style" && graphMode === "person");
}

function viewMode() {
  for (const control of document.querySelectorAll("[data-mode]")) {
    control.setAttribute("aria-pressed", String(control.dataset.mode === mode));
  }
  el("people-label").hidden = !showingPerson();
  el("styling").hidden = mode !== "style";
  el("graph-panel").hidden = mode === "passages" || (showingPerson() && !person);
  el("passage-panel").hidden = mode !== "passages";
  el("relationship-index").hidden = el("graph-panel").hidden;
}

async function refresh() {
  const request = ++revision;
  const focus = showingPerson() ? person : "";
  const pinned = url.searchParams.get("node");
  viewMode();
  el("status").textContent = "Reading archive…";
  graph = null;
  nodes.clear();
  adjacency.clear();
  select(null);
  el("graph").replaceChildren();
  el("passages").replaceChildren();
  el("relationship-rows").replaceChildren();
  try {
    const data = await read("/graph-detail-data", readParams({person: focus}));
    if (request !== revision) return;
    graph = data;
    nodes = new Map(data.nodes.map(node => [node.id, node]));
    for (const edge of data.edges) {
      for (const id of new Set([edge.source, edge.target])) {
        if (!adjacency.has(id)) adjacency.set(id, []);
        adjacency.get(id).push(edge);
      }
    }
    const typeSet = new Set(data.nodes.map(node => node.kind));
    style.order = [...new Set([...style.order, ...typeSet])];
    el("people").replaceChildren(new Option("Choose a person", ""), ...data.people.map(row => new Option(row.name, row.id)));
    el("people").value = person;
    el("node-options").replaceChildren(...data.nodes.map(node => new Option(node.name, node.name)));
    const scope = data.through ? (data.from ? data.from + " to " : "Through ") + data.through : "Entire archive";
    el("status").textContent = showingPerson() && !person ? "Choose a person to see all direct archived relationships. · " + scope
      : mode === "passages" ? scope
      : data.nodes.length.toLocaleString() + " named nodes · " + data.edges.length.toLocaleString() +
          " relationships · " + scope;
    drawStyle();
    zoom = 1;
    drawGraph();
    el("viewport").scrollTo(0, 0);
    indexRelationships();
    showPassages();
    const initial = nodes.get(focus || pinned);
    if (initial) select(initial, true);
    else if (mode === "passages" && pinned) {
      const passage = data.passages.find(node => node.id === pinned);
      if (passage) select(passage);
    }
  } catch (error) {
    if (request !== revision) return;
    el("status").textContent = error.message;
    if (focus) {
      person = "";
      await refresh();
      el("status").textContent = error.message + " Choose a person.";
    }
  }
}

function changeMode(next) {
  if (next === "person" || next === "graph") graphMode = next;
  if (graph && next === "style" && (mode === "graph" || mode === "person")) {
    mode = next;
    viewMode();
    return;
  }
  mode = next;
  refresh();
}

for (const control of document.querySelectorAll("[data-mode]")) {
  control.addEventListener("click", () => changeMode(control.dataset.mode));
}
for (const control of [el("day"), el("scope")]) control.addEventListener("change", refresh);
el("people").addEventListener("change", () => {
  person = el("people").value;
  refresh();
});
el("node-person").addEventListener("click", () => {
  person = selected.id;
  changeMode("person");
});
el("zoom-in").addEventListener("click", () => changeZoom(zoom * 1.25));
el("zoom-out").addEventListener("click", () => changeZoom(zoom / 1.25));
el("fit").addEventListener("click", () => {
  const viewport = el("viewport");
  if (extent[0]) changeZoom(Math.min(viewport.clientWidth / extent[0], viewport.clientHeight / extent[1]), false);
  viewport.scrollTo(0, 0);
});
el("size").addEventListener("input", () => {
  style.size = Number(el("size").value);
  el("size-value").value = style.size;
  save();
  drawGraph();
});
el("palette").addEventListener("change", () => { style.palette = el("palette").value; applyStyle(); });
el("edge-labels").addEventListener("change", () => { style.edgeLabels = el("edge-labels").checked; applyStyle(); });
el("reset-style").addEventListener("click", () => {
  style = {...defaults, order: [...new Set(graph?.nodes.map(node => node.kind) || [])]};
  applyStyle();
});
el("find").addEventListener("change", () => {
  const term = el("find").value.trim().toLowerCase();
  if (!term) return;
  const entries = [...nodes.values()];
  const match = entries.find(node => node.name.toLowerCase() === term) ||
    entries.find(node => node.name.toLowerCase().includes(term) || node.id.toLowerCase().includes(term));
  if (match) select(match, true);
  el("find").setCustomValidity(match ? "" : "No visible node matches.");
  if (!match) el("find").reportValidity();
});
el("find").addEventListener("input", () => el("find").setCustomValidity(""));
el("find-passage").addEventListener("input", showPassages);
el("relationship-index").addEventListener("toggle", indexRelationships);
el("read-vector").addEventListener("click", async () => {
  if (!selected?.dimensions || !graph) return;
  const node = selected;
  const request = revision;
  el("read-vector").disabled = true;
  el("vector").hidden = false;
  el("vector").textContent = "Reading stored vector…";
  try {
    const data = await read("/graph-detail-vector", readParams({id: node.id, generation: graph.generation, person: showingPerson() ? person : ""}));
    if (request === revision && selected === node) el("vector").textContent = JSON.stringify(data.vector, null, 2);
  } catch (error) {
    if (request === revision && selected === node) el("vector").textContent = error.message;
  } finally {
    if (request === revision && selected === node) el("read-vector").disabled = false;
  }
});

refresh();
