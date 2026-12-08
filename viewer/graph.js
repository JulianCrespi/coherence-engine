const glyphPaths = {
  source: "M6 3.5h8l4 4v13H6z M14 3.5v4h4 M9 12h6 M9 15h5",
  component: "m12 3 8 4.5v9L12 21l-8-4.5v-9z M4 7.5l8 4.5 8-4.5 M12 12v9",
  job: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3.5 2",
  proposal: "M5 6h10 M5 11h6 M5 16h4 M13 15l5.7-5.7 2 2L15 17l-3 1z",
  agent: "M7 6h10a2 2 0 0 1 2 2v9H5V8a2 2 0 0 1 2-2z M12 6V3 M9 10v2 M15 10v2 M9 15h6",
  person: "M12 4a3.5 3.5 0 1 0 .01 0 M5 20v-2a7 7 0 0 1 14 0v2",
  session: "M4 6h16v12H4z M4 9h16 M7 13l2 2-2 2 M11 16h4",
  inbox: "m4 8 2-4h12l2 4v11H4z M4 13h4l2 3h4l2-3h4",
  receipt: "M4 13h4l2 3h4l2-3h4v7H4z M8 7l3 3 5-6",
  work: "M4 7h16v13H4z M9 7V4h6v3 M4 12h16",
};
const glyphKinds = {
  "scheduler job": "job", scheduler: "job", operations: "person", "former lead": "person",
  approval: "receipt", controls: "session", pulse: "inbox",
};

function graphGlyph(kind) {
  const key = glyphKinds[kind] || kind;
  const frame = document.createElement("span");
  frame.className = "node-symbol";
  frame.dataset.symbol = key;
  frame.setAttribute("aria-hidden", "true");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", glyphPaths[key] || glyphPaths.work);
  svg.append(path);
  frame.append(svg);
  return frame;
}

// These small, published projections have fixed reading orders. Positions change
// at a width breakpoint; inspecting a node or removing a link never sorts them.
const graphSlots = {
  component: [
    {note: [0, 0], component: [1, 0], change: [2, 0], job: [2, 1], proposal: [1, 1]},
    {note: [0, 0], component: [1, 0], change: [1, 1], job: [0, 1], proposal: [0, 2]},
  ],
  maya: [
    {maya: [0, 0], prior: [0, 1], delivery: [1, 1], work: [2, 1], ari: [2, 0]},
    {maya: [0, 0], prior: [0, 1], delivery: [1, 1], work: [1, 2], ari: [0, 2]},
  ],
  product: [
    {copy: [0, 0], shift: [1, 0], product: [1, 1], trial: [2, 1], pilot: [2, 0], ticket: [0, 1]},
    {copy: [0, 0], shift: [1, 0], product: [1, 1], trial: [1, 2], pilot: [0, 2], ticket: [0, 1]},
  ],
};

function render(nextView) {
  view = nextView;
  sceneTitle.textContent = view.title;
  sceneSummary.textContent = view.summary;
  nodes.replaceChildren();
  nodeButtons.clear();
  for (const node of view.nodes) {
    const kind = node.kind.toLowerCase();
    const button = document.createElement("button");
    button.className = "graph-node";
    button.type = "button";
    button.dataset.kind = kind;
    button.append(graphGlyph(kind), textElement("strong", node.title), textElement("span", node.kind, "kind"));
    button.addEventListener("click", () => inspect(node.id));
    nodeButtons.set(node.id, button);
    nodes.append(button);
  }
  const titles = Object.fromEntries(view.nodes.map(node => [node.id, node.title]));
  const edges = view.edges.map(link => textElement("li",
    titles[link.start] + " · " + link.label + " · " + titles[link.end]));
  if (hasMissingRename()) edges.push(textElement("li", "REVISED_BY is disconnected."));
  relationships.replaceChildren(...edges);
  inspect(view.focus);
}

function hasMissingRename() {
  return experiment?.rename_connected === false && nodeButtons.has("component");
}

function graphLayout(width) {
  const compact = width < 525;
  const key = Object.keys(graphSlots).find(id => nodeButtons.has(id));
  const slots = key && graphSlots[key][Number(compact)];
  const n = view.nodes.length;
  const columns = compact ? 2 : 3;
  const gap = compact ? 122 : 118;
  const top = 43;
  const points = new Map();
  if (slots && view.nodes.every(node => Object.hasOwn(slots, node.id))) {
    const rowCount = 1 + Math.max(...view.nodes.map(node => slots[node.id][1]));
    for (const node of view.nodes) {
      const [column, row] = slots[node.id];
      points.set(node.id, {x: (column + .5) * width / columns, y: top + row * gap});
    }
    return {points, height: top + gap * (rowCount - 1) + 83};
  }
  // Single role and independent readback projections have at most two nodes.
  if (n <= 2) {
    view.nodes.forEach((node, i) => points.set(node.id, {x: width * (i + .5) / n, y: 58}));
    return {points, height: 150};
  }
  // Preserve server-supplied positions for other recorded projections.
  const height = compact ? 400 : 320;
  view.nodes.forEach(node => points.set(node.id, {x: width * node.x / 100, y: (height - 55) * node.y / 100}));
  return {points, height};
}

function graphRoute(a, b, width) {
  const radius = 28;
  if (a.y === b.y) {
    const direction = Math.sign(b.x - a.x);
    return {path: [[a.x + direction * radius, a.y], [b.x - direction * radius, b.y]],
      label: [(a.x + b.x) / 2, a.y - 14]};
  }
  if (a.x === b.x) {
    // A side port leaves the name and kind readable directly below the icon.
    const side = a.x >= width / 2 ? 1 : -1;
    const rail = a.x + side * Math.min(64, Math.min(a.x, width - a.x) - 9);
    return {path: [[a.x + side * radius, a.y], [rail, a.y], [rail, b.y], [b.x + side * radius, b.y]],
      label: [rail, Math.min(a.y, b.y) + Math.abs(b.y - a.y) * .68]};
  }
  const right = Math.sign(b.x - a.x);
  const down = Math.sign(b.y - a.y);
  return {path: [[a.x + right * radius, a.y], [b.x, a.y], [b.x, b.y - down * radius]],
    label: [(a.x + b.x) / 2, a.y - 14]};
}

function graphLabel(ctx, label, [x, y], width, ink, surface) {
  ctx.font = '500 11px ui-monospace, Menlo, Consolas, monospace';
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const w = ctx.measureText(label).width + 9;
  x = Math.max(5 + w / 2, Math.min(width - 5 - w / 2, x));
  ctx.fillStyle = surface;
  ctx.fillRect(x - w / 2, y - 8, w, 16);
  ctx.fillStyle = ink;
  ctx.fillText(label, x, y);
}

function draw() {
  const width = map.clientWidth;
  if (!width) return;
  const ctx = canvas.getContext("2d");
  if (!view) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    return;
  }
  const {points, height} = graphLayout(width);
  map.classList.toggle("compact-graph", width < 525);
  map.style.height = height + "px";
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  ctx.scale(ratio, ratio);
  ctx.lineJoin = "round";
  const palette = getComputedStyle(map);
  const surface = palette.getPropertyValue("--navy").trim();
  const signal = palette.getPropertyValue("--signal").trim();
  const labelInk = palette.getPropertyValue("--stage-text").trim();
  for (const [id, point] of points) {
    const button = nodeButtons.get(id);
    button.style.left = point.x + "px";
    button.style.top = point.y + "px";
  }
  for (const edge of view.edges) {
    const {path, label} = graphRoute(points.get(edge.start), points.get(edge.end), width);
    const key = edge.label === "REVISED_BY";
    const active = edge.start === selected || edge.end === selected;
    ctx.strokeStyle = key ? signal : active ? "#b7bafa" : "#9caad0";
    ctx.lineWidth = key ? 2 : 1.5;
    ctx.setLineDash(edge.copy ? [4, 4] : []);
    ctx.beginPath();
    ctx.moveTo(...path[0]);
    path.slice(1).forEach(point => ctx.lineTo(...point));
    ctx.stroke();
    ctx.setLineDash([]);
    const [x, y] = path.at(-1);
    const [px, py] = path.at(-2);
    const angle = Math.atan2(y - py, x - px);
    ctx.beginPath();
    ctx.moveTo(x - 7 * Math.cos(angle - .48), y - 7 * Math.sin(angle - .48));
    ctx.lineTo(x, y);
    ctx.lineTo(x - 7 * Math.cos(angle + .48), y - 7 * Math.sin(angle + .48));
    ctx.stroke();
    graphLabel(ctx, edge.label, label, width, key ? signal : labelInk, surface);
  }
  if (hasMissingRename()) {
    const {label} = graphRoute(points.get("component"), points.get("change"), width);
    graphLabel(ctx, "Link removed", label, width, "#ffcea1", surface);
  }
}
