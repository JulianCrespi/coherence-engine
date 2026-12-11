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

async function homeActions(page, votingOpen) {
  const time = Date.parse(votingOpen ? "2026-12-17T01:59:59Z" : "2026-12-17T02:00:00Z");
  await page.addInitScript(now => { Date.now = () => now; }, time);
  await page.goto(base.href);
  const actions = page.locator(".home-hero-actions");
  const north = actions.getByRole("link", {name: "Try the North experiment", exact: true});
  await north.waitFor();
  assert.equal(await north.getAttribute("href"), "#respond");
  assert.equal(await actions.getByRole("link").count(), 2);
  assert.equal(await north.evaluate(element => getComputedStyle(element).borderTopStyle), "solid");
  const devpost = page.locator(".home-hackathon").getByRole("link", {
    name: votingOpen ? "View and vote" : "View project", exact: true,
  });
  await devpost.waitFor();
  assert.equal(await devpost.getAttribute("href"), "https://devpost.com/software/coherence-engine");
}

async function filmPlayback(page) {
  const requests = [];
  page.on("request", request => {
    if (new URL(request.url()).pathname.endsWith("/video/coherence-engine.mp4")) requests.push(request.url());
  });
  await page.goto(base.href);
  const trigger = page.getByRole("link", {name: /Watch the demo/});
  const dialog = page.getByRole("dialog", {name: "Coherence Engine", exact: true});
  const video = page.locator("#demo-film video");
  await trigger.waitFor();
  assert.equal(requests.length, 0, "The film must load on demand.");
  // In landscape on a phone, the introductory copy extends below the fold.
  if (page.viewportSize().height < 520) await trigger.scrollIntoViewIfNeeded();
  assert.ok(await inFirstView(page, ".film-trigger"));
  await trigger.focus();
  await page.keyboard.press("Enter");
  await dialog.waitFor();
  await page.waitForFunction(() => {
    const v = document.querySelector("#demo-film video");
    return !v.paused && !v.muted && v.currentTime > .1 && v.videoWidth === 1920;
  });
  assert.ok(requests.length > 0);
  assert.equal(await video.evaluate(v => v.duration), 90);
  // Modal dialogs occupy the top layer, above the sticky header.
  assert.ok(await dialog.evaluate(d => {
    const r = d.getBoundingClientRect();
    return r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth &&
      d.scrollWidth <= d.clientWidth && d.scrollHeight <= d.clientHeight;
  }), "The film and all controls must fit in the viewport.");
  assert.match(await dialog.getByRole("link", {name: "Transcript", exact: true}).getAttribute("href"), /DEMO.md#transcript$/);
  assert.equal(await dialog.locator("button").count(), 1, "Only the close button belongs outside the native controls.");
  assert.ok(await video.evaluate(v => v.controls), "Keep the native playback controls available.");
  for (const time of [64, 16]) {
    await video.evaluate((v, start) => { v.currentTime = start; }, time);
    await page.waitForFunction(start => {
      const v = document.querySelector("#demo-film video");
      return !v.seeking && v.currentTime >= start && v.currentTime < start + 3;
    }, time);
  }
  await page.keyboard.press("Escape");
  await dialog.waitFor({state: "hidden"});
  await page.waitForFunction(() => document.querySelector("#demo-film video").paused);
  assert.ok(await trigger.evaluate(link => document.activeElement === link));
  await trigger.click();
  await page.waitForFunction(() => {
    const v = document.querySelector("#demo-film video");
    return !v.paused && v.currentTime >= 16 && v.currentTime < 20;
  });
  await dialog.getByRole("button", {name: "Close video"}).click();
  await page.waitForFunction(() => document.querySelector("#demo-film video").paused);
  await trigger.click();
  await page.goto(new URL("#research", base).href);
  await dialog.waitFor({state: "hidden"});
  assert.ok(await video.evaluate(v => v.paused));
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
    assert.match(await page.locator("#north-judge-state").innerText(),
      /Without the rename link, Maya’s agent could not propose a repair/);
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
    assert.match(await page.locator("#north-judge-state").innerText(),
      /Without Operations approval, the proposal stays pending/);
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
    if (process.argv.includes("--north-only")) {
      await newPage(browser, desktop, page => north(page, false));
      await newPage(browser, desktop, page => north(page, true));
      console.log("Passed missing rename, withheld approval and approved receipt.");
      return;
    }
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
    await newPage(browser, desktop, page => homeActions(page, true));
    await newPage(browser, {width: 390, height: 844}, page => homeActions(page, false));
    for (const viewport of [desktop, {width: 390, height: 844}, {width: 844, height: 390}]) {
      await newPage(browser, viewport, filmPlayback);
    }
    await newPage(browser, {width: 390, height: 844}, sectionNavigation);
    await newPage(browser, desktop, page => north(page, true));
    await newPage(browser, {width: 390, height: 844}, page => north(page, true));
    await newPage(browser, desktop, page => north(page, false));
    await newPage(browser, desktop, graph);
    console.log("Passed desktop and phone film playback, seeking and dismissal, North controls, rename proof and hosted Browser startup.");
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
