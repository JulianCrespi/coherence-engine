"use strict";

const assert = require("node:assert/strict");
const {chromium} = require("playwright-core");

const base = new URL(process.argv[2]);
const folder = "Aster Harbor questions";
const expected = {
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
  const startY = (await launch.boundingBox()).y;
  for (const key of ["properties", "topics", "neighbors", "incident"]) {
    const choice = page.locator(`[data-graph-key="${key}"]`);
    await choice.click();
    assert.equal(await choice.getAttribute("aria-pressed"), "true");
    assert.equal(await select.inputValue(), key);
  }
  for (const key of Object.keys(expected)) {
    await select.selectOption(key);
    assert.equal(new URL(page.url()).hash, "#relate/" + key);
    const example = page.locator("[data-query-example]:visible");
    assert.equal(await example.getAttribute("data-query-example"), key);
    const cypher = await page.locator("#relate-query-preview").textContent();
    const target = new URL(await launch.getAttribute("href"));
    assert.ok(target.searchParams.get("arg").endsWith(cypher), key + " must open the previewed Cypher");
    assert.equal((await launch.boundingBox()).y, startY, key + " moved the launch link");
  }
  await page.goto(new URL("#relate/topics", base).href);
  await page.reload();
  await page.locator('[data-query-example="topics"]:visible').waitFor();
  assert.equal(await select.inputValue(), "topics");
  await page.locator('[data-graph-key="incident"]').click();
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
      await page.getByText(expected[key]).first().waitFor();
      const result = await page.getByTestId("frameContents").first().innerText();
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
    assert.equal(customized.length, 4, "Install three additions once and retain the edited topic query.");
    assert.equal(customized[0].content, "// My own topic counts\nRETURN 20");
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
      const visible = ["topics", "properties", "neighbors", "indexes"].includes(key);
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
