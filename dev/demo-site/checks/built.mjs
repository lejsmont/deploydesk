/**
 * The browser check of the page "How DeployDesk is built", at /built/.
 *
 * check.mjs opens this page with every other page of the site, at each width and in each
 * mode. There it gets the checks that every page gets: sideways scrolling, the keyboard's
 * focus ring, motion when the visitor's computer asks for less, axe-core's accessibility
 * checks, and console errors, failed requests and blocked files.
 *
 * This file adds what those visits can't see: the picture as it changes form. The picture,
 * `.wiring`, is a container named `wiring`. A container query on it gives the picture its
 * wide form from a width written in rem, and a screen's width seldom lands on that width.
 * So the check sets the picture's own width: half a pixel below the switch, at it, and half
 * a pixel above it. There each sign must have a width, at most 40 px less than 10 px
 * further into the same form, and the picture must show one head for each arrow. A picture
 * caught between its two forms squeezes some of its signs and loses arrows.
 *
 * The check returns {problems, ...}, and an empty list of problems means it passed.
 * `proveBuilt` first shows that it fails on two plants, stylesheets in plants/ that the page
 * loads over its own. One puts back the sum over the picture's width that chose the form
 * before the container query, and one hides an arrow's head. It also fails on the page
 * changed by a script in four ways, each of which leaves the check nothing to measure.
 * `checkBuilt` then runs the check on the site.
 */
import {withPolicy} from "./browser.mjs";

const ADDRESS = "/built/";
// why: the picture at its widest form fits a screen this wide, so no width set below
// overflows the page.
const WIDE_SCREEN = 1440;
// why: on the page, each sign at the switch or half a pixel from it was at most 10 px
// narrower than 10 px further into the same form. The plant with the old sum made at least
// one sign 128 px narrower or more, at each of the three widths. Measure both again before
// changing either number.
const FURTHER = 10;
const SLACK = 40;

/** Wait until the page on show has its fonts, then for two frames. */
async function ready(page) {
  await page.evaluate(() => document.fonts.ready.then(() => {}));
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

/**
 * Set the picture's width near its switch. There, compare each sign with the same sign
 * 10 px further into the same form, and count the arrows' heads that show. Returns
 * {problems, signs, at}: `signs` is how many signs the picture has, and `at` is the switch in
 * px. `plant`, when given, is the address of a stylesheet that the page loads first, for
 * `proveBuilt`.
 * A page with no picture, a picture with no signs or no arrows, or no container query that
 * gives the switch in rem, is a problem, because then this check would measure nothing.
 * why: an arrow is a box of class lead-in or link, and the stylesheet draws each head as a
 * ::before or ::after of one of those boxes. In the narrow form, the box of the arrow from
 * approval to the database draws two heads, and the box of the arrow from policy search
 * draws none. So the check counts heads, and wants one for each arrow.
 */
export async function formSwitch(page, plant = "") {
  await ready(page);
  if (plant) {
    await page.evaluate(href => new Promise((resolve, reject) => {
      const link = Object.assign(document.createElement("link"), {rel: "stylesheet", href});
      link.onload = resolve;
      link.onerror = () => reject(new Error(`The plant ${href} didn't load`));
      document.head.append(link);
    }), plant);
  }
  return page.evaluate(async (further, slack) => {
    const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const wiring = document.querySelector(".wiring");
    if (!wiring) return {problems: ["The page has no picture of the web service"], signs: 0, at: 0};
    const rules = [...document.styleSheets].flatMap(sheet => [...sheet.cssRules]);
    const query = rules.find(rule => rule instanceof CSSContainerRule && /^wiring\b/.test(rule.conditionText));
    const rem = query?.conditionText.match(/^wiring \(inline-size >= ([\d.]+)rem\)$/);
    if (!rem) return {problems: ["No container query on the wiring container gives the picture's switch in rem"], signs: 0, at: 0};
    const at = Number(rem[1]) * parseFloat(getComputedStyle(document.documentElement).fontSize);
    const signs = [...wiring.querySelectorAll(".part-sign")];
    const arrows = [...wiring.querySelectorAll(".lead-in, .link")];
    if (!signs.length || !arrows.length) return {problems: ["The picture has no signs or no arrows to measure"], signs: signs.length, at};
    // why: a head keeps its size in the computed style when it draws nothing: when its
    // arrow's box isn't drawn, or the head has no content or is hidden.
    const shown = (arrow, style) => arrow.getClientRects().length > 0 && style.display !== "none"
      && style.content !== "none" && style.visibility === "visible"
      && parseFloat(style.width) > 0 && parseFloat(style.height) > 0;
    const widths = async picture => {
      wiring.style.inlineSize = `${picture}px`;
      await frames();
      return signs.map(sign => sign.getBoundingClientRect().width);
    };
    const problems = [];
    for (const [near, far] of [[at - 0.5, at - further], [at, at + further], [at + 0.5, at + further]]) {
      // why: the near width is set last, so the heads below are counted there.
      const there = await widths(far);
      const here = await widths(near);
      signs.forEach((sign, index) => {
        const name = sign.querySelector("h3").textContent;
        if (!(here[index] > 0)) {
          problems.push(`With the picture ${near} px wide, the sign "${name}" has no width`);
        } else if (here[index] < there[index] - slack) {
          problems.push(`With the picture ${near} px wide, the sign "${name}" is ${Math.round(here[index])} px wide, and ${Math.round(there[index])} px at ${far} px`);
        }
      });
      const heads = arrows.flatMap(arrow => ["::before", "::after"].filter(part => shown(arrow, getComputedStyle(arrow, part)))).length;
      if (heads !== arrows.length) {
        problems.push(`With the picture ${near} px wide, heads shown: ${heads}, for ${arrows.length} arrows`);
      }
    }
    return {problems, signs: signs.length, at};
  }, FURTHER, SLACK);
}

/**
 * Show that the check fails on each plant, on the page changed by a script in four ways, and
 * on a page with no picture. Throw an Error if one passes or fails for another reason.
 * `withPage(browser, url, settings, check)` comes from check.mjs.
 *
 * Each plant is a stylesheet in plants/, which the page loads over its own rules. At each of
 * the three widths near the switch, plants/built-switch.css must squeeze a sign, and may
 * also lose heads. plants/built-heads.css must leave an arrow without its head, and do
 * nothing else.
 * Each change by a script leaves the check nothing to measure, and must give only the
 * problem that says so.
 */
export async function proveBuilt(browser, base, withPage) {
  const said = problems => problems.join(" | ") || "no failures";
  const url = `${base}${ADDRESS}`;
  // Each plant: its file, what it does, the problem it must give at each width near the
  // switch, and the other problems it may give there.
  const plants = [
    ["built-switch.css", "the switch by a sum over the picture's width", ", the sign ", [", heads shown: "]],
    ["built-heads.css", "the arrow from the answer graph to approval without its head", ", heads shown: ", []],
  ];
  for (const [file, what, must, may] of plants) {
    const planted = await withPage(browser, url, {width: WIDE_SCREEN},
      page => formSwitch(page, `${base}/__plants__/${file}`));
    const near = [planted.at - 0.5, planted.at, planted.at + 0.5].map(width => `With the picture ${width} px wide`);
    const starts = words => near.map(start => start + words);
    const allowed = [must, ...may].flatMap(starts);
    if (!planted.at || !starts(must).every(start => planted.problems.some(problem => problem.startsWith(start)))
        || !planted.problems.every(problem => allowed.some(start => problem.startsWith(start)))) {
      throw new Error(`Plant ${file}, ${what}, passed or failed for the wrong reason: ${said(planted.problems)}`);
    }
    console.log(`Plant ${file}, ${what}, failed as expected: ${said(planted.problems)}`);
  }
  // Each change: what it does to the page, the script, how many problems the check must
  // give, and the words that each of them must be.
  const nothing = /^The picture has no signs or no arrows to measure$/;
  const changes = [
    ["without the signs' class", () => document.querySelectorAll(".wiring .part-sign")
      .forEach(sign => sign.classList.remove("part-sign")), 1, nothing],
    ["without the arrows' classes", () => document.querySelectorAll(".wiring :is(.lead-in, .link)")
      .forEach(arrow => arrow.classList.remove("lead-in", "link")), 1, nothing],
    ["with approval's sign hidden", () => { document.querySelector(".wiring .cell-out").style.display = "none"; },
      3, /^With the picture [\d.]+ px wide, the sign "[^"]+" has no width$/],
    ["without its container query", () => {
      for (const sheet of document.styleSheets) {
        const index = [...sheet.cssRules].findIndex(rule => rule instanceof CSSContainerRule && rule.conditionText.startsWith("wiring"));
        if (index >= 0) sheet.deleteRule(index);
      }
    }, 1, /^No container query on the wiring container gives the picture's switch in rem$/],
  ];
  for (const [how, change, count, words] of changes) {
    const changed = await withPage(browser, url, {width: WIDE_SCREEN}, async page => {
      await page.evaluate(change);
      return formSwitch(page);
    });
    if (changed.problems.length !== count || !changed.problems.every(problem => words.test(problem))) {
      throw new Error(`The page "How DeployDesk is built" ${how} passed the check of the picture's switch, or failed for the wrong reason: ${said(changed.problems)}`);
    }
    console.log(`The page "How DeployDesk is built" ${how} failed as expected: ${said(changed.problems)}`);
  }
  const none = await withPage(browser, `${base}/__plants__/layout.html`, {}, page => formSwitch(page));
  if (none.problems.length !== 1 || none.problems[0] !== "The page has no picture of the web service") {
    throw new Error(`A page with no picture passed the check of the picture's switch, or failed for the wrong reason: ${said(none.problems)}`);
  }
  console.log(`Plant layout.html, which has no picture, failed as expected: ${said(none.problems)}`);
}

/**
 * Run the check on the page "How DeployDesk is built", print one line, and return true if
 * it failed. The line holds the check's problems and the policy check's for that visit:
 * each console error, failed request and blocked file. `withPage` comes from check.mjs.
 */
export async function checkBuilt(browser, base, withPage) {
  // why: withPage hands a check a second argument, which formSwitch would take for a plant.
  const result = await withPage(browser, `${base}${ADDRESS}`, {width: WIDE_SCREEN}, withPolicy(page => formSwitch(page)));
  if (result.problems.length) {
    console.error(`How DeployDesk is built — The picture as it changes form: FAILED. ${result.problems.join(" | ")}`);
    return true;
  }
  console.log(`How DeployDesk is built — The picture as it changes form: passed. Signs: ${result.signs}. Switch: ${result.at} px.`);
  return false;
}
