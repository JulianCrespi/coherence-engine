"use strict";

window.projectHome = (() => {
  const home = document.querySelector("#project-home");
  const metrics = Array.from(home.querySelectorAll("[data-metric]"));
  const status = home.querySelector("#project-metric-status");
  const statusText = status.querySelector("span");
  const retry = status.querySelector("button");
  const number = new Intl.NumberFormat("en");
  for (const node of home.querySelectorAll("[data-home-node]")) {
    node.prepend(graphGlyph(node.dataset.homeNode));
  }
  let loading = false;
  let loaded = false;

  function show(research = false) {
    for (const section of home.querySelectorAll(":scope > .home-hero, :scope > .home-cards")) {
      section.hidden = research;
    }
    home.querySelector("#research").hidden = !research;
    home.setAttribute("aria-labelledby", research ? "experiment-overview-title" : "project-title");
    void loadMetrics();
  }

  async function loadMetrics() {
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

  retry.addEventListener("click", loadMetrics);
  const examples = home.querySelector("#impact-examples");
  home.querySelector("#open-impact-examples").addEventListener("click", () => examples.showModal());

  const layers = home.querySelector(".home-stack-layers");
  const tabs = Array.from(layers.querySelectorAll('[role="tab"]'));

  function selectStage(selected) {
    for (const tab of tabs) {
      const active = tab === selected;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
    }
  }

  for (const tab of tabs) {
    tab.addEventListener("click", event => {
      selectStage(tab);
      const panel = document.getElementById(tab.getAttribute("aria-controls"));
      if (event.detail > 0 && panel.getBoundingClientRect().top > window.innerHeight - 160) {
        panel.scrollIntoView({block: "nearest"});
      }
    });
  }

  layers.addEventListener("keydown", event => {
    const index = tabs.indexOf(event.target);
    if (index === -1) return;
    const last = tabs.length - 1;
    const keys = {
      ArrowUp: index === 0 ? last : index - 1,
      ArrowDown: index === last ? 0 : index + 1,
      Home: 0,
      End: last,
    };
    if (!Object.hasOwn(keys, event.key)) return;
    event.preventDefault();
    const next = tabs[keys[event.key]];
    selectStage(next);
    next.focus();
  });

  return {show};
})();
