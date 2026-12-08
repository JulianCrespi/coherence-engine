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
const queryDetail = document.querySelector("#query-detail");
const discoverAction = document.querySelector("#open-discover");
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
const comparison = document.querySelector("#north-scenarios");
const scenarios = comparison.querySelectorAll("[data-scenario]");
const scenarioRename = document.querySelector("#scenario-rename");
const scenarioNext = document.querySelector("#scenario-next");
const scenarioWithhold = document.querySelector("#scenario-withhold");
const proofRoute = document.querySelector("#north-proof-route");
const proofTarget = document.querySelector("#proof-target");
const primaryState = document.querySelector("#north-judge-state");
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
  discoverAction.hidden = scene !== 1 || !canDiscover();
  previous.textContent = scene === 1 ? "Remember the handoff" : "Back to the North decision";
  previous.hidden = scene === 0;
  previous.disabled = scene === 0 || mutating;
  next.hidden = scene !== 0;
  next.disabled = loading;
  for (const button of roleList.querySelectorAll("button")) button.disabled = mutating;
}

function updateRoles() {
  roleList.replaceChildren(...scenes[scene].roles.map(([id, label]) => {
    const button = textElement("button", label, "role");
    button.setAttribute("aria-pressed", String(id === role));
    button.addEventListener("click", () => selectView(scene, id, "role"));
    return button;
  }));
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
  if (!mutating || role !== "delivery") {
    queryDetail.hidden = true;
    queryDetail.open = false;
    document.querySelector("#dependency-query").textContent = "";
  }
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
  mapStatus.textContent = mutating && !judgeSite.hosted ? "Running experiment" : "Loading graph";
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
      const current = await judgeSite.request("/api/north-control?role=delivery");
      const decision = await current.json();
      if (request !== requestId) return;
      if (!current.ok || decision.run_id !== inspectedRunId || decision.status !== "verified") {
        inspectedRunId = null;
        selectView(1);
        return;
      }
    }
    const response = await judgeSite.request(url, options);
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
      if (role === "delivery") {
        document.querySelector("#dependency-query").textContent = data.dependency_query;
        queryDetail.hidden = !data.dependency_query;
      }
      if (role === "verifier" && data.status === "verified") inspectedRunId = runId;
      status.textContent = judgeSite.hosted ? "Scenario replay" : "Scripted experiment";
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
    mapStatus.textContent = isNorth ? error.message : "Reload this page to retry the replay.";
  } finally {
    if (request === requestId) {
      loading = false;
      mutating = false;
      map.removeAttribute("aria-busy");
      updateNavigation();
      renderNorth();
      if (surfaces.north.hidden) return;
      if (action && window.location.hash !== "#" + scenes[scene].id) {
        selectHash();
        return;
      }
      if (!runError && focus === "verification") document.querySelector("#verification-title")?.focus();
      if (!runError && focus === "next") northNext.focus();
      if (!runError && focus === "rename") renameButton.focus();
      if (focus === "scenario-rename" || focus === "scenario-next") {
        if (runError) (runId === null ? reloadButton : resetButton).focus();
        else (focus === "scenario-rename" ? scenarioRename : scenarioNext).focus();
      }
    }
  }
}

function selectView(index, selectedRole, focus = "") {
  if (mutating) return;
  scene = index === 2 && !canDiscover() ? 1 : index;
  role = selectedRole || scenes[scene].roles[0][0];
  const hash = "#" + scenes[scene].id;
  if (window.location.hash !== hash) history.replaceState(null, "", hash);
  renderNorthBrief(scenes[scene].id);
  document.title = scenes[scene].label + " · North notice test | Coherence Engine";
  updateRoles();
  if (focus === "role") roleList.querySelector('[aria-pressed="true"]').focus();
  loadView(null, focus || (role === "verifier" ? "verification" : ""));
}

document.querySelector("#north-hosted-note").hidden = !judgeSite.hosted;
document.querySelector("#north-local-note").hidden = judgeSite.hosted;

const surfaces = {
  home: document.querySelector("#project-home"),
  arrival: document.querySelector("#company-arrival"),
  reader: document.querySelector("#case-reader"),
  daybook: document.querySelector("#organization-archive"),
  north: document.querySelector("#north-walkthrough"),
  relate: document.querySelector("#relate-browser"),
};

const explore = document.querySelector(".suite-explore");
explore.addEventListener("click", event => {
  if (event.target.closest("a")) explore.open = false;
});
explore.addEventListener("keydown", event => {
  if (event.key !== "Escape" || !explore.open) return;
  explore.open = false;
  explore.querySelector("summary").focus();
});

function selectHash(event) {
  const path = window.location.hash.slice(1);
  const index = scenes.findIndex(item => item.id === path);
  const chapter = /^story\/([1-5])$/.exec(path);
  const archive = /^daybook(?:\/([1-9]|1[0-9]|20)(?:\/from\/([1-5]))?)?$/.exec(path);
  const surface = index >= 0 ? "north" : chapter || archive?.[2] ? "reader" : archive ? "daybook" :
    path === "relate" ? "relate" : path === "story" ? "arrival" : "home";
  const navItem = path === "research" ? "research" : surface === "arrival" || surface === "reader" ? "story" : surface;
  for (const [name, section] of Object.entries(surfaces)) section.hidden = name !== surface;
  for (const link of document.querySelectorAll(".global-nav a")) {
    if (link.dataset.surface === navItem) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (surface !== "daybook") window.workdayArchive.leave();
  explore.open = false;
  if (surface !== "reader") window.caseStory.leave();
  if (surface === "north") {
    if (mutating) document.title = scenes[index].label + " · North notice test | Coherence Engine";
    else selectView(index);
  } else {
    if (!mutating) ++requestId;
    if (surface === "reader") {
      const chapterNumber = Number(archive?.[2] || chapter[1]);
      const workday = archive?.[2] ? Number(archive[1]) : null;
      if (workday) history.replaceState(null, "", "#story/" + chapterNumber);
      document.title = "Chapter " + chapterNumber + " · Flint Pier | Coherence Engine";
      window.caseStory.show(chapterNumber, workday);
    } else if (surface === "daybook") {
      document.title = "Workday archive | Coherence Engine";
      window.workdayArchive.show(archive[1] ? Number(archive[1]) : undefined);
    } else if (surface === "relate") {
      document.title = "Full Relate graph | Coherence Engine";
      window.officialBrowser.show();
    } else if (surface === "home") {
      const research = path === "research";
      document.title = research ? "Research and evidence | Coherence Engine" : "Coherence Engine | Project overview";
      window.projectHome.show(research);
    } else {
      document.title = "The Flint Pier escalation | Coherence Engine";
    }
  }
  if (event) {
    document.querySelector("#main").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
}
for (const button of actButtons) {
  button.addEventListener("click", () => selectView(scenes.findIndex(item => item.id === button.dataset.scene)));
}
discoverAction.addEventListener("click", () => selectView(2));
previous.addEventListener("click", () => selectView(scene - 1));
next.addEventListener("click", () => selectView(1));
function toggleRename(focus) {
  loadView(experiment.rename_connected ? "disconnect" : "restore", focus);
}

function nextNorth(focus = "") {
  if (role === "verifier") selectView(1, "delivery", focus);
  else if (role === "delivery" && experiment.status === "approval_pending") selectView(1, "operations", focus);
  else selectView(1, "verifier");
}

renameButton.addEventListener("click", () => toggleRename("rename"));
scenarioRename.addEventListener("click", () => toggleRename("scenario-rename"));
approveButton.addEventListener("click", () => loadView("approve", "next"));
resetButton.addEventListener("click", () => loadView("reset"));
reloadButton.addEventListener("click", () => loadView());
northNext.addEventListener("click", () => nextNorth());
scenarioWithhold.addEventListener("click", () => nextNorth());
scenarioNext.addEventListener("click", () => {
  if (role === "operations" && experiment.status === "approval_pending") loadView("approve", "scenario-next");
  else nextNorth("scenario-next");
});
// Jumping to the main landmark must preserve the active scene.
document.querySelector(".skip").addEventListener("click", event => {
  event.preventDefault();
  document.querySelector("#main").focus();
});
window.addEventListener("hashchange", selectHash);
new ResizeObserver(draw).observe(map);
selectHash();
