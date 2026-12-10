"use strict";

(() => {
  const status = document.querySelector("#relate-browser-status");
  const ready = document.querySelector("#relate-browser-ready");
  const setup = document.querySelector("#relate-browser-setup");
  const query = document.querySelector("#relate-query");
  const preview = document.querySelector("#relate-query-preview");
  const summary = document.querySelector("#relate-query-summary");
  const launch = document.querySelector("#relate-browser-open");
  const starters = window.archiveQuestions;
  const facets = document.querySelectorAll("[data-graph-key]");
  const groups = [
    {name: "Relationships and evidence", keys: ["incident", "source", "handoff", "whole"]},
    {name: "Nodes and properties", keys: ["properties", "jules", "indexes"]},
    {name: "Community detection", keys: ["topics"]},
    {name: "Vector search", keys: ["neighbors"]},
  ];
  const menuLabels = {
    incident: "Imani’s report → Jira ticket",
    whole: "Most common relationships",
    topics: "How big are the clusters?",
    source: "What supports Jules’s advice?",
  };
  for (const group of groups) {
    const options = document.createElement("optgroup");
    options.label = group.name;
    for (const key of group.keys) options.append(new Option(menuLabels[key] ?? starters[key].title, key));
    query.append(options);
  }
  const embedded = document.querySelector('meta[name="coherence-browser"]')?.content === "embedded";
  let bolt;
  let request = 0;

  async function showMetrics() {
    const fields = document.querySelectorAll("[data-graph-stat]");
    try {
      const response = await judgeSite.request("/api/project-summary");
      if (!response.ok) return;
      const counts = await response.json();
      for (const field of fields) {
        const count = counts[field.dataset.graphStat];
        if (Number.isSafeInteger(count)) field.textContent = count.toLocaleString("en-US");
      }
    } catch {
      // The HTML also carries verified values for the packaged read-only archive.
    }
  }

  function updateQuery() {
    const starter = starters[query.value];
    const active = groups.find(group => group.keys.includes(query.value));
    for (const facet of facets) {
      facet.setAttribute("aria-pressed", String(facet.dataset.graphKey === active.keys[0]));
    }
    preview.textContent = starter.statement;
    summary.textContent = starter.summary;
    for (const example of document.querySelectorAll("[data-query-example]")) {
      example.hidden = example.dataset.queryExample !== query.value;
    }
    if (!bolt) return;
    const url = new URL(embedded ? "neo4j-browser/" : "/neo4j-browser/", document.baseURI);
    url.search = new URLSearchParams({
      dbms: bolt, db: "neo4j", preselectAuthMethod: "NO_AUTH", cmd: "edit", arg: "// " + starter.title + "\n// More questions: Favorites → Aster Harbor questions.\n" + starter.statement,
    });
    if (embedded) url.searchParams.set("discoveryURL", new URL("discovery.json", url).href);
    launch.href = url.href;
  }

  function choose(key) {
    query.value = key;
    updateQuery();
    const hash = "#relate/" + key;
    if (location.hash !== hash) history.pushState(null, "", hash);
  }
  query.addEventListener("change", () => choose(query.value));
  for (const facet of facets) {
    facet.addEventListener("click", () => choose(facet.dataset.graphKey));
  }

  async function show(key) {
    const current = ++request;
    query.value = Object.hasOwn(starters, key) ? key : "incident";
    bolt = undefined;
    updateQuery();
    if (current === 1) showMetrics();
    ready.hidden = true;
    setup.hidden = true;
    if (embedded) {
      status.textContent = "Read-only Cypher · Relate runs on your device via WebAssembly.";
      bolt = "bolt://archive.coherence.invalid:7687";
      updateQuery();
      ready.hidden = false;
      document.querySelector("#relate-connect-local").hidden = true;
      document.querySelector("#relate-connect-embedded").hidden = false;
      return;
    }
    if (judgeSite.hosted) {
      status.textContent = "The full Neo4j Browser connects to Relate on your computer.";
      setup.hidden = false;
      document.querySelector("#relate-hosted-setup").hidden = false;
      return;
    }
    status.textContent = "Checking the local archive connection…";
    try {
      const response = await judgeSite.request("/api/relate-browser");
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (current !== request) return;
      bolt = data.bolt;
      if (bolt) {
        status.textContent = "Read-only archive ready at " + bolt;
        updateQuery();
        ready.hidden = false;
      } else {
        status.textContent = "The full Browser is disabled for this run.";
        setup.hidden = false;
      }
    } catch {
      if (current !== request) return;
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "secondary relate-retry";
      retry.textContent = "Check again";
      retry.addEventListener("click", () => show(query.value));
      status.replaceChildren("The viewer could not check the local connection. ", retry);
    }
  }

  window.officialBrowser = {show};
})();
