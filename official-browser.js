"use strict";

(() => {
  const status = document.querySelector("#relate-browser-status");
  const ready = document.querySelector("#relate-browser-ready");
  const setup = document.querySelector("#relate-browser-setup");
  const query = document.querySelector("#relate-query");
  const preview = document.querySelector("#relate-query-preview");
  const summary = document.querySelector("#relate-query-summary");
  const launch = document.querySelector("#relate-browser-open");
  const statements = {
    jules: "MATCH (j:KGNode {id: 'person:Jules'})-[r]-(record)\nRETURN j, r, record LIMIT 60",
    incident: "MATCH (report:KGNode {id: 'observation:slack:slack/channels/incidents/2026-11-09.json:1:6a3db251b422eee7'})\n" +
      "      -[r:REFERS_TO_RECORD]->(ticket:KGNode {id: 'record:jira/ENG-110.json'})\n" +
      "RETURN report, r, ticket",
    whole: "MATCH ()-[r]->()\nRETURN type(r) AS relationship, count(*) AS records\nORDER BY records DESC",
    topics: "MATCH (group:CommunitySummary)\nOPTIONAL MATCH (record)-[:IN_COMMUNITY]->(group)\nRETURN group.id AS id, group.name AS topic, count(record) AS records\nORDER BY records DESC, topic",
  };
  const embedded = document.querySelector('meta[name="coherence-browser"]')?.content === "embedded";
  let bolt;
  let request = 0;

  function updateQuery() {
    const statement = statements[query.value];
    const url = new URL(embedded ? "neo4j-browser/" : "/neo4j-browser/", document.baseURI);
    url.search = new URLSearchParams({
      dbms: bolt, db: "neo4j", preselectAuthMethod: "NO_AUTH", cmd: "edit", arg: statement,
    });
    if (embedded) url.searchParams.set("discoveryURL", new URL("discovery.json", url).href);
    preview.textContent = statement;
    summary.hidden = query.value !== "incident";
    summary.textContent = "Imani, Aster Harbor’s telemetry lead, reported a delayed reading at cold-storage customer Flint Pier. REFERS_TO_RECORD links that Slack report to Jira ticket ENG-110.";
    launch.href = url.href;
  }
  query.addEventListener("change", updateQuery);

  async function show() {
    const current = ++request;
    ready.hidden = true;
    setup.hidden = true;
    if (embedded) {
      status.textContent = "The full archive opens read-only in this browser. Relate runs the queries on your device.";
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
      retry.addEventListener("click", show);
      status.replaceChildren("The viewer could not check the local connection. ", retry);
    }
  }

  window.officialBrowser = {show};
})();
