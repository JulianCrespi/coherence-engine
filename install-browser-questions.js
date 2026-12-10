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
    const previous = localStorage.getItem(installed);
    // The original six-question release used a single installation flag.
    const known = previous === "installed"
      ? ["incident", "jules", "source", "handoff", "whole", "topics"]
      : JSON.parse(previous ?? "[]");
    if (!Array.isArray(known)) return;
    const additions = Object.entries(window.archiveQuestions).filter(([key]) => !known.includes(key));
    if (!additions.length) return;
    const folders = JSON.parse(localStorage.getItem("neo4j.folders") ?? "[]");
    const favorites = JSON.parse(localStorage.getItem("neo4j.documents") ?? "[]");
    if (!Array.isArray(folders) || !Array.isArray(favorites)) return;

    const questions = additions.map(([key, question]) => ({
      id: folder.id + "-" + key,
      folder: folder.id,
      content: "// " + question.title + "\n" + question.statement,
    }));
    if (!folders.some(item => item?.id === folder.id)) {
      if (previous) return;
      localStorage.setItem("neo4j.folders", JSON.stringify([...folders, folder]));
    }
    const missing = questions.filter(question => !favorites.some(item => item?.id === question.id));
    // Correct the old count label only on the exact, untouched six-question script.
    const oldTopics = `// Which topics connect these records?
MATCH (group:CommunitySummary)
OPTIONAL MATCH (record)-[:IN_COMMUNITY]->(group)
RETURN group.id AS id, group.name AS topic, count(record) AS records
ORDER BY records DESC, topic`;
    const topics = favorites.find(item => item?.id === folder.id + "-topics");
    const updateTopics = previous === "installed" && topics?.content === oldTopics;
    if (updateTopics) {
      const {title, statement} = window.archiveQuestions.topics;
      topics.content = "// " + title + "\n" + statement;
    }
    if (missing.length || updateTopics) {
      localStorage.setItem("neo4j.documents", JSON.stringify([...favorites, ...missing]));
    }
    // Favorites belong to the judge after installation, including edits and deletions.
    localStorage.setItem(installed, JSON.stringify([...known, ...additions.map(([key]) => key)]));
  } catch {
    // Storage can be unavailable or full. The selected query still opens in the editor.
  }
})();
