function renderNorth() {
  const readout = document.querySelector("#decision-readout");
  panel.hidden = scene !== 1;
  proof.hidden = panel.hidden;
  comparison.hidden = panel.hidden;
  for (const row of scenarios) row.removeAttribute("aria-current");
  scenarioRename.hidden = true;
  scenarioNext.hidden = true;
  scenarioWithhold.hidden = true;
  const keepSources = scene === 1 && role === "delivery" && loading && mutating;
  if (!keepSources) {
    pinned.hidden = true;
    proofRoute.hidden = true;
    pinned.replaceChildren();
  }
  verification.hidden = true;
  primaryState.textContent = "";
  for (const region of [verification, outcomeItems, readout]) region.replaceChildren();
  for (const button of [renameButton, approveButton, northNext, resetButton, reloadButton]) button.hidden = true;
  experimentState.textContent = "";
  experimentNote.textContent = "";
  delete panel.dataset.state;
  if (panel.hidden) return;
  if (loading) {
    experimentState.textContent = "Reading experiment…";
    if (keepSources) proofTarget.textContent = "Checking the target…";
    else primaryState.textContent = "Reading experiment…";
    return;
  }
  if (runError) {
    panel.dataset.state = "unresolved";
    experimentState.textContent = "Experiment unavailable";
    experimentNote.textContent = judgeSite.hosted
      ? "Reload the experiment to try opening the replay again."
      : "Check the local judge server, then reload the experiment.";
    resetButton.hidden = runId === null;
    reloadButton.hidden = runId !== null;
    if (runId !== null) experimentNote.textContent = "Reset the experiment to open a fresh run.";
    queryDetail.hidden = true;
    primaryState.textContent = experimentState.textContent + ". " + experimentNote.textContent;
    return;
  }
  if (!experiment) return;

  const approved = experiment.status === "verified";
  const pending = experiment.status === "approval_pending";
  panel.dataset.state = experiment.status;
  resetButton.hidden = false;
  experimentState.textContent = approved ? "Operations approved" : pending ? "Approval pending" : "Target unresolved";
  const counts = factList(Object.entries(experiment.counts));
  for (const row of counts.children) {
    row.dataset.active = String(Number(row.querySelector("dd").textContent) > 0);
  }
  outcomeItems.append(counts);
  let windowValue;
  let windowLabel;
  let target;
  let revision;

  if (role === "verifier") {
    const {receipt, jobs} = experiment.verification;
    const north = jobs.find(job => job.site === "north" && job.kind === "critical");
    windowValue = north?.hours;
    windowLabel = "North scheduler window";
    target = north?.id;
    experimentState.textContent = receipt ? "Delivery verified" : "No delivery receipt";
    experimentNote.textContent = receipt ?
      `North’s notice arrived after ${receipt.elapsed} hours. The original scheduler window was ${north.previous_hours} hours. The other ${jobs.filter(job => job.previous_hours === job.hours).length} jobs kept their windows.` :
      "The independent readback shows the original schedule. The North inbox has no delivery for this run.";
    renderVerification(experiment.verification);
  } else {
    const proposalNode = experiment.view.nodes.find(node => node.id === "proposal");
    const facts = Object.fromEntries(proposalNode?.facts ?? []);
    windowValue = experiment.proposal?.hours ?? parseFloat(facts["Notice window"]);
    windowLabel = approved ? "Approved North notice window" : "Proposed North notice window";
    target = experiment.proposal?.job ?? facts.Target;
    revision = experiment.proposal?.revision ?? facts.Revision;

    if (role === "delivery") {
      const sourceTitles = {"handoff-note": "Handoff note", "scheduler-change": "Scheduler rename"};
      const records = document.createElement("div");
      records.className = "source-pair";
      for (const source of experiment.sources) {
        const record = document.createElement("article");
        const author = source.source === "handoff-note" ? source.author + ", former Delivery lead" : source.author;
        const meta = textElement("p", author + " · Day " + source.recorded_day, "source-byline");
        record.append(textElement("h3", sourceTitles[source.source] || source.source), meta,
          textElement("blockquote", source.passage), textElement("code", source.source + " / " + source.span));
        records.append(record);
      }
      pinned.replaceChildren(records);
      pinned.hidden = false;
      document.querySelector("#proof-component").textContent = experiment.view.nodes.find(node => node.id === "component").title;
      document.querySelector("#proof-change").textContent = experiment.view.nodes.find(node => node.id === "change").title;
      proofRoute.dataset.connected = String(experiment.rename_connected);
      document.querySelector("#proof-edge-state").textContent = experiment.rename_connected ? "Connected" : "Disconnected";
      proofTarget.textContent = target ? "Resolved job · " + target : "Target unresolved · no proposal";
      proofRoute.hidden = false;
      renameButton.textContent = experiment.rename_connected ? "Disconnect rename" : "Restore rename";
      renameButton.hidden = false;
      experimentNote.textContent = approved ?
        "Operations approved this exact repair. Inspect the simulated North inbox for the independent receipt." :
        pending ? "Delivery traced the rename to this job. Only Operations can authorize the change." :
          "Delivery can still read both passages. Restore the rename link to resolve the scheduler job.";
    } else if (role === "operations" && pending) {
      approveButton.textContent = "Approve " + target + " at " + windowValue + "h";
      approveButton.hidden = false;
      experimentNote.textContent = experiment.approver + " has simulated Operations authority. " + (judgeSite.hosted
        ? "Open the verified result for this exact repair."
        : "Approval runs this exact repair in a fresh fixture.");
    } else {
      experimentNote.textContent = approved ?
        "Operations authorized this repair. The verifier can inspect the independent scheduler and inbox." :
        "Operations needs a resolved job before it can authorize a change.";
    }
  }

  if (Number.isFinite(windowValue)) {
    const measure = document.createElement("p");
    measure.className = "decision-measure";
    measure.append(document.createTextNode(String(windowValue)), textElement("span", "h"));
    readout.append(measure, textElement("p", windowLabel, "decision-caption"));
  } else {
    readout.append(textElement("p", "No proposal", "decision-empty"),
      textElement("p", "North critical notices", "decision-caption"));
  }
  if (target) readout.append(textElement("code", [target, revision].filter(Boolean).join(" / "), "decision-target"));

  northNext.hidden = role === "verifier" && approved;
  northNext.classList.toggle("decision-alternate", role === "operations" && pending);
  if (role === "verifier") northNext.textContent = "Back to decision";
  else if (approved) northNext.textContent = "Inspect North receipt";
  else if (pending && role === "delivery") northNext.textContent = "Review as Operations";
  else if (pending && role === "operations") northNext.textContent = "Withhold approval and inspect";
  else northNext.textContent = "Inspect unchanged state";

  comparison.querySelector(`[data-scenario="${experiment.status}"]`)?.setAttribute("aria-current", "true");
  scenarioRename.hidden = renameButton.hidden;
  scenarioRename.textContent = renameButton.textContent;
  scenarioRename.classList.toggle("decision-alternate", experiment.rename_connected);
  scenarioNext.hidden = northNext.hidden;
  scenarioNext.classList.toggle("decision-alternate", !experiment.rename_connected && role === "delivery");
  scenarioNext.textContent = approveButton.hidden ? northNext.textContent : approveButton.textContent;
  scenarioWithhold.hidden = approveButton.hidden;
  if (role === "operations") primaryState.textContent = experimentNote.textContent;
}

function renderVerification({receipt, jobs}) {
  const heading = textElement("h2", receipt ? "North inbox receipt" : "Independent scheduler and inbox readback");
  heading.id = "verification-title";
  heading.tabIndex = -1;
  const summary = receipt ?
    receipt.recipient + " received " + receipt.job + " after " + receipt.elapsed + " hours." :
    "The inbox read returned no receipt. The scheduler still holds these settings.";
  const table = document.createElement("table");
  const tableHead = table.createTHead().insertRow();
  for (const label of ["Scheduler job", "Customer site", "Window"]) {
    const cell = textElement("th", label);
    cell.scope = "col";
    tableHead.append(cell);
  }
  const body = table.createTBody();
  const orderedJobs = [...jobs.filter(job => job.kind === "critical"), ...jobs.filter(job => job.kind !== "critical")];
  for (const job of orderedJobs) {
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
    if (receipt && !changed) windowCell.append(textElement("span", " · unchanged", "receipt-previous"));
    row.append(windowCell);
  }
  verification.append(heading, textElement("p", summary, "receipt-summary"), table);
  verification.hidden = false;
}
