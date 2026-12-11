"use strict";

window.projectHome = (() => {
  const home = document.querySelector("#project-home");
  const watch = home.querySelector(".film-trigger");
  const film = home.querySelector("#demo-film");
  const video = film.querySelector("video");
  const error = film.querySelector(".film-error");
  const chapters = [...film.querySelectorAll("[data-start]")];

  function markChapter() {
    const current = chapters.filter(button => Number(button.dataset.start) <= video.currentTime).pop();
    for (const button of chapters) {
      if (button === current) button.setAttribute("aria-current", "time");
      else button.removeAttribute("aria-current");
    }
  }

  function playFilm() {
    // A browser may require another gesture. Its own playback controls stay available.
    video.play().catch(() => {
      if (film.open && video.error) error.hidden = false;
    });
  }

  watch.addEventListener("click", event => {
    if (!film.showModal || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    film.showModal();
    error.hidden = true;
    if (!video.hasAttribute("src") || video.error) video.src = watch.href;
    if (video.ended) video.currentTime = 0;
    markChapter();
    playFilm();
  });
  video.addEventListener("timeupdate", markChapter);
  video.addEventListener("error", () => { error.hidden = false; });
  for (const button of chapters) {
    button.addEventListener("click", () => {
      video.currentTime = Number(button.dataset.start);
      playFilm();
    });
  }
  film.addEventListener("close", () => video.pause());
  function leaveFilm() {
    if (film.open) film.close();
    video.pause();
  }
  window.addEventListener("hashchange", leaveFilm);
  window.addEventListener("pagehide", leaveFilm);

  const metrics = Array.from(home.querySelectorAll("[data-metric]"));
  const status = home.querySelector("#project-metric-status");
  const statusText = status.querySelector("span");
  const retry = status.querySelector("button");
  const number = new Intl.NumberFormat("en");
  for (const node of home.querySelectorAll("[data-home-node]")) {
    node.prepend(graphGlyph(node.dataset.homeNode));
  }
  const proof = home.querySelector(".home-proof");
  const proofToggle = proof.querySelector(".home-proof-toggle");
  const proofEdge = proof.querySelector(".home-proof-edge code");
  const proofResult = proof.querySelector(".home-proof-result");
  let preview;
  let readingPreview = false;
  let loading = false;
  let loaded = false;

  function showRename(connected) {
    const target = connected ? preview.connected_target : preview.disconnected_target;
    proof.dataset.connected = String(connected);
    proofEdge.textContent = connected ? "REVISED_BY" : "Link removed";
    proofToggle.textContent = connected ? "Disconnect link" : "Restore link";
    if (target === null) {
      proofResult.textContent = "No job resolved";
    } else {
      const job = document.createElement("strong");
      job.textContent = target;
      proofResult.replaceChildren("Resolved job ", job);
    }
  }

  async function loadPreview() {
    if (preview || readingPreview) return;
    readingPreview = true;
    proofToggle.setAttribute("aria-disabled", "true");
    try {
      const response = await judgeSite.request("/api/north-preview");
      if (!response.ok) throw new Error("Rename preview unavailable");
      const data = await response.json();
      if (typeof data.component !== "string" || typeof data.connected_target !== "string" ||
          data.disconnected_target !== null) throw new Error("Incomplete rename preview");
      preview = data;
      proof.querySelector('[data-home-node="component"] strong').textContent = preview.component;
      showRename(true);
    } catch {
      proofResult.textContent = "Preview unavailable";
      proofToggle.textContent = "Retry preview";
    } finally {
      readingPreview = false;
      proofToggle.disabled = false;
      proofToggle.removeAttribute("aria-disabled");
    }
  }

  proofToggle.addEventListener("click", () => {
    if (preview) showRename(proof.dataset.connected !== "true");
    else void loadPreview();
  });

  function show(research = false) {
    for (const section of home.querySelectorAll(":scope > .home-hero, :scope > .home-cards, :scope > .home-sources")) {
      section.hidden = research;
    }
    home.querySelector("#research-evidence").hidden = !research;
    home.setAttribute("aria-labelledby", research ? "experiment-overview-title" : "project-title");
    if (!research) void loadPreview();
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
  if (!("commandForElement" in HTMLButtonElement.prototype)) {
    const examples = home.querySelector("#impact-examples");
    home.querySelector("#open-impact-examples").addEventListener("click", () => examples.showModal());
  }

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
