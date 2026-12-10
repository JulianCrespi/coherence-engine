"use strict";

const {chromium} = require("playwright-core");

async function verify() {
  const base = new URL(process.argv[2]);
  const options = process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {};
  const browser = await chromium.launch(options);
  try {
    const context = await browser.newContext();
    const launcher = await context.newPage();
    await launcher.goto(new URL("#relate", base).href);
    const launch = launcher.locator("#relate-browser-open");
    await launch.waitFor();
    const page = await context.newPage();
    await page.goto(new URL(await launch.getAttribute("href"), launcher.url()).href);
    page.setDefaultTimeout(30000);
    await page.getByRole("heading", {name: "Connected to Neo4j", exact: true}).waitFor();
    await page.getByTestId("editor-Run").click();
    await page.getByText(/Displaying 4 nodes, 3 relationships/).waitFor();

    const editor = page.locator('[data-testid="activeEditor"] textarea').first();
    const selectAll = process.platform === "darwin" ? "Meta+a" : "Control+a";
    async function run(statement, expected) {
      await editor.click();
      await page.keyboard.press(selectAll);
      await page.keyboard.insertText(statement);
      await page.getByTestId("editor-Run").click();
      await page.getByTestId("frame").first().getByText(expected).first().waitFor();
    }

    await run(":use system", /database system as the target/);
    await run("SHOW DATABASES YIELD name RETURN name", /^"neo4j"$/);
    await run("CALL dbms.components() YIELD name, versions, edition", /^"Relate"$/);
    await run("MATCH (n) RETURN count(n) AS measured", /system database supports a restricted set/i);
    await run(":use neo4j", /database neo4j as the target/);
    await run("MATCH (n) RETURN count(n) AS measured", /^40,?369$/);
    await run("EXPLAIN MATCH (n:Person) RETURN n.id LIMIT 1", /^NodeByLabelScan$/);
    await run("PROFILE MATCH (n:Person) RETURN n.id LIMIT 1", /16 total db hits/);
    const profile = page.getByTestId("frame").first();
    await profile.getByText("Warn", {exact: true}).click();
    await profile.getByText(/estimated rows 10x or more above the actual rows/i).first().waitFor();
    await run("MATCH (n:KGNode {id: 'person:Jules'}) RETURN n.name AS person", /^"Jules"$/);
    console.log("Verified catalog and archive reads, EXPLAIN, PROFILE, the engine warning, and a follow-up query.");
  } finally {
    await browser.close();
  }
}

verify().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
