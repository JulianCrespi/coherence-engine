"use strict";

const assert = require("node:assert/strict");
const {chromium} = require("playwright-core");

const base = new URL(process.argv[2]);
const main = "#scenario-next";
const rename = "#scenario-rename";
const receipt = "#north-verification";
const deadline = "north-customer-inbox received notify-8 after 24 hours";

async function text(page, selector, expected) {
  const result = page.locator(selector).filter({hasText: expected});
  await result.waitFor({state: "visible"});
  return result.innerText();
}

async function inFirstView(page, selector) {
  return page.locator(selector).evaluate(element => {
    const bounds = element.getBoundingClientRect();
    const header = document.querySelector(".global-head");
    const top = getComputedStyle(header).position === "sticky"
      ? header.getBoundingClientRect().bottom : 0;
    return bounds.top >= top && bounds.bottom <= innerHeight;
  });
}

async function newPage(browser, viewport, run) {
  const context = await browser.newContext({viewport, reducedMotion: "reduce"});
  try {
    const page = await context.newPage();
    page.setDefaultTimeout(18000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await run(page, context);
    assert.deepEqual(errors, []);
  } finally {
    await context.close();
  }
}

async function sectionNavigation(page) {
  await page.goto(new URL("#respond", base).href);
  const toggle = page.getByRole("button", {name: "Sections", exact: true});
  const nav = page.getByRole("navigation", {name: "Main navigation"});
  await toggle.click();
  await nav.getByRole("link", {name: "Workday archive"}).focus();
  await page.keyboard.press("Escape");
  assert.ok(await toggle.evaluate(element => element === document.activeElement));
  assert.equal(await toggle.getAttribute("aria-expanded"), "false");
  await toggle.click();
  await nav.getByRole("link", {name: "Research evidence"}).click();
  await page.getByRole("heading", {name: "Research and evidence", exact: true}).waitFor();
  assert.equal(await nav.isHidden(), true);
  await toggle.click();
  assert.equal(await nav.locator('[aria-current="page"]').innerText(), "Research evidence");
}

async function north(page, approve) {
  await page.goto(base.href);
  await page.locator(".home-proof-toggle:enabled").waitFor();
  const nodes = page.locator("#home-proof-path [data-home-node]");
  const originalNodes = await nodes.allTextContents();
  await page.getByRole("button", {name: "Disconnect link", exact: true}).click();
  assert.deepEqual(await nodes.allTextContents(), originalNodes);
  await text(page, "#home-proof-result", "No job resolved");
  await page.getByRole("button", {name: "Restore link", exact: true}).click();
  await text(page, "#home-proof-result", "notify-8");

  await page.getByRole("link", {name: "Try the North experiment", exact: true}).click();
  await text(page, "#proof-target", "notify-8");
  const documentStart = await page.evaluate(() => performance.timeOrigin);
  const progress = page.locator("#north-progress [aria-current='step']");
  assert.equal(await progress.getAttribute("data-role"), "delivery");
  const sources = page.locator("#pinned-sources blockquote");
  const original = await sources.allTextContents();
  assert.equal(original.length, 2);
  assert.equal(await page.getByRole("button", {name: "Disconnect rename", exact: true}).count(), 1);
  assert.ok(await inFirstView(page, rename), "The North rename test must fit the first view.");
  await page.locator(rename).click();
  await text(page, "#proof-target", "Target unresolved");
  assert.deepEqual(await sources.allTextContents(), original);
  assert.equal(await sources.first().isVisible(), true);
  assert.equal(await sources.last().isVisible(), true);
  if (!approve) {
    await page.locator(main).click();
    await text(page, receipt + " .receipt-summary", "no receipt");
    await page.getByRole("button", {name: "Return to decision"}).click();
    await text(page, rename, "Restore rename");
  }
  await page.locator(rename).click();
  await text(page, "#proof-target", "notify-8");

  await page.locator(main).click();
  await text(page, main, "Approve notify-8 at 24h");
  assert.equal(await progress.getAttribute("data-role"), "operations");
  await page.goBack();
  await text(page, "#proof-target", "notify-8");
  await page.goForward();
  await text(page, main, "Approve notify-8 at 24h");
  if (approve) {
    await page.locator(main).click();
    await text(page, main, "Inspect North receipt");
    assert.equal(await page.locator("#open-discover").isHidden(), true);
    await page.locator(main).click();
    await text(page, receipt + " .receipt-summary", deadline);
    assert.equal(await page.evaluate(() => document.activeElement.id), "verification-title");
    await text(page, receipt + " tbody tr:nth-child(2)", /South.*48 h/s);
    assert.ok(await inFirstView(page, receipt + " .receipt-summary"), "The receipt must land in view.");
    assert.ok(await inFirstView(page, receipt + " tbody tr:nth-child(2)"), "South must be visible with the receipt.");
    await page.locator("#open-discover").click();
    await text(page, "#north-replay-record", "Pending one-site trial");
    await page.locator("#previous").click();
    await text(page, receipt + " .receipt-summary", deadline);
    await page.locator("#reset").click();
    await text(page, "#proof-target", "notify-8");
    await page.goto(new URL("#discover", base).href);
    await text(page, "#proof-target", "notify-8");
    assert.equal(new URL(page.url()).hash, "#respond");
  } else {
    await page.getByRole("button", {name: "Withhold approval", exact: true}).click();
    await text(page, receipt + " .receipt-summary", "no receipt");
    await text(page, receipt + " tbody tr:first-child", /North.*48 h/s);
    await page.locator("#north-experiment > summary").click();
    for (const count of ["Effects", "Receipts"]) {
      const row = page.locator("#outcomes dl > div").filter({has: page.getByText(count, {exact: true})});
      assert.equal(await row.locator("dd").innerText(), "0");
    }
  }
  assert.equal(await page.evaluate(() => performance.timeOrigin), documentStart, "North controls must keep the same document.");
}

async function graph(page, context) {
  await page.goto(new URL("#relate", base).href);
  let resumeArchive;
  const release = new Promise(resolve => { resumeArchive = resolve; });
  await context.route("**/slot-03.gz", async route => {
    await release;
    await route.continue();
  }, {times: 1});
  const nextTab = context.waitForEvent("page");
  await page.getByRole("link", {name: /Open Neo4j Browser/}).click();
  const browserPage = await nextTab;
  browserPage.setDefaultTimeout(30000);
  try {
    await browserPage.locator("#mount[inert]").waitFor({state: "attached"});
    await browserPage.locator("#archive-progress").waitFor();
    await text(browserPage, "#archive-progress", "4 of 5 files ready");
    const run = browserPage.getByTestId("editor-Run");
    await run.waitFor();
    assert.ok(await run.evaluate(button => Boolean(button.closest("[inert]"))));
  } finally {
    resumeArchive();
  }
  await browserPage.locator("#mount:not([inert])").waitFor({state: "attached"});
  await browserPage.getByTestId("editor-Run").click();
  await browserPage.getByText(/Displaying 4 nodes, 3 relationships/).waitFor();
}

(async () => {
  const options = process.env.CHROME_PATH ? {executablePath: process.env.CHROME_PATH} : {};
  const browser = await chromium.launch(options);
  const desktop = {width: 1280, height: 720};
  try {
    await newPage(browser, desktop, async page => {
      await page.goto(new URL("#research", base).href);
      await page.getByRole("heading", {name: "Research and evidence", exact: true}).waitFor();
      assert.equal(await page.evaluate(() => scrollY), 0, "Research links must open at the introduction.");
    });
    for (const viewport of [desktop, {width: 1024, height: 768}]) {
      await newPage(browser, viewport, async page => {
        await page.goto(base.href);
        await page.locator(".home-proof-toggle:enabled").waitFor();
        await page.evaluate(() => document.fonts.ready);
        assert.ok(await inFirstView(page, ".home-cards"), "All three Home panels must fit on a laptop.");
      });
    }
    await newPage(browser, {width: 390, height: 844}, sectionNavigation);
    await newPage(browser, desktop, page => north(page, true));
    await newPage(browser, {width: 390, height: 844}, page => north(page, true));
    await newPage(browser, desktop, page => north(page, false));
    await newPage(browser, desktop, graph);
    console.log("Passed North approval, withheld approval, rename proof, and hosted Browser startup.");
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
