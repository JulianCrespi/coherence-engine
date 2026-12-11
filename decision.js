function renderDelivery() {
  const graph = experiment.view.nodes;
  const title = id => graph.find(node => node.id === id)?.title;
  const target = title("job");
  const connected = experiment.rename_connected;
  stageTitle.textContent = "Find the renamed job";
  primaryState.textContent = connected
    ? "Relate links Ari’s handoff to the scheduler rename. Disconnect the link and see what Maya’s agent can still find."
    : "Both records remain visible. Without the link, Maya’s agent cannot identify the job or propose a repair.";
  document.getElementById("proof-component").textContent = title("component");
  document.getElementById("proof-change").textContent = title("change");
  document.getElementById("proof-edge-state").textContent = connected ? "Connected" : "Disconnected";
  proofRoute.dataset.connected = String(connected);
  proofTarget.textContent = target ? "Resolved job · " + target : "Target unresolved · no proposal";
  scenarioRename.textContent = connected ? "Disconnect rename" : "Restore rename";
  scenarioRename.hidden = false;
  proofRoute.hidden = false;
  const labels = {"handoff-note": "Ari’s handoff", "scheduler-change": "Scheduler rename"};
  const records = document.createElement("div");
  records.className = "source-pair";
  for (const source of experiment.sources) {
    const record = document.createElement("article");
    record.append(textElement("h3", labels[source.source] || source.source),
      textElement("p", source.author + " · Day " + source.recorded_day, "source-byline"),
      textElement("blockquote", source.passage),
      textElement("code", source.source + " / " + source.span));
    records.append(record);
  }
  pinned.replaceChildren(records);
  sourceDetail.hidden = false;
  document.getElementById("dependency-query").textContent = experiment.dependency_query;
  queryDetail.hidden = !experiment.dependency_query;
}

function renderOperations() {
  const proposal = experiment.proposal;
  const approved = experiment.status === "verified";
  stageTitle.textContent = approved ? "Stan authorized the change" : "Authorize the repair";
  primaryState.textContent = approved
    ? "Operations approved this repair for North. Check the simulated inbox to see whether the notice arrived on time."
    : proposal ? "Maya’s agent found the job. Stan in Operations decides whether to approve this repair. Withhold approval to see what stays unchanged."
      : "Maya has no target for a repair. Operations has nothing to authorize.";
  if (!proposal) return;
  approval.querySelector("strong").textContent = approved ? "Approved repair" : "Proposed repair";
  const fields = factList([["Customer site", proposal.site], ["Scheduler job", proposal.job],
    ["Contract revision", proposal.revision], ["Notice window", proposal.hours + " hours"]]);
  document.getElementById("north-order-facts").replaceChildren(fields);
  approval.hidden = false;
  scenarioWithhold.hidden = approved;
}

function renderNorth() {
  for (const element of [scenarioRename, scenarioNext, scenarioWithhold, proofRoute, approval, verification,
    sourceDetail, queryDetail, panel, monthlyDetail, replayRecord, resetButton, reloadButton, next, previous, discoverAction]) element.hidden = true;
  for (const region of [pinned, verification, outcomeItems, replayRecord, monthlyDetail.lastElementChild]) region.replaceChildren();
  document.getElementById("dependency-query").textContent = "";
  renderNorthBrief();
  if (runError) {
    stageTitle.textContent = scene === 1 ? "The experiment could not load" : "The replay could not load";
    primaryState.textContent = judgeSite.hosted ? "Check your connection and try again." : "Check that the local judge server is running and try again.";
    reloadButton.hidden = false;
    resetButton.hidden = scene !== 1 || runId === null;
    graphDetail.hidden = true;
    return;
  }
  graphDetail.hidden = false;
  previous.hidden = scene === 0;
  previous.textContent = scene === 2 ? "← Back to receipt" : role === "operations" ? "← Back to job" :
    role === "verifier" && experiment?.rename_connected ? "← Back to approval" :
    role === "verifier" ? "← Back to job" : "← Earlier handoff";
  if (scene !== 1) {
    stageTitle.textContent = scene === 0 ? "Maya takes over Delivery" : "Noor finds a second question";
    primaryState.textContent = scene === 0
      ? "Maya’s agent starts a fresh session and recovers Ari’s handoff from Relate. The graph shows who wrote the note and who can read it."
      : "Delivery and Customer Success each recorded uncertainty about acknowledgments. Noor’s Product agent proposes a North alert trial.";
    const record = view.nodes.find(node => node.id === (scene === 0 ? "work" : "trial"));
    replayRecord.append(textElement("strong", scene === 0 ? "Ari’s open handoff" : "Pending one-site trial"),
      textElement("p", record.detail), factList(record.facts));
    replayRecord.hidden = false;
    next.hidden = scene !== 0;
    return;
  }
  if (!experiment) return;
  panel.hidden = false;
  outcomeItems.append(factList(Object.entries(experiment.counts)));
  if (role === "verifier") {
    stageTitle.textContent = experiment.verification.receipt ? "North received its notice in 24 hours" : "North’s schedule stayed at 48 hours";
    primaryState.textContent = experiment.verification.receipt
      ? "An independent check confirms delivery to North’s simulated inbox. South’s schedule stayed at 48 hours."
      : experiment.status === "approval_pending"
        ? "Without Operations approval, the proposal stays pending. The simulated inbox is empty."
        : "Without the rename link, Maya’s agent could not propose a repair. The simulated inbox is empty.";
    renderVerification(experiment.verification);
    discoverAction.hidden = !canDiscover();
    if (!canDiscover()) {
      previous.hidden = true;
      scenarioNext.textContent = "Return to decision";
      scenarioNext.hidden = false;
    }
    resetButton.hidden = false;
  } else {
    if (role === "delivery") renderDelivery();
    else renderOperations();
    scenarioNext.hidden = false;
    if (experiment.status === "verified") scenarioNext.textContent = "Inspect North receipt";
    else if (experiment.status === "unresolved") scenarioNext.textContent = "Inspect unchanged state";
    else if (role === "delivery") scenarioNext.textContent = "Review as Operations";
    else scenarioNext.textContent = "Approve " + experiment.proposal.job + " at " + experiment.proposal.hours + "h";
  }
}

function renderVerification({receipt, jobs}) {
  const heading = textElement("h3", receipt ? "North inbox receipt" : "Independent inbox readback");
  heading.id = "verification-title";
  heading.tabIndex = -1;
  const summary = receipt ?
    receipt.recipient + " received " + receipt.job + " after " + receipt.elapsed + " hours." :
    "The independent check found no receipt. Both schedules stayed unchanged.";
  verification.append(heading, textElement("p", summary, "receipt-summary"),
    schedulerTable(jobs.filter(job => job.kind === "critical")));
  const monthly = jobs.filter(job => job.kind !== "critical");
  monthlyDetail.hidden = !monthly.length;
  if (monthly.length) monthlyDetail.lastElementChild.replaceChildren(schedulerTable(monthly));
  verification.hidden = false;
}

function schedulerTable(jobs) {
  const table = document.createElement("table");
  const tableHead = table.createTHead().insertRow();
  for (const label of ["Scheduler job", "Customer site", "Window"]) {
    const cell = textElement("th", label);
    cell.scope = "col";
    tableHead.append(cell);
  }
  const body = table.createTBody();
  for (const job of jobs) {
    const changed = job.previous_hours !== undefined && job.hours !== job.previous_hours;
    const row = body.insertRow();
    const name = textElement("th", job.id);
    name.scope = "row";
    const site = document.createElement("td");
    const siteLabel = textElement("span", job.site[0].toUpperCase() + job.site.slice(1), "receipt-site");
    if (job.site === "north" || job.site === "south") {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      const use = document.createElementNS(svg.namespaceURI, "use");
      use.setAttribute("href", "story-icons.svg#" + job.site);
      svg.setAttribute("aria-hidden", "true");
      svg.append(use);
      siteLabel.prepend(svg);
    }
    site.append(siteLabel);
    row.append(name, site);
    const windowCell = document.createElement("td");
    if (changed) windowCell.append(textElement("span", job.previous_hours + " h to ", "receipt-previous"));
    windowCell.append(textElement("strong", job.hours + " h"));
    if (job.previous_hours !== undefined && !changed) windowCell.append(textElement("span", " · unchanged", "receipt-previous"));
    row.append(windowCell);
  }
  return table;
}
