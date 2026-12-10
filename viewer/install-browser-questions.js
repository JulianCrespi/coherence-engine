"use strict";

// Neo4j Browser 2025.08 hydrates native Favorites from these two arrays at startup.
(() => {
  const installed = "coherence-engine.aster-harbor-questions";
  const folder = {id: "coherence-engine-aster-harbor", name: "Aster Harbor questions"};
  try {
    const settings = JSON.parse(localStorage.getItem("neo4j.settings") ?? "{}");
    if (settings && typeof settings === "object" && !Array.isArray(settings) &&
        !Object.hasOwn(settings, "initCmd")) {
      // Keep the generic welcome guide available through the native :play start command.
      localStorage.setItem("neo4j.settings", JSON.stringify({...settings, initCmd: ""}));
    }
  } catch {
    // Browser handles unavailable storage and unreadable settings with its own defaults.
  }
  try {
    if (localStorage.getItem(installed)) return;
    const folders = JSON.parse(localStorage.getItem("neo4j.folders") ?? "[]");
    const favorites = JSON.parse(localStorage.getItem("neo4j.documents") ?? "[]");
    if (!Array.isArray(folders) || !Array.isArray(favorites)) return;

    const questions = Object.entries(window.archiveQuestions).map(([key, question]) => ({
      id: folder.id + "-" + key,
      folder: folder.id,
      content: "// " + question.title + "\n" + question.statement,
    }));
    if (!folders.some(item => item?.id === folder.id)) {
      localStorage.setItem("neo4j.folders", JSON.stringify([...folders, folder]));
    }
    const missing = questions.filter(question => !favorites.some(item => item?.id === question.id));
    if (missing.length) {
      localStorage.setItem("neo4j.documents", JSON.stringify([...favorites, ...missing]));
    }
    // Favorites belong to the judge after installation, including edits and deletions.
    localStorage.setItem(installed, "installed");
  } catch {
    // Storage can be unavailable or full. The selected query still opens in the editor.
  }
})();
