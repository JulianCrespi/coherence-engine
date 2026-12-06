"use strict";

const scenes = [
  { id: "remember", label: "Remember", roles: [["delivery", "Delivery"]] },
  { id: "respond", label: "Respond", roles: [
    ["delivery", "Delivery"], ["operations", "Operations · simulated"], ["verifier", "Verifier"],
  ] },
  { id: "discover", label: "Discover", roles: [["product", "Product"]] },
];

const map = document.querySelector("#map");
const canvas = document.querySelector("#links");
const nodes = document.querySelector("#nodes");
const roleList = document.querySelector("#roles");
const evidence = document.querySelector("#evidence");
const sceneTitle = document.querySelector("#scene-title");
const sceneSummary = document.querySelector("#scene-summary");
const status = document.querySelector("#run-status");
const mapStatus = document.querySelector("#map-status");
const relationships = document.querySelector("#relationship-items");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");
const actButtons = [...document.querySelectorAll(".act")];
let scene = 0;
let role = "delivery";
let selected = "";
let view;
let requestId = 0;
let runId = null;
let inspectedRunId = null;
let experiment = null;
let loading = true;
let mutating = false;
let runError = false;
const panel = document.querySelector("#north-experiment");
const outcomeItems = document.querySelector("#outcomes");
const experimentState = document.querySelector("#experiment-state");
const experimentNote = document.querySelector("#experiment-note");
const pinned = document.querySelector("#pinned-sources");
const verification = document.querySelector("#north-verification");
const renameButton = document.querySelector("#rename-control");
const approveButton = document.querySelector("#approve");
const northNext = document.querySelector("#north-next");
const resetButton = document.querySelector("#reset");
const reloadButton = document.querySelector("#reload");
const nodeButtons = new Map();

function textElement(tag, value, className = "") {
  const element = document.createElement(tag);
  element.textContent = value;
  if (className) element.className = className;
  return element;
}

function factList(entries) {
  const facts = document.createElement("dl");
  facts.className = "facts";
  for (const [label, value] of entries) {
    const row = document.createElement("div");
    row.append(textElement("dt", label), textElement("dd", value));
    facts.append(row);
  }
  return facts;
}

function inspect(id) {
  const node = view.nodes.find(item => item.id === id);
  if (!node) return;
  selected = id;
  for (const [key, button] of nodeButtons) {
    button.setAttribute("aria-pressed", String(key === id));
  }
  const parts = [
    textElement("h3", node.title),
    textElement("p", node.kind, "kind"),
    textElement("p", node.detail, "detail"),
  ];
  if (node.facts.length) parts.push(factList(node.facts));
  for (const result of node.readback ?? []) {
    const record = document.createElement("section");
    record.className = "readback-record";
    record.append(textElement("h4", result.title), textElement("p", result.detail));
    if (result.facts) record.append(factList(result.facts));
    parts.push(record);
  }
  evidence.replaceChildren(...parts);
  draw();
}

function render(nextView) {
  view = nextView;
  sceneTitle.textContent = view.title;
  sceneSummary.textContent = view.summary;
  nodes.replaceChildren();
  nodeButtons.clear();
  for (const node of view.nodes) {
    const button = document.createElement("button");
    button.className = "graph-node";
    button.dataset.kind = node.kind.toLowerCase();
    button.style.left = node.x + "%";
    button.style.top = node.y + "%";
    button.append(textElement("span", node.kind, "kind"), textElement("strong", node.title));
    button.addEventListener("click", () => inspect(node.id));
    nodeButtons.set(node.id, button);
    nodes.append(button);
  }
  const titles = Object.fromEntries(view.nodes.map(node => [node.id, node.title]));
  relationships.replaceChildren(...view.edges.map(link => textElement(
    "li", titles[link.start] + " · " + link.label + " · " + titles[link.end],
  )));
  inspect(view.focus);
}

function draw() {
  const width = map.clientWidth;
  const height = map.clientHeight;
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  const ctx = canvas.getContext("2d");
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  ctx.scale(ratio, ratio);
  if (!view) return;

  const points = new Map(view.nodes.map(node => {
    const button = nodeButtons.get(node.id);
    return [node.id, {
      x: node.x * width / 100,
      y: node.y * height / 100,
      rx: button.offsetWidth / 2 + 2,
      ry: button.offsetHeight / 2 + 2,
    }];
  }));
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = "600 11px Avenir Next, Segoe UI, sans-serif";
  for (const [index, link] of view.edges.entries()) {
    const a = points.get(link.start);
    const b = points.get(link.end);
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    const ux = (b.x - a.x) / length;
    const uy = (b.y - a.y) / length;
    const start = Math.min(a.rx / Math.abs(ux), a.ry / Math.abs(uy));
    const end = Math.min(b.rx / Math.abs(ux), b.ry / Math.abs(uy));
    if (start + end >= length) continue;
    const sx = a.x + ux * start;
    const sy = a.y + uy * start;
    const tx = b.x - ux * end;
    const ty = b.y - uy * end;
    const mx = (sx + tx) / 2;
    const my = (sy + ty) / 2;
    const bend = index % 2 === 0 ? 7 : -7;
    const cx = mx - uy * bend;
    const cy = my + ux * bend;
    const active = link.start === selected || link.end === selected;
    ctx.strokeStyle = active ? "#58479c" : "#6c859b";
    ctx.fillStyle = ctx.strokeStyle;
    ctx.lineWidth = active ? 1.8 : 1.15;
    ctx.setLineDash(link.copy ? [5, 4] : []);
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.quadraticCurveTo(cx, cy, tx, ty);
    ctx.stroke();
    ctx.setLineDash([]);
    const arrow = Math.atan2(ty - cy, tx - cx);
    ctx.beginPath();
    ctx.moveTo(tx, ty);
    ctx.lineTo(tx - 7 * Math.cos(arrow - 0.47), ty - 7 * Math.sin(arrow - 0.47));
    ctx.lineTo(tx - 7 * Math.cos(arrow + 0.47), ty - 7 * Math.sin(arrow + 0.47));
    ctx.fill();
    if (width >= 475 && length - start - end > 37) {
      const along = link.copy ? 0.27 : 0.5;
      const rest = 1 - along;
      const lx = rest * rest * sx + 2 * rest * along * cx + along * along * tx;
      const ly = rest * rest * sy + 2 * rest * along * cy + along * along * ty;
      const labelWidth = ctx.measureText(link.label).width + 7;
      ctx.fillStyle = "#edf4f8";
      ctx.fillRect(lx - labelWidth / 2, ly - 8, labelWidth, 16);
      ctx.fillStyle = active ? "#4b3987" : "#3b566e";
      ctx.fillText(link.label, lx, ly);
    }
  }
}

function canDiscover() {
  return !mutating && runId !== null && runId === inspectedRunId;
}

function updateNavigation() {
  for (const button of actButtons) {
    const id = button.dataset.scene;
    button.disabled = mutating || (id === "discover" && !canDiscover());
    if (id === scenes[scene].id) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  }
  previous.disabled = scene === 0 || mutating;
  next.hidden = scene !== 0;
  next.disabled = loading;
  for (const button of roleList.querySelectorAll("button")) button.disabled = mutating;
}

function updateRoles() {
  roleList.replaceChildren(...scenes[scene].roles.map(([id, label]) => {
    const button = textElement("button", label, "role");
    button.setAttribute("aria-pressed", String(id === role));
    button.addEventListener("click", () => selectView(scene, id, true));
    return button;
  }));
}

function renderNorth() {
  panel.hidden = scene !== 1;
  pinned.replaceChildren();
  pinned.hidden = true;
  verification.replaceChildren();
  verification.hidden = true;
  outcomeItems.replaceChildren();
  for (const button of [renameButton, approveButton, northNext, resetButton, reloadButton]) {
    button.hidden = true;
  }
  if (panel.hidden) return;

  experimentState.textContent = "";
  experimentNote.textContent = "";
  if (loading) {
    experimentState.textContent = "Running or reading the scripted fixture…";
    return;
  }
  if (runError) {
    experimentState.textContent = "The experiment result is unavailable.";
    resetButton.hidden = runId === null;
    reloadButton.hidden = runId !== null;
    return;
  }
  if (!experiment) return;

  resetButton.hidden = false;
  const approved = experiment.status === "verified";
  const pending = experiment.status === "approval_pending";
  const state = approved ? (role === "verifier" ? "Handoff verified" : "Approved · receipt ready") :
    (pending ? "Approval pending" : "Target unresolved");
  experimentState.textContent = state + (experiment.handoff === "open" ? " · Handoff open" : "");
  outcomeItems.append(factList(Object.entries(experiment.counts)));

  if (role === "delivery") {
    const sourceTitles = {"handoff-note": "Handoff note", "scheduler-change": "Scheduler rename"};
    const cards = experiment.sources.map(source => {
      const card = document.createElement("article");
      card.append(
        textElement("h3", sourceTitles[source.source]),
        textElement("p", source.author + " · Day " + source.recorded_day + " · " + source.span, "kind"),
        textElement("p", source.passage, "passage"),
      );
      return card;
    });
    pinned.replaceChildren(...cards);
    pinned.hidden = false;
    renameButton.textContent = experiment.rename_connected ? "Disconnect rename" : "Restore rename";
    renameButton.hidden = false;
    const link = experiment.rename_connected ? "REVISED_BY is connected." : "REVISED_BY is disconnected.";
    experimentNote.textContent = link + (pending ? " Only Operations can approve the repair." :
      " Each link change runs a fresh fixture with both passages intact.");
  }

  if (role === "operations" && pending) {
    const proposal = experiment.proposal;
    approveButton.textContent = "Approve " + proposal.site[0].toUpperCase() + proposal.site.slice(1) +
      " · " + proposal.job + " · " + proposal.revision + " · " + proposal.hours + "h";
    approveButton.hidden = false;
    experimentNote.textContent = experiment.approver + " is simulated. Approval reruns the fixture in a fresh store and checks the inbox.";
  }

  if (role === "verifier") {
    const proof = experiment.verification;
    renderVerification(proof);
    experimentNote.textContent = proof.receipt ? "Verifier reads the receipt produced by the approved run." :
      "Leave approval withheld to keep this schedule, or return to the decision.";
  }

  northNext.hidden = role === "verifier" && approved;
  if (role === "verifier") northNext.textContent = "Back to decision";
  else if (approved) northNext.textContent = "Inspect North receipt";
  else if (pending && role === "delivery") northNext.textContent = "Review as Operations";
  else northNext.textContent = "Inspect unchanged state";
}

function renderVerification({receipt, jobs}) {
  const heading = textElement("h2", receipt ? "North inbox receipt" : "Independent scheduler and inbox readback");
  heading.id = "verification-title";
  heading.tabIndex = -1;
  const summary = textElement("p", receipt ?
    receipt.recipient + " received " + receipt.job + " after " + receipt.elapsed + " hours." :
    "No delivery receipt. All four scheduler jobs keep their original windows.");
  const orderedJobs = [...jobs.filter(job => job.kind === "critical"),
    ...jobs.filter(job => job.kind !== "critical")];
  const scheduler = orderedJobs.map(job => {
    const changed = job.previous_hours !== undefined && job.hours !== job.previous_hours;
    const value = changed ? job.previous_hours + " → " + job.hours + " hours" : job.hours + " hours";
    const site = job.site[0].toUpperCase() + job.site.slice(1);
    const label = job.kind === "critical" ? site + " · " + job.id : job.id;
    return [label, value + (receipt && !changed ? " · unchanged" : "")];
  });
  verification.append(heading, summary, factList(scheduler));
  verification.hidden = false;
}

async function loadView(action = null, focus = "") {
  const request = ++requestId;
  const previousRun = runId;
  const isNorth = scene === 1;
  loading = true;
  mutating = action !== null;
  runError = false;
  if (mutating) {
    runId = null;
    inspectedRunId = null;
  }
  experiment = null;
  updateNavigation();
  renderNorth();
  view = null;
  selected = "";
  nodes.replaceChildren();
  nodeButtons.clear();
  relationships.replaceChildren();
  sceneTitle.textContent = scenes[scene].label;
  sceneSummary.textContent = "";
  evidence.replaceChildren(textElement("p", "Select a graph node.", "placeholder"));
  mapStatus.textContent = mutating ? "Running experiment" : "Loading graph";
  mapStatus.hidden = false;
  map.setAttribute("aria-busy", "true");
  status.removeAttribute("data-error");
  status.textContent = isNorth ? "Loading scripted experiment" : "Loading recorded replay";
  draw();

  try {
    const url = new URL(isNorth ? "/api/north-control" : "/api/view", window.location.origin);
    let options;
    if (action) {
      options = {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({action, role, run_id: previousRun})};
    } else {
      url.searchParams.set("role", role);
      if (!isNorth) url.searchParams.set("scene", scenes[scene].id);
    }
    if (scene === 2) {
      const current = await fetch("/api/north-control?role=delivery");
      const decision = await current.json();
      if (request !== requestId) return;
      if (!current.ok || decision.run_id !== inspectedRunId || decision.status !== "verified") {
        inspectedRunId = null;
        selectView(1);
        return;
      }
    }
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (request !== requestId) return;
    if (!response.ok) {
      if (isNorth) runId = data.run_id ?? null;
      throw new Error(data.error || "View unavailable");
    }
    if (isNorth) {
      runId = data.run_id;
      experiment = data;
      render(data.view);
      if (role === "verifier" && data.status === "verified") inspectedRunId = runId;
      status.textContent = "Scripted experiment";
    } else {
      render(data);
      status.textContent = "Recorded replay";
    }
    mapStatus.hidden = true;
  } catch (error) {
    if (request !== requestId) return;
    if (isNorth) inspectedRunId = null;
    experiment = null;
    runError = true;
    status.dataset.error = "";
    status.textContent = isNorth ? "Experiment unavailable" : "Replay unavailable";
    mapStatus.textContent = isNorth ? error.message : "Start the local judge server and refresh this page.";
  } finally {
    if (request === requestId) {
      loading = false;
      mutating = false;
      map.removeAttribute("aria-busy");
      updateNavigation();
      renderNorth();
      if (!runError && focus === "verification") document.querySelector("#verification-title")?.focus();
      if (!runError && focus === "next") northNext.focus();
      if (!runError && focus === "rename") renameButton.focus();
    }
  }
}

function selectView(index, selectedRole, keepRoleFocus = false) {
  if (mutating) return;
  scene = index === 2 && !canDiscover() ? 1 : index;
  role = selectedRole || scenes[scene].roles[0][0];
  const hash = "#" + scenes[scene].id;
  if (window.location.hash !== hash) history.replaceState(null, "", hash);
  updateRoles();
  if (keepRoleFocus) roleList.querySelector('[aria-pressed="true"]').focus();
  loadView(null, role === "verifier" && !keepRoleFocus ? "verification" : "");
}

function selectHash() {
  const index = scenes.findIndex(item => "#" + item.id === window.location.hash);
  selectView(index < 0 ? 0 : index);
}

for (const button of actButtons) {
  button.addEventListener("click", () => selectView(scenes.findIndex(item => item.id === button.dataset.scene)));
}
previous.addEventListener("click", () => selectView(scene - 1));
next.addEventListener("click", () => selectView(1));
renameButton.addEventListener("click", () => loadView(
  experiment.rename_connected ? "disconnect" : "restore", "rename",
));
approveButton.addEventListener("click", () => loadView("approve", "next"));
resetButton.addEventListener("click", () => {
  role = "delivery";
  updateRoles();
  loadView("reset");
});
reloadButton.addEventListener("click", () => loadView());
northNext.addEventListener("click", () => {
  if (role === "verifier") selectView(1, "delivery");
  else if (role === "delivery" && experiment.status === "approval_pending") selectView(1, "operations");
  else selectView(1, "verifier");
});
window.addEventListener("hashchange", selectHash);
new ResizeObserver(draw).observe(map);
selectHash();
