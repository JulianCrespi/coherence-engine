"use strict";
const assert = require("node:assert/strict");
const puppeteer = require(process.env.ASTER_PUPPETEER);
const base = "http://127.0.0.1:" + process.argv[2];
const sample = "observation:record:salesforce/opportunities/OPP-1001.json:d90475c3f0b9fa1f";
const selectedIncident = "event:EVT-17-incident_opened-494";

async function query(route, params, expect = 200) {
  const result = await fetch(base + route + "?" + new URLSearchParams(params));
  assert.equal(result.status, expect, route);
  return result.json();
}

(async () => {
  const full = await query("/graph-detail-data", {scope:"archive", day:20});
  const graph = await query("/relate-overview", {change:"archive", day:20});
  assert.deepEqual([full.nodes.length, full.edges.length, full.passages.length, full.people.length], [489,748,1771,16]);
  assert.deepEqual([graph.nodes.length, graph.edges.length], [40369,73189]);
  assert(full.nodes.every(n => n.name && n.kind));
  assert(full.edges.every(e => e.kind && e.source && e.target));
  for (const person of full.people) {
    const result = await query("/graph-detail-data", {person:person.id, scope:"archive", day:20});
    const referenceIndex = graph.nodes.findIndex(row => row[0] === person.id);
    const reference = graph.edges.filter(([a,b]) => a === referenceIndex || b === referenceIndex);
    const pairs = edges => edges.map(([a, b]) => JSON.stringify([a, b])).sort();
    assert.deepEqual(pairs(result.edges.map(edge => [edge.source, edge.target])),
      pairs(reference.map(edge => edge.map(i => graph.nodes[i][0]))), person.name);
    const referenceNodes = new Set([person.id, ...reference.flatMap(edge => edge.map(i => graph.nodes[i][0]))]);
    assert.deepEqual(new Set(result.nodes.map(n => n.id)), referenceNodes, person.name);
  }
  const recent = await query("/graph-detail-data", {person:"person:Teo",scope:"week",day:6});
  assert(recent.edges.every(e => e.day >= recent.from_day && e.day <= recent.through_day));
  const common = {generation:full.generation, day:20, scope:"archive"};
  const vector = await query("/graph-detail-vector", {...common, id:sample});
  assert.equal(vector.vector.length, 256);
  assert(vector.vector.every(x => Number.isFinite(x)));
  assert.equal((await query("/graph-detail-vector", {...common, id:selectedIncident})).vector, null);
  const historical = await query("/graph-detail-data", {day:1, scope:"all"});
  assert(historical.passages.length < full.passages.length);
  const future = full.passages.find(item => !historical.passages.some(p => p.id === item.id));
  await query("/graph-detail-vector", {...common, id:future.id, scope:"all",day:1}, 404);
  await query("/graph-detail-vector", {...common, id:sample,generation:"changed"}, 400);
  await query("/graph-detail-data", {person:selectedIncident,scope:"archive",day:20}, 404);

  const browser = await puppeteer.launch({headless:true, args:["--no-sandbox"]});
  const errors = [];
  try {
    const page = await browser.newPage();
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(base + "/#relate");
    await page.waitForSelector("#relate-detail-links a[data-mode=graph]", {visible:true});
    await page.click("#relate-detail-links a[data-mode=graph]");
    await page.waitForFunction(() => document.querySelectorAll("#graph .node").length === 489);
    assert.equal(await page.$$eval(".edge-label", labels => labels.length), 748);
    await page.click("#relationship-index summary");
    await page.waitForFunction(() => document.querySelectorAll("#relationship-rows tr").length === 748);
    await page.click("button[data-mode=style]");
    await page.waitForSelector("#type-order li");
    const type = await page.$eval("#type-order li:first-child span", n => n.textContent);
    await page.click("#type-order li:first-child button + button");
    assert.notEqual(await page.$eval("#type-order li:first-child span", n => n.textContent), type);
    await page.$eval("#size", n => { n.value = "15"; n.dispatchEvent(new Event("input")); });
    await page.waitForSelector("#graph circle[r='15']");
    await page.reload();
    await page.waitForSelector("#graph circle[r='15']");
    await page.click("button[data-mode=person]");
    await page.waitForSelector("#people option[value='person:Teo']");
    await page.select("#people", "person:Teo");
    await page.waitForFunction(() => document.querySelector("#node-name").textContent === "Teo");
    const outgoing = await page.$$eval("#relationship-list li", items => items.length);
    const teo = await query("/graph-detail-data", {person:"person:Teo", scope:"archive", day:20});
    assert.equal(outgoing, teo.edges.length);
    await page.click("button[data-mode=passages]");
    await page.waitForFunction(() => document.querySelector("#passage-count").textContent.includes("1,771"));
    await page.type("#find-passage", sample);
    await page.waitForFunction(() => document.querySelectorAll("#passages li").length === 1);
    await page.click("#passages button");
    assert.equal(await page.$eval("#embedding-note", n => n.textContent), "Jina v3 · 256 dimensions");
    await page.click("#read-vector");
    await page.waitForFunction(() => document.querySelector("#vector").textContent.startsWith("["));
    assert.equal(await page.$eval("#vector", n => JSON.parse(n.textContent).length), 256);
    await page.goto(base + "/relate-native?" + new URLSearchParams({id:selectedIncident,day:20,depth:2,scope:"archive"}));
    await page.waitForSelector("#archive-detail-links a", {visible:true});
    assert.equal(await page.$$eval("#archive-detail-links a", a => a.length), 3);
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({businessNodes:489,businessEdges:748,archiveNodes:40369,archiveEdges:73189,
      exactPersonNeighborhoods:16,teoEdges:teo.edges.length,passages:1771,dimensions:256,blocked:["future vector",
        "stale generation","non-person identity"],styling:["node size persists","type order"],browserErrors:errors}));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
