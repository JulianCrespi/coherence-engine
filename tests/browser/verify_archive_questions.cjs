"use strict";

const assert = require("node:assert/strict");
const {chromium} = require("playwright-core");

const base = new URL(process.argv[2]);
const folder = "Aster Harbor questions";
const expected = {
  recurrence: /Displaying 4 nodes, 3 relationships/,
  local: /The local replay passed/,
  global: /Project Tideglass/,
  incident: /Displaying 2 nodes, 1 relationships/,
  jules: /Displaying 61 nodes, 60 relationships/,
  source: /Displaying 4 nodes, 3 relationships/,
  handoff: /Jules owns Flint Pier freshness escalations from Support through resolution/,
  whole: /^14,?226$/,
  topics: /Buffered replay, Device timestamp, Delivery timestamp/,
  properties: /INTEGER NOT NULL/,
  neighbors: /^0\.9867$/,
  indexes: /^"?aster_jina_v3"?$/,
};

async function checkShowcase(page) {
  const select = page.locator("#relate-query");
  const launch = page.locator("#relate-browser-open");
  const hero = page.locator('[data-open-query="recurrence"]');
  await page.locator("#cluster-map canvas").last().waitFor();
  assert.equal(await select.inputValue(), "recurrence");
  assert.equal(await hero.getAttribute("href"), await launch.getAttribute("href"));
  assert.equal(await page.locator("#relate-browser details").count(), 0);
  for (const [selector, match] of [
    [".match-graph", /DECLARED_RECURRENCE_OF/], [".match-score", /0\.9867/],
    [".model-trail", /EVIDENCED_BY/], [".model-note", /Flint Pier/],
    [".model-record", /ENG-110/], [".cluster-bridge", /ENG-117/],
    ["#relate-query-preview", /db\.index\.vector\.queryNodes/],
  ]) {
    const evidence = page.locator(selector);
    assert.ok(await evidence.isVisible(), selector);
    assert.match(await evidence.textContent(), match);
  }
  await page.locator('#relate-retrieval[data-loaded="true"]').waitFor();
  assert.deepEqual(await page.locator("#rag-neighbors code").allTextContents(), ["0.9867", "0.9861", "0.9838"]);
  assert.equal(await page.locator("#rag-early").innerText(), "0");
  assert.equal(await page.locator("#rag-late").innerText(), "21");
  assert.deepEqual(await page.locator("#rag-groups strong").allTextContents(), ["18", "2"]);
  assert.match(await page.locator(".rag-scope").innerText(), /Datadog alert/);
  assert.match(await page.locator("#rag-quote").innerText(), /original device timestamp/);
  const members = await page.locator("#cluster-map [data-community]").evaluateAll(items =>
    items.map(item => [Number(item.dataset.records), Number(item.dataset.concepts)]));
  assert.deepEqual(members, [[140,3], [87,2], [72,1], [60,1], [36,0], [23,1], [13,0], [4,0]]);
  assert.equal(await page.locator('.vector-pair canvas[data-dimensions="256"]').count(), 2);
  const probe = page.locator("#vector-probe");
  await probe.press("Home");
  assert.match(await page.locator("#vector-values").innerText(), /Dim 1 · 0\.1432 \/ 0\.1218/);
  await probe.press("End");
  assert.match(await page.locator("#vector-values").innerText(), /Dim 256/);
  await page.emulateMedia({reducedMotion: "reduce"});
  assert.equal(await page.locator(".match-recurrence").evaluate(el => getComputedStyle(el, "::before").animationName), "none");
  const size = page.viewportSize();
  for (const viewport of [{width: 320, height: 640}, {width: 390, height: 844}, {width: 1280, height: 660}]) {
    await page.setViewportSize(viewport);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "No horizontal scroll");
    assert.ok(await page.locator(".match-recurrence").evaluate(element => {
      const left = document.querySelector(".first-ticket .node-symbol").getBoundingClientRect();
      const right = document.querySelector(".next-ticket .node-symbol").getBoundingClientRect();
      const edge = element.getBoundingClientRect();
      return edge.left > left.right && edge.right < right.left && edge.top > left.top && edge.top < left.bottom;
    }), "The recurrence arrow must sit between its two Jira nodes");
  }
  await page.setViewportSize(size);
  for (const key of Object.keys(expected)) {
    await select.selectOption(key);
    assert.equal(new URL(page.url()).hash, "#relate/" + key);
    const cypher = await page.locator("#relate-query-preview").textContent();
    const target = new URL(await launch.getAttribute("href"));
    assert.ok(target.searchParams.get("arg").endsWith(cypher), key + " must open the previewed Cypher");
  }
  await page.goto(new URL("#relate/graphrag", base).href);
  await page.reload();
  await page.waitForFunction(() => document.activeElement.id === "relate-retrieval");
  assert.ok(await page.locator(".rag-showcase .relate-kicker").evaluate(el => {
    const header = document.querySelector(".global-head");
    return el.getBoundingClientRect().top >= header.getBoundingClientRect().bottom;
  }), "The sticky header must leave the GraphRAG label visible.");
  for (const key of ["neighbors", "local", "global"]) {
    await page.locator('.rag-route a[href="#relate/' + key + '"]').click();
    await page.waitForFunction(value => document.activeElement.id === "relate-query" &&
      document.activeElement.value === value, key);
    assert.ok((await launch.getAttribute("href")).startsWith("http"));
  }
  await page.locator('.cluster-copy a[href="#relate/topics"]').click();
  await page.reload();
  await page.waitForFunction(() => document.activeElement.id === "relate-query");
  assert.equal(await select.inputValue(), "topics");
  assert.ok(await select.evaluate(el => el.getBoundingClientRect().bottom <= innerHeight));
  await page.locator('.model-record a[href="#relate/properties"]').click();
  await page.waitForFunction(() => document.querySelector("#relate-query").value === "properties");
  await select.selectOption("recurrence");
  await launch.waitFor();
  assert.equal(await hero.getAttribute("href"), await launch.getAttribute("href"));
}

async function checkRecurrence(frame) {
  const arrows = frame.locator("g.relationship");
  await arrows.nth(2).waitFor({state: "attached"});
  const links = await arrows.evaluateAll(elements => elements.map(element => {
    const {source, type, target} = element.__data__;
    return [source.propertyMap.id, type, target.propertyMap.id];
  }));
  const earlier = "record:jira/ENG-110.json";
  const later = "record:jira/ENG-124.json";
  const reports = "observation:slack:slack/channels/incidents/";
  assert.deepEqual(links.sort(), [
    [reports + "2026-11-09.json:1:6a3db251b422eee7", "REFERS_TO_RECORD", earlier],
    [reports + "2026-11-25.json:0:afb6fc9b5a6ad5a8", "REFERS_TO_RECORD", later],
    [later, "DECLARED_RECURRENCE_OF", earlier],
  ].sort());
  await frame.getByTestId("cypherFrameSidebarTable").click();
  await frame.getByText("0.9867", {exact: true}).waitFor();
  const table = await frame.getByTestId("frameContents").innerText();
  assert.match(table, /original\s+recurrence\s+similarity\s+trail/);
  assert.match(table, /"?ENG-110"?\s+"?ENG-124"?\s+0\.9867/);
  await frame.getByTestId("cypherFrameSidebarVisualization").click();
}

async function run() {
  const options = process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {};
  const browser = await chromium.launch(options);
  try {
    const context = await browser.newContext();
    const launcher = await context.newPage();
    await launcher.goto(new URL("#relate", base).href);
    await launcher.locator("#relate-browser-open").waitFor();
    await checkShowcase(launcher);
    const questions = await launcher.evaluate(() => Object.entries(window.archiveQuestions)
      .map(([key, entry]) => ({key, title: entry.title})));
    assert.deepEqual(questions.map(entry => entry.key).sort(), Object.keys(expected).sort());
    await launcher.evaluate(() => {
      localStorage.setItem("neo4j.history", JSON.stringify(["RETURN 197 AS original_history"]));
      localStorage.setItem("neo4j.folders", JSON.stringify([{id: "personal", name: "Personal notes"}]));
      localStorage.setItem("neo4j.documents", JSON.stringify([
        {id: "judge-notes", content: "// My original query\nRETURN 10 AS original"},
      ]));
    });

    const opened = context.waitForEvent("page");
    await launcher.locator("#relate-browser-open").click();
    const page = await opened;
    page.setDefaultTimeout(30000);
    await page.getByText("Connected to Neo4j", {exact: true}).waitFor();
    const openQuestions = async () => {
      await page.getByTestId("navigationFavorites").click();
      await page.getByTestId("expandFolder-" + folder).click();
    };
    await openQuestions();
    await page.getByTestId("scriptTitle-My original query").waitFor();
    for (const {key, title} of questions) {
      const saved = page.getByTestId("scriptTitle-" + title);
      assert.ok(await saved.evaluate(label => label.scrollWidth <= label.clientWidth), "Read the full question: " + title);
      await saved.click();
      await page.getByTestId("editor-Run").click();
      const frame = page.getByTestId("frame").first();
      await frame.getByText(expected[key]).first().waitFor();
      if (key === "recurrence") await checkRecurrence(frame);
      const result = await frame.getByTestId("frameContents").innerText();
      if (key === "local") {
        assert.match(result, /2026-11-27T14:39.*Jules.*The local replay passed.*ENG-124\.json#\/comments\/2/s);
      }
      if (key === "global") {
        assert.match(result, /HarborQueue"?\s+18\s+.*Project Tideglass"?\s+2\s+/s);
        assert.match(result, /standup\/2026-11-27\.json#0/);
      }
      if (key === "properties") {
        assert.match(result, /KGNode.*JiraIssue.*day.*INTEGER NOT NULL.*6/);
        assert.match(result, /native_id.*STRING NOT NULL.*ENG-110/);
      }
      if (key === "neighbors") {
        assert.match(result, /0\.9867.*ENG-124.*2026-11-25\.json/);
        assert.match(result, /0\.9861.*2026-11-09\.json/);
      }
      if (key === "indexes") {
        assert.match(result, /aster_jina_v3.*VECTOR.*ONLINE.*EmbeddedPassage.*jina_vec_v3/);
        assert.match(result, /kg_node_id.*RANGE.*ONLINE.*KGNode.*id/);
      }
      if (key === "topics") {
        assert.match(result, /topic\s+members/);
        assert.equal((result.match(/Linked records/g) || []).length, 3);
      }
      console.log("Verified native favorite:", title);
    }

    const guide = page.getByRole("heading", {name: /Try the new hosted Browser/});
    assert.equal(await guide.count(), 0, "A fresh archive session opens at the selected question.");
    assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem("neo4j.settings")).initCmd), "");

    // Edit, add and remove through the official controls in the isolated profile.
    const edited = questions.find(entry => entry.key === "source").title;
    await page.getByTestId("scriptTitle-" + edited).click();
    const editor = page.locator('[data-testid="activeEditor"] textarea').first();
    await editor.focus();
    await page.keyboard.press(process.platform === "darwin" ? "Meta+a" : "Control+a");
    await page.keyboard.insertText("// My edited question\nRETURN 42 AS edited");
    await page.getByTestId("editor-Favorite").click();
    await page.getByTestId("scriptTitle-My edited question").waitFor();
    await page.getByTestId("createNewFavorite").click();
    await editor.focus();
    await page.keyboard.press(process.platform === "darwin" ? "Meta+a" : "Control+a");
    await page.keyboard.insertText("// My added question\nRETURN 91 AS added");
    await page.getByTestId("editor-Favorite").click();
    await page.getByTestId("scriptTitle-My added question").waitFor();
    const removed = questions.find(entry => entry.key === "handoff").title;
    await page.getByTestId("scriptTitle-" + removed).hover();
    await page.getByTestId("navicon-" + removed).click();
    await page.getByTestId("contextMenuDelete").click();
    await page.waitForFunction(() => {
      const docs = JSON.parse(localStorage.getItem("neo4j.documents") || "[]");
      return docs.some(doc => doc.content.includes("RETURN 91 AS added")) &&
        docs.some(doc => doc.content.includes("RETURN 42 AS edited")) &&
        !docs.some(doc => doc.id === "coherence-engine-aster-harbor-handoff");
    });
    await page.reload();
    await page.getByText("Connected to Neo4j", {exact: true}).waitFor();
    await openQuestions();
    for (const name of ["My original query", "My added question", "My edited question"]) {
      await page.getByTestId("scriptTitle-" + name).waitFor();
    }
    assert.equal(await page.getByTestId("scriptTitle-" + edited).count(), 0);
    assert.equal(await page.getByTestId("scriptTitle-" + removed).count(), 0);
    assert.equal(await page.getByTestId("expandFolder-" + folder).count(), 1);
    await page.getByTestId("expandFolder-Personal notes").waitFor();
    await page.getByTestId("expandFolder-" + folder).hover();
    await page.getByTestId("navicon-" + folder).click();
    await page.getByTestId("contextMenuRemove").click();
    await page.waitForFunction(() => {
      const folders = JSON.parse(localStorage.getItem("neo4j.folders") || "[]");
      return !folders.some(item => item.id === "coherence-engine-aster-harbor");
    });
    await page.reload();
    await page.getByText("Connected to Neo4j", {exact: true}).waitFor();
    await page.getByTestId("navigationFavorites").click();
    await page.getByTestId("expandFolder-Personal notes").waitFor();
    assert.equal(await page.getByTestId("expandFolder-" + folder).count(), 0);
    await editor.focus();
    await page.keyboard.press(process.platform === "darwin" ? "Meta+a" : "Control+a");
    await page.keyboard.insertText(":history");
    await page.getByTestId("editor-Run").click();
    await page.getByText("RETURN 197 AS original_history", {exact: true}).waitFor();
    console.log("Verified existing, added, edited and deleted favorites, folders and original command history after reload.");

    await editor.focus();
    await page.keyboard.press(process.platform === "darwin" ? "Meta+a" : "Control+a");
    await page.keyboard.insertText(":play start");
    await page.getByTestId("editor-Run").click();
    await guide.waitFor();
    await context.close();

    const returning = await browser.newContext();
    const home = await returning.newPage();
    await home.goto(new URL("#relate", base).href);
    const installer = new URL("install-browser-questions.js", base).href;
    await home.evaluate(() => {
      localStorage.setItem("coherence-engine.aster-harbor-questions", "installed");
      localStorage.setItem("neo4j.folders", "[]");
      localStorage.setItem("neo4j.documents", "[]");
    });
    await home.addScriptTag({url: installer});
    assert.equal(await home.evaluate(() => localStorage.getItem("neo4j.folders")), "[]");
    assert.equal(await home.evaluate(() => localStorage.getItem("neo4j.documents")), "[]");
    await home.evaluate(() => {
      const folder = "coherence-engine-aster-harbor";
      localStorage.setItem("neo4j.folders", JSON.stringify([{id: folder, name: "My renamed folder"}]));
      localStorage.setItem("neo4j.documents", JSON.stringify([
        {id: folder + "-topics", folder, content: "// My own topic counts\nRETURN 20"},
      ]));
    });
    await home.addScriptTag({url: installer});
    await home.addScriptTag({url: installer});
    const customized = await home.evaluate(() => JSON.parse(localStorage.getItem("neo4j.documents")));
    assert.equal(customized.length, 7, "Install six additions once and retain the edited topic query.");
    assert.equal(customized[0].content, "// My own topic counts\nRETURN 20");
    // Upgrade both previous releases, preserving a lone edited topic and every deletion.
    for (const additions of [["recurrence", "local", "global"], ["local", "global"]]) {
      await home.evaluate(({additions, edited}) => {
        const previous = Object.keys(window.archiveQuestions).filter(key => !additions.includes(key));
        localStorage.setItem("coherence-engine.aster-harbor-questions", JSON.stringify(previous));
        localStorage.setItem("neo4j.documents", JSON.stringify([edited]));
      }, {additions, edited: customized[0]});
      await home.addScriptTag({url: installer});
      await home.addScriptTag({url: installer});
      const upgraded = await home.evaluate(() => JSON.parse(localStorage.getItem("neo4j.documents")));
      assert.deepEqual(upgraded[0], customized[0]);
      assert.deepEqual(upgraded.slice(1).map(entry => entry.id),
        additions.map(key => "coherence-engine-aster-harbor-" + key));
      await home.evaluate(edited => localStorage.setItem("neo4j.documents", JSON.stringify([edited])), upgraded[0]);
      await home.addScriptTag({url: installer});
      assert.deepEqual(await home.evaluate(() => JSON.parse(localStorage.getItem("neo4j.documents"))), [upgraded[0]]);
    }
    await home.evaluate(() => {
      localStorage.setItem("neo4j.settings", JSON.stringify({initCmd: ":play start", maxHistory: 73}));
      const folder = "coherence-engine-aster-harbor";
      localStorage.setItem("coherence-engine.aster-harbor-questions", "installed");
      localStorage.setItem("neo4j.folders", JSON.stringify([{id: folder, name: "My renamed folder"}]));
      localStorage.setItem("neo4j.documents", JSON.stringify([
        {id: folder + "-source", folder, content: "// My edited legacy script\nRETURN 7"},
        {id: folder + "-topics", folder, content: `// Which topics connect these records?
MATCH (group:CommunitySummary)
OPTIONAL MATCH (record)-[:IN_COMMUNITY]->(group)
RETURN group.id AS id, group.name AS topic, count(record) AS records
ORDER BY records DESC, topic`},
      ]));
    });
    const next = returning.waitForEvent("page");
    await home.locator("#relate-browser-open").click();
    const existing = await next;
    await existing.getByRole("heading", {name: /Try the new hosted Browser/}).waitFor();
    const prefs = await existing.evaluate(() => JSON.parse(localStorage.getItem("neo4j.settings")));
    assert.equal(prefs.initCmd, ":play start");
    assert.equal(prefs.maxHistory, 73);
    await existing.getByTestId("navigationFavorites").click();
    await existing.getByTestId("expandFolder-My renamed folder").click();
    await existing.getByTestId("scriptTitle-My edited legacy script").waitFor();
    for (const {key, title} of questions) {
      const visible = ["topics", "properties", "neighbors", "indexes", "recurrence", "local", "global"].includes(key);
      assert.equal(await existing.getByTestId("scriptTitle-" + title).count(), visible ? 1 : 0);
    }
    const topics = await existing.evaluate(() => JSON.parse(localStorage.getItem("neo4j.documents"))
      .find(item => item.id === "coherence-engine-aster-harbor-topics"));
    assert.match(topics.content, /count\(member\) AS members/);
    await returning.close();
    console.log("Verified upgrade into a renamed folder without restoring deleted or edited questions.");
    console.log("Verified clean archive startup, manual :play start and the saved startup preference.");
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
