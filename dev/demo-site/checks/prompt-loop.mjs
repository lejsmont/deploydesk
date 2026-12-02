/**
 * The browser check of the prompt loop's deep dive, at /prompt-loop/.
 *
 * check.mjs opens this page with every other page of the site, at each width and in each
 * mode. There it gets the checks that every page gets: sideways scrolling, the keyboard's
 * focus ring, motion when the visitor's computer asks for less, axe-core's accessibility
 * checks, and console errors, failed requests and blocked files.
 *
 * This file adds what those visits can't see on this page:
 * - the page with every picture's table open. A table is shut when the page loads, so the
 *   layout check above never measures one. Here each "Read this picture as a table" is
 *   opened, and the page must still fit the screen;
 * - the links in the page's main region. A link to a place on the page must name an element
 *   that the page has. Following it must bring that element into view, below the menu, and
 *   the element must show. A link to another page of the site must open a page;
 * - the loop's picture and the box beside it, which the page's one script runs. The page
 *   must open with the first station on show. Continue must put the stations on show one at
 *   a time, in the order of their numbers, and come round to the first again. Back must step
 *   back. Play must move on by itself, and stop when it is pressed again. A press on a
 *   station must put that station on show. All the while, the box must show the explanation
 *   that the station on show leads to, and no other. After the presses, the loop and the box
 *   must have the sizes they started with. With reduced motion, the same presses must run no
 *   animation or transition;
 * - the page's words. The script may only light the line and choose the explanation: after
 *   the presses above, the words in the page's main region, and each figure marked
 *   data-history, must be those the page was served with;
 * - the page without a script. Every explanation must then show, one under another in the
 *   loop's order, each station's link must name its own explanation, and no control may show.
 *
 * tests/test_demo_prompt_loop.py holds the marked figures to the history file of the prompt
 * loop, by reading the page as a file.
 *
 * Each check returns {problems, ...}, and an empty list of problems means it passed.
 * `provePromptLoop` first shows that each check fails on a planted page.
 * `checkPromptLoop` then runs them on the site.
 */
import {layout, withPolicy} from "./browser.mjs";

const ADDRESS = "/prompt-loop/";
const STAGE = "[data-ring-stage]";
// How long the check waits to see that a paused loop stays where it is, in milliseconds.
// why: longer than the 1500 ms that site/js/prompt-loop.js keeps a station on show while a
// round plays. A loop that Pause didn't stop would move on within this time.
const PAUSED_MS = 2200;

/**
 * Open every picture's table on the page on show, and report sideways scrolling.
 * Returns {problems, tables}: `tables` is how many were opened. A page with no table is a
 * problem, because then this check would measure nothing.
 */
export async function tablesOpen(page) {
  const tables = await page.$$eval("main details", all => {
    for (const one of all) one.open = true;
    return all.length;
  });
  // why: the page lays the opened tables out in the next frame.
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const problems = tables ? await layout(page) : ["The page has no table to open"];
  return {problems, tables};
}

/**
 * Follow each link in the main region of the page on show. Returns {problems, links}.
 * - A link to a place on the page, such as #wrong: the page must have an element with that
 *   address. Loaded afresh at that address, the element must show, and its top must be in
 *   view, below the menu. A station's link names its explanation, which shows only while the
 *   page's script has put that station on show. A link to a place on another page of the
 *   site is held to the same, once that page has filled itself from the data files.
 * - A link to another page of the site: the page must open, with no HTTP error.
 * A link to another site is left alone.
 */
export async function links(page) {
  const home = page.url();
  const hrefs = [...new Set(await page.$$eval("main a[href]", anchors => anchors.map(anchor => anchor.getAttribute("href"))))];
  const problems = [];
  for (const href of hrefs) {
    const url = new URL(href, home);
    if (url.origin !== new URL(home).origin) continue;
    await page.goto("about:blank");
    const response = await page.goto(url.href, {waitUntil: "load"});
    if (!response || response.status() >= 400) {
      problems.push(`A link opens no page: ${href} (HTTP ${response?.status() ?? "no response"})`);
      continue;
    }
    if (!url.hash) continue;
    const address = decodeURIComponent(url.hash);
    // why: a page marked data-source-page makes its places after it loads, and sets
    // data-page-state when it has. Before that, the place a link names may not be there yet.
    await page.waitForFunction(() => [...document.querySelectorAll("[data-source-page]")].every(part => part.dataset.pageState));
    // why: the browser moves to the element in the frame after the page loads.
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const found = await page.evaluate(id => {
      const target = document.getElementById(id);
      return target && {
        shows: target.getClientRects().length > 0 && getComputedStyle(target).visibility !== "hidden",
        top: Math.round(target.getBoundingClientRect().top),
        menuBottom: Math.round(document.querySelector("body > header")?.getBoundingClientRect().bottom ?? 0),
        windowHeight: innerHeight,
      };
    }, address.slice(1));
    if (!found) {
      problems.push(`No element has the address ${address}`);
    } else if (!found.shows) {
      problems.push(`A link leads to a place that doesn't show: ${address}`);
    } else if (found.top < found.menuBottom - 1 || found.top >= found.windowHeight) {
      problems.push(`Not brought into view: ${address}. Its top is at ${found.top} px, and the window shows ${found.menuBottom} to ${found.windowHeight} px`);
    }
  }
  await page.goto(home, {waitUntil: "load"});
  return {problems, links: hrefs.length};
}

/**
 * Read the loop and its box on the page on show. Returns:
 * - `count`: how many stations the loop has;
 * - `lit`: the numbers of the stations shown as current, as their dots write them;
 * - `leadsTo`: the ids that the links of those stations name;
 * - `shown`: the ids of the explanations that show;
 * - `marked`: how many stations' links carry aria-current="step";
 * - `said`: how many stations show their words for a screen reader;
 * - `line`: whether part of the line is lit;
 * - `name`: the Play button's name on show;
 * - `size`: the loop's width and height, then the box's, in pixels. A page with no box gives
 *   the loop's alone.
 */
async function readLoop(page) {
  return page.$eval(STAGE, stage => {
    const ring = stage.querySelector("[data-ring]"), box = stage.querySelector("[data-ring-box]");
    const stations = [...stage.querySelectorAll("[data-ring-stop]")];
    const current = stations.filter(station => station.dataset.state === "current");
    const shows = element => element.getClientRects().length > 0 && getComputedStyle(element).visibility !== "hidden";
    const sizeOf = element => {
      const edges = element.getBoundingClientRect();
      return `${Math.round(edges.width)} × ${Math.round(edges.height)} px`;
    };
    return {
      count: stations.length,
      lit: current.map(station => station.querySelector("[data-ring-dot]").textContent.trim()),
      leadsTo: current.map(station => (station.querySelector("a")?.getAttribute("href") ?? "").replace(/^#/, "")),
      shown: [...stage.querySelectorAll("[data-ring-says]")].filter(shows).map(explanation => explanation.id),
      marked: stations.filter(station => station.querySelector("a")?.getAttribute("aria-current") === "step").length,
      said: stations.filter(station => station.querySelector("[data-ring-here]")?.hidden === false).length,
      line: ring.hasAttribute("data-lit"),
      name: stage.querySelector("[data-ring-play] [data-current]")?.textContent.trim() ?? "",
      size: [ring, ...box ? [box] : []].map(sizeOf).join(", and "),
    };
  });
}

/**
 * Press the loop's controls and one station on the page on show, and report what they did
 * wrong. Returns {problems, stations}: `stations` is how many the loop has. A page with no
 * loop is a problem, because then this check would press nothing.
 *
 * - Before a press, the first station is on show.
 * - Each press of Continue puts the next station on show, by number, and only that one.
 *   After the last station comes the first again.
 * - After a press, the station on show is the one marked for a screen reader, and part of
 *   the line is lit.
 * - Back then shows the last station.
 * - Play, pressed twice, starts the next round at the second station and moves on by
 *   itself. Its name on show is then Pause. Pressed again, it keeps the station it has.
 * - A press on the last station puts it on show.
 * - Each time, the box shows the explanation that the station on show leads to, and no
 *   other.
 * - The loop and the box have the sizes they started with, and the page fits the screen.
 */
export async function loopSteps(page) {
  if (!await page.$(STAGE)) return {problems: ["The page has no loop to step through"], stations: 0};
  const problems = [];
  const station = found => found.lit.join(", ") || "none";
  // Compare what one reading shows with the station that should be on show at `when`.
  const compare = (when, found, wanted) => {
    if (station(found) !== wanted) problems.push(`${when}: the station on show is ${station(found)}, not ${wanted}`);
    if (found.shown.join(", ") !== found.leadsTo.join(", ")) {
      problems.push(`${when}: the box shows ${found.shown.join(", ") || "nothing"}, not only ${found.leadsTo.join(", ") || "nothing"}`);
    }
  };
  const start = await readLoop(page);
  compare("Before a press", start, "1");
  for (let press = 1; press <= start.count; press += 1) {
    await page.click("[data-ring-continue]");
    const now = await readLoop(page), wanted = String(press % start.count + 1);
    compare(`Continue, press ${press}`, now, wanted);
    if (station(now) === wanted && (now.marked !== 1 || now.said !== 1)) {
      problems.push(`Continue, press ${press}: station ${wanted} is on show, but it isn't the one station marked for a screen reader`);
    }
    if (!now.line) problems.push(`Continue, press ${press}: no part of the line is lit`);
  }
  await page.click("[data-ring-back]");
  compare("Back, after a full round", await readLoop(page), String(start.count));
  // The first press ends the round at the first station. The second starts the next round.
  await page.click("[data-ring-play]");
  await page.click("[data-ring-play]");
  const playing = await readLoop(page);
  compare("Play, pressed after a full round", playing, "2");
  if (playing.name !== "Pause") problems.push(`Play, while a round plays, has the name ${playing.name || "none"}, not Pause`);
  const moved = await page.waitForFunction(stage =>
    stage.querySelector('[data-ring-stop][data-state="current"] [data-ring-dot]')?.textContent.trim() === "3",
  {}, await page.$(STAGE)).then(() => true, () => false);
  if (!moved) problems.push("Play didn't move on to station 3 by itself");
  await page.click("[data-ring-play]");
  const paused = await readLoop(page);
  await new Promise(resolve => setTimeout(resolve, PAUSED_MS));
  const later = await readLoop(page);
  if (station(later) !== station(paused) || later.name !== "Play") {
    problems.push(`Pause left station ${station(paused)} on show, and ${PAUSED_MS} ms later it is ${station(later)}, with the name ${later.name || "none"}`);
  }
  // The last station, as its own dot numbers it.
  // why: the menu stays at the top of the window, and the controls at its bottom. A press
  // aimed at a station under either would land on that instead. So the station is brought
  // to the middle of the window first.
  const last = await page.$eval(`${STAGE} [data-ring-stop]:last-of-type`, station => {
    station.scrollIntoView({block: "center", behavior: "instant"});
    return station.querySelector("[data-ring-dot]").textContent.trim();
  });
  await page.click(`${STAGE} [data-ring-stop]:last-of-type a`);
  const chosen = await readLoop(page);
  compare("A press on the last station", chosen, last);
  if (chosen.size !== start.size) problems.push(`The loop or its box changed size while the controls were pressed: from ${start.size} to ${chosen.size}`);
  return {problems: [...problems, ...await layout(page)], stations: start.count};
}

/**
 * Load the page on show again with JavaScript off, and report what it then shows wrong.
 * Returns {problems, explanations}: `explanations` is how many show. A page with no loop is
 * a problem, because then this check would read nothing. JavaScript is on again when the
 * check returns.
 *
 * - No control shows, because none can work.
 * - The loop has one explanation for each station, and every one shows.
 * - Each explanation lies under the one before it.
 * - Each station's link names its own explanation: the one in the same place.
 * - The page fits the screen.
 */
export async function withoutScript(page) {
  await page.setJavaScriptEnabled(false);
  await page.reload({waitUntil: "load"});
  try {
    const found = await page.evaluate(selector => {
      const stage = document.querySelector(selector);
      if (!stage) return null;
      const shows = element => element.getClientRects().length > 0 && getComputedStyle(element).visibility !== "hidden";
      return {
        controls: [...stage.querySelectorAll("[data-ring-play], [data-ring-back], [data-ring-continue]")].filter(shows).length,
        links: [...stage.querySelectorAll("[data-ring-stop]")].map(station => station.querySelector("a")?.getAttribute("href") ?? ""),
        explanations: [...stage.querySelectorAll("[data-ring-says]")].map(explanation => {
          const edges = explanation.getBoundingClientRect();
          return {id: explanation.id, shows: shows(explanation), top: edges.top, bottom: edges.bottom};
        }),
      };
    }, STAGE);
    if (!found) return {problems: ["The page has no loop to read without a script"], explanations: 0};
    const problems = [], {controls, links: stationLinks, explanations} = found;
    if (controls) problems.push(`Controls that show without a script: ${controls}`);
    if (explanations.length !== stationLinks.length) {
      problems.push(`The loop has ${stationLinks.length} stations and ${explanations.length} explanations`);
    }
    explanations.forEach((explanation, index) => {
      if (!explanation.shows) problems.push(`Without a script, the explanation ${explanation.id} doesn't show`);
      else if (index && explanations[index - 1].shows && explanation.top < explanations[index - 1].bottom) {
        problems.push(`Without a script, the explanation ${explanation.id} doesn't lie under ${explanations[index - 1].id}`);
      }
      if (stationLinks[index] !== undefined && stationLinks[index] !== `#${explanation.id}`) {
        problems.push(`Station ${index + 1} of the loop leads to ${stationLinks[index] || "nothing"}, not to #${explanation.id}`);
      }
    });
    return {problems: [...problems, ...await layout(page)], explanations: explanations.filter(explanation => explanation.shows).length};
  } finally {
    // why: the checks that follow this one on the same visit read what the page's scripts
    // noted, so the page must run them again.
    await page.setJavaScriptEnabled(true);
    await page.reload({waitUntil: "load"});
  }
}

/**
 * Compare the page on show with the page as it was served. Returns {problems, figures}:
 * `figures` is how many elements the page marks data-history.
 * - Each marked figure must hold the words it was served with.
 * - The words in the page's main region must be those it was served with.
 * Run it after the loop's controls were pressed, so that it sees what the script did.
 */
export async function wordsKept(page) {
  return page.evaluate(async () => {
    const tidy = text => text.replace(/\s+/g, " ").trim();
    const figures = root => [...root.querySelectorAll("[data-history]")].map(figure => `${figure.dataset.history} = "${tidy(figure.textContent)}"`);
    const served = new DOMParser().parseFromString(await (await fetch(location.href)).text(), "text/html");
    const [was, now] = [figures(served), figures(document)];
    const problems = [];
    for (let index = 0; index < Math.max(was.length, now.length); index += 1) {
      if (was[index] !== now[index]) {
        problems.push(`A marked figure changed: served as ${was[index] ?? "nothing"}, now ${now[index] ?? "nothing"}`);
      }
    }
    if (tidy(served.querySelector("main").textContent) !== tidy(document.querySelector("main").textContent)) {
      problems.push("The words in the page's main region differ from those the page was served with");
    }
    return {problems, figures: now.length};
  });
}

/**
 * Show that each check fails on the planted page, and throw an Error if one passes or
 * fails for another reason. `withPage(browser, url, settings, check)` comes from check.mjs.
 *
 * The planted page fits the screen while its table is shut, and its table is wider than the
 * screen. It links to a place it doesn't have, to a place that its menu covers, to a place
 * that doesn't show, and to a page that the site doesn't have. Three more of its links lead
 * to places in view, and must pass.
 * Its loop runs with the site's own script. Its second and third stations carry each
 * other's numbers. Nothing lays its explanations on top of each other, so more than one
 * shows at a time. Its third explanation never shows, and its third station's link names no
 * explanation. Its controls show without a script.
 * One of its blocks moves when the page loads, and a script rewrites a block that is marked
 * as a figure.
 */
export async function provePromptLoop(browser, base, withPage) {
  const plant = `${base}/__plants__/prompt-loop.html`;
  const said = problems => problems.join(" | ") || "no failures";
  const shut = await withPage(browser, plant, {}, layout);
  if (shut.length) throw new Error(`Plant prompt-loop.html must fit the screen while its table is shut: ${said(shut)}`);
  const open = await withPage(browser, plant, {}, tablesOpen);
  if (open.tables !== 1 || open.problems.length !== 1 || !open.problems[0].startsWith("Sideways overflow:")) {
    throw new Error(`Plant prompt-loop.html, with its table open, passed or failed for the wrong reason: ${said(open.problems)}`);
  }
  console.log(`Plant prompt-loop.html, with its table open, failed as expected: ${said(open.problems)}`);
  const none = await withPage(browser, `${base}/__plants__/layout.html`, {}, tablesOpen);
  if (none.problems.length !== 1 || none.problems[0] !== "The page has no table to open") {
    throw new Error(`A page with no table passed the check of open tables, or failed for the wrong reason: ${said(none.problems)}`);
  }
  console.log(`Plant layout.html, which has no table, failed as expected: ${said(none.problems)}`);
  const followed = await withPage(browser, plant, {}, links);
  const expected = ["No element has the address #no-such-place", "Not brought into view: #under-the-menu",
    "A link leads to a place that doesn't show: #planted-says-3", "A link opens no page: /no-such-page/ (HTTP 404)"];
  if (followed.links !== 7 || followed.problems.length !== expected.length
      || !expected.every(start => followed.problems.some(problem => problem.startsWith(start)))) {
    throw new Error(`Plant prompt-loop.html, read by the link check, passed or failed for the wrong reason: ${said(followed.problems)}`);
  }
  console.log(`Plant prompt-loop.html, read by the link check, failed as expected: ${said(followed.problems)}`);

  // The loop out of order: Continue shows station 3 first, and station 2 after it. The box
  // shows two explanations at once, and none is the third station's.
  const stepped = await withPage(browser, plant, {}, loopSteps);
  const outOfOrder = [
    "Before a press: the box shows planted-says-1, planted-says-2, not only planted-says-1",
    "Continue, press 1: the station on show is 3, not 2",
    "Continue, press 2: the station on show is 2, not 3",
    "Continue, press 2: the box shows planted-says-1, planted-says-2, not only nothing",
  ];
  if (stepped.stations !== 3 || !outOfOrder.every(problem => stepped.problems.includes(problem))) {
    throw new Error(`Plant prompt-loop.html, with its loop out of order, passed or failed for the wrong reason: ${said(stepped.problems)}`);
  }
  console.log(`Plant prompt-loop.html, with its loop out of order, failed as expected: ${said(stepped.problems)}`);
  const noLoop = await withPage(browser, `${base}/__plants__/layout.html`, {}, loopSteps);
  if (noLoop.problems.length !== 1 || noLoop.problems[0] !== "The page has no loop to step through") {
    throw new Error(`A page with no loop passed the check of the loop's controls, or failed for the wrong reason: ${said(noLoop.problems)}`);
  }
  console.log(`Plant layout.html, which has no loop, failed as expected: ${said(noLoop.problems)}`);
  // The page without a script: its controls show, one explanation doesn't, and one station
  // leads nowhere.
  const bare = await withPage(browser, plant, {}, withoutScript);
  const unscripted = ["Controls that show without a script: 3", "Without a script, the explanation planted-says-3 doesn't show",
    "Station 3 of the loop leads to nothing, not to #planted-says-3"];
  if (bare.explanations !== 2 || bare.problems.length !== unscripted.length
      || !unscripted.every(problem => bare.problems.includes(problem))) {
    throw new Error(`Plant prompt-loop.html, without a script, passed or failed for the wrong reason: ${said(bare.problems)}`);
  }
  console.log(`Plant prompt-loop.html, without a script, failed as expected: ${said(bare.problems)}`);
  const noStage = await withPage(browser, `${base}/__plants__/layout.html`, {}, withoutScript);
  if (noStage.problems.length !== 1 || noStage.problems[0] !== "The page has no loop to read without a script") {
    throw new Error(`A page with no loop passed the check without a script, or failed for the wrong reason: ${said(noStage.problems)}`);
  }
  console.log(`Plant layout.html, without a script, failed as expected: ${said(noStage.problems)}`);
  // The block that moves, with reduced motion asked for.
  const motion = await withPage(browser, plant, {reduced: true}, async (page, seen) => {
    await loopSteps(page);
    return [...seen.motion];
  });
  if (!motion.some(problem => problem.startsWith("Motion ran: CSSAnimation"))) {
    throw new Error(`Plant prompt-loop.html, with reduced motion, passed or failed for the wrong reason: ${said(motion)}`);
  }
  console.log(`Plant prompt-loop.html, with reduced motion, failed as expected: ${said(motion)}`);
  // The figure that a script rewrites.
  const words = await withPage(browser, plant, {}, wordsKept);
  const rewritten = ["A marked figure changed: served as 1:number = \"\"", "The words in the page's main region differ"];
  if (words.figures !== 1 || words.problems.length !== rewritten.length
      || !rewritten.every(start => words.problems.some(problem => problem.startsWith(start)))) {
    throw new Error(`Plant prompt-loop.html, with a figure that a script rewrites, passed or failed for the wrong reason: ${said(words.problems)}`);
  }
  console.log(`Plant prompt-loop.html, with a figure that a script rewrites, failed as expected: ${said(words.problems)}`);
}

/**
 * Run the checks on the prompt loop's page, print one line for each visit, and return true
 * if any failed. Each line holds the check's problems and the policy check's for that
 * visit: each console error, failed request and blocked file.
 *
 * The tables are opened, the loop's controls pressed, and the page read without a script, at
 * the narrowest and the widest screen: the box lies under the loop at the first, and beside
 * it at the second. The controls are pressed once more with reduced motion, and that visit
 * also fails on anything that moved. Each visit that presses the controls then compares the
 * page's words with those it was served with. `widths` are the widths check.mjs opens every
 * page at, and `withPage` comes from it.
 */
export async function checkPromptLoop(browser, base, withPage, widths) {
  let failed = false;
  const visit = async (label, settings, check, detail) => {
    const result = await withPage(browser, `${base}${ADDRESS}`, settings, withPolicy(check));
    if (result.problems.length) {
      failed = true;
      console.error(`The prompt loop — ${label}: FAILED. ${result.problems.join(" | ")}`);
    } else {
      console.log(`The prompt loop — ${label}: passed. ${detail(result)}.`);
    }
  };
  const pressed = async (page, seen, reduced) => {
    const steps = await loopSteps(page), words = await wordsKept(page);
    return {
      problems: [...steps.problems, ...words.problems, ...reduced ? seen.motion : []],
      stations: steps.stations, figures: words.figures,
    };
  };
  const counts = result => `Stations: ${result.stations}. Marked figures: ${result.figures}`;
  for (const width of [widths[0], widths.at(-1)]) {
    await visit(`Every table open, ${width} px`, {width}, tablesOpen, result => `Tables: ${result.tables}`);
    await visit(`The loop's controls, ${width} px`, {width}, (page, seen) => pressed(page, seen, false), counts);
    await visit(`Without a script, ${width} px`, {width}, withoutScript, result => `Explanations on show: ${result.explanations}`);
  }
  await visit("The loop's controls, with reduced motion", {reduced: true}, (page, seen) => pressed(page, seen, true), counts);
  await visit("Links", {}, links, result => `Links: ${result.links}`);
  return failed;
}
