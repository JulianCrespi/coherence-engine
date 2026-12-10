"use strict";

function renderNorthBrief() {
  const north = document.getElementById("north-walkthrough");
  north.dataset.scene = scenes[scene].id;
  const responsibility = document.getElementById("north-responsibility");
  const actors = {
    operations: ["signature", "Stan · Operations", "Stan can authorize one scheduler change for North’s signed amendment."],
    verifier: ["inbox", "Independent reader", "The verifier opens a separate connection to the scheduler and reads the customer inbox."],
    product: ["agent", "Noor · Product", "Noor’s agent looks across teams for related problems and records the next test."],
  };
  document.getElementById("north-person").hidden = role !== "delivery";
  responsibility.hidden = role === "delivery";
  if (actors[role]) {
    const [symbol, name, description] = actors[role];
    responsibility.querySelector("use").setAttribute("href", "story-icons.svg#" + symbol);
    responsibility.querySelector("strong").textContent = name;
    responsibility.querySelector("p").textContent = description;
  }
  const progress = document.querySelectorAll("#north-progress li");
  const current = scene === 2 ? 3 : scene === 0 ? -1 : [...progress].findIndex(step => step.dataset.role === role);
  progress.forEach((step, index) => {
    step.dataset.complete = String(index < current);
    if (index === current) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  });
  const labels = ["Step 1 of 3 · Delivery", "Step 2 of 3 · Operations", "Step 3 of 3 · Independent verifier"];
  document.getElementById("north-stage-label").textContent = scene === 0 ? "Before the handoff" :
    scene === 2 ? "After the receipt · Product" : labels[current];
  document.getElementById("north-hosted-note").hidden = scene !== 1 || !judgeSite.hosted;
  document.getElementById("north-local-note").hidden = scene !== 1 || judgeSite.hosted;
  document.getElementById("north-replay-note").hidden = scene === 1;
}
