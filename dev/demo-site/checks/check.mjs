/** Prove each browser check catches its planted defect, then check the pages in site/. */
import {spawn} from "node:child_process";
import {once} from "node:events";
import {readdir} from "node:fs/promises";
import {createRequire} from "node:module";
import {join, relative, sep} from "node:path";
import {createInterface} from "node:readline";
import {fileURLToPath} from "node:url";

import {accessibility, accountText, download, keyboard, layout, observe, playback, policy} from "./browser.mjs";

const require = createRequire(new URL("../../skills/mermaid-c4/package.json", import.meta.url));
const puppeteer = require("puppeteer");
const SITE = new URL("../../../site/", import.meta.url);
const SERVER = fileURLToPath(new URL("../../demo-design/tools/serve.py", import.meta.url));
const WIDTHS = [320, 768, 1440];
const MODES = ["light", "dark"];
const HEIGHT = 900;
const WAIT_MS = 15_000;

async function withPage(browser, url, {width = 320, mode = "light", reduced = false} = {}, check) {
  const page = await browser.newPage();
  try {
    page.setDefaultTimeout(WAIT_MS);
    await page.setCacheEnabled(false);
    await page.setViewport({width, height: HEIGHT});
    await page.emulateMediaFeatures([
      {name: "prefers-color-scheme", value: mode},
      {name: "prefers-reduced-motion", value: reduced ? "reduce" : "no-preference"},
    ]);
    const observed = await observe(page);
    await page.goto(url, {waitUntil: "load", timeout: WAIT_MS});
    await settled(page);
    return await check(page, observed);
  } finally {
    await page.close();
  }
}

async function settled(page) {
  await page.evaluate(() => document.fonts.ready.then(() => {}));
  await page.waitForNetworkIdle({idleTime: 100});
}

async function expectFailure(browser, base, file, check, expected, settings, query = "") {
  const problems = await withPage(browser, `${base}/__plants__/${file}.html${query}`, settings, check);
  if (!expected.every(prefix => problems.some(problem => problem.startsWith(prefix)))) {
    throw new Error(`Plant ${file}.html passed or failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
  }
  console.log(`Plant ${file}.html failed as expected: ${problems.join(" | ")}`);
}

async function checkPageWithPlayback(page, report) {
  report("Layout", await layout(page));
  report("Accessibility", await accessibility(page));
  report("Keyboard", await keyboard(page));
  const run = await playback(page);
  if (!run.players) return 0;
  report("Playback", run.problems);
  await settled(page);
  report("Layout after playing", await layout(page));
  report("Accessibility after playing", await accessibility(page));
  // why: Play leaves focus partway through the page. Start Tab from the top again.
  await page.evaluate(() => {
    const body = document.body;
    const tabIndex = body.getAttribute("tabindex");
    body.tabIndex = -1;
    body.focus({preventScroll: true});
    if (tabIndex === null) body.removeAttribute("tabindex");
    else body.setAttribute("tabindex", tabIndex);
  });
  report("Keyboard after playing", await keyboard(page));
  return run.players;
}

async function proveChecks(browser, base) {
  await expectFailure(browser, base, "layout", layout, ["Sideways overflow:"]);
  await expectFailure(browser, base, "keyboard", async page => {
    const problems = await keyboard(page);
    if (problems.some(problem => problem.includes("#changed-shadow"))) {
      throw new Error("The changed shadow must count as a focus ring");
    }
    return problems;
  }, ["Focus ring missing: #static-shadow"]);
  await expectFailure(browser, base, "motion", async (_page, seen) => [...seen.motion],
    ["Motion ran: CSSAnimation", "Motion ran: CSSTransition", "Motion ran: WebAnimation"], {reduced: true});
  await expectFailure(browser, base, "playback", async page => (await playback(page)).problems,
    ["Layout shifts while playing at 4×:"]);
  const steady = await withPage(browser, `${base}/__plants__/playback.html?steady`, {}, playback);
  if (steady.players !== 1 || steady.problems.length) throw new Error("The steady playback plant must pass");
  console.log("Plant playback.html?steady passed: the recording finished without a layout shift.");
  const checks = new Map();
  await withPage(browser, `${base}/__plants__/playback.html?overflow`, {}, page =>
    checkPageWithPlayback(page, (name, problems) => checks.set(name, problems)));
  const after = checks.get("Layout after playing");
  if (checks.get("Layout")?.length !== 0 || checks.get("Playback")?.length !== 0
      || !after?.some(problem => problem.startsWith("Sideways overflow:"))) {
    throw new Error(`Plant playback.html?overflow must fit before Play and overflow after it finishes: ${JSON.stringify([...checks])}`);
  }
  console.log("Plant playback.html?overflow — Layout: passed.");
  console.log(`Plant playback.html?overflow — Layout after playing: FAILED as expected. ${after.join(" | ")}`);
  await expectFailure(browser, base, "accessibility", accessibility, ["button-name:"]);
  await expectFailure(browser, base, "policy", (page, seen) => policy(page, seen.errors),
    ["Console error: Planted error", "Request failed: /__plants__/missing",
      "Blocked resource: inline"]);
  await expectFailure(browser, base, "size", async (_page, seen) => (await download(seen.responses)).problems,
    ["Download, Brotli:"]);
  await expectFailure(browser, base, "account-text",
    accountText, ["The account field made an element"], {}, "?add-element");
  const text = await withPage(browser, `${base}/__plants__/account-text.html`, {}, async (page, seen) => [
    ...await accountText(page), ...await policy(page, seen.errors),
  ]);
  if (text.length) throw new Error(`Account text failed: ${text.join(" | ")}`);
  console.log("Account text: passed with site/js/text.js. The markup stayed as text and ran nothing.");
}

async function sitePages() {
  const files = (await readdir(SITE, {recursive: true, withFileTypes: true}))
    .filter(entry => entry.isFile() && entry.name.endsWith(".html"))
    .map(entry => relative(fileURLToPath(SITE), join(entry.parentPath, entry.name))
      .split(sep).map(encodeURIComponent).join("/"))
    .sort();
  if (!files.includes("index.html")) throw new Error("Restore the site's index.html before checking its pages");
  return files;
}

async function checkSite(browser, base) {
  const files = await sitePages();
  let failed = false, players = 0, visits = 0;
  for (const file of files) {
    // why: Cloudflare serves index files at the folder and other HTML files without .html.
    const url = `${base}/${file.endsWith("/index.html") || file === "index.html"
      ? file.slice(0, -"index.html".length) : file.slice(0, -".html".length)}`;
    for (const mode of MODES) {
      for (const width of WIDTHS) {
        const label = `${file}, ${width} px, ${mode}`;
        const report = (name, problems, detail = "passed") => {
          if (problems.length) {
            failed = true;
            console.error(`${label} — ${name}: FAILED. ${problems.join(" | ")}`);
          } else {
            console.log(`${label} — ${name}: ${detail}.`);
          }
        };
        await withPage(browser, url, {width, mode}, async (page, seen) => {
          visits += 1;
          if (file === "index.html") {
            const size = await download(seen.responses);
            report("Size", size.problems, size.summary);
          }
          players += await checkPageWithPlayback(page, report);
          await settled(page);
          report("Policy", await policy(page, seen.errors));
        });
        await withPage(browser, url, {width, mode, reduced: true}, async (page, seen) => {
          visits += 1;
          report("Keyboard with reduced motion", await keyboard(page));
          const run = await playback(page);
          if (run.players) report("Playback with reduced motion", run.problems);
          await settled(page);
          report("Reduced motion", [...seen.motion]);
          report("Policy with reduced motion", await policy(page, seen.errors));
        });
      }
    }
  }
  if (!players) console.log("Playback skipped: no site page marks a recording player.");
  console.log(`Site pages checked: ${files.length}. Browser visits: ${visits}.`);
  return failed;
}

async function main() {
  const started = performance.now();
  const server = spawn(process.argv[2], [SERVER, "--port", "0", "--plants"],
    {stdio: ["ignore", "pipe", "inherit"]});
  const lines = createInterface({input: server.stdout});
  const stopped = once(server, "close");
  let browser;
  try {
    const base = await Promise.race([
      once(lines, "line").then(([line]) => line),
      stopped.then(() => {throw new Error("The local site server could not start");}),
    ]);
    browser = await puppeteer.launch({args: ["--no-sandbox", "--disable-dev-shm-usage"]});
    await proveChecks(browser, base);
    if (await checkSite(browser, base)) process.exitCode = 1;
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      lines.close();
      server.kill();
      await stopped;
      console.log(`Browser check time: ${((performance.now() - started) / 1000).toFixed(1)} s.`);
    }
  }
}

main().catch(error => {console.error(error.message); process.exitCode = 1;});
