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
  const groups = [
    {name: "Vector search and graph traversal", keys: ["recurrence"]},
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
  let metricsReady;
  const loaded = new Promise(resolve => {
    if (document.readyState === "complete") resolve();
    else window.addEventListener("load", resolve, {once: true});
  });

  // Both strips use the same symmetric scale so a column compares one coordinate.
  function drawEmbeddings(vectors) {
    const scale = Math.max(...vectors.flat().map(Math.abs));
    const peak = Math.max(...vectors[0].map(Math.abs));
    const strips = document.querySelectorAll(".vector-pair canvas");
    vectors.forEach((vector, row) => {
      const canvas = strips[row];
      const context = canvas.getContext("2d");
      const width = canvas.width / vector.length;
      vector.forEach((value, index) => {
        const color = value < 0 ? "189, 154, 255" : "98, 234, 255";
        context.fillStyle = "rgba(" + color + ", " + Math.sqrt(Math.abs(value) / scale) + ")";
        context.fillRect(index * width, 0, width, canvas.height);
      });
      canvas.dataset.dimensions = vector.length;
    });

    const probe = document.querySelector("#vector-probe");
    const values = document.querySelector("#vector-values");
    function compare() {
      const column = probe.valueAsNumber - 1;
      const pair = vectors.map(vector => vector[column].toFixed(4));
      values.textContent = "Dim " + probe.value + " · " + pair.join(" / ");
      probe.setAttribute("aria-valuetext", "Dimension " + probe.value + ", Nov 9 " + pair[0] + ", Nov 25 " + pair[1]);
    }
    probe.addEventListener("input", compare);
    probe.value = String(1 + vectors[0].findIndex(v => Math.abs(v) === peak));
    compare();
  }

  // Each group has its own space. Position within a group has no semantic meaning.
  const groupNames = {
    "community:00df9b6151cf": "Replay & timestamps",
    "community:5bbfdb9414e4": "Freshness & escalation",
    "community:c1b42cc04394": "Project Tideglass",
    "community:e20e8feba967": "HarborQueue",
    "community:0af84d696fa1": "Customer email",
    "community:722a98714f8c": "Freshness clause",
    "community:3ba2434a4020": "Replay · ENG-117",
    "community:526e3b5c0b0a": "Flint Pier · ENG-126",
  };
  const groupPalette = ["#7adffa", "#b7a6ff", "#80a8fe", "#54e6c5", "#9fc4fc", "#f3b28d", "#8ce6da", "#efb0ea"];
  function drawGroups(groups) {
    const map = document.querySelector("#cluster-map");
    map.replaceChildren();
    groups.forEach(({id, name, records, concepts}, index) => {
      const group = document.createElement("div");
      const canvas = document.createElement("canvas");
      const count = document.createElement("strong");
      const label = document.createElement("span");
      canvas.width = canvas.height = 420;
      canvas.setAttribute("role", "img");
      canvas.setAttribute("aria-label", records + " records and " + concepts + " concepts");
      group.dataset.community = id;
      group.dataset.records = records;
      group.dataset.concepts = concepts;
      const context = canvas.getContext("2d");
      context.translate(210, 210);
      context.scale(3, 3);
      const members = records + concepts;
      for (let i = 0; i < members; i++) {
        const angle = i * Math.PI * (3 - Math.sqrt(5));
        const radius = Math.sqrt(i + .5) * 5.28;
        const x = Math.cos(angle) * radius;
        const y = Math.sin(angle) * radius;
        context.beginPath();
        if (i < concepts) {
          context.fillStyle = "#fff";
          context.moveTo(x, y - 4);
          context.lineTo(x + 4, y);
          context.lineTo(x, y + 4);
          context.lineTo(x - 4, y);
          context.closePath();
        } else {
          context.fillStyle = groupPalette[index];
          context.arc(x, y, 3.14, 0, 2 * Math.PI);
        }
        context.fill();
      }
      count.textContent = members;
      label.textContent = groupNames[id] || name;
      group.append(canvas, count, label);
      map.append(group);
    });
  }

  function highlight(statement) {
    const tokens = statement.split(/('[^']*'|:[A-Z][A-Za-z_]*|\b(?:MATCH|CALL|WITH|WHERE|LIMIT|ORDER BY|RETURN|YIELD|DESC|AS|IN|UNWIND|OPTIONAL|SHOW|INDEXES)\b)/g);
    preview.replaceChildren();
    tokens.forEach((token, i) => {
      if (i % 2 === 0) {
        preview.append(token);
      } else {
        const span = document.createElement("span");
        span.className = token.startsWith("'") ? "literal" : token.startsWith(":") ? "pattern" : "keyword";
        span.textContent = token;
        preview.append(span);
      }
    });
  }

  async function showMetrics() {
    const fields = document.querySelectorAll("[data-graph-stat]");
    try {
      const response = await judgeSite.request("/api/project-summary");
      if (!response.ok) throw new Error("Graph summary unavailable");
      const counts = await response.json();
      for (const field of fields) {
        const count = counts[field.dataset.graphStat];
        if (Number.isSafeInteger(count)) field.textContent = count.toLocaleString("en-US");
      }
      drawEmbeddings(counts.recurrence_vectors);
      drawGroups(counts.community_groups);
    } catch {
      document.querySelector(".vector-key").hidden = true;
      document.querySelector(".vector-pair").textContent = "November 9 and 25 · vector preview unavailable";
      document.querySelector("#cluster-map").textContent = "Group sizes unavailable. Run the community query to inspect memberships.";
    }
  }

  function browserUrl(starter) {
    const url = new URL(embedded ? "neo4j-browser/" : "/neo4j-browser/", document.baseURI);
    url.search = new URLSearchParams({
      dbms: bolt, db: "neo4j", preselectAuthMethod: "NO_AUTH", cmd: "edit", arg: "// " + starter.title + "\n// More questions: Favorites → Aster Harbor questions.\n" + starter.statement,
    });
    if (embedded) url.searchParams.set("discoveryURL", new URL("discovery.json", url).href);
    return url.href;
  }

  function updateQuery() {
    const starter = starters[query.value];
    highlight(starter.statement);
    summary.textContent = starter.summary;
    document.querySelector("#relate-runtime").textContent = embedded ? "In-browser WebAssembly" : bolt ? "Local Bolt" : "";
    if (bolt) launch.href = browserUrl(starter);
    for (const link of document.querySelectorAll("[data-open-query]")) {
      link.hidden = !bolt;
      if (bolt) link.href = browserUrl(starters[link.dataset.openQuery]);
    }
    document.querySelector("[data-launch-hint]").hidden = !bolt;
  }

  query.addEventListener("change", () => {
    updateQuery();
    const hash = "#relate/" + query.value;
    if (location.hash !== hash) history.pushState(null, "", hash);
  });

  async function show(key) {
    const current = ++request;
    query.value = Object.hasOwn(starters, key) ? key : "recurrence";
    bolt = undefined;
    updateQuery();
    metricsReady ??= showMetrics();
    if (Object.hasOwn(starters, key)) {
      // The chart changes the document height. Native reload scroll restoration
      // also runs after the first paint. Land on the query once both have settled.
      Promise.all([loaded, metricsReady, document.fonts.ready]).then(() => {
        requestAnimationFrame(() => {
          if (current !== request || location.hash !== "#relate/" + key) return;
          document.querySelector("#graph-example").scrollIntoView({block: "start"});
          query.focus({preventScroll: true});
        });
      });
    }
    ready.hidden = true;
    setup.hidden = true;
    if (embedded) {
      status.textContent = "Neo4j Browser runs Cypher against Relate in the new tab through WebAssembly. The archive stays on your device.";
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
