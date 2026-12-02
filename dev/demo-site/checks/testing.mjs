/**
 * The browser check of the page "How DeployDesk is tested", at /testing/.
 *
 * check.mjs opens this page with every other page of the site, at each width and in each
 * mode. There it gets the checks that every page gets: sideways scrolling, the keyboard's
 * focus ring, motion when the visitor's computer asks for less, axe-core's accessibility
 * checks, and console errors, failed requests and blocked files.
 *
 * This file adds what those visits can't see on this page:
 * - the page with every picture's table open, which prompt-loop.mjs's check of open tables
 *   measures. A table is shut when the page loads;
 * - the links in the page's main region, which prompt-loop.mjs's link check follows;
 * - today's count of policy documents. Each place the page marks for it must show the count
 *   that site/data/manifest.json holds;
 * - the page's figures. The page's script may write only that count. So each figure marked
 *   data-report must be the one the page was served with, and so must the words in the
 *   page's main region, once the count's places are set aside.
 *
 * tests/test_demo_testing.py holds each marked figure to the line of the record it names,
 * by reading the page as a file.
 *
 * Each check returns {problems, ...}, and an empty list of problems means it passed.
 * `proveTesting` first shows that each check of this file fails on a planted page.
 * `checkTesting` then runs them on the site.
 */
import {readFile} from "node:fs/promises";

import {withPolicy} from "./browser.mjs";
import {links, tablesOpen} from "./prompt-loop.mjs";

const ADDRESS = "/testing/";
const MANIFEST = new URL("../../../site/data/manifest.json", import.meta.url);
const NUMBER = new Intl.NumberFormat("en-GB");

/** Wait until the page on show has its fonts and has filled itself, then for two frames. */
async function ready(page) {
  await page.evaluate(() => document.fonts.ready.then(() => {}));
  // why: a page marked data-source-page fills itself after it loads, and sets
  // data-page-state when it has. A place read before that could still move.
  await page.waitForFunction(() => [...document.querySelectorAll("[data-source-page]")].every(part => part.dataset.pageState));
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

/**
 * Compare each place the page on show marks data-policy-documents with `manifest`, which
 * is what manifest.json holds. Returns {problems, places}: `places` is how many the page
 * marks. A page that marks none is a problem, because then this check would read nothing.
 */
export async function todaysCount(page, manifest) {
  await ready(page);
  const wanted = NUMBER.format(manifest.policy_documents);
  const places = await page.$$eval("[data-policy-documents]", all => all.map(place => ({
    text: place.textContent.trim(), shows: place.getClientRects().length > 0,
  })));
  const problems = places.length ? [] : ["The page marks no place for today's count of policy documents"];
  places.forEach((place, index) => {
    if (place.text !== wanted) problems.push(`Place ${index + 1} for today's count of policy documents holds "${place.text}", and manifest.json holds ${wanted}`);
    else if (!place.shows) problems.push(`Place ${index + 1} for today's count of policy documents doesn't show`);
  });
  return {problems, places: places.length};
}

/**
 * Compare the page on show with the page as it was served. Returns {problems, figures}:
 * `figures` is how many elements the page marks data-report. A page that marks none is a
 * problem, because then this check would compare nothing.
 * - Each marked figure must hold the words it was served with.
 * - The words in the page's main region must be those it was served with, once each place
 *   marked data-policy-documents is emptied in both.
 */
export async function figuresKept(page) {
  await ready(page);
  return page.evaluate(async () => {
    const tidy = text => text.replace(/\s+/g, " ").trim();
    const figures = root => [...root.querySelectorAll("[data-report]")].map(figure => `${figure.dataset.report} = "${tidy(figure.textContent)}"`);
    const words = root => {
      const main = root.querySelector("main").cloneNode(true);
      for (const place of main.querySelectorAll("[data-policy-documents]")) place.textContent = "";
      return tidy(main.textContent);
    };
    const served = new DOMParser().parseFromString(await (await fetch(location.href)).text(), "text/html");
    const [was, now] = [figures(served), figures(document)];
    const problems = now.length ? [] : ["The page marks no figure with data-report"];
    for (let index = 0; index < Math.max(was.length, now.length); index += 1) {
      if (was[index] !== now[index]) {
        problems.push(`A marked figure changed: served as ${was[index] ?? "nothing"}, now ${now[index] ?? "nothing"}`);
      }
    }
    if (words(served) !== words(document)) {
      problems.push("The words in the page's main region differ from those the page was served with");
    }
    return {problems, figures: now.length};
  });
}

/**
 * Show that each check of this file fails on the planted page, and throw an Error if one
 * passes or fails for another reason. `withPage(browser, url, settings, check)` comes from
 * check.mjs.
 *
 * The planted page marks two places for today's count of policy documents. One holds a
 * count other than the one the check is given, and the other holds nothing. A script rewrites a block
 * that is marked as a figure.
 */
export async function proveTesting(browser, base, withPage) {
  const plant = `${base}/__plants__/testing.html`;
  const said = problems => problems.join(" | ") || "no failures";
  const counted = await withPage(browser, plant, {}, page => todaysCount(page, {policy_documents: 1234}));
  const miscounted = ['Place 1 for today\'s count of policy documents holds "1,233", and manifest.json holds 1,234',
    'Place 2 for today\'s count of policy documents holds "", and manifest.json holds 1,234'];
  if (counted.places !== 2 || counted.problems.length !== miscounted.length || !miscounted.every(problem => counted.problems.includes(problem))) {
    throw new Error(`Plant testing.html, with two wrong counts, passed or failed for the wrong reason: ${said(counted.problems)}`);
  }
  console.log(`Plant testing.html, with two wrong counts, failed as expected: ${said(counted.problems)}`);
  const none = await withPage(browser, `${base}/__plants__/layout.html`, {}, page => todaysCount(page, {policy_documents: 1234}));
  if (none.problems.length !== 1 || none.problems[0] !== "The page marks no place for today's count of policy documents") {
    throw new Error(`A page with no place for today's count passed the count check, or failed for the wrong reason: ${said(none.problems)}`);
  }
  console.log(`Plant layout.html, which marks no place for today's count, failed as expected: ${said(none.problems)}`);

  const kept = await withPage(browser, plant, {}, figuresKept);
  const rewritten = ['A marked figure changed: served as planted.md:1 = ""', "The words in the page's main region differ"];
  if (kept.figures !== 1 || kept.problems.length !== rewritten.length
      || !rewritten.every(start => kept.problems.some(problem => problem.startsWith(start)))) {
    throw new Error(`Plant testing.html, with a figure that a script rewrites, passed or failed for the wrong reason: ${said(kept.problems)}`);
  }
  console.log(`Plant testing.html, with a figure that a script rewrites, failed as expected: ${said(kept.problems)}`);
  const unmarked = await withPage(browser, `${base}/__plants__/layout.html`, {}, figuresKept);
  if (unmarked.problems.length !== 1 || unmarked.problems[0] !== "The page marks no figure with data-report") {
    throw new Error(`A page with no marked figure passed the check of kept figures, or failed for the wrong reason: ${said(unmarked.problems)}`);
  }
  console.log(`Plant layout.html, which marks no figure, failed as expected: ${said(unmarked.problems)}`);
}

/**
 * Run the checks on the page "How DeployDesk is tested", print one line for each visit, and
 * return true if any failed. Each line holds the check's problems and the policy check's
 * for that visit: each console error, failed request and blocked file.
 *
 * The tables are opened at the narrowest and the widest screen. `widths` are the widths
 * check.mjs opens every page at, and `withPage` comes from it.
 */
export async function checkTesting(browser, base, withPage, widths) {
  let failed = false;
  const manifest = JSON.parse(await readFile(MANIFEST, "utf8"));
  const visit = async (label, address, settings, check, detail) => {
    const result = await withPage(browser, `${base}${address}`, settings, withPolicy(check));
    if (result.problems.length) {
      failed = true;
      console.error(`How DeployDesk is tested — ${label}: FAILED. ${result.problems.join(" | ")}`);
    } else {
      console.log(`How DeployDesk is tested — ${label}: passed. ${detail(result)}.`);
    }
  };
  for (const width of [widths[0], widths.at(-1)]) {
    await visit(`Every table open, ${width} px`, ADDRESS, {width}, tablesOpen, result => `Tables: ${result.tables}`);
  }
  await visit("Today's count of policy documents", ADDRESS, {}, page => todaysCount(page, manifest), result => `Places: ${result.places}`);
  await visit("Marked figures", ADDRESS, {}, figuresKept, result => `Marked figures: ${result.figures}`);
  await visit("Links", ADDRESS, {}, links, result => `Links: ${result.links}`);
  return failed;
}
