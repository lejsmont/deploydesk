/**
 * Prove each browser check catches its planted defect, then check the pages in site/. Next,
 * count the rows that each page's menu takes on a phone. Then run each page's own checks:
 * - the home page's, from home.mjs;
 * - those of the home page's live mode, from live.mjs, on the local live stack;
 * - the Policies page's and the Account records page's, from sources.mjs;
 * - those of the deep dive "Search the policies", from search.mjs;
 * - those of the other deep dives of DeployDesk's steps, from steps.mjs;
 * - those of the prompt loop's deep dive, from prompt-loop.mjs;
 * - those of the page "How DeployDesk is tested", from testing.mjs;
 * - that of the page "How DeployDesk is built", from built.mjs;
 * - those of the page "Limits and cost", from cost.mjs.
 */
import {spawn} from "node:child_process";
import {once} from "node:events";
import {readdir} from "node:fs/promises";
import {createRequire} from "node:module";
import {join, relative, sep} from "node:path";
import {createInterface} from "node:readline";
import {fileURLToPath} from "node:url";

import {accessibility, accountText, download, keyboard, layout, menuRows, observe, playback, policy, startPlayback} from "./browser.mjs";
import {checkBuilt, proveBuilt} from "./built.mjs";
import {checkCost, proveCost} from "./cost.mjs";
import {checkHome, proveHome} from "./home.mjs";
import {REAL_RUNS, checkLive, checkLiveMode, proveLive, proveLiveMode} from "./live.mjs";
import {checkPromptLoop, provePromptLoop} from "./prompt-loop.mjs";
import {checkSearch, proveSearch} from "./search.mjs";
import {checkSources, proveSources} from "./sources.mjs";
import {checkSteps, proveSteps} from "./steps.mjs";
import {checkTesting, proveTesting} from "./testing.mjs";

const require = createRequire(new URL("../../skills/mermaid-c4/package.json", import.meta.url));
const puppeteer = require("puppeteer");
const SITE = new URL("../../../site/", import.meta.url);
const SERVER = fileURLToPath(new URL("../../demo-design/tools/serve.py", import.meta.url));
const LIVE_SERVER = fileURLToPath(new URL("../../demo-design/tools/live_serve.py", import.meta.url));
const ROOT = fileURLToPath(new URL("../../../", import.meta.url));
const WIDTHS = [320, 768, 1440];
const MODES = ["light", "dark"];
const HEIGHT = 900;
const WAIT_MS = 15_000;
// Chrome's phone view, which a visit asks for with `phone`: 2 device pixels for each CSS
// pixel, the page's viewport tag read as a phone reads it, and touch in place of a mouse.
const PHONE_VIEW = {deviceScaleFactor: 2, isMobile: true, hasTouch: true};
// The widths that the menu's rows are counted at, in the phone view.
// why: F13 names both. 320 px is the narrowest screen the site is checked at. At 375 px,
// the labels "How it's tested" and "How it's built" once put the menu on three rows.
const MENU_WIDTHS = [320, 375];

async function withPage(browser, url, {width = 320, mode = "light", reduced = false, phone = false} = {}, check) {
  const page = await browser.newPage();
  try {
    page.setDefaultTimeout(WAIT_MS);
    await page.setCacheEnabled(false);
    await page.setViewport({width, height: HEIGHT, ...(phone ? PHONE_VIEW : {})});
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
  // why: a page marked data-source-page fills itself from the data files after it loads. It
  // sets data-page-state when it has, and a check that ran before would read an empty page.
  await page.waitForFunction(() => [...document.querySelectorAll("[data-source-page]")].every(part => part.dataset.pageState));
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
  await expectFailure(browser, base, "menu", async page => (await menuRows(page)).problems,
    ["Rows the menu takes: 3"], {width: MENU_WIDTHS[0], phone: true});
  await expectFailure(browser, base, "keyboard", async page => {
    const problems = await keyboard(page);
    if (problems.some(problem => problem.includes("#changed-shadow"))) {
      throw new Error("The changed shadow must count as a focus ring");
    }
    return problems;
  }, ["Focus ring missing: #static-shadow"]);
  await expectFailure(browser, base, "motion", async (_page, seen) => [...seen.motion],
    ["Motion ran: CSSAnimation", "Motion ran: CSSTransition", "Motion ran: WebAnimation"], {reduced: true});
  const shifted = "Layout shifts while playing at 4×, apart from the parts below the answer when it shows: 1";
  await expectFailure(browser, base, "playback", async page => (await playback(page)).problems, [shifted]);
  const steady = await withPage(browser, `${base}/__plants__/playback.html?steady`, {}, playback);
  if (steady.players !== 1 || steady.problems.length) throw new Error("The steady playback plant must pass");
  console.log("Plant playback.html?steady passed: the recording finished without a layout shift.");
  // The far plant: the same shift, 2000 px down the page. The window opens 900 px tall, so
  // the check must make it as tall as the page to see the shift.
  const far = await withPage(browser, `${base}/__plants__/playback.html?far`, {}, playback);
  if (far.problems.length !== 1 || !far.problems[0].startsWith(shifted)) {
    throw new Error(`Plant playback.html?far passed or failed for the wrong reason: ${far.problems.join(" | ") || "no failures"}`);
  }
  console.log(`Plant playback.html?far failed as expected, below the first screen: ${far.problems.join(" | ")}`);
  // The answer plant: its answer grows at the last step, and the words below it move down.
  // That alone must pass. It must fail when the words above the answer move too, when the
  // answer itself is pushed down, and when the answer grows before the last step. Each
  // failure must name the element that the variant moves.
  for (const [query, moved] of [["", "p#above-words"], ["?pushed", "section#pushed-answer"], ["?early", "p#below-words"]]) {
    const {problems} = await withPage(browser, `${base}/__plants__/playback-answer.html${query}`, {}, playback);
    if (problems.length !== 1 || !problems[0].startsWith(shifted) || !problems[0].includes(moved)) {
      throw new Error(`Plant playback-answer.html${query} passed or failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
    }
    console.log(`Plant playback-answer.html${query} failed as expected: ${problems.join(" | ")}`);
  }
  const below = await withPage(browser, `${base}/__plants__/playback-answer.html?below`, {}, playback);
  if (below.players !== 1 || below.problems.length) {
    throw new Error(`Plant playback-answer.html?below must pass: ${below.problems.join(" | ") || "it marks no player"}`);
  }
  console.log("Plant playback-answer.html?below passed: at the last step, only the words below the answer moved.");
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

/** Return the address that the site serves a page's file at. `file` is one of `sitePages`. */
function addressOf(base, file) {
  // why: Cloudflare serves index files at the folder and other HTML files without .html.
  return `${base}/${file.endsWith("/index.html") || file === "index.html"
    ? file.slice(0, -"index.html".length) : file.slice(0, -".html".length)}`;
}

/**
 * Count the rows that the menu takes on every page of the site, in the phone view, at each
 * of MENU_WIDTHS and at the default text size. Prints one line for each page and width, and
 * returns true if a menu took more rows than `menuRows` allows.
 */
async function checkMenus(browser, base) {
  const files = await sitePages();
  let failed = false;
  for (const file of files) {
    for (const width of MENU_WIDTHS) {
      const {summary, problems} = await withPage(browser, addressOf(base, file), {width, phone: true}, menuRows);
      const label = `${file}, ${width} px, phone view — Menu`;
      if (problems.length) {
        failed = true;
        console.error(`${label}: FAILED. ${problems.join(" | ")}`);
      } else {
        console.log(`${label}: passed. ${summary}.`);
      }
    }
  }
  console.log(`Pages whose menu was measured: ${files.length}. Widths for each page: ${MENU_WIDTHS.length}.`);
  return failed;
}

async function checkSite(browser, base) {
  const files = await sitePages();
  let failed = false, players = 0, visits = 0;
  for (const file of files) {
    const url = addressOf(base, file);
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
          // why: a play to the end takes seconds. So here a page plays to its end with reduced
          // motion once, at the first width and mode. At the others, this visit presses Play
          // and reads what started to move. A page that plays a recording needs its own checks
          // to play it to the end at the others, as home.mjs does for the home page.
          if (width === WIDTHS[0] && mode === MODES[0]) {
            const run = await playback(page);
            if (run.players) report("Playback with reduced motion", run.problems);
          } else {
            await startPlayback(page);
          }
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

function liveInfo(lines) {
  return new Promise(resolve => {
    let url, code;
    lines.on("line", line => {
      if (line.startsWith("Open: ")) url = line.slice("Open: ".length);
      if (line.startsWith("Test code: ")) code = line.slice("Test code: ".length);
      if (url && code) resolve({url, code});
    });
  });
}

async function checkStopped(url) {
  try {
    await fetch(url, {signal: AbortSignal.timeout(WAIT_MS)});
  } catch (error) {
    if (error.cause?.code === "ECONNREFUSED") return;
    throw error;
  }
  throw new Error("The local live stack still accepts connections after shutdown");
}

async function main() {
  const started = performance.now();
  const server = spawn(process.argv[2], [SERVER, "--port", "0", "--plants"],
    {stdio: ["ignore", "pipe", "inherit"]});
  const lines = createInterface({input: server.stdout});
  const stopped = once(server, "close");
  // why: the gateway refuses a code's runs past GATEWAY_RUNS_PER_CODE within its window. The
  // live checks start REAL_RUNS runs with the stack's one test code, so the stack gets
  // exactly that many: the smallest setting that lets them all through.
  const live = spawn(process.argv[2], [LIVE_SERVER, "--port", "0"], {
    cwd: ROOT, env: {...process.env, PYTHONPATH: "src", GATEWAY_RUNS_PER_CODE: String(REAL_RUNS)}, stdio: ["ignore", "pipe", "pipe"],
  });
  const liveLines = createInterface({input: live.stdout});
  // The stack's log lines, which it writes on stderr: the gateway's among them, one for each
  // request it answered. The live checks read them, and each still shows in this command's
  // output.
  const liveLog = [];
  const liveLogLines = createInterface({input: live.stderr});
  liveLogLines.on("line", line => {
    liveLog.push(line);
    console.error(line);
  });
  const liveStopped = once(live, "close");
  let browser, liveUrl;
  try {
    const [base, liveStack] = await Promise.all([
      Promise.race([
        once(lines, "line").then(([line]) => line),
        stopped.then(() => {throw new Error("The local site server could not start");}),
      ]),
      Promise.race([
        liveInfo(liveLines),
        liveStopped.then(() => {throw new Error("The local live stack could not start");}),
      ]),
    ]);
    liveUrl = liveStack.url;
    browser = await puppeteer.launch({args: ["--no-sandbox", "--disable-dev-shm-usage"]});
    const liveStackFacts = {code: liveStack.code, log: liveLog};
    await proveLive(browser, liveUrl, withPage);
    if (await checkLive(browser, liveUrl, withPage)) process.exitCode = 1;
    await proveLiveMode(browser, liveUrl, withPage, liveStackFacts);
    await proveChecks(browser, base);
    await proveHome(browser, base, withPage, expectFailure);
    await proveSources(browser, base, withPage, expectFailure);
    await proveSearch(browser, base, withPage);
    await proveSteps(browser, base, withPage);
    await provePromptLoop(browser, base, withPage);
    await proveTesting(browser, base, withPage);
    await proveBuilt(browser, base, withPage);
    await proveCost(browser, base, withPage);
    if (await checkSite(browser, base)) process.exitCode = 1;
    if (await checkMenus(browser, base)) process.exitCode = 1;
    if (await checkHome(browser, base, withPage)) process.exitCode = 1;
    if (await checkLiveMode(browser, liveUrl, withPage, liveStackFacts)) process.exitCode = 1;
    if (await checkSources(browser, base, withPage)) process.exitCode = 1;
    if (await checkSearch(browser, base, withPage, WIDTHS)) process.exitCode = 1;
    if (await checkSteps(browser, base, withPage, WIDTHS)) process.exitCode = 1;
    if (await checkPromptLoop(browser, base, withPage, WIDTHS)) process.exitCode = 1;
    if (await checkTesting(browser, base, withPage, WIDTHS)) process.exitCode = 1;
    if (await checkBuilt(browser, base, withPage)) process.exitCode = 1;
    if (await checkCost(browser, base, withPage)) process.exitCode = 1;
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      lines.close();
      liveLines.close();
      liveLogLines.close();
      server.kill();
      live.kill();
      const [, [liveExit]] = await Promise.all([stopped, liveStopped]);
      if (liveUrl) {
        if (liveExit !== 0) throw new Error("The local live stack failed during the browser checks");
        await checkStopped(liveUrl);
      }
      console.log(`Browser check time: ${((performance.now() - started) / 1000).toFixed(1)} s.`);
    }
  }
}

main().catch(error => {console.error(error.message); process.exitCode = 1;});
