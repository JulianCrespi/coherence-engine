"use strict";

const assert = require("node:assert/strict");
const {chromium} = require("playwright-core");
const base = new URL(process.argv[2]);

async function waitForLayout(page) {
  await page.waitForFunction(() => {
    const positions = Array.from(document.querySelectorAll("g.node circle.b-outline"), circle => {
      // Camera fitting can continue after layout coordinates stop changing.
      const bounds = circle.getBoundingClientRect();
      return [bounds.x, bounds.y, bounds.width].join(",");
    }).join("|");
    if (!positions) return false;
    if (positions !== window.lastNodePositions) {
      window.lastNodePositions = positions;
      window.lastNodeChange = performance.now();
    }
    return performance.now() - window.lastNodeChange > 500;
  });
}

async function positions(page) {
  return page.locator("g.node").evaluateAll(nodes => nodes.map(node => {
    const bounds = node.querySelector("circle.b-outline").getBoundingClientRect();
    const x = bounds.x + bounds.width / 2;
    const y = bounds.y + bounds.height / 2;
    return {
      id: node.__data__.id, key: node.__data__.propertyMap.id, x, y,
      reachable: document.elementFromPoint(x, y)?.closest("g.node") === node,
    };
  }));
}

async function exercise(browser, limit, checkControls) {
  const context = await browser.newContext({viewport: {width: 1400, height: 910}});
  try {
    const launcher = await context.newPage();
    await launcher.goto(new URL("#relate", base).href);
    await launcher.selectOption("#relate-query", "jules");
    const tab = context.waitForEvent("page");
    await launcher.locator("#relate-browser-open").click();
    const page = await tab;
    page.setDefaultTimeout(30000);
    await page.getByText("Connected to Neo4j", {exact: true}).waitFor();
    if (limit !== 60) {
      const editor = page.locator('[data-testid="activeEditor"] textarea').first();
      await editor.focus();
      await page.keyboard.press(process.platform === "darwin" ? "Meta+a" : "Control+a");
      await page.keyboard.insertText("MATCH (j:KGNode {id:'person:Jules'})-[r]-(record) RETURN j,r,record LIMIT " + limit);
    }
    await page.getByTestId("editor-Run").click();
    await page.locator("g.node").nth(limit - 3).waitFor({state: "attached"});
    await waitForLayout(page);
    const before = await positions(page);
    const target = before.find(n => n.key === "person:Jules" && n.reachable) || before.find(n => n.reachable);
    assert.ok(target, "The graph must contain a reachable node.");
    const node = page.locator('[aria-label="graph-node' + target.id + '"]');
    const byId = new Map(before.map(n => [n.id, n]));
    const initialEdges = await page.locator("g.relationship").evaluateAll(edges => edges.map(edge => edge.getAttribute("transform")));
    let maxOtherMovement = 0;
    async function checkOtherPositions() {
      for (const n of await positions(page)) {
        if (n.id === target.id) continue;
        const original = byId.get(n.id);
        maxOtherMovement = Math.max(maxOtherMovement, Math.hypot(n.x - original.x, n.y - original.y));
      }
      assert.ok(maxOtherMovement < 1, "Dragging displaced another node by " + maxOtherMovement + " CSS px.");
    }

    await page.mouse.move(target.x, target.y);
    await page.mouse.down();
    for (const portion of [.5, 1]) {
      await page.mouse.move(target.x + 92 * portion, target.y + 45 * portion, {steps: 8});
      await checkOtherPositions();
    }
    await page.mouse.up();
    await page.mouse.move(12, 8);
    await waitForLayout(page);
    await checkOtherPositions();
    const after = (await positions(page)).find(n => n.id === target.id);
    assert.ok(Math.hypot(after.x - target.x - 92, after.y - target.y - 45) < 1, "The dragged node follows the pointer.");
    assert.ok(await node.evaluate(n => n.__data__.fx != null && n.__data__.fy != null), "The dropped node is pinned.");
    const finalEdges = await page.locator("g.relationship").evaluateAll(edges => edges.map(edge => edge.getAttribute("transform")));
    assert.notDeepEqual(finalEdges, initialEdges, "The visible relationships follow the moved node.");
    console.log(before.length + " nodes, " + limit + " relationships. Maximum movement of other nodes: " + maxOtherMovement + " CSS px.");

    if (!checkControls) return;
    await node.locator("circle.b-outline").click();
    const unlock = node.locator(".icon.unlock-node");
    await unlock.waitFor();
    await page.waitForFunction(id => {
      const icon = document.querySelector('[aria-label="graph-node' + id + '"] .icon.unlock-node');
      const bounds = icon.getBoundingClientRect();
      return document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2)?.closest(".unlock-node");
    }, target.id);
    // The icon has transparent fill. The segment underneath uses the same unlock action.
    const box = await unlock.boundingBox();
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.move(12, 8);
    await page.waitForFunction(id => {
      const n = document.querySelector('[aria-label="graph-node' + id + '"]').__data__;
      return n.fx === null && n.fy === null;
    }, target.id);

    const viewport = await node.evaluate(n => {
      const b = n.ownerSVGElement.getBoundingClientRect();
      return {x: b.x, y: b.y};
    });
    await page.mouse.move(viewport.x + 30, viewport.y + 16);
    await page.mouse.down();
    await page.mouse.move(viewport.x + 60, viewport.y + 37, {steps: 8});
    await page.mouse.up();
    await page.waitForFunction(({id, x}) => {
      const b = document.querySelector('[aria-label="graph-node' + id + '"] circle.b-outline').getBoundingClientRect();
      return Math.abs(b.x + b.width / 2 - x - 30) < 1;
    }, after);
    const circle = node.locator("circle.b-outline");
    const size = await circle.evaluate(element => element.getBoundingClientRect().width);
    await page.getByRole("button", {name: "zoom-in", exact: true}).click();
    await page.waitForFunction(({id, size}) => {
      const circle = document.querySelector('[aria-label="graph-node' + id + '"] circle.b-outline');
      return circle.getBoundingClientRect().width > size * 1.28;
    }, {id: target.id, size});
    const neighbor = before.find(n => n.key === "slack:slack/channels/standup/2026-11-27.json:0");
    await page.locator('[aria-label="graph-node' + neighbor.id + '"] circle.b-outline').dblclick();
    await page.waitForFunction(oldCount => document.querySelectorAll("g.node").length > oldCount, before.length);
    console.log("Native unpin, pan, zoom, and expansion passed (" + await page.locator("g.node").count() + " nodes after expansion).");
  } finally {
    await context.close();
  }
}

(async () => {
  const options = process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {};
  const browser = await chromium.launch(options);
  try {
    await exercise(browser, 60, true);
    await exercise(browser, 240, false);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
