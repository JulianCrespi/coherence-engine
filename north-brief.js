"use strict";

function renderNorthBrief(sceneId) {
  const north = document.getElementById("north-walkthrough");
  north.dataset.scene = sceneId;
  const brief = document.getElementById("north-brief");
  brief.hidden = sceneId !== "remember" && sceneId !== "respond";
  if (brief.hidden) return;
  if (brief.dataset.scene === sceneId) return;
  brief.dataset.scene = sceneId;
  document.getElementById("north-judge-task").textContent = sceneId === "respond" ?
    "Test the rename link, then trace the decision to the inbox." :
    "Follow the handoff from Ari to Maya’s agent.";
}
