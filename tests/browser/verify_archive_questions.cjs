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
};

async function run() {
  const options = process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {};
  const browser = await chromium.launch(options);
  try {
    const context = await browser.newContext();
    const launcher = await context.newPage();
    await launcher.goto(new URL("#relate", base).href);
    await launcher.locator("#relate-browser-open").waitFor();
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
    await home.evaluate(() => {
      localStorage.setItem("neo4j.settings", JSON.stringify({initCmd: ":play start", maxHistory: 73}));
    });
    const next = returning.waitForEvent("page");
    await home.locator("#relate-browser-open").click();
    const existing = await next;
    await existing.getByRole("heading", {name: /Try the new hosted Browser/}).waitFor();
    const prefs = await existing.evaluate(() => JSON.parse(localStorage.getItem("neo4j.settings")));
    assert.equal(prefs.initCmd, ":play start");
    assert.equal(prefs.maxHistory, 73);
    await returning.close();
    console.log("Verified clean archive startup, manual :play start and the saved startup preference.");
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
