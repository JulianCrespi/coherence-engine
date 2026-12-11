"use strict";

// Keep the full navigation available when scripts are disabled.
const sectionToggle = document.querySelector(".section-toggle");
const siteSections = document.getElementById("site-sections");
const compactNav = window.matchMedia("(max-width: 760px)");

function setSectionMenu(open) {
  sectionToggle.hidden = !compactNav.matches;
  sectionToggle.setAttribute("aria-expanded", String(open));
  siteSections.hidden = compactNav.matches && !open;
}

sectionToggle.addEventListener("click", () => setSectionMenu(siteSections.hidden));
compactNav.addEventListener("change", () => setSectionMenu(false));
siteSections.addEventListener("click", event => {
  if (compactNav.matches && event.target.closest("a")) {
    setSectionMenu(false);
    document.getElementById("main").focus({preventScroll: true});
  }
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && compactNav.matches && !siteSections.hidden) {
    setSectionMenu(false);
    sectionToggle.focus();
  }
});
window.addEventListener("hashchange", () => setSectionMenu(false));
setSectionMenu(false);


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
const stageTitle = document.getElementById("north-scenarios-title");
const sourceDetail = document.getElementById("north-sources");
const graphDetail = document.getElementById("north-graph-detail");
const approval = document.getElementById("north-approval");
const monthlyDetail = document.getElementById("north-monthly");
const replayRecord = document.getElementById("north-replay-record");
let scene = 0;
let role = "delivery";
let selected = "";
let view;
let requestId = 0;
let runId = null;
let inspectedRunId = null;
let experiment = null;
let mutating = false;
let runError = false;
const panel = document.querySelector("#north-experiment");
const outcomeItems = document.querySelector("#outcomes");
const pinned = document.querySelector("#pinned-sources");
const verification = document.querySelector("#north-verification");
const resetButton = document.querySelector("#reset");
const proof = document.querySelector("#north-scenarios");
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

function northHash(index = scene, viewpoint = role) {
  return "#" + scenes[index].id + (index === 1 && viewpoint !== "delivery" ? "/" + viewpoint : "");
}

async function loadView(action = null, focus = "") {
  const request = ++requestId;
  const previousRun = runId;
  const isNorth = scene === 1;
  mutating = action !== null;
  if (mutating) inspectedRunId = null;
  const controls = [scenarioRename, scenarioNext, scenarioWithhold, previous, next, discoverAction, reloadButton, resetButton];
  for (const button of controls) button.disabled = true;
  proof.setAttribute("aria-busy", "true");
  status.textContent = mutating && !judgeSite.hosted ? "Running the experiment…" : "Opening evidence…";
  runError = false;
  try {
    if (scene === 2) {
      const response = await judgeSite.request("/api/north-control?role=delivery");
      const data = await response.json();
      if (request !== requestId) return;
      if (!response.ok || data.run_id !== inspectedRunId || data.status !== "verified") {
        inspectedRunId = null;
        selectView(1, "delivery", "stage", true);
        return;
      }
    }
    const url = new URL(isNorth ? "/api/north-control" : "/api/view", window.location.origin);
    let options;
    if (action) {
      options = {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({action, role, run_id: previousRun})};
    } else {
      url.searchParams.set("role", role);
      if (!isNorth) url.searchParams.set("scene", scenes[scene].id);
    }
    const response = await judgeSite.request(url, options);
    const data = await response.json();
    if (request !== requestId) return;
    if (!response.ok) {
      if (isNorth) runId = data.run_id ?? null;
      throw new Error(data.error || "View unavailable");
    }
    experiment = isNorth ? data : null;
    if (isNorth) {
      runId = data.run_id;
      if (role === "verifier" && data.status === "verified") inspectedRunId = runId;
    }
    render(isNorth ? data.view : data);
    mapStatus.hidden = true;
  } catch (error) {
    if (request !== requestId) return;
    if (isNorth) inspectedRunId = null;
    experiment = null;
    view = null;
    runError = true;
    mapStatus.textContent = error.message;
    mapStatus.hidden = false;
    nodes.replaceChildren();
    nodeButtons.clear();
    relationships.replaceChildren();
    evidence.replaceChildren();
    draw();
  } finally {
    if (request === requestId) {
      mutating = false;
      proof.removeAttribute("aria-busy");
      for (const button of controls) button.disabled = false;
      renderNorth();
      status.textContent = runError ? "Evidence unavailable" : "";
      if (!surfaces.north.hidden) {
        if (action && window.location.hash !== northHash()) {
          selectHash();
        } else if (focus) {
          const destination = runError ? reloadButton : focus === "verification" ? document.getElementById("verification-title") :
            focus === "scenario-rename" ? scenarioRename : focus === "scenario-next" ? scenarioNext : stageTitle;
          destination?.focus({preventScroll: true});
        }
      }
    }
  }
}

function selectView(index, selectedRole, focus = "", replace = false) {
  if (mutating) return;
  const blocked = index === 2 && !canDiscover();
  const destinationScene = blocked ? 1 : index;
  const destinationRole = selectedRole || scenes[destinationScene].roles[0][0];
  const differentView = scene !== destinationScene || role !== destinationRole;
  scene = destinationScene;
  role = destinationRole;
  const hash = northHash();
  if (window.location.hash !== hash) {
    if (blocked || replace) history.replaceState(null, "", hash);
    else history.pushState(null, "", hash);
  }
  if (differentView || !view) {
    graphDetail.open = false;
    monthlyDetail.open = false;
    queryDetail.open = false;
    panel.open = false;
  }
  document.title = (scene === 1 ? "North experiment" : scenes[scene].label + " · North") + " | Coherence Engine";
  loadView(null, focus || (role === "verifier" ? "verification" : ""));
}

const surfaces = {
  home: document.querySelector("#project-home"),
  arrival: document.querySelector("#company-arrival"),
  reader: document.querySelector("#case-reader"),
  daybook: document.querySelector("#organization-archive"),
  north: document.querySelector("#north-walkthrough"),
  relate: document.querySelector("#relate-browser"),
};

function selectHash(event) {
  const path = window.location.hash.slice(1);
  const northRoute = /^(remember|respond|discover)(?:\/(operations|verifier))?$/.exec(path);
  const index = northRoute && (!northRoute[2] || northRoute[1] === "respond")
    ? scenes.findIndex(item => item.id === northRoute[1]) : -1;
  const wasNorth = !surfaces.north.hidden;
  const graphRoute = /^relate(?:\/([a-z]+))?$/.exec(path);
  const chapter = /^story\/([1-5])$/.exec(path);
  const archive = /^daybook(?:\/([1-9]|1[0-9]|20)(?:\/from\/([1-5]))?)?$/.exec(path);
  const surface = index >= 0 ? "north" : chapter || archive?.[2] ? "reader" : archive ? "daybook" :
    graphRoute ? "relate" : path === "story" ? "arrival" : "home";
  const navItem = path === "research" ? "research" : surface === "arrival" || surface === "reader" ? "story" : surface;
  for (const [name, section] of Object.entries(surfaces)) section.hidden = name !== surface;
  for (const link of document.querySelectorAll(".global-nav a")) {
    if (link.dataset.surface === navItem) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (surface !== "daybook") window.workdayArchive.leave();
  if (surface !== "reader") window.caseStory.leave();
  if (surface === "north") {
    if (mutating) document.title = scenes[index].label + " · North notice test | Coherence Engine";
    else selectView(index, northRoute[2]);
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
      window.officialBrowser.show(graphRoute[1]);
    } else if (surface === "home") {
      const research = path === "research";
      document.title = research ? "Research and evidence | Coherence Engine" : "Coherence Engine | A knowledge factory on Neo4j Relate";
      window.projectHome.show(research);
    } else {
      document.title = "The Flint Pier escalation | Coherence Engine";
    }
  }
  if (event && !(wasNorth && surface === "north")) {
    document.querySelector("#main").focus({preventScroll: true});
    window.scrollTo(0, 0);
  }
}
discoverAction.addEventListener("click", () => selectView(2, "product", "stage"));
previous.addEventListener("click", () => {
  if (scene === 2) selectView(1, "verifier", "verification");
  else if (role === "delivery") selectView(0, "delivery", "stage");
  else if (role === "verifier" && experiment?.rename_connected) selectView(1, "operations", "stage");
  else selectView(1, "delivery", "stage");
});
next.addEventListener("click", () => selectView(1, "delivery", "stage"));
scenarioRename.addEventListener("click", () => {
  if (experiment) loadView(experiment.rename_connected ? "disconnect" : "restore", "scenario-rename");
});
resetButton.addEventListener("click", () => {
  role = "delivery";
  if (window.location.hash !== northHash()) history.pushState(null, "", northHash());
  graphDetail.open = false;
  sourceDetail.open = true;
  loadView("reset", "stage");
});
reloadButton.addEventListener("click", () => loadView(null, "stage"));
scenarioWithhold.addEventListener("click", () => selectView(1, "verifier", "verification"));
scenarioNext.addEventListener("click", () => {
  if (!experiment) return;
  if (role === "verifier") selectView(1, experiment.rename_connected ? "operations" : "delivery", "stage");
  else if (experiment.status !== "approval_pending") selectView(1, "verifier", "verification");
  else if (role === "delivery") selectView(1, "operations", "stage");
  else loadView("approve", "scenario-next");
});
// Jumping to the main landmark must preserve the active scene.
document.querySelector(".skip").addEventListener("click", event => {
  event.preventDefault();
  document.querySelector("#main").focus();
});
window.addEventListener("hashchange", selectHash);
new ResizeObserver(draw).observe(map);
selectHash();
