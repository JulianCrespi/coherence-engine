"use strict";

function renderNorthBrief(sceneId) {
  const brief = document.getElementById("north-brief");
  brief.hidden = sceneId !== "remember" && sceneId !== "respond";
  if (brief.hidden) return;
  if (brief.dataset.scene === sceneId) return;
  brief.dataset.scene = sceneId;
  document.getElementById("north-cast").open = false;
  document.getElementById("north-judge-task").textContent = sceneId === "respond" ?
    "Test the rename link, then trace the decision to the inbox." :
    "Follow the handoff from Ari to Maya’s agent.";
}
