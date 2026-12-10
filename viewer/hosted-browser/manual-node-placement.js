// Coherence Engine, 2026-12-10. Modified Neo4j Browser drag behavior.
// SPDX-License-Identifier: GPL-3.0-or-later
export function manualNodePlacement(simulation, render) {
  return function startDrag(start) {
    let dragging = false;
    const group = start.sourceEvent.currentTarget;
    // D3 keeps this listener on this pointer's gesture. Clicks and double-clicks
    // retain the Browser's selection, pin and expand behavior.
    start.on("drag", (event, node) => {
      if (!dragging) {
        if (Math.hypot(event.x - start.x, event.y - start.y) <= 5) return;
        dragging = true;
        simulation.stop();
        // Keep the grabbed node reachable when the drop overlaps another node.
        group.parentNode.appendChild(group);
        // A manual arrangement supersedes a pending automatic zoom-to-fit.
        simulation.on("end", null);
      }
      node.hoverFixed = false;
      node.fx = node.x = event.x;
      node.fy = node.y = event.y;
      node.vx = node.vy = 0;
      // Recalculate the Browser's edge geometry without advancing a force tick.
      render();
    });
  };
}
