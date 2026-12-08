"use strict";

window.projectHome = (() => {
  const home = document.querySelector("#project-home");
  const metrics = Array.from(home.querySelectorAll("[data-metric]"));
  const status = home.querySelector("#project-metric-status");
  const statusText = status.querySelector("span");
  const retry = status.querySelector("button");
  const number = new Intl.NumberFormat("en");
  let loading = false;
  let loaded = false;

  async function show() {
    if (loaded || loading) return;
    loading = true;
    retry.hidden = true;
    statusText.textContent = "Loading verified archive counts…";
    try {
      const response = await judgeSite.request("/api/project-summary");
      if (!response.ok) throw new Error("Summary unavailable");
      const values = await response.json();
      if (metrics.some(metric => !Number.isSafeInteger(values[metric.dataset.metric]))) {
        throw new Error("Incomplete summary");
      }
      for (const metric of metrics) metric.textContent = number.format(values[metric.dataset.metric]);
      loaded = true;
      status.hidden = true;
    } catch {
      statusText.textContent = "Archive counts could not load.";
      retry.hidden = false;
    } finally {
      loading = false;
    }
  }

  retry.addEventListener("click", show);
  const examples = home.querySelector("#impact-examples");
  home.querySelector("#open-impact-examples").addEventListener("click", () => examples.showModal());
  return {show};
})();
