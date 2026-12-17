/**
 * The browser check of the page "How DeployDesk is built", at /built/.
 *
 * check.mjs opens this page with every other page of the site, at each width and in each
 * mode. There it gets the checks that every page gets: sideways scrolling, the keyboard's
 * focus ring, motion when the visitor's computer asks for less, axe-core's accessibility
 * checks, and console errors, failed requests and blocked files.
 *
 * This file adds what those visits can't see: each of the page's two pictures as it changes
 * form. The first shows the web service, and the second live mode. Each picture is a
 * container named `wiring`. One container query gives both pictures their wide form, from a
 * width written in rem, and a screen's width seldom lands on that width.
 * So the check sets each picture's own width: half a pixel below the switch, at it, and half
 * a pixel above it. There each sign must have a width, at most 40 px less than 10 px
 * further into the same form, and the picture must show one head for each arrow. A picture
 * caught between its two forms squeezes some of its signs and loses arrows.
 *
 * The check returns {problems, ...}, and an empty list of problems means it passed.
 * `proveBuilt` first shows that it fails on four plants, stylesheets in plants/ that the
 * page loads over its own. For each picture, one plant chooses the form by the sum over the
 * picture's width that the page used before the container query, and one hides an arrow's
 * head. The check also fails on the page changed by a script in nine ways, each of which
 * leaves it nothing to measure. `checkBuilt` then runs the check on the site.
 */
import {withPolicy} from "./browser.mjs";

const ADDRESS = "/built/";
// why: each picture at its widest form fits a screen this wide, so no width set below
// overflows the page.
const WIDE_SCREEN = 1440;
// why: on the page, each sign at the switch or half a pixel from it was at most 10 px
// narrower than 10 px further into the same form. Each plant with the old sum made at least
// one sign 128 px narrower or more, at each width where it must fail. Measure both again
// before changing either number.
const FURTHER = 10;
const SLACK = 40;
// The page's two pictures: the id of each one's container, and the name that the check's
// problems and its printed line give it.
// why: the list is here, not read from the page. A picture that the page lost must fail
// the check, and a list read from the page would only be shorter.
const PICTURES = [["service-picture", "the web service"], ["live-picture", "live mode"]];

/** Wait until the page on show has its fonts, then for two frames. */
async function ready(page) {
  await page.evaluate(() => document.fonts.ready.then(() => {}));
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

/**
 * Set each picture's width near the switch. There, compare each sign with the same sign
 * 10 px further into the same form, and count the arrows' heads that show. Returns
 * {problems, at, pictures}. `at` is the switch in px. `pictures` has one entry for each
 * picture found: its name, and how many signs and arrows it has. `plant`, when given, is
 * the address of a stylesheet that the page loads first, for `proveBuilt`.
 * A missing picture, a picture with no signs or no arrows, or no container query that
 * gives the switch in rem, is a problem, because then this check would measure nothing.
 * why: an arrow is a box of class lead-in or link, and the stylesheet draws each head as a
 * ::before or ::after of one of those boxes. A box doesn't always draw its own arrow's
 * head. In the narrow form of the first picture, the box of the arrow from approval to the
 * database draws two heads, and the box of the arrow from policy search draws none. In the
 * narrow form of the second, a request's box draws the head of its reply. So the check
 * counts heads in a picture, and wants one for each of its arrows.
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
  return page.evaluate(async (pictures, further, slack) => {
    const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const problems = [];
    const found = [];
    for (const [id, name] of pictures) {
      const wiring = document.getElementById(id);
      if (wiring) found.push([wiring, name]);
      else problems.push(`The page has no picture of ${name}`);
    }
    if (!found.length) return {problems, at: 0, pictures: []};
    const rules = [...document.styleSheets].flatMap(sheet => [...sheet.cssRules]);
    const query = rules.find(rule => rule instanceof CSSContainerRule && /^wiring\b/.test(rule.conditionText));
    const rem = query?.conditionText.match(/^wiring \(inline-size >= ([\d.]+)rem\)$/);
    if (!rem) {
      problems.push("No container query on the wiring container gives the pictures' switch in rem");
      return {problems, at: 0, pictures: []};
    }
    const at = Number(rem[1]) * parseFloat(getComputedStyle(document.documentElement).fontSize);
    // why: a head keeps its size in the computed style when it draws nothing: when its
    // arrow's box isn't drawn, or the head has no content or is hidden.
    const shown = (arrow, style) => arrow.getClientRects().length > 0 && style.display !== "none"
      && style.content !== "none" && style.visibility === "visible"
      && parseFloat(style.width) > 0 && parseFloat(style.height) > 0;
    const measured = [];
    for (const [wiring, name] of found) {
      const signs = [...wiring.querySelectorAll(".part-sign")];
      const arrows = [...wiring.querySelectorAll(".lead-in, .link")];
      measured.push({name, signs: signs.length, arrows: arrows.length});
      if (!signs.length || !arrows.length) {
        problems.push(`The picture of ${name} has no signs or no arrows to measure`);
        continue;
      }
      const widths = async picture => {
        wiring.style.inlineSize = `${picture}px`;
        await frames();
        return signs.map(sign => sign.getBoundingClientRect().width);
      };
      for (const [near, far] of [[at - 0.5, at - further], [at, at + further], [at + 0.5, at + further]]) {
        // why: the near width is set last, so the heads below are counted there.
        const there = await widths(far);
        const here = await widths(near);
        const where = `With the picture of ${name} ${near} px wide`;
        signs.forEach((sign, index) => {
          const title = sign.querySelector("h3").textContent;
          if (!(here[index] > 0)) {
            problems.push(`${where}, the sign "${title}" has no width`);
          } else if (here[index] < there[index] - slack) {
            problems.push(`${where}, the sign "${title}" is ${Math.round(here[index])} px wide, and ${Math.round(there[index])} px at ${far} px`);
          }
        });
        const heads = arrows.flatMap(arrow => ["::before", "::after"].filter(part => shown(arrow, getComputedStyle(arrow, part)))).length;
        if (heads !== arrows.length) {
          problems.push(`${where}, heads shown: ${heads}, for ${arrows.length} arrows`);
        }
      }
      // why: the next picture is measured on a page where this one has its own width again.
      wiring.style.inlineSize = "";
      await frames();
    }
    return {problems, at, pictures: measured};
  }, PICTURES, FURTHER, SLACK);
}

/**
 * Show that the check fails on each plant, on the page changed by a script in nine ways, and
 * on a page with no picture. Throw an Error if one passes or fails for another reason.
 * `withPage(browser, url, settings, check)` comes from check.mjs.
 *
 * Each plant is a stylesheet in plants/, which the page loads over its own rules. It
 * changes one picture, and every problem it gives must name that picture.
 * - plants/built-switch.css and plants/built-live-switch.css each put the old sum in one
 *   picture. Each must squeeze a sign at the widths listed below, and may also lose heads.
 *   The first picture breaks at all three widths. The second breaks at the switch and
 *   half a pixel above it. Half a pixel below, the container query still gives it the
 *   narrow form's places, and the sum the narrow form's lengths.
 * - plants/built-heads.css and plants/built-live-heads.css each leave one arrow without its
 *   head, at each of the three widths, and must do nothing else.
 * Each change by a script leaves the check nothing to measure in one picture, or in both,
 * and must give only the problem that says so.
 */
export async function proveBuilt(browser, base, withPage) {
  const said = problems => problems.join(" | ") || "no failures";
  const url = `${base}${ADDRESS}`;
  const [[, service], [, live]] = PICTURES;
  // Each plant: its file, what it does, the picture it changes, the problem it must give,
  // which of the three widths near the switch must give it (below, at, above), and the
  // other problems it may give at any of the three.
  const plants = [
    ["built-switch.css", "the switch of the first picture by a sum over its width", service, ", the sign ", [true, true, true], [", heads shown: "]],
    ["built-heads.css", "the arrow from the answer graph to approval without its head", service, ", heads shown: ", [true, true, true], []],
    ["built-live-switch.css", "the switch of the second picture by a sum over its width", live, ", the sign ", [false, true, true], [", heads shown: "]],
    ["built-live-heads.css", "the request from the home page to the site's Worker without its head", live, ", heads shown: ", [true, true, true], []],
  ];
  for (const [file, what, name, must, where, may] of plants) {
    const planted = await withPage(browser, url, {width: WIDE_SCREEN},
      page => formSwitch(page, `${base}/__plants__/${file}`));
    const near = [planted.at - 0.5, planted.at, planted.at + 0.5].map(width => `With the picture of ${name} ${width} px wide`);
    const needed = near.filter((_, index) => where[index]).map(start => start + must);
    const allowed = [must, ...may].flatMap(words => near.map(start => start + words));
    if (!planted.at || !needed.every(start => planted.problems.some(problem => problem.startsWith(start)))
        || !planted.problems.every(problem => allowed.some(start => problem.startsWith(start)))) {
      throw new Error(`Plant ${file}, ${what}, passed or failed for the wrong reason: ${said(planted.problems)}`);
    }
    console.log(`Plant ${file}, ${what}, failed as expected: ${said(planted.problems)}`);
  }
  // Each change: what it does to the page, the script, its argument, how many problems the
  // check must give, and the words that each of them must be.
  const nothing = name => new RegExp(`^The picture of ${name} has no signs or no arrows to measure$`);
  const noWidth = name => new RegExp(`^With the picture of ${name} [\\d.]+ px wide, the sign "[^"]+" has no width$`);
  const noPicture = name => new RegExp(`^The page has no picture of ${name}$`);
  const changes = [];
  // The sign that each picture loses: approval's in the first, and the gateway's database
  // in the second. Hiding either leaves every other sign its width and every arrow its head.
  for (const [[id, name], hidden] of [[PICTURES[0], ".cell-out"], [PICTURES[1], ".at-store"]]) {
    changes.push(
      [`without the signs' class in the picture of ${name}`, picture => document.querySelectorAll(`#${picture} .part-sign`)
        .forEach(sign => sign.classList.remove("part-sign")), id, 1, nothing(name)],
      [`without the arrows' classes in the picture of ${name}`, picture => document.querySelectorAll(`#${picture} :is(.lead-in, .link)`)
        .forEach(arrow => arrow.classList.remove("lead-in", "link")), id, 1, nothing(name)],
      [`with a sign hidden in the picture of ${name}`, sign => { document.querySelector(sign).style.display = "none"; },
        `#${id} ${hidden}`, 3, noWidth(name)],
      [`without the picture of ${name}`, picture => document.getElementById(picture).remove(), id, 1, noPicture(name)],
    );
  }
  changes.push(["without its container query", () => {
    for (const sheet of document.styleSheets) {
      const index = [...sheet.cssRules].findIndex(rule => rule instanceof CSSContainerRule && rule.conditionText.startsWith("wiring"));
      if (index >= 0) sheet.deleteRule(index);
    }
  }, null, 1, /^No container query on the wiring container gives the pictures' switch in rem$/]);
  for (const [how, change, argument, count, words] of changes) {
    const changed = await withPage(browser, url, {width: WIDE_SCREEN}, async page => {
      await page.evaluate(change, argument);
      return formSwitch(page);
    });
    if (changed.problems.length !== count || !changed.problems.every(problem => words.test(problem))) {
      throw new Error(`The page "How DeployDesk is built" ${how} passed the check of the pictures' switch, or failed for the wrong reason: ${said(changed.problems)}`);
    }
    console.log(`The page "How DeployDesk is built" ${how} failed as expected: ${said(changed.problems)}`);
  }
  const none = await withPage(browser, `${base}/__plants__/layout.html`, {}, page => formSwitch(page));
  if (none.problems.length !== PICTURES.length || !PICTURES.every(([, name], index) => noPicture(name).test(none.problems[index]))) {
    throw new Error(`A page with no picture passed the check of the pictures' switch, or failed for the wrong reason: ${said(none.problems)}`);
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
    console.error(`How DeployDesk is built — The two pictures as they change form: FAILED. ${result.problems.join(" | ")}`);
    return true;
  }
  const counted = result.pictures.map(({name, signs, arrows}) => `In the picture of ${name}, signs: ${signs}, and arrows: ${arrows}.`).join(" ");
  console.log(`How DeployDesk is built — The two pictures as they change form: passed. ${counted} Switch: ${result.at} px.`);
  return false;
}
