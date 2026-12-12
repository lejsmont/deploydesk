/**
 * The browser check of the page "Limits and cost", at /cost/.
 *
 * check.mjs opens this page with every other page of the site, at each width and in each
 * mode. There it gets the checks that every page gets: sideways scrolling, the keyboard's
 * focus ring, motion when the visitor's computer asks for less, axe-core's accessibility
 * checks, and console errors, failed requests and blocked files.
 *
 * This file holds the page to the files its figures come from. From disk it reads
 * site/data/limits.json, the list of recordings in site/data/manifest.json, every recording
 * in site/data/recordings/, and the home page's HTML. It works out each sum itself, without
 * the page's code. It reads the page as a visitor sees it: only text that shows counts, so
 * a right figure that is hidden beside a wrong one fails. The one exception is the check of
 * the pictures, which also reads the steps' names that only a screen reader reads.
 * - The recordings listed. manifest.json must list each recording on disk, and no other.
 * - Part 1, the limits. Part 1 is two groups, each a picture with one box under it. Each
 *   limit in limits.json must have one row in a box, and the row must show the limit's
 *   value, or a sum worked out from it. Beside its name, a row whose limit has a setting
 *   must show "Setting:" with the setting's name, and "Default:" with the value. A row
 *   whose limit has none must show "In the code:" with the value. No row may show both. A
 *   row whose limit has a ceiling must also show "Ceiling setting:" with the name of the
 *   ceiling's own setting, and "Ceiling default:" with the ceiling's value. A row whose
 *   limit has none must show neither. A box's words on ceilings must show only when one
 *   of the limits they name has a ceiling, and the error they quote must be the one that
 *   DeployDesk gives for a setting one above its ceiling. A
 *   box's heading must be larger than the names of its rows. A list of a picture's terms
 *   must stand between that picture and its box, each term in bold before its meaning,
 *   under a label as large as the box's heading. Every place for a figure, in a box or in
 *   a picture, must show the file's value, and no other figure may show. A picture must
 *   say "default" when a setting changes a limit it gives, and must not when none does.
 * - Part 1, the two pictures. The line of the time limits must be drawn to scale: each of
 *   its parts takes the share that limits.json gives, with one wait for each try of a model
 *   call. An example of a call must stand in the part of the line it belongs in: a call
 *   that starts follows a time check in the part where a call may start, and a call that
 *   can't start follows one in the waits. So no call that starts may show when that part
 *   has no width. Each step that a picture names must carry the name that the home page's
 *   loop gives it.
 * - Part 1, the loops of the picture of the repetition limits. Each loop must be one
 *   element that holds its arrow and its words, and the words must touch the arrow on
 *   screen. So must each way out of a loop, and a way out's own arrow must stand on one row
 *   with the sign it points at. That sign must be as wide as its name needs. The check
 *   measures this at three widths, each at the
 *   default text size and with text twice as large, and the page must not scroll sideways
 *   at any of the six.
 * - Part 2, the recorded questions. The page must hold one entry for each recording on
 *   disk, and none for a recording that isn't there. Each entry must show its recording's
 *   question, date and models, its model calls by purpose, and the time and the cost of all
 *   its steps. For each role that the recording called a model in and keeps prices for, it
 *   must show one line of prices: the role in the home page's words, the model, the date and
 *   the two prices. When the home page offers the question, the entry must link to it there,
 *   and each of its links must show and lead there. Otherwise the entry holds no link. The
 *   entries must stand from the cheapest to the most expensive, and the prices that two
 *   recordings differ on must be those on disk.
 * - The page as served, which must write no figure, in its words or in an attribute that a
 *   reader meets. The script writes them all.
 * - The links in the page's main region, which prompt-loop.mjs's link check follows. One of
 *   them must lead to the measured result of answer review.
 * - The ways to the page, besides the menu's link "Cost". Three pages must each link to
 *   it, each at its own place: the home page under the facts of "This recording", the deep
 *   dive "Review, if switched on" in its part on the measured result, and the page "How
 *   DeployDesk is built" at its end.
 *
 * The check takes the cost from the token totals in a recording's trace, where the page
 * adds up the tokens of each step. It reads a line of prices by its own rule, without the
 * site's words for one. From site/js/words.js it takes only the home page's words for the
 * two roles, for a time, and for a cost that isn't known.
 *
 * Each check returns {problems, ...}, and an empty list of problems means it passed.
 * `proveCost` first shows that each check of this file fails on a page, a list or data made
 * to fail it, and for the reason the plant was made for. `checkCost` then runs them on the
 * site.
 */
import {readFile} from "node:fs/promises";

import {WORDS} from "../../../site/js/words.js";
import {layout, withPolicy} from "./browser.mjs";
import {readRecordings} from "./home.mjs";
import {links} from "./prompt-loop.mjs";

const ADDRESS = "/cost/";
const LIMITS = new URL("../../../site/data/limits.json", import.meta.url);
const MANIFEST = new URL("../../../site/data/manifest.json", import.meta.url);
const HOME_PAGE = new URL("../../../site/index.html", import.meta.url);
const NUMBER = new Intl.NumberFormat("en-GB");
// The purposes that a recording counts its model calls by.
const PURPOSES = ["draft", "repair", "review"];
// why: the recording's prices are dollars for a million tokens.
const TOKENS_PER_PRICE = 1_000_000;
// The two roles that a recording keeps prices for. Each has the home page's words for the
// role, the purposes its model is called for, and where the recording's header keeps the
// model's name and its prices.
// why: the answer model makes the drafts and the repairs, and the answer-review model makes
// the reviews. A line of prices belongs to a role, not to a model's name: two roles that
// use one model still have prices of their own in the header.
const ROLES = [
  {name: WORDS.runModel, purposes: ["draft", "repair"], model: header => header.answer_model.name, prices: header => header.answer_prices},
  {name: WORDS.runReviewModel, purposes: ["review"], model: header => header.review_model, prices: header => header.review_prices},
];
// The numbers that the page works out from limits: the page's mark for each, the limits it
// comes from, and the sum.
const SUMS = [
  // why: DeployDesk starts a model call only when the wait for a reply fits once for the
  // first try and once for each retry. `_call_allowance_seconds` in
  // src/deploydesk/request_calls.py holds the sum.
  ["call-allowance", ["llm_timeout_seconds", "llm_max_retries"],
    limits => limits.llm_timeout_seconds.value * (limits.llm_max_retries.value + 1)],
];
// The places that may show a figure, in part 1 and in part 2. A figure that shows anywhere
// else in its part is a problem.
const LIMIT_PLACES = "[data-limit-value], [data-limit-sum], [data-limit-setting], [data-ceiling-setting], [data-ceiling-value], [data-ceiling-error]";
const ENTRY_PLACES = "[data-entry-question], [data-run-date], [data-run-model], [data-run-review-model], [data-entry-calls], "
  + "[data-run-time], [data-run-cost], [data-entry-prices] > li, [data-price-difference] [data-field=\"model\"], [data-difference-prices] > li";
// How a line beside a row's name starts: with a setting's name, with the default value of a
// limit that has a setting, or with the value of a limit that only the code sets.
const SETTING_LABEL = "Setting:", DEFAULT_LABEL = "Default:", CODE_LABEL = "In the code:";
// How the two lines for a ceiling start: with the name of the ceiling's own setting, and
// with the ceiling's default value.
const CEILING_SETTING_LABEL = "Ceiling setting:", CEILING_DEFAULT_LABEL = "Ceiling default:";
// How far two sizes of letters may differ and still count as the same size, in pixels.
// why: the browser works a size out from the look's scale as a fraction of a pixel, so two
// sizes from the same step of the scale can differ in their last digits.
const SIZE_SLACK_PX = 0.01;
// How far a part of the line may lie from its place, in pixels.
// why: the browser sets each part to a fraction of a pixel, so a part that is to scale lies
// within one pixel of its place. On a phone 320 px wide, one pixel is under half a second
// of the line.
const LINE_SLACK_PX = 1;
// The widths at which the check measures the loops of the picture of the repetition limits:
// a phone's, a wider phone's, and a wide screen's.
// why: at some widths, a way out's words leave room on their row for the arrow and none
// for the sign. An arrow that wraps on its own ends that row there, with its sign on the
// row below. At the middle width and the default text size, the way out of the repair does
// that, and the other two don't.
// Measure again when a way out's words change.
const LOOP_WIDTHS = [320, 390, 1440];
// The loop and the width that `proveCost` shows such an arrow on.
const PARTED_AT = {loop: "repair", width: LOOP_WIDTHS[1]};
// The text sizes it measures them at: how many times as large as the default, and the words
// for that in a problem.
const TEXT_SIZES = [{times: 1, name: "at the default text size"}, {times: 2, name: "with text twice as large"}];
// The attributes of this page that hold no words for a reader: names, addresses, and what a
// drawing is made of. An attribute whose name starts with "data-" is a mark for a script or
// a check, and is left out too. Every other attribute is read as words.
const SILENT_ATTRIBUTES = ["class", "id", "href", "role", "tabindex", "hidden", "viewBox", "d", "focusable", "aria-hidden", "aria-labelledby"];
// The link that part 2 must hold: to the measured result of answer review.
const MEASURED = "/steps/review/#measured";
// The pages that must link to this one at a place of their own, besides the menu's link
// "Cost". Each names the element that the link must lie in, and the place in words. `under`
// is an element in it that the link must stand below. `last` says that no words may show
// after the link.
const WAYS_IN = [
  {address: "/", where: "under the facts of \"This recording\"", within: "[data-this-recording]", under: "dl"},
  {address: "/steps/review/", where: "in the part on the measured result", within: "#measured"},
  {address: "/built/", where: "at the end of the page", within: "main", last: true},
];
// How long the check of the ways in waits for a link to show.
// why: the home page makes its link once its first recording has loaded. Three seconds
// cover that on a busy computer, and a page with no link costs the check no more.
const LINK_WAIT_MS = 3000;

/** Wait until the page on show has its fonts and has filled itself, then for two frames. */
async function ready(page) {
  await page.evaluate(() => document.fonts.ready.then(() => {}));
  // why: a page marked data-source-page fills itself after it loads, and sets
  // data-page-state when it has. A place read before that could still be empty.
  await page.waitForFunction(() => [...document.querySelectorAll("[data-source-page]")].every(part => part.dataset.pageState));
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

/** Return a value as a problem quotes it: in quotation marks, "none" for null, or "nothing" for no text. */
const quoted = value => value === null ? "none" : value === "" ? "nothing" : `"${value}"`;

/**
 * Runs in the page. Returns {seen, loose, last, boxes}: the functions that read what a
 * visitor sees.
 * - `seen(root)`: the text under `root` that shows, with each run of white space as one
 *   space. It is "" when nothing shows.
 * - `loose(root, marks)`: each word under `root` that shows, holds a digit, and lies in no
 *   element that matches `marks`.
 * - `last(root)`: the last piece of text under `root` that shows, or null.
 * - `boxes(root)`: where the text under `root` that shows lies in the window: one {left,
 *   top, right, bottom} for each line of each piece of text.
 *
 * A piece of text shows when the browser lays it out, and nothing below hides it:
 * - an element around it with display: none, visibility: hidden or an opacity of 0;
 * - an element around it that cuts off what lies outside its box, and leaves at most one
 *   pixel of the text. The class visually-hidden does that;
 * - a place off the page, above its top or left of its left edge.
 * A stylesheet's own text, in ::before or ::after, isn't read.
 */
function sight() {
  const tidy = text => text.replace(/\s+/g, " ").trim();
  const cuts = css => css.clipPath !== "none" || [css.overflowX, css.overflowY].some(way => way === "hidden" || way === "clip");
  // The boxes of a piece of text that show: none when the text is hidden.
  const shown = node => {
    // why: an element with display: contents has no box, so checkVisibility says no for it.
    // Its text is laid out in the nearest element around it that has one.
    let holder = node.parentElement;
    while (holder && getComputedStyle(holder).display === "contents") holder = holder.parentElement;
    if (!holder?.checkVisibility({opacityProperty: true, visibilityProperty: true})) return [];
    const range = document.createRange();
    range.selectNodeContents(node);
    let boxes = [...range.getClientRects()].map(box => ({left: box.left, top: box.top, right: box.right, bottom: box.bottom}));
    for (let around = node.parentElement; around && around !== document.documentElement; around = around.parentElement) {
      if (!cuts(getComputedStyle(around))) continue;
      const edge = around.getBoundingClientRect();
      boxes = boxes.map(box => ({
        left: Math.max(box.left, edge.left), top: Math.max(box.top, edge.top),
        right: Math.min(box.right, edge.right), bottom: Math.min(box.bottom, edge.bottom),
      }));
    }
    return boxes.filter(box => box.right - box.left > 1 && box.bottom - box.top > 1 && box.right + scrollX > 0 && box.bottom + scrollY > 0);
  };
  const pieces = root => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), found = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      // why: white space between two elements has no box of its own, and still parts their
      // words.
      if (!node.data.trim()) {
        found.push({node, text: " ", words: false, boxes: []});
        continue;
      }
      const boxes = shown(node);
      if (boxes.length) found.push({node, text: node.data, words: true, boxes});
    }
    return found;
  };
  return {
    seen: root => tidy(pieces(root).map(piece => piece.text).join("")),
    loose: (root, marks) => pieces(root).filter(piece => piece.words && !piece.node.parentElement.closest(marks))
      .flatMap(piece => piece.text.match(/\S*\d\S*/g) ?? []),
    last: root => pieces(root).findLast(piece => piece.words)?.node ?? null,
    boxes: root => pieces(root).flatMap(piece => piece.boxes),
  };
}

/**
 * Run `work` in the page on show, and return what it returns. `work` gets what `sight`
 * returns, then each of `given`.
 */
async function look(page, work, ...given) {
  const see = await page.evaluateHandle(sight);
  try {
    return await page.evaluate(work, see, ...given);
  } finally {
    await see.dispose();
  }
}

/**
 * Return what the page must show, read from disk: {limits, listed, recordings, offered,
 * steps}.
 * - `limits`: what limits.json holds.
 * - `listed`: the list of recordings in manifest.json, as the file holds it.
 * - `recordings`: a Map from each question's id to its recording, for every recording in
 *   site/data/recordings/.
 * - `offered`: a Set of the ids that the home page's list of questions offers.
 * - `steps`: a Map from the id of each step in the home page's loop to its name there.
 *
 * Throws an Error when the home page has no list of questions or no loop, because the
 * check could then not say which entries must link to it, or how a step is named.
 */
export async function readFacts() {
  const [limits, manifest, recordings, home] = await Promise.all([
    readFile(LIMITS, "utf8").then(JSON.parse), readFile(MANIFEST, "utf8").then(JSON.parse), readRecordings(), readFile(HOME_PAGE, "utf8"),
  ]);
  const picker = home.match(/<select\b[^>]*\bdata-question-picker\b[^>]*>([\s\S]*?)<\/select>/);
  const offered = new Set([...(picker?.[1] ?? "").matchAll(/<option\b[^>]*\bvalue="([^"]*)"/g)].map(option => option[1]));
  if (!offered.size) throw new Error("site/index.html offers no question in a list marked data-question-picker");
  const named = home.matchAll(/<li\b[^>]*\bdata-step="([^"]*)"[^>]*>\s*<a\b[^>]*>\s*<span class="step-name">([^<]*)<\/span>/g);
  const steps = new Map([...named].map(step => [step[1], step[2]]));
  if (!steps.size) throw new Error("site/index.html names no step of the loop in an element marked data-step");
  return {limits, listed: manifest.recordings, recordings, offered, steps};
}

/**
 * Compare `listed`, the list of recordings in manifest.json, with `recordings`, the Map of
 * those on disk. Returns {problems, listed}: `listed` is how many ids the list holds.
 * The list must hold each recording on disk once, and no other id.
 */
export function recordingsListed(listed, recordings) {
  if (!Array.isArray(listed)) return {problems: ["manifest.json holds no list named recordings"], listed: 0};
  const problems = [];
  for (const id of new Set(listed)) {
    if (!recordings.has(id)) problems.push(`manifest.json lists ${id}, and site/data/recordings/ holds no recording of it`);
    if (listed.filter(other => other === id).length > 1) problems.push(`manifest.json lists ${id} more than once`);
  }
  for (const id of recordings.keys()) {
    if (!listed.includes(id)) problems.push(`site/data/recordings/ holds a recording of ${id}, and manifest.json doesn't list it`);
  }
  return {problems, listed: listed.length};
}

/**
 * Compare part 1 of the page on show with `limits`, which is what limits.json holds.
 * Returns {problems, limits, set, coded, ceilings, sums, places, pictures, groups, terms}:
 * how many limits, rows with a setting, rows with a value that only the code sets, rows
 * with a ceiling, sums, places for a figure, pictures, groups and terms were compared.
 * - The page must have filled itself.
 * - Each group, marked data-group, holds one picture, and one box below it, marked
 *   data-limit-box. The box's heading is larger than the names of its rows.
 * - Each limit in the file has one row, marked data-limit. No row gives another limit.
 *   The row stands in the box of a group, and that group's picture shows the limit's
 *   value, or a sum worked out from it.
 * - Each row shows its name, marked data-limit-name, and its limit's value, or a sum worked
 *   out from it. It shows the value of no other limit.
 * - Beside the name, a row whose limit has a setting shows one line that starts with
 *   "Setting:", which names that setting, and one that starts with "Default:". It shows
 *   none that starts with "In the code:". A row whose limit has no setting shows one line
 *   that starts with "In the code:", and neither of the other two.
 * - A row whose limit has a ceiling shows two more lines, marked data-when-ceiling: one
 *   that starts with "Ceiling setting:", which names the ceiling's own setting, and one
 *   that starts with "Ceiling default:", which gives the ceiling's value. A row whose
 *   limit has no ceiling shows neither.
 * - Words on ceilings, marked data-ceilings-for with the limits they speak of, don't show
 *   when none of those limits has a ceiling. Each limit that has one is named by such
 *   words that show, in the box of its row. An error that they quote,
 *   marked data-ceiling-error with a limit, is the one that DeployDesk gives when that
 *   limit's setting is one above its ceiling.
 * - Part 1 holds a list of a picture's terms, marked data-terms-of with the picture's
 *   name. It stands in that picture's group, below the picture and above the box. Its
 *   label shows, at the size of the box's heading. Each item shows a term in bold, then
 *   the term's meaning.
 * - Each place marked data-limit-value shows the value of its limit, and each place marked
 *   data-limit-sum shows the sum that the file gives. That holds in a box and in a picture.
 * - No other figure shows in part 1.
 * - A place for a figure stands in a line of a row, or in a picture. A picture shows the
 *   word "default" when a setting changes a limit it gives, and doesn't when none does.
 */
export async function limitsShown(page, limits) {
  await ready(page);
  const shown = await look(page, (see, places) => {
    const part = document.querySelector("#limits");
    const top = element => element.getBoundingClientRect().top, bottom = element => element.getBoundingClientRect().bottom;
    // The size of an element's letters, in pixels, or null when the element isn't there or
    // shows nothing.
    const size = element => element && see.seen(element) ? parseFloat(getComputedStyle(element).fontSize) : null;
    const headingOf = box => box?.querySelector("h2, h3, h4, h5, h6") ?? null;
    const limitOf = place => place.dataset.limitValue || place.closest("[data-limit]")?.dataset.limit || null;
    const place = (found, name) => ({
      name, seen: see.seen(found), picture: found.closest("[data-picture]")?.dataset.picture ?? null,
      group: found.closest("[data-group]")?.dataset.group ?? null,
      row: found.closest("[data-limit]")?.dataset.limit ?? null,
      held: Boolean(found.closest("[data-picture], [data-limit] [data-when-setting]")),
    });
    const rowOf = row => {
      const group = row.closest("[data-limit-box]")?.closest("[data-group]");
      return {
        name: row.dataset.limit,
        group: group?.querySelector("[data-picture]") ? group.dataset.group : null,
        nameSize: size(row.querySelector("[data-limit-name]")),
        lines: [...row.querySelectorAll("[data-when-setting]")].map(see.seen).filter(Boolean),
        settings: [...row.querySelectorAll("[data-limit-setting]")].map(see.seen).filter(Boolean),
        ceilingLines: [...row.querySelectorAll("[data-when-ceiling]")].map(see.seen).filter(Boolean),
        ceilingSettings: [...row.querySelectorAll("[data-when-ceiling] [data-ceiling-setting]")].map(see.seen).filter(Boolean),
        ceilingValues: [...row.querySelectorAll("[data-when-ceiling] [data-ceiling-value]")].map(see.seen).filter(Boolean),
      };
    };
    const groupOf = group => {
      const pictures = [...group.querySelectorAll("[data-picture]")], boxes = [...group.querySelectorAll("[data-limit-box]")];
      return {
        name: group.dataset.group, pictures: pictures.length, boxes: boxes.length,
        below: pictures.length === 1 && boxes.length === 1 && top(boxes[0]) >= bottom(pictures[0]),
        headingSize: size(headingOf(boxes[0])),
      };
    };
    const termsOf = list => {
      const group = list.closest("[data-group]"), box = group?.querySelector("[data-limit-box]");
      const picture = [...(group?.querySelectorAll("[data-picture]") ?? [])].find(found => found.dataset.picture === list.dataset.termsOf);
      return {
        of: list.dataset.termsOf, placed: Boolean(picture),
        below: Boolean(picture) && top(list) >= bottom(picture),
        above: Boolean(box) && bottom(list) <= top(box),
        labelSize: size(headingOf(list)), headingSize: size(headingOf(box)),
        items: [...list.querySelectorAll("li")].map(item => {
          const term = item.querySelector("b"), named = term ? see.seen(term) : "", all = see.seen(item);
          return {
            seen: all, term: named,
            // why: a term is in bold when its letters are heavier than those of its meaning.
            bold: Boolean(term) && Number(getComputedStyle(term).fontWeight) > Number(getComputedStyle(item).fontWeight),
            meaning: all.startsWith(named) ? all.slice(named.length).replace(/^[\s:]+/, "") : "",
          };
        }),
      };
    };
    const gives = root => ({
      seen: see.seen(root),
      values: [...root.querySelectorAll("[data-limit-value]")].map(limitOf),
      sums: [...root.querySelectorAll("[data-limit-sum]")].map(found => found.dataset.limitSum),
    });
    return {
      state: document.querySelector("[data-source-page]")?.dataset.pageState ?? "not set",
      ceilingWords: [...part.querySelectorAll("[data-ceilings-for]")].map(words => ({
        of: words.dataset.ceilingsFor.split(" "), shows: Boolean(see.seen(words)),
        group: words.closest("[data-limit-box]")?.closest("[data-group]")?.dataset.group ?? null,
      })),
      ceilingErrors: [...part.querySelectorAll("[data-ceiling-error]")].map(found => ({of: found.dataset.ceilingError, seen: see.seen(found)})),
      // A place for a ceiling that stands in no line of a row marked data-when-ceiling.
      looseCeilings: [...part.querySelectorAll("[data-ceiling-setting], [data-ceiling-value]")].filter(found => !found.closest("[data-limit] [data-when-ceiling]")).length,
      values: [...part.querySelectorAll("[data-limit-value]")].map(found => place(found, limitOf(found))),
      sums: [...part.querySelectorAll("[data-limit-sum]")].map(found => place(found, found.dataset.limitSum)),
      rows: [...part.querySelectorAll("[data-limit]")].map(rowOf),
      groups: [...part.querySelectorAll("[data-group]")].map(groupOf),
      terms: [...part.querySelectorAll("[data-terms-of]")].map(termsOf),
      pictures: [...part.querySelectorAll("[data-picture]")].map(picture => ({name: picture.dataset.picture, ...gives(picture)})),
      loose: see.loose(part, places),
    };
  }, LIMIT_PLACES);
  if (shown.state !== "ready") {
    return {
      problems: [`The page didn't fill itself: its state is "${shown.state}"`],
      limits: 0, set: 0, coded: 0, ceilings: 0, sums: 0, places: 0, pictures: 0, groups: 0, terms: 0,
    };
  }

  const problems = [];
  const where = place => place.picture ? `the picture "${place.picture}"` : "a box";
  // The limits that a sum is worked out from.
  const sources = sum => SUMS.find(([name]) => name === sum)?.[1] ?? [];
  const pixels = size => `${Math.round(size * 10) / 10} px`;
  for (const place of shown.values) {
    if (!place.name) {
      problems.push(`A place for a limit's value in ${where(place)} names no limit`);
    } else if (!Object.hasOwn(limits, place.name)) {
      problems.push(`A place in ${where(place)} gives a limit that limits.json doesn't hold: ${place.name}`);
    } else if (place.seen !== NUMBER.format(limits[place.name].value)) {
      problems.push(`${place.name}: its value in ${where(place)} shows ${quoted(place.seen)}. In limits.json: "${NUMBER.format(limits[place.name].value)}"`);
    }
  }
  for (const [name, , sum] of SUMS) {
    const found = shown.sums.filter(place => place.name === name);
    if (!found.length) problems.push(`The page marks no place for the sum ${name}`);
    for (const place of found) {
      if (place.seen !== NUMBER.format(sum(limits))) {
        problems.push(`The sum ${name} in ${where(place)} shows ${quoted(place.seen)}. From limits.json: "${NUMBER.format(sum(limits))}"`);
      }
    }
  }
  for (const place of shown.sums) {
    if (!SUMS.some(([name]) => name === place.name)) problems.push(`The page marks a sum that this check can't work out: ${place.name}`);
  }
  for (const place of [...shown.values, ...shown.sums]) {
    if (!place.held) problems.push(`${place.name}: a place for a figure stands in no picture and in no line of a row, so nothing holds it to "default"`);
  }
  if (shown.loose.length) {
    problems.push(`Figures that show in part 1 outside the places for a limit: ${shown.loose.length}. The first: ${shown.loose.slice(0, 5).join(", ")}`);
  }

  for (const group of shown.groups) {
    if (group.pictures !== 1) problems.push(`The group "${group.name}" holds ${group.pictures} pictures, marked data-picture. It needs one`);
    if (group.boxes !== 1) {
      problems.push(`The group "${group.name}" holds ${group.boxes} boxes, marked data-limit-box. It needs one`);
      continue;
    }
    if (group.pictures === 1 && !group.below) problems.push(`The group "${group.name}": its box doesn't stand below its picture`);
    const names = shown.rows.filter(row => row.group === group.name && row.nameSize !== null).map(row => row.nameSize);
    if (group.headingSize === null) {
      problems.push(`The box of the group "${group.name}" shows no heading`);
    } else if (names.length && group.headingSize <= Math.max(...names)) {
      problems.push(`The box of the group "${group.name}": its heading is ${pixels(group.headingSize)}, and the largest name of a row in it is ${pixels(Math.max(...names))}. The heading must be the larger`);
    }
  }
  for (const name of Object.keys(limits)) {
    const rows = shown.rows.filter(row => row.name === name).length;
    if (rows !== 1) problems.push(`limits.json holds the limit ${name}, and the page has ${rows || "no"} ${rows > 1 ? "rows" : "row"} for it`);
  }
  for (const row of shown.rows) {
    const limit = Object.hasOwn(limits, row.name) ? limits[row.name] : null;
    if (!limit) {
      problems.push(`A row gives a limit that limits.json doesn't hold: ${row.name}`);
      continue;
    }
    // A place shows this row's limit when it gives the limit's value, or a sum worked out
    // from it.
    const shows = place => place.seen && (shown.values.includes(place) ? place.name === row.name : sources(place.name).includes(row.name));
    const figures = [...shown.values, ...shown.sums];
    if (row.group === null) {
      problems.push(`${row.name}: its row stands in no box, marked data-limit-box, of a group that holds a picture`);
    } else if (!figures.some(place => place.group === row.group && place.picture && shows(place))) {
      problems.push(`${row.name}: the picture of its group, "${row.group}", shows neither its value nor a sum worked out from it`);
    }
    if (row.nameSize === null) problems.push(`${row.name}: its row shows no name, marked data-limit-name`);
    const inRow = figures.filter(place => place.row === row.name);
    if (!inRow.some(shows)) problems.push(`${row.name}: its row shows neither its value nor a sum worked out from it`);
    for (const place of inRow) {
      const other = shown.values.includes(place) ? place.name !== row.name : !sources(place.name).includes(row.name);
      if (other) problems.push(`${row.name}: its row gives a figure of another limit: ${place.name}`);
    }

    const named = row.settings.length ? row.settings.join(", ") : null;
    if (named !== limit.setting) problems.push(`${row.name}: the setting in its row: ${quoted(named)}. In limits.json: ${quoted(limit.setting)}`);
    const settable = limit.setting !== null;
    for (const [label, wanted] of [[SETTING_LABEL, settable], [DEFAULT_LABEL, settable], [CODE_LABEL, !settable]]) {
      const lines = row.lines.filter(line => line.startsWith(label)).length;
      if (lines !== Number(wanted)) {
        problems.push(`${row.name}: lines in its row that start "${label}": ${lines}. ${settable ? "A setting changes" : "No setting changes"} its limit, so ${wanted ? "one" : "none"} must show`);
      }
    }
    const unlabelled = row.lines.filter(line => ![SETTING_LABEL, DEFAULT_LABEL, CODE_LABEL].some(label => line.startsWith(label)));
    if (unlabelled.length) problems.push(`${row.name}: a line in its row starts with none of "${SETTING_LABEL}", "${DEFAULT_LABEL}" and "${CODE_LABEL}": ${quoted(unlabelled[0])}`);

    // The two lines for a ceiling.
    const ceiling = limit.ceiling ?? null;
    for (const label of [CEILING_SETTING_LABEL, CEILING_DEFAULT_LABEL]) {
      const lines = row.ceilingLines.filter(line => line.startsWith(label)).length;
      if (lines !== Number(ceiling !== null)) {
        problems.push(`${row.name}: lines in its row that start "${label}": ${lines}. ${ceiling ? "Its setting has a ceiling" : "Its setting has no ceiling"} in limits.json, so ${ceiling ? "one" : "none"} must show`);
      }
    }
    const stray = row.ceilingLines.filter(line => ![CEILING_SETTING_LABEL, CEILING_DEFAULT_LABEL].some(label => line.startsWith(label)));
    if (stray.length) problems.push(`${row.name}: a line for a ceiling in its row starts with neither "${CEILING_SETTING_LABEL}" nor "${CEILING_DEFAULT_LABEL}": ${quoted(stray[0])}`);
    const ceilingNamed = row.ceilingSettings.length ? row.ceilingSettings.join(", ") : null;
    if (ceilingNamed !== (ceiling?.setting ?? null)) problems.push(`${row.name}: the ceiling's setting in its row: ${quoted(ceilingNamed)}. In limits.json: ${quoted(ceiling?.setting ?? null)}`);
    const ceilingValue = row.ceilingValues.length ? row.ceilingValues.join(", ") : null;
    const wantedValue = ceiling ? NUMBER.format(ceiling.value) : null;
    if (ceilingValue !== wantedValue) problems.push(`${row.name}: the ceiling's default in its row: ${quoted(ceilingValue)}. In limits.json: ${quoted(wantedValue)}`);
  }
  if (shown.looseCeilings) problems.push(`Places for a ceiling that stand in no line of a row, marked data-when-ceiling: ${shown.looseCeilings}`);
  for (const words of shown.ceilingWords) {
    const unknown = words.of.filter(name => !Object.hasOwn(limits, name));
    if (unknown.length) {
      problems.push(`Words on ceilings name a limit that limits.json doesn't hold: ${unknown.join(", ")}`);
      continue;
    }
    if (!words.of.some(name => limits[name].ceiling) && words.shows) {
      problems.push(`The words on the ceilings of ${words.of.join(", ")} show, and limits.json gives none of them a ceiling`);
    }
  }
  // why: the page takes its words on ceilings away when no limit they name has one. So the
  // check asks for them from the file's side: each limit with a ceiling needs such words
  // in the box of its row.
  for (const row of shown.rows) {
    if (!limits[row.name]?.ceiling || row.group === null) continue;
    if (!shown.ceilingWords.some(words => words.shows && words.group === row.group && words.of.includes(row.name))) {
      problems.push(`${row.name}: the box of its row shows no words on ceilings that name it, marked data-ceilings-for. In limits.json its setting has a ceiling`);
    }
  }
  for (const error of shown.ceilingErrors) {
    const limit = Object.hasOwn(limits, error.of) ? limits[error.of] : null;
    const wanted = limit?.setting ? limit.ceiling?.error : null;
    if (!wanted) {
      if (error.seen) problems.push(`The page quotes an error for the ceiling of ${error.of}, and limits.json gives it no error: ${quoted(error.seen)}`);
    } else if (error.seen !== wanted) {
      problems.push(`${error.of}: the error quoted for a setting above its ceiling: ${quoted(error.seen)}. From limits.json: "${wanted}"`);
    }
  }

  if (!shown.terms.length) problems.push("Part 1 holds no list of a picture's terms, marked data-terms-of");
  for (const list of shown.terms) {
    const terms = `The terms of the picture "${list.of}"`;
    if (!list.placed) problems.push(`${terms} stand in no group that holds that picture`);
    else if (!list.below) problems.push(`${terms} don't stand below that picture`);
    if (list.placed && !list.above) problems.push(`${terms} don't stand above the box of their group`);
    if (list.labelSize === null) {
      problems.push(`${terms} show no label`);
    } else if (list.headingSize !== null && Math.abs(list.labelSize - list.headingSize) > SIZE_SLACK_PX) {
      problems.push(`${terms}: their label is ${pixels(list.labelSize)}, and the heading of the box under them is ${pixels(list.headingSize)}. The two must be the same size`);
    }
    if (!list.items.length) problems.push(`${terms} hold no term`);
    for (const item of list.items) {
      if (!item.term || !item.bold) problems.push(`${terms}: an item shows no term in bold: ${quoted(item.seen)}`);
      else if (!item.meaning) problems.push(`${terms}: the term "${item.term}" shows no meaning after it`);
    }
  }

  // A picture gives the limit of each value in it, and the limits that each of its sums
  // comes from.
  for (const picture of shown.pictures) {
    const what = `The picture "${picture.name}"`;
    const settable = [...picture.values, ...picture.sums.flatMap(sources)].some(name => (limits[name]?.setting ?? null) !== null);
    if (!picture.values.length && !picture.sums.length) problems.push(`${what} gives no limit`);
    else if (settable && !picture.seen.includes("default")) problems.push(`${what} lacks "default", and a setting changes a limit it gives`);
    else if (!settable && picture.seen.includes("default")) problems.push(`${what} says "default", and no setting changes a limit it gives`);
  }
  const starting = label => shown.rows.filter(row => row.lines.some(line => line.startsWith(label))).length;
  return {
    problems, limits: Object.keys(limits).length, set: starting(SETTING_LABEL), coded: starting(CODE_LABEL),
    ceilings: shown.rows.filter(row => row.ceilingLines.length).length, sums: SUMS.length,
    places: shown.values.length + shown.sums.length, pictures: shown.pictures.length, groups: shown.groups.length,
    terms: shown.terms.reduce((sum, list) => sum + list.items.length, 0),
  };
}

/**
 * Compare how the two pictures of part 1 are drawn with `limits`, which is what
 * limits.json holds, and `steps`, the names in the home page's loop. Returns {problems,
 * parts, examples, steps}: how many parts of the line, examples of a call and names of
 * steps were compared.
 * - The page must have filled itself.
 * - The line marked data-line holds one part marked "open", then one marked "wait" for
 *   each try of a model call: its first try and each retry.
 * - Each part starts and ends where limits.json puts it, as a share of the line: a wait
 *   takes the share that one wait has of a question's time.
 * - The key's words for a retry, marked data-when-retries, show once when a model call
 *   gets a retry, and don't show when it gets none.
 * - The picture shows an example of a call, marked data-lane. Each holds a time check that
 *   shows, marked data-time-check, then a call that starts, marked data-call, or a call
 *   that can't, marked data-no-call. Before a call that starts, the time check's middle
 *   lies in the part of the line where a call may start. Before a call that can't, it
 *   lies in the waits. So when limits.json leaves that first part no width, no call that
 *   starts may show.
 * - Each step that a picture names, marked data-names-step, shows the name that the home
 *   page's loop gives the step with that id. A name in words that only a screen reader
 *   reads, in an element with the class visually-hidden, is held to the same name.
 */
export async function picturesDrawn(page, limits, steps) {
  await ready(page);
  const shown = await look(page, see => {
    const edges = element => {
      const box = element.getBoundingClientRect();
      return {left: box.left, right: box.right};
    };
    const line = document.querySelector("[data-line]");
    return {
      state: document.querySelector("[data-source-page]")?.dataset.pageState ?? "not set",
      line: line && edges(line),
      parts: [...(line?.querySelectorAll("[data-line-part]") ?? [])].map(part => ({kind: part.dataset.linePart, ...edges(part)})),
      retryWords: [...document.querySelectorAll("[data-when-retries]")].filter(words => see.seen(words)).length,
      // why: a time check and a call are shapes with no words, so one shows when the
      // browser lays it out with a box.
      lanes: [...document.querySelectorAll("[data-picture] [data-lane]")].map(lane => {
        const drawn = mark => [...lane.querySelectorAll(mark)]
          .filter(shape => shape.checkVisibility({opacityProperty: true, visibilityProperty: true})).map(edges)
          .filter(box => box.right > box.left);
        const [check] = drawn("[data-time-check]");
        return {name: lane.dataset.lane, check: check ? (check.left + check.right) / 2 : null, calls: drawn("[data-call]").length, refused: drawn("[data-no-call]").length};
      }),
      named: [...document.querySelectorAll("[data-picture] [data-names-step]")].map(step => {
        const spoken = Boolean(step.closest(".visually-hidden"));
        return {id: step.dataset.namesStep, spoken, name: spoken ? step.textContent.replace(/\s+/g, " ").trim() : see.seen(step)};
      }),
    };
  });
  if (shown.state !== "ready") return {problems: [`The page didn't fill itself: its state is "${shown.state}"`], parts: 0, examples: 0, steps: 0};

  const problems = [];
  const whole = limits.request_deadline_seconds.value, wait = limits.llm_timeout_seconds.value;
  const retries = limits.llm_max_retries.value;
  // Each part that the line must hold: its kind, and the seconds it starts and ends at.
  const wanted = [["open", 0, whole - wait * (retries + 1)]];
  for (let attempt = retries; attempt >= 0; attempt -= 1) wanted.push(["wait", whole - wait * (attempt + 1), whole - wait * attempt]);
  const length = shown.line ? shown.line.right - shown.line.left : 0;
  const kinds = list => list.map(part => part.kind ?? part[0]).join(", ") || "none";
  if (length <= 0) {
    problems.push("The line of the time limits doesn't show");
  } else if (kinds(shown.parts) !== kinds(wanted)) {
    problems.push(`The line's parts on the page: ${kinds(shown.parts)}. From limits.json: ${kinds(wanted)}`);
  } else {
    const share = seconds => `${(100 * seconds / whole).toFixed(1)}%`;
    const drawn = pixels => `${(100 * (pixels - shown.line.left) / length).toFixed(1)}%`;
    shown.parts.forEach((part, index) => {
      const [kind, from, to] = wanted[index];
      const place = seconds => shown.line.left + length * seconds / whole;
      if (Math.abs(part.left - place(from)) > LINE_SLACK_PX || Math.abs(part.right - place(to)) > LINE_SLACK_PX) {
        problems.push(`The line's part ${index + 1}, ${kind}: drawn from ${drawn(part.left)} to ${drawn(part.right)} of the line. From limits.json: from ${share(from)} to ${share(to)}`);
      }
    });
  }
  if (shown.retryWords !== (retries > 0 ? 1 : 0)) {
    problems.push(`The key's lines for a retry that show: ${shown.retryWords}. Retries for each model call, in limits.json: ${retries}`);
  }
  // The examples of a call. `open` is the seconds in which a call may start.
  // why: DeployDesk starts a call only while the waits of one whole call still fit before
  // the question's time ends. `generate` in src/deploydesk/request_calls.py holds the test.
  const open = whole - wait * (retries + 1);
  if (!shown.lanes.length) problems.push("The picture of the time limits shows no example of a call, marked data-lane");
  for (const lane of shown.lanes) {
    const what = `The example "${lane.name}"`;
    if (lane.calls + lane.refused !== 1) {
      problems.push(`${what} shows ${lane.calls} calls that start and ${lane.refused} that can't. It needs one of the two`);
    } else if (lane.check === null || length <= 0) {
      problems.push(`${what} shows no time check, marked data-time-check`);
    } else {
      const at = whole * (lane.check - shown.line.left) / length, slack = whole * LINE_SLACK_PX / length;
      const second = seconds => `${seconds.toFixed(1)} s`;
      if (lane.calls && open <= 0) {
        problems.push(`${what} shows a call that starts. In limits.json a question's time equals what one call may need, so the line has no part where a call may start`);
      } else if (lane.calls && at > open + slack) {
        problems.push(`${what} shows a call that starts after a time check at ${second(at)}. From limits.json: a call may start up to ${second(open)}`);
      } else if (lane.refused && at < open - slack) {
        problems.push(`${what} shows a call that can't start after a time check at ${second(at)}. From limits.json: a call may start up to ${second(open)}`);
      }
    }
  }
  if (!shown.named.length) problems.push("The pictures name no step in an element marked data-names-step");
  for (const step of shown.named) {
    if (!steps.has(step.id)) problems.push(`A picture names a step that the home page's loop doesn't have: ${step.id}`);
    else if (step.name !== steps.get(step.id)) {
      problems.push(`A picture names the step ${step.id} ${quoted(step.name)}${step.spoken ? ", in words that only a screen reader reads" : ""}. The home page's loop names it "${steps.get(step.id)}"`);
    }
  }
  return {problems, parts: shown.parts.length, examples: shown.lanes.length, steps: shown.named.length};
}

/**
 * Measure the loops of the picture of the repetition limits on the page on show, with its
 * text `times` as large as the default. Returns {problems, loops, measured}: how many
 * loops the picture holds, and how many of their words and ways out were measured.
 * - The page must have filled itself.
 * - The picture holds a loop. Each loop is one element marked data-loop, and no arrow or
 *   words of a loop stand outside one.
 * - Each loop holds an arrow that shows, marked data-loop-arrow, and words that show,
 *   marked data-loop-words.
 * - The words touch the arrow: they stand no farther from its nearest part than the room
 *   between two lines of the words. Each way out of a loop, marked data-loop-exit, touches
 *   the arrow too: its words, or the sign of the step it leads to.
 * - A way out holds an arrow of its own that shows, marked data-exit-arrow, and the sign of
 *   a step, marked data-names-step. The two stand on one row: the arrow's middle lies
 *   between the sign's top and its bottom.
 * - A way out's sign is as wide as its name needs: no narrower than the sign would be with
 *   its longest word on a line of its own.
 * - The page doesn't scroll sideways, by browser.mjs's check of that.
 */
export async function loopsTouch(page, times = 1) {
  await ready(page);
  // why: the site counts every size of text from the size of the page's root, and no rule
  // of its stylesheets tests the screen's width. So a root that is twice as large lays the
  // page out as a browser does whose default text size is doubled. The content security
  // policy lets a script set this property, where it blocks a style attribute.
  if (times !== 1) {
    await page.evaluate(times => document.documentElement.style.setProperty("font-size", `${times * 100}%`), times);
    await ready(page);
  }
  const shown = await look(page, see => {
    const edges = element => {
      const box = element.getBoundingClientRect();
      return {left: box.left, top: box.top, right: box.right, bottom: box.bottom};
    };
    // How far apart two boxes are: 0 when they meet or overlap.
    const apart = (first, second) => Math.hypot(
      Math.max(0, first.left - second.right, second.left - first.right), Math.max(0, first.top - second.bottom, second.top - first.bottom));
    const picture = document.querySelector("[data-picture] [data-loop]")?.closest("[data-picture]");
    const marked = [...(picture?.querySelectorAll("[data-loop-arrow], [data-loop-words], [data-loop-exit]") ?? [])];
    return {
      state: document.querySelector("[data-source-page]")?.dataset.pageState ?? "not set",
      strays: marked.filter(part => !part.closest("[data-loop]")).length,
      loops: [...(picture?.querySelectorAll("[data-loop]") ?? [])].map(loop => {
        // why: each part of an arrow is a block of ink of its own, so the arrow's boxes are
        // where its ink lies. The element around them may have no box.
        const arrow = [...loop.querySelectorAll("[data-loop-arrow], [data-loop-arrow] *")]
          .filter(part => part.checkVisibility({opacityProperty: true, visibilityProperty: true})).map(edges)
          .filter(box => box.right > box.left && box.bottom > box.top);
        const piece = (words, kind) => {
          const css = getComputedStyle(words);
          const named = kind === "way out" ? [...words.querySelectorAll("[data-names-step]")].filter(sign => see.seen(sign)) : [];
          const signs = named.map(edges);
          // why: a sign may be set narrower than its content, and a row that is too short
          // for the arrow and the sign then squeezes the sign. Its name still shows, but
          // it reaches into the sign's padding. A copy of the sign that takes the least
          // width its content allows shows how wide the sign must be.
          const squeezed = named.map(sign => {
            const copy = sign.cloneNode(true);
            for (const [property, value] of [["position", "absolute"], ["visibility", "hidden"], ["inline-size", "min-content"]]) {
              copy.style.setProperty(property, value);
            }
            sign.after(copy);
            const short = copy.getBoundingClientRect().width - sign.getBoundingClientRect().width;
            copy.remove();
            return {name: sign.textContent.replace(/\s+/g, " ").trim(), short};
          }).filter(sign => sign.short > 0.5);
          // A way out's own arrows: an arrow has no words, so it shows when it has a box.
          const points = kind === "way out" ? [...words.querySelectorAll("[data-exit-arrow]")]
            .filter(part => part.checkVisibility({opacityProperty: true, visibilityProperty: true})).map(edges)
            .filter(box => box.right > box.left && box.bottom > box.top) : [];
          const boxes = [...see.boxes(words), ...signs];
          return {
            kind, seen: see.seen(words), signs: signs.length, points: points.length, squeezed,
            parted: points.filter(point => !signs.some(sign => (point.top + point.bottom) / 2 >= sign.top && (point.top + point.bottom) / 2 <= sign.bottom)).length,
            gap: boxes.length && arrow.length ? Math.min(...boxes.flatMap(box => arrow.map(part => apart(box, part)))) : null,
            // why: the largest gap that still counts as touching is the room between two
            // lines of the words: their line height less the size of their letters. Words
            // that stand no farther from the arrow than from their own next line read as
            // one with it, and words that stand farther read as a paragraph of their own.
            // Counted from the words' own size, the gap grows when the text is enlarged.
            allowed: parseFloat(css.lineHeight) - parseFloat(css.fontSize),
          };
        };
        return {
          name: loop.dataset.loop, arrow: arrow.length,
          pieces: [
            ...[...loop.querySelectorAll("[data-loop-words]")].map(words => piece(words, "words")),
            ...[...loop.querySelectorAll("[data-loop-exit]")].map(words => piece(words, "way out")),
          ],
        };
      }),
    };
  });
  if (shown.state !== "ready") return {problems: [`The page didn't fill itself: its state is "${shown.state}"`], loops: 0, measured: 0};

  const problems = [];
  if (!shown.loops.length) problems.push("The picture of the repetition limits holds no loop, marked data-loop");
  if (shown.strays) problems.push(`Arrows and words of a loop that stand in no element marked data-loop: ${shown.strays}`);
  let measured = 0;
  for (const loop of shown.loops) {
    if (!loop.arrow) problems.push(`The loop "${loop.name}" holds no arrow that shows, marked data-loop-arrow`);
    if (!loop.pieces.some(piece => piece.kind === "words")) problems.push(`The loop "${loop.name}" holds no words, marked data-loop-words`);
    for (const piece of loop.pieces) {
      const [stand, touch] = piece.kind === "words" ? ["stand", "They touch"] : ["stands", "It touches"];
      if (!piece.seen) {
        problems.push(`The loop "${loop.name}": its ${piece.kind} ${piece.kind === "words" ? "don't" : "doesn't"} show`);
      } else if (Number.isNaN(piece.allowed)) {
        problems.push(`The loop "${loop.name}": its ${piece.kind} ${piece.kind === "words" ? "have" : "has"} no line height that the check can read`);
      } else if (piece.gap !== null) {
        measured += 1;
        if (piece.gap > piece.allowed) {
          problems.push(`The loop "${loop.name}": its ${piece.kind} ${stand} ${piece.gap.toFixed(1)} px from its arrow. ${touch} it at ${piece.allowed.toFixed(1)} px or nearer: "${piece.seen}"`);
        }
      }
      if (piece.kind !== "way out") continue;
      if (!piece.signs) problems.push(`The loop "${loop.name}": its way out names no step that shows, marked data-names-step`);
      if (!piece.points) problems.push(`The loop "${loop.name}": its way out holds no arrow that shows, marked data-exit-arrow`);
      else if (piece.signs && piece.parted) problems.push(`The loop "${loop.name}": its way out's arrow and its sign stand on different rows: "${piece.seen}"`);
      for (const sign of piece.squeezed) {
        problems.push(`The loop "${loop.name}": the sign "${sign.name}" of its way out is ${sign.short.toFixed(1)} px narrower than its name needs`);
      }
    }
  }
  problems.push(...await layout(page));
  return {problems, loops: shown.loops.length, measured};
}

/**
 * Read a date and two prices out of words that a visitor sees. Returns {date, input,
 * output}, or null when the words don't hold one date and two amounts in dollars, the
 * first followed by the word "in" and the second by the word "out".
 * why: the check reads a line of prices by this rule of its own. Read with the site's
 * words for a line, it would pass any figure that those words were given.
 */
function pricesIn(text) {
  const dates = text.match(/\b\d{4}-\d{2}-\d{2}\b/g) ?? [];
  const amounts = [...text.matchAll(/\$(\d[\d,]*(?:\.\d+)?)([^$]*)/g)];
  if (dates.length !== 1 || amounts.length !== 2) return null;
  const [input, output] = amounts;
  if (!/\bin\b/.test(input[2]) || !/\bout\b/.test(output[2])) return null;
  const dollars = amount => Number(amount[1].replaceAll(",", ""));
  return {date: dates[0], input: dollars(input), output: dollars(output)};
}

/**
 * Read one line of an entry's prices, as a visitor sees it. Returns {role, model, date,
 * input, output}, or null when the line doesn't read as a role, a colon, a model's name,
 * then words that `pricesIn` can read.
 */
function priceLine(line) {
  const [, role, model, rest] = line.match(/^(.+?): (\S+) (.*)$/) ?? [];
  const prices = rest ? pricesIn(rest) : null;
  return prices && {role, model, ...prices};
}

/**
 * Return what the entry of one recording must show: {question, date, model, reviewModel,
 * calls, time, cost, millionths, prices}.
 * - `reviewModel` is null for a recording made with answer review off.
 * - `calls` holds the model calls for each purpose, as text.
 * - `time` is each step's finish less its start, added up, in the home page's words. A
 *   total of 0 reads "under 1 ms each".
 * - `cost` is the token totals of the recording's trace times its own prices, as the page
 *   shows a cost. `millionths` is the same cost in millionths of a dollar, or null when it
 *   can't be known.
 * - `prices` holds one {role, model, date, input, output} for each of ROLES that the
 *   recording called a model in and keeps prices for.
 */
function wantedEntry(recording) {
  const {header, events, trace} = recording;
  const date = header.run_at.slice(0, 10);
  const started = new Map();
  let tookMs = 0;
  for (const event of events) {
    const visit = `${event.step} ${event.pass}`;
    if (event.event === "step_started") started.set(visit, event.at);
    else if (event.event === "step_finished") tookMs += event.at - started.get(visit);
  }
  const prices = [];
  let millionths = 0;
  for (const role of ROLES) {
    const totals = role.purposes.map(purpose => trace.model_calls[purpose]);
    if (!totals.some(total => total.application_calls)) continue;
    const held = role.prices(header);
    if (held) prices.push({role: role.name, model: role.model(header), date, input: held.input, output: held.output});
    if (!held || totals.some(total => total.unknown_usage_calls)) {
      millionths = null;
    } else if (millionths !== null) {
      millionths += totals.reduce((sum, total) => sum + total.input_tokens * held.input + total.output_tokens * held.output, 0);
    }
  }
  return {
    question: recording.question.question,
    date,
    model: header.answer_model.name,
    reviewModel: header.review_on ? header.review_model : null,
    calls: Object.fromEntries(PURPOSES.map(purpose => [purpose, NUMBER.format(trace.model_calls[purpose].application_calls)])),
    // why: a recording counts each step's time in whole milliseconds, rounded down. So a
    // total of 0 says only that each step took under 1 ms.
    time: tookMs === 0 ? WORDS.underOneMsEach : WORDS.ms(tookMs),
    cost: millionths === null ? WORDS.costUnknown : millionths === 0 ? "$0" : `$${(millionths / TOKENS_PER_PRICE).toFixed(6)}`,
    millionths,
    prices,
  };
}

/**
 * Return the prices that recordings made with answer review on differ on, from disk: one
 * {model, prices} for each answer-review model that two recordings priced differently, in
 * the order of the models' names. Each of `prices` is a {date, input, output}, and they
 * stand in the order of their dates.
 */
function wantedDifferences(recordings) {
  const byModel = new Map();
  for (const {header} of recordings.values()) {
    if (!header.review_on || !header.review_prices) continue;
    const held = byModel.get(header.review_model) ?? new Map();
    const price = {date: header.run_at.slice(0, 10), input: header.review_prices.input, output: header.review_prices.output};
    byModel.set(header.review_model, held.set(JSON.stringify(price), price));
  }
  return [...byModel]
    .filter(([, held]) => new Set([...held.values()].map(price => `${price.input} ${price.output}`)).size > 1)
    .map(([model, held]) => ({model, prices: [...held.values()].sort((first, second) => first.date.localeCompare(second.date))}))
    .sort((first, second) => first.model.localeCompare(second.model));
}

/**
 * Compare part 2 of the page on show with `recordings`, the Map of the recordings on disk,
 * and `offered`, the ids that the home page offers. Returns {problems, entries, offered,
 * prices, differences}: how many entries were compared, how many of them must link to the
 * home page, how many lines of prices they must show, and how many models the recordings
 * priced differently.
 * - The page must have filled itself.
 * - Each recording has one entry, and each entry has a recording.
 * - Each entry shows what `wantedEntry` returns for its recording. Each of its lines of
 *   prices reads, by `priceLine`, as one of the recording's roles with its model, its date
 *   and its two prices.
 * - An entry of a question that the home page offers links to the home page at the
 *   question's own address, and each of its links leads there and shows. Any other entry
 *   holds no link.
 * - The entries stand from the cheapest to the most expensive, with a cost that isn't
 *   known last.
 * - The prices that recordings differ on are those `wantedDifferences` returns.
 * - No other figure shows in part 2.
 */
export async function entriesShown(page, recordings, offered) {
  await ready(page);
  const shown = await look(page, (see, places) => {
    const part = document.querySelector("#recordings");
    const textIn = (root, mark) => {
      const place = root.querySelector(mark);
      return place ? see.seen(place) : null;
    };
    return {
      state: document.querySelector("[data-source-page]")?.dataset.pageState ?? "not set",
      entries: [...part.querySelectorAll("[data-entries] > [data-recording]")].map(item => ({
        id: item.dataset.recording,
        question: textIn(item, "[data-entry-question]"),
        date: textIn(item, "[data-run-date]"),
        model: textIn(item, "[data-run-model]"),
        reviewModel: textIn(item, "[data-run-review-model]"),
        calls: Object.fromEntries([...item.querySelectorAll("[data-entry-calls]")].map(place => [place.dataset.entryCalls, see.seen(place)])),
        time: textIn(item, "[data-run-time]"),
        cost: textIn(item, "[data-run-cost]"),
        prices: [...item.querySelectorAll("[data-entry-prices] > li")].map(see.seen),
        links: [...item.querySelectorAll("a")].map(link => ({href: link.getAttribute("href"), shows: see.seen(link) !== ""})),
      })),
      differences: [...part.querySelectorAll("[data-price-difference]")].map(block => ({
        model: textIn(block, "[data-field=\"model\"]"),
        prices: [...block.querySelectorAll("[data-difference-prices] > li")].map(see.seen),
      })),
      loose: see.loose(part, places),
    };
  }, ENTRY_PLACES);
  if (shown.state !== "ready") {
    return {problems: [`The page didn't fill itself: its state is "${shown.state}"`], entries: 0, offered: 0, prices: 0, differences: 0};
  }

  const problems = [];
  const ids = shown.entries.map(entry => entry.id);
  for (const id of recordings.keys()) {
    if (!ids.includes(id)) problems.push(`No entry for the recording of ${id}`);
  }
  for (const id of new Set(ids)) {
    if (!recordings.has(id)) problems.push(`An entry for ${id}, which has no recording in site/data/recordings/`);
    if (ids.filter(other => other === id).length > 1) problems.push(`More than one entry for ${id}`);
  }
  const costs = [];
  let linked = 0, priced = 0;
  for (const entry of shown.entries) {
    if (!recordings.has(entry.id)) continue;
    const wanted = wantedEntry(recordings.get(entry.id));
    const compare = (name, on, held) => {
      if (on !== held) problems.push(`${entry.id}: ${name} on the page: ${quoted(on)}. From the recording: ${quoted(held)}`);
    };
    compare("the question", entry.question, wanted.question);
    compare("the date recorded", entry.date, wanted.date);
    compare("the answer model", entry.model, wanted.model);
    compare("the answer-review model", entry.reviewModel, wanted.reviewModel);
    for (const purpose of PURPOSES) compare(`the ${purpose} calls`, entry.calls[purpose] ?? null, wanted.calls[purpose]);
    compare("the time all steps took", entry.time, wanted.time);
    compare("the cost of all steps", entry.cost, wanted.cost);
    if (JSON.stringify(entry.prices.map(priceLine)) !== JSON.stringify(wanted.prices)) {
      problems.push(`${entry.id}: the prices on the page: ${entry.prices.map(quoted).join(" and ") || "none"}. From the recording: ${JSON.stringify(wanted.prices)}`);
    }
    const address = offered.has(entry.id) ? `/?${new URLSearchParams({question: entry.id})}` : null;
    if (address && !entry.links.some(link => link.href === address)) {
      problems.push(`${entry.id}: no link to the home page at "${address}". The home page offers this question`);
    }
    for (const link of entry.links) {
      if (link.href !== address) {
        problems.push(`${entry.id}: a link to ${quoted(link.href)}. `
          + (address ? `Its entry may link only to "${address}"` : "The home page doesn't offer this question, so its entry may hold no link"));
      } else if (!link.shows) {
        problems.push(`${entry.id}: its link to the home page doesn't show`);
      }
    }
    linked += address ? 1 : 0;
    priced += wanted.prices.length;
    costs.push(wanted.millionths ?? Number.POSITIVE_INFINITY);
  }
  if (costs.some((cost, index) => index > 0 && cost < costs[index - 1])) {
    problems.push(`The entries aren't in order, from the cheapest to the most expensive: ${ids.filter(id => recordings.has(id)).join(", ")}`);
  }
  const held = wantedDifferences(recordings);
  const on = shown.differences.map(block => ({model: block.model, prices: block.prices.map(pricesIn)}))
    .sort((first, second) => String(first.model).localeCompare(String(second.model)));
  if (JSON.stringify(on) !== JSON.stringify(held)) {
    const lines = shown.differences.map(block => `${quoted(block.model)}: ${block.prices.map(quoted).join(" and ") || "no price"}`);
    problems.push(`The prices that recordings differ on, on the page: ${lines.join("; ") || "none"}. From the recordings: ${JSON.stringify(held)}`);
  }
  if (shown.loose.length) {
    problems.push(`Figures that show in part 2 outside the places for a recording's facts: ${shown.loose.length}. The first: ${shown.loose.slice(0, 5).join(", ")}`);
  }
  return {problems, entries: shown.entries.length, offered: linked, prices: priced, differences: held.length};
}

/**
 * Read the page on show as it was served, before any script ran. Returns {problems,
 * templates, attributes}: how many templates the served page holds, and how many
 * attributes were read as words.
 * - Any digit in the words of its main region, or of a template, is a problem.
 * - So is any digit in an attribute that a reader meets, in the main region or in a
 *   template: every attribute but those in SILENT_ATTRIBUTES and those whose name starts
 *   with "data-". An attribute such as aria-label, alt or title is read.
 * why: every figure on this page comes from limits.json or a recording, and the script
 * writes it. A figure written in the page would stay when the data changed.
 */
export async function noFigureServed(page) {
  return page.evaluate(async silent => {
    const served = new DOMParser().parseFromString(await (await fetch(location.href)).text(), "text/html");
    const templates = [...served.querySelectorAll("template")];
    // why: a template's words aren't among its page's words until a script copies them.
    const roots = [served.querySelector("main"), ...templates.map(template => template.content)].filter(Boolean);
    const words = roots.flatMap(root => root.textContent.match(/\S*\d\S*/g) ?? []);
    const attributes = roots.flatMap(root => [...root.querySelectorAll("*")]).flatMap(element => [...element.attributes])
      .filter(attribute => !silent.includes(attribute.name) && !attribute.name.startsWith("data-"));
    const figured = attributes.filter(attribute => /\d/.test(attribute.value)).map(attribute => `${attribute.name}="${attribute.value}"`);
    const problems = [];
    if (words.length) problems.push(`Figures written in the words of the page as served: ${words.length}. The first: ${words.slice(0, 5).join(", ")}`);
    if (figured.length) problems.push(`Figures written in an attribute of the page as served: ${figured.length}. The first: ${figured.slice(0, 5).join(", ")}`);
    return {problems, templates: templates.length, attributes: attributes.length};
  }, SILENT_ATTRIBUTES);
}

/**
 * Check the links in the main region of the page on show. Returns {problems, links}:
 * `links` is how many links were followed.
 * - A link to the measured result of answer review, at MEASURED, must show in part 2.
 * - prompt-loop.mjs's link check follows every link: each must open a page, and one that
 *   names a place must bring that place into view.
 */
export async function linksOut(page) {
  await ready(page);
  const measured = await look(page, (see, address) =>
    [...document.querySelectorAll("#recordings a")].some(link => link.getAttribute("href") === address && see.seen(link) !== ""), MEASURED);
  const followed = await links(page);
  return {
    problems: [...measured ? [] : [`No link to the measured result of answer review shows in part 2: ${MEASURED}`], ...followed.problems],
    links: followed.links,
  };
}

/**
 * Find the link to this page on the page on show, at the place that `way` names, and
 * follow it. `way` is one of WAYS_IN. Returns {problems}.
 * - A link to this page must show inside the element that `way.within` names, within three
 *   seconds.
 * - It must stand below the element that `way.under` names, when the way has one. When the
 *   way says `last`, no words may show after it.
 * - Its address must open a page. When it names a place, that place must show, with its
 *   top in view, below the menu.
 */
export async function leadsHere(page, way) {
  const from = new URL(page.url()).pathname;
  const link = await page.waitForSelector(`${way.within} a[href^="${ADDRESS}"]`, {visible: true, timeout: LINK_WAIT_MS}).catch(() => null);
  if (!link) return {problems: [`No link to the page "Limits and cost" shows ${way.where} on ${from}`]};
  const misplaced = await look(page, (see, way, address) => {
    const place = document.querySelector(way.within), found = place.querySelector(`a[href^="${address}"]`);
    if (way.under) {
      const above = place.querySelector(way.under);
      return !above || found.getBoundingClientRect().top < above.getBoundingClientRect().bottom - 1;
    }
    return Boolean(way.last) && !found.contains(see.last(place));
  }, way, ADDRESS);
  if (misplaced) return {problems: [`The link to the page "Limits and cost" on ${from} doesn't stand ${way.where}`]};

  const href = await link.evaluate(anchor => anchor.getAttribute("href"));
  const url = new URL(href, page.url());
  const response = await page.goto(url.href, {waitUntil: "load"});
  if (!response || response.status() >= 400) {
    return {problems: [`The link on ${from} opens no page: ${href} (HTTP ${response?.status() ?? "no response"})`]};
  }
  if (!url.hash) return {problems: []};
  await ready(page);
  const found = await page.evaluate(id => {
    const target = document.getElementById(id);
    return target && {
      shows: target.getClientRects().length > 0 && getComputedStyle(target).visibility !== "hidden",
      top: Math.round(target.getBoundingClientRect().top),
      menuBottom: Math.round(document.querySelector("body > header")?.getBoundingClientRect().bottom ?? 0),
      windowHeight: innerHeight,
    };
  }, decodeURIComponent(url.hash).slice(1));
  if (!found) return {problems: [`The link on ${from} names a place that the page doesn't have: ${href}`]};
  if (!found.shows) return {problems: [`The link on ${from} leads to a place that doesn't show: ${href}`]};
  if (found.top < found.menuBottom - 1 || found.top >= found.windowHeight) {
    return {problems: [`The link on ${from} doesn't bring its place into view: ${href}. Its top is at ${found.top} px, and the window shows ${found.menuBottom} to ${found.windowHeight} px`]};
  }
  return {problems: []};
}

/**
 * Runs in the page before its scripts. It changes what the page reads from its data
 * files, so the page is served data that the files in site/data/ don't hold. `plant.name`
 * chooses the change:
 * - "limits": limits.json holds three other values, a setting by another name, and a
 *   limit that lost its setting. One ceiling has another value, one has a setting by
 *   another name, and one limit lost its ceiling;
 * - "repeat settings removed": limits.json drops the settings for look-ups, repairs and
 *   revisions, each with its ceiling;
 * - "limit added": limits.json holds a limit that the page has no box for;
 * - "limit taken out": limits.json lacks a limit that the page gives;
 * - "ceiling added": limits.json gives a ceiling to a limit whose row has no place for one;
 * - "times equal": limits.json gives a question exactly the time that one model call may
 *   need;
 * - "time too short": limits.json gives a question one second less than that;
 * - "recordings": the recording of `plant.priced` holds other prices for the answer-review
 *   model. The recording of `plant.changed` holds other words for its question, another
 *   date and another answer model, and its last step takes longer;
 * - "miscounted": the recording of `plant.changed` counts one of its draft calls as a
 *   repair, so its calls still add up to the same number;
 * - "no time": the recording of `plant.changed` has every event at the same millisecond,
 *   so its steps' times add up to 0;
 * - "one model": the recording of `plant.priced` names its answer model as its
 *   answer-review model too;
 * - "priced apart": the recording of `plant.priced` holds other prices for the
 *   answer-review model, and nothing else changes;
 * - "recording left out": manifest.json doesn't list the recording of `plant.left`;
 * - "recording not there": manifest.json lists a recording that no file holds.
 */
function plantData(plant) {
  const recording = id => `/data/recordings/${id}.json`;
  const changes = {
    "limits": {"/data/limits.json": held => {
      held.request_deadline_seconds.value += 1;
      held.llm_timeout_seconds.setting = "PLANTED_SETTING";
      held.llm_max_retries.value += 1;
      held.llm_max_retries.setting = null;
      held.max_repairs.value += 1;
      held.max_look_ups.ceiling.value += 1;
      held.max_look_ups.ceiling.error = "Planted ceiling error.";
      held.max_repairs.ceiling.setting = "PLANTED_CEILING";
      delete held.max_revisions.ceiling;
    }},
    "repeat settings removed": {"/data/limits.json": held => {
      for (const name of ["max_look_ups", "max_repairs", "max_revisions"]) {
        held[name].setting = null;
        delete held[name].ceiling;
      }
    }},
    "limit added": {"/data/limits.json": held => { held.planted_limit = {value: 1, setting: null}; }},
    "limit taken out": {"/data/limits.json": held => { delete held.max_look_ups; }},
    "ceiling added": {"/data/limits.json": held => { held.llm_max_retries.ceiling = {value: held.llm_max_retries.value + 1, setting: "PLANTED_CEILING"}; }},
    "times equal": {"/data/limits.json": held => {
      held.request_deadline_seconds.value = held.llm_timeout_seconds.value * (held.llm_max_retries.value + 1);
    }},
    "time too short": {"/data/limits.json": held => {
      held.request_deadline_seconds.value = held.llm_timeout_seconds.value * (held.llm_max_retries.value + 1) - 1;
    }},
    "recordings": {
      [recording(plant.priced)]: held => {
        held.header.review_prices.input += 1;
        held.header.review_prices.output += 1;
      },
      [recording(plant.changed)]: held => {
        held.question.question += " Planted words.";
        held.header.run_at = `2001-01-01${held.header.run_at.slice(10)}`;
        held.header.answer_model.name = "planted-model";
        held.events.findLast(event => event.event === "step_finished").at += 7;
      },
    },
    "miscounted": {[recording(plant.changed)]: held => {
      held.trace.model_calls.draft.application_calls -= 1;
      held.trace.model_calls.repair.application_calls += 1;
    }},
    "no time": {[recording(plant.changed)]: held => { for (const event of held.events) event.at = 0; }},
    "one model": {[recording(plant.priced)]: held => { held.header.review_model = held.header.answer_model.name; }},
    "priced apart": {[recording(plant.priced)]: held => {
      held.header.review_prices.input += 1;
      held.header.review_prices.output += 1;
    }},
    "recording left out": {"/data/manifest.json": held => { held.recordings = held.recordings.filter(id => id !== plant.left); }},
    "recording not there": {"/data/manifest.json": held => { held.recordings.push("planted_question"); }},
  }[plant.name];
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    const change = changes[new URL(String(request[0]), location.href).pathname];
    if (!change) return response;
    const held = await response.json();
    change(held);
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

/**
 * Runs in the page before its scripts. A fetch of the page's own address then returns its
 * HTML with three figures written in: one in an attribute named title, one in the words of
 * the first heading of its main region, and one in the words of its first template.
 */
function plantFigures() {
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    if (new URL(String(request[0]), location.href).pathname !== location.pathname) return response;
    const html = (await response.text())
      .replace("<h2 ", "<h2 title=\"Planted: 120 seconds\" ").replace("</h2>", " in 121 seconds</h2>")
      .replace(/<template\b[^>]*>/, "$&<p>Planted: 122</p>");
    return new Response(html, {status: 200, headers: {"content-type": "text/html"}});
  };
}

/**
 * Show that each check of this file fails on a page made to fail it, for the reason the
 * plant was made for, and throw an Error if one passes or misses a planted difference.
 * Each line it prints holds the problems that the check listed. For a page that stopped,
 * the line also holds the error that the page threw. `withPage(browser, url, settings,
 * check)` comes from check.mjs.
 *
 * why: no planted page holds the site's limits or its recordings. So the checks run on the
 * site's own pages, each first served changed data, or changed by a script after it has
 * filled itself.
 */
export async function proveCost(browser, base, withPage) {
  const {limits, recordings, offered, steps} = await readFacts();
  const said = problems => problems.join(" | ") || "no failures";
  const insist = (name, problems, starts) => {
    const missed = starts.filter(start => !problems.some(problem => problem.startsWith(start)));
    if (missed.length) {
      throw new Error(`The check of the page "Limits and cost", ${name}, missed: ${missed.join(" | ")}. It reported: ${said(problems)}`);
    }
    console.log(`Page "Limits and cost", ${name}, failed as expected: ${said(problems)}`);
  };
  // why: withPolicy adds what Chrome heard on the visit to a check's problems. So a page
  // that stopped is shown with the error it threw, not only with its state. Chrome adds the
  // lines of code that an error came from, and only its first line is the error.
  const served = async (plant, check) => (await withPage(browser, `${base}${ADDRESS}`, {}, withPolicy(async page => {
    await page.evaluateOnNewDocument(plantData, plant);
    await page.reload({waitUntil: "load"});
    return check(page);
  }))).problems.map(problem => problem.split("\n")[0]);
  const edited = (address, edit, given, check) => withPage(browser, `${base}${address}`, {}, async page => {
    await ready(page);
    await page.evaluate(edit, given);
    return (await check(page)).problems;
  });
  const unfilled = "The page didn't fill itself: its state is \"failed\"";
  const both = async (page, ...checks) => {
    const problems = [];
    for (const check of checks) problems.push(...(await check(page)).problems);
    return {problems};
  };

  // The recordings that the plants change, chosen from disk: the first made with answer
  // review on, and the first with a draft call and no answer review.
  const made = [...recordings].map(([id, recording]) => ({id, on: recording.header.review_on, drafts: recording.trace.model_calls.draft.application_calls}));
  const priced = made.find(one => one.on)?.id, changed = made.find(one => !one.on && one.drafts)?.id;
  if (!priced || !changed) throw new Error("The plants of the page \"Limits and cost\" need a recording with answer review on, and one with a draft call and answer review off");
  const [removed, renamed] = [...recordings.keys()];
  const kept = [...recordings.keys()].filter(id => id !== removed && id !== renamed);
  const unlinked = kept.find(id => offered.has(id)), linked = kept.find(id => !offered.has(id));
  if (!unlinked || !linked) throw new Error("The plants of the page \"Limits and cost\" need a third recording that the home page offers, and one that it doesn't");
  const entries = page => entriesShown(page, recordings, offered);

  // The list in manifest.json, compared with the recordings on disk.
  insist("given a list that leaves out a recording on disk and names one that isn't there",
    recordingsListed([...recordings.keys()].filter(id => id !== removed).concat("planted_question"), recordings).problems, [
      "manifest.json lists planted_question, and site/data/recordings/ holds no recording of it",
      `site/data/recordings/ holds a recording of ${removed}, and manifest.json doesn't list it`,
    ]);
  insist("served a manifest.json that leaves out a recording on disk", await served({name: "recording left out", left: removed}, entries),
    [`No entry for the recording of ${removed}`]);
  insist("served a manifest.json that lists a recording that isn't there", await served({name: "recording not there"}, entries), [
    unfilled,
    "Page error: /data/recordings/planted_question.json: HTTP 404",
    "Request failed: /data/recordings/planted_question.json (HTTP 404)",
  ]);

  // Part 1: the limits and the two pictures.
  const repairs = NUMBER.format(limits.max_repairs.value);
  const plantedRepairs = NUMBER.format(limits.max_repairs.value + 1);
  insist("served a changed limits.json",
    await served({name: "limits"}, page => both(page, shown => limitsShown(shown, limits), shown => picturesDrawn(shown, limits, steps))), [
      "request_deadline_seconds: its value in the picture \"time\" shows \"121\". In limits.json: \"120\"",
      "request_deadline_seconds: its value in a box shows \"121\". In limits.json: \"120\"",
      "llm_timeout_seconds: the setting in its row: \"PLANTED_SETTING\". In limits.json: \"LLM_TIMEOUT_SECONDS\"",
      "llm_max_retries: its value in a box shows \"2\". In limits.json: \"1\"",
      "llm_max_retries: the setting in its row: none. In limits.json: \"LLM_MAX_RETRIES\"",
      "llm_max_retries: lines in its row that start \"Setting:\": 0. A setting changes its limit, so one must show",
      "llm_max_retries: lines in its row that start \"Default:\": 0. A setting changes its limit, so one must show",
      "llm_max_retries: lines in its row that start \"In the code:\": 1. A setting changes its limit, so none must show",
      "The sum call-allowance in the picture \"time\" shows \"90\". From limits.json: \"60\"",
      `max_repairs: its value in the picture "repeats" shows "${plantedRepairs}". In limits.json: "${repairs}"`,
      `max_repairs: its value in a box shows "${plantedRepairs}". In limits.json: "${repairs}"`,
      "The line's parts on the page: open, wait, wait, wait. From limits.json: open, wait, wait",
      `max_look_ups: the ceiling's default in its row: "${NUMBER.format(limits.max_look_ups.ceiling.value + 1)}". In limits.json: "${NUMBER.format(limits.max_look_ups.ceiling.value)}"`,
      `max_look_ups: the error quoted for a setting above its ceiling: "Planted ceiling error.". From limits.json: "${limits.max_look_ups.ceiling.error}"`,
      `max_repairs: the ceiling's setting in its row: "PLANTED_CEILING". In limits.json: "${limits.max_repairs.ceiling.setting}"`,
      "max_revisions: lines in its row that start \"Ceiling setting:\": 0. Its setting has a ceiling in limits.json, so one must show",
      "max_revisions: lines in its row that start \"Ceiling default:\": 0. Its setting has a ceiling in limits.json, so one must show",
    ]);
  // why: With the three repetition settings removed, the caption's words on the defaults
  // should disappear along with the setting, default and ceiling lines, and the box's words
  // on ceilings. Check against the original data, then against the changed data.
  const repeated = [["max_look_ups", "MAX_LOOK_UPS"], ["max_repairs", "MAX_REPAIRS"], ["max_revisions", "MAX_REVISIONS"]];
  const noRepeatSettings = {name: "repeat settings removed"};
  insist("served a limits.json without look-up, repair and revision settings", await served(noRepeatSettings, page => limitsShown(page, limits)), [
    ...repeated.flatMap(([name, setting]) => [
      `${name}: the setting in its row: none. In limits.json: "${setting}"`,
      `${name}: lines in its row that start "Setting:": 0. A setting changes its limit, so one must show`,
      `${name}: lines in its row that start "Default:": 0. A setting changes its limit, so one must show`,
      `${name}: lines in its row that start "In the code:": 1. A setting changes its limit, so none must show`,
      `${name}: lines in its row that start "Ceiling setting:": 0. Its setting has a ceiling in limits.json, so one must show`,
      `${name}: the ceiling's setting in its row: none. In limits.json: "${setting}_CEILING"`,
    ]),
    ...repeated.map(([name]) => `${name}: the box of its row shows no words on ceilings that name it, marked data-ceilings-for. In limits.json its setting has a ceiling`),
    "The picture \"repeats\" lacks \"default\", and a setting changes a limit it gives",
  ]);
  const withoutSettings = structuredClone(limits);
  for (const [name] of repeated) {
    withoutSettings[name].setting = null;
    delete withoutSettings[name].ceiling;
  }
  const told = await served(noRepeatSettings, page => limitsShown(page, withoutSettings));
  if (told.length) {
    throw new Error(`The page "Limits and cost" must show "In the code:" for look-ups, repairs and revisions, and omit "default" in the picture and every word on a ceiling, when their settings are removed. Problems: ${said(told)}`);
  }
  console.log("Page \"Limits and cost\" showed \"In the code:\" for look-ups, repairs and revisions, and omitted \"default\" in the picture and every word on a ceiling, as expected.");
  insist("served a limits.json with a limit that the page has no row for", await served({name: "limit added"}, page => limitsShown(page, limits)),
    [unfilled, "Page error: The page has no words for a limit in limits.json: planted_limit."]);
  insist("served a limits.json with a limit taken out", await served({name: "limit taken out"}, page => limitsShown(page, limits)),
    [unfilled, "Page error: limits.json holds no limit named max_look_ups."]);
  insist("served a limits.json that gives a ceiling to a limit whose row has no place for one", await served({name: "ceiling added"}, page => limitsShown(page, limits)),
    [unfilled, "Page error: The row of llm_max_retries has no place for its ceiling, marked [data-ceiling-setting]."]);
  insist("with a ceiling's line put in a row whose limit has none, a ceiling's default changed, the quoted error changed, and a limit no longer named by the words on ceilings", await edited(ADDRESS, () => {
    const row = name => document.querySelector(`[data-limit="${name}"]`);
    row("llm_max_retries").querySelector("[data-when-setting]").after(row("max_repairs").querySelector("[data-when-ceiling]").cloneNode(true));
    row("max_revisions").querySelector("[data-ceiling-value]").textContent = "999";
    document.querySelector("[data-ceiling-error]").textContent = "Planted error 999";
    const words = document.querySelector("[data-ceilings-for]");
    words.dataset.ceilingsFor = words.dataset.ceilingsFor.replace("max_repairs", "llm_max_retries");
  }, null, page => limitsShown(page, limits)), [
    "max_repairs: the box of its row shows no words on ceilings that name it, marked data-ceilings-for. In limits.json its setting has a ceiling",
    "llm_max_retries: lines in its row that start \"Ceiling setting:\": 1. Its setting has no ceiling in limits.json, so none must show",
    `llm_max_retries: the ceiling's setting in its row: "${limits.max_repairs.ceiling.setting}". In limits.json: none`,
    `max_revisions: the ceiling's default in its row: "999". In limits.json: "${NUMBER.format(limits.max_revisions.ceiling.value)}"`,
    `max_look_ups: the error quoted for a setting above its ceiling: "Planted error 999". From limits.json: "${limits.max_look_ups.ceiling.error}"`,
  ]);
  insist("with a picture's figures changed, and its words on the defaults taken out", await edited(ADDRESS, () => {
    document.querySelector("[data-picture=\"time\"] [data-limit-value=\"request_deadline_seconds\"]").textContent = "999";
    document.querySelector("[data-picture=\"repeats\"] [data-limit-value=\"max_repairs\"]").textContent = "7";
    document.querySelector("[data-picture=\"time\"] [data-by-default-for]").remove();
  }, null, page => limitsShown(page, limits)), [
    "request_deadline_seconds: its value in the picture \"time\" shows \"999\". In limits.json: \"120\"",
    `max_repairs: its value in the picture "repeats" shows "7". In limits.json: "${repairs}"`,
    "The picture \"time\" lacks \"default\", and a setting changes a limit it gives",
  ]);
  insist("with one row moved to the other group's box, one moved out of every box, and one doubled", await edited(ADDRESS, () => {
    const row = name => document.querySelector(`[data-limit="${name}"]`);
    const box = document.querySelector("[data-group=\"time\"] [data-limit-box]");
    box.append(row("max_repairs"), row("llm_timeout_seconds").cloneNode(true));
    document.querySelector("#limits").append(row("max_look_ups"));
  }, null, page => limitsShown(page, limits)), [
    "max_repairs: the picture of its group, \"time\", shows neither its value nor a sum worked out from it",
    "limits.json holds the limit llm_timeout_seconds, and the page has 2 rows for it",
    "max_look_ups: its row stands in no box, marked data-limit-box, of a group that holds a picture",
  ]);
  // The lines beside a row's name. A script copies a row's "Default:" line as "In the
  // code:", changes another row's default value, takes a third row's value out, and makes
  // a fourth row give another limit's value.
  insist("with \"In the code:\" shown for a limit that has a setting, a \"Default:\" value changed, a row's value taken out, and a row given another limit's value", await edited(ADDRESS, labels => {
    const row = name => document.querySelector(`[data-limit="${name}"]`);
    const line = (name, label) => [...row(name).querySelectorAll("[data-when-setting]")].find(found => found.textContent.trim().startsWith(label));
    const coded = line("llm_timeout_seconds", labels.default).cloneNode(true);
    coded.firstChild.data = `${labels.code} `;
    line("llm_timeout_seconds", labels.default).after(coded);
    line("request_deadline_seconds", labels.default).querySelector("[data-limit-value]").textContent = "999";
    line("max_look_ups", labels.default).querySelector("[data-limit-value]").remove();
    line("llm_max_retries", labels.default).querySelector("[data-limit-value]").dataset.limitValue = "llm_timeout_seconds";
  }, {default: DEFAULT_LABEL, code: CODE_LABEL}, page => limitsShown(page, limits)), [
    "llm_timeout_seconds: lines in its row that start \"In the code:\": 1. A setting changes its limit, so none must show",
    "request_deadline_seconds: its value in a box shows \"999\". In limits.json: \"120\"",
    "max_look_ups: its row shows neither its value nor a sum worked out from it",
    "llm_max_retries: its row gives a figure of another limit: llm_timeout_seconds",
  ]);
  insist("with a box's heading the same size as its rows' names", await edited(ADDRESS, () => {
    const box = document.querySelector("[data-group=\"time\"] [data-limit-box]");
    box.querySelector("h4").style.setProperty("font-size", getComputedStyle(box.querySelector("[data-limit-name]")).fontSize);
  }, null, page => limitsShown(page, limits)), [
    "The box of the group \"time\": its heading is ",
    "The terms of the picture \"time\": their label is ",
  ]);
  insist("with a box moved above its picture, and a second box put in the other group", await edited(ADDRESS, () => {
    const time = document.querySelector("[data-group=\"time\"]");
    time.prepend(time.querySelector("[data-limit-box]"));
    const second = document.createElement("div");
    second.toggleAttribute("data-limit-box", true);
    document.querySelector("[data-group=\"repeats\"]").append(second);
  }, null, page => limitsShown(page, limits)), [
    "The group \"time\": its box doesn't stand below its picture",
    "The terms of the picture \"time\" don't stand above the box of their group",
    "The group \"repeats\" holds 2 boxes, marked data-limit-box. It needs one",
  ]);
  insist("with the list of terms moved to the other group, its label taken out, a term no longer in bold, and a meaning taken out", await edited(ADDRESS, () => {
    const list = document.querySelector("[data-terms-of]"), [first, second] = list.querySelectorAll("li");
    document.querySelector("[data-group=\"repeats\"]").append(list);
    list.querySelector("h4").remove();
    first.querySelector("b").style.setProperty("font-weight", "inherit");
    second.replaceChildren(second.querySelector("b"));
  }, null, page => limitsShown(page, limits)), [
    "The terms of the picture \"time\" stand in no group that holds that picture",
    "The terms of the picture \"time\" show no label",
    "The terms of the picture \"time\": an item shows no term in bold: ",
    "The terms of the picture \"time\": the term \"",
  ]);
  insist("with the line out of scale, the key's line for a retry taken out, and two steps renamed", await edited(ADDRESS, () => {
    const timeline = document.querySelector("[data-timeline]");
    timeline.style.setProperty("--whole", String(2 * Number(timeline.style.getPropertyValue("--whole"))));
    document.querySelector("[data-when-retries]").remove();
    document.querySelector("[data-picture] [data-names-step=\"decline\"]").textContent = "Stop";
    document.querySelector("[data-picture] .visually-hidden [data-names-step=\"draft\"]").textContent = "Draft";
  }, null, page => picturesDrawn(page, limits, steps)), [
    "The line's part 1, open: drawn from 0.0% to 75.0% of the line. From limits.json: from 0.0% to 50.0%",
    "The key's lines for a retry that show: 0. Retries for each model call, in limits.json: 1",
    `A picture names the step decline "Stop". The home page's loop names it "${steps.get("decline")}"`,
    `A picture names the step draft "Draft", in words that only a screen reader reads. The home page's loop names it "${steps.get("draft")}"`,
  ]);

  // The examples of a call, when a question's time equals what one model call may need.
  // The part of the line where a call may start then has no width. The page must show only
  // the example of a call that can't start, so the check passes when it is told of the
  // same change. A script then puts back the examples that the page took away, each from
  // the page's own HTML. Their calls stand where the waits begin, and the check must fail.
  const equal = structuredClone(limits);
  equal.request_deadline_seconds.value = equal.llm_timeout_seconds.value * (equal.llm_max_retries.value + 1);
  const drawnEqual = page => picturesDrawn(page, equal, steps);
  const level = await served({name: "times equal"}, drawnEqual);
  if (level.length) {
    throw new Error(`The page "Limits and cost", served a question's time equal to what one model call may need, must show no call that starts. The check, told of the same times, reported: ${said(level)}`);
  }
  console.log("Page \"Limits and cost\", served a question's time equal to what one model call may need, showed no call that starts, as expected.");
  insist("served the same times, with the examples of a call that starts put back", await served({name: "times equal"}, async page => {
    await ready(page);
    await page.evaluate(async () => {
      const served = new DOMParser().parseFromString(await (await fetch(location.href)).text(), "text/html");
      const list = document.querySelector("[data-lane]").parentElement;
      for (const lane of served.querySelectorAll("[data-lane]")) {
        if (!document.querySelector(`[data-lane="${lane.dataset.lane}"]`)) list.prepend(document.importNode(lane, true));
      }
    });
    return drawnEqual(page);
  }), [
    "The example \"starts\" shows a call that starts. In limits.json a question's time equals what one call may need, so the line has no part where a call may start",
    "The example \"runs-past\" shows a call that starts. In limits.json a question's time equals what one call may need, so the line has no part where a call may start",
  ]);
  // A question's time below what one model call may need. DeployDesk refuses such settings
  // before it answers, so the page stops and shows no picture.
  insist("served a question's time one second below what one model call may need", await served({name: "time too short"}, drawnEqual),
    [unfilled, "Page error: limits.json gives a question less time than one model call may need."]);
  // An example moved to the wrong part of the line, on the site's own limits: a call that
  // starts after a time check in the waits, and a call that can't start after one in the
  // part where a call may start.
  insist("with a call that starts moved into the waits, and a call that can't start moved out of them", await edited(ADDRESS, () => {
    const lane = name => document.querySelector(`[data-lane="${name}"]`);
    lane("starts").style.setProperty("--at", "90%");
    lane("cannot-start").style.setProperty("--at", "10%");
  }, null, page => picturesDrawn(page, limits, steps)), [
    "The example \"starts\" shows a call that starts after a time check at ",
    "The example \"cannot-start\" shows a call that can't start after a time check at ",
  ]);

  // The three loops of the picture of the repetition limits. A script moves one loop's words
  // and its way out away from its arrow, and empties another loop's arrow.
  // In the third loop, it takes the words out and moves the way out away from the arrow.
  const looped = (settings, times, edit) => withPage(browser, `${base}${ADDRESS}`, settings, async page => {
    await ready(page);
    await page.evaluate(edit);
    return (await loopsTouch(page, times)).problems;
  });
  insist("with a loop's words and its way out moved away from its arrow, an arrow emptied, and a loop's words taken out and its way out moved away", await looped({}, 1, () => {
    const loop = name => document.querySelector(`[data-loop="${name}"]`);
    loop("repair").querySelector("[data-loop-words]").style.setProperty("margin-inline-start", "3em");
    loop("repair").querySelector("[data-loop-exit]").style.setProperty("margin-inline-start", "3em");
    loop("look-ups").querySelector("[data-loop-arrow]").replaceChildren();
    loop("revision").querySelector("[data-loop-words]").remove();
    loop("revision").querySelector("[data-loop-exit]").style.setProperty("margin-block-start", "3em");
  }), [
    "The loop \"repair\": its words stand ",
    "The loop \"repair\": its way out stands ",
    "The loop \"look-ups\" holds no arrow that shows, marked data-loop-arrow",
    "The loop \"revision\" holds no words, marked data-loop-words",
    "The loop \"revision\": its way out stands ",
  ]);
  // A way out's arrow parted from its sign. A script takes one way out's arrow from the
  // element that holds it with its sign, and puts it before that element. On the wider
  // phone, the arrow then ends the row of the way out's words, and the sign stands on the
  // row below.
  insist(`with a way out's arrow taken from the element that holds it with its sign, at ${PARTED_AT.width} px wide`, await withPage(browser, `${base}${ADDRESS}`, {width: PARTED_AT.width}, async page => {
    await ready(page);
    await page.evaluate(loop => {
      const arrow = document.querySelector(`[data-loop="${loop}"] [data-exit-arrow]`);
      arrow.parentElement.before(arrow);
    }, PARTED_AT.loop);
    return (await loopsTouch(page, 1)).problems;
  }), [`The loop "${PARTED_AT.loop}": its way out's arrow and its sign stand on different rows`]);
  // A block that fits a phone's width at the default text size, and is wider than the
  // phone once the text is twice as large. So the check must pass the first page and fail
  // the second, which shows that it does enlarge the text.
  const [phone] = LOOP_WIDTHS, [, larger] = TEXT_SIZES;
  const widened = () => {
    const block = document.createElement("div");
    // why: a block with no height adds nothing to the width that a page scrolls over.
    block.style.setProperty("block-size", "1rem");
    block.style.setProperty("inline-size", "15rem");
    document.querySelector("main").append(block);
  };
  const fits = await looped({width: phone}, 1, widened);
  if (fits.length) throw new Error(`The check of the page "Limits and cost", with a block 15rem wide at the default text size, must pass. It reported: ${said(fits)}`);
  console.log("Page \"Limits and cost\", with a block 15rem wide at the default text size, passed, as expected.");
  insist(`with the same block, ${larger.name}`, await looped({width: phone}, larger.times, widened), ["Sideways overflow: "]);
  // A way out's sign squeezed. On the phone with text twice as large, a script gives one way
  // out's sign the padding of the picture's wide form. The row is then too short for the
  // arrow and the sign, and the sign gets narrower than its name needs.
  insist(`with a way out's sign given the wide form's padding, at ${phone} px wide, ${larger.name}`, await looped({width: phone}, larger.times, () => {
    document.querySelector("[data-loop=\"look-ups\"] [data-loop-exit] [data-names-step]").style.setProperty("padding-inline", "var(--s-2)");
  }), ["The loop \"look-ups\": the sign \"Decline\" of its way out is "]);

  // Part 2: the recorded questions.
  insist("served two changed recordings", await served({name: "recordings", priced, changed}, entries), [
    `${priced}: the cost of all steps on the page:`,
    `${priced}: the prices on the page:`,
    "The prices that recordings differ on, on the page:",
    `${changed}: the question on the page:`,
    `${changed}: the date recorded on the page: "2001-01-01"`,
    `${changed}: the answer model on the page: "planted-model"`,
    `${changed}: the time all steps took on the page:`,
    `${changed}: the prices on the page:`,
  ]);
  insist("served a recording that counts a draft call as a repair", await served({name: "miscounted", changed}, entries), [
    unfilled,
    `Page error: The recording of ${changed} disagrees with itself: it counts 0 model calls for the purpose draft, and its step draft holds 1.`,
  ]);
  // A recording whose steps' times add up to 0. Its entry must say that each step took
  // under 1 ms: a step's time is whole milliseconds, rounded down, so the steps together
  // may have taken more. So the check passes when it is told of the same change, and fails
  // once a script gives the entry the words for one step's time.
  const still = structuredClone(recordings.get(changed));
  for (const event of still.events) event.at = 0;
  const stilled = page => entriesShown(page, new Map([...recordings, [changed, still]]), offered);
  const timed = await served({name: "no time", changed}, stilled);
  if (timed.length) {
    throw new Error(`The page "Limits and cost", served a recording whose steps' times add up to 0, must show "${WORDS.underOneMsEach}" for it. The check, told of the recording, reported: ${said(timed)}`);
  }
  console.log(`Page "Limits and cost", served a recording whose steps' times add up to 0, showed "${WORDS.underOneMsEach}", as expected.`);
  insist(`served the same recording, with "${WORDS.underOneMs}" shown for its total`, await served({name: "no time", changed}, async page => {
    await ready(page);
    await page.evaluate((id, words) => {
      document.querySelector(`[data-recording="${id}"] [data-run-time]`).textContent = words;
    }, changed, WORDS.underOneMs);
    return stilled(page);
  }), [`${changed}: the time all steps took on the page: "${WORDS.underOneMs}". From the recording: "${WORDS.underOneMsEach}"`]);
  // A recording whose two roles use one model: the page must keep one line of prices for
  // each role, so the check passes when it is told of the same change.
  const twin = structuredClone(recordings.get(priced));
  twin.header.review_model = twin.header.answer_model.name;
  const twinned = await served({name: "one model", priced}, page => entriesShown(page, new Map([...recordings, [priced, twin]]), offered));
  if (twinned.length) {
    throw new Error(`The page "Limits and cost", served a recording whose two roles use one model, didn't keep one line of prices for each role: ${said(twinned)}`);
  }
  console.log("Page \"Limits and cost\", served a recording whose two roles use one model, kept one line of prices for each role, as expected.");
  // Two recordings that priced one answer-review model differently: the page must say so,
  // with each price and its date, so the check passes when it is told of the same change.
  // why: the recordings on disk may all agree on a model's prices, and the page then shows
  // no such block. This serves one recording with other prices, so the block is still checked.
  const apart = structuredClone(recordings.get(priced));
  apart.header.review_prices.input += 1;
  apart.header.review_prices.output += 1;
  const pricedApart = new Map([...recordings, [priced, apart]]);
  if (!wantedDifferences(pricedApart).length) {
    throw new Error("The plants of the page \"Limits and cost\" need two recordings made with answer review on that name one answer-review model");
  }
  const parted = await served({name: "priced apart", priced}, page => entriesShown(page, pricedApart, offered));
  if (parted.length) {
    throw new Error(`The page "Limits and cost", served a recording with other prices for its answer-review model, didn't show the prices that the recordings differ on: ${said(parted)}`);
  }
  console.log("Page \"Limits and cost\", served a recording with other prices for its answer-review model, showed the prices that the recordings differ on, as expected.");

  // After the page has filled itself, a script takes one entry out, gives another the id
  // of no recording, takes one entry's link to the home page away, gives two links to an
  // entry that must have none, renames a role in a line of prices, and puts the last entry
  // first.
  insist("with one entry taken out, and six more changes to its entries", await edited(ADDRESS, plant => {
    const list = document.querySelector("[data-entries]");
    const entry = id => list.querySelector(`[data-recording="${id}"]`);
    entry(plant.removed).remove();
    entry(plant.renamed).dataset.recording = "planted_question";
    entry(plant.unlinked).querySelector("[data-home-link]").remove();
    for (const address of [`/?question=${plant.linked}`, "/planted"]) {
      const link = Object.assign(document.createElement("a"), {textContent: "Planted link"});
      link.setAttribute("href", address);
      entry(plant.linked).append(link);
    }
    entry(plant.changed).querySelector("[data-price-role]").textContent = "Planted role";
    list.prepend(list.lastElementChild);
  }, {removed, renamed, unlinked, linked, changed}, entries), [
    `No entry for the recording of ${removed}`,
    `No entry for the recording of ${renamed}`,
    "An entry for planted_question, which has no recording in site/data/recordings/",
    `${unlinked}: no link to the home page at "/?question=${unlinked}". The home page offers this question`,
    `${linked}: a link to "/?question=${linked}". The home page doesn't offer this question, so its entry may hold no link`,
    `${linked}: a link to "/planted". The home page doesn't offer this question, so its entry may hold no link`,
    `${changed}: the prices on the page: "Planted role: `,
    "The entries aren't in order, from the cheapest to the most expensive:",
  ]);

  // A right figure hidden, with a wrong one that shows beside it. Each of the three is
  // hidden in another way: with display: none, with the class visually-hidden, and with an
  // opacity of 0.
  // why: the third figure is a price that two recordings differ on. So the page is served
  // the recording with other prices again, and the check is told of the same change.
  insist("with three right figures hidden, and a wrong one that shows beside each", await served({name: "priced apart", priced}, async page => {
    await ready(page);
    await page.evaluate(plant => {
      const value = document.querySelector("[data-limit=\"llm_max_retries\"] [data-limit-value]");
      value.style.setProperty("display", "none");
      value.after(Object.assign(document.createElement("b"), {textContent: "999"}));
      const cost = document.querySelector(`[data-recording="${plant.changed}"] [data-run-cost]`);
      cost.replaceChildren(Object.assign(document.createElement("span"), {className: "visually-hidden", textContent: cost.textContent}), "$9.99");
      const price = document.querySelector("[data-difference-prices] > li"), wrong = price.cloneNode(true);
      price.style.setProperty("opacity", "0");
      wrong.querySelector("[data-field=\"input\"]").textContent = "999";
      price.after(wrong);
    }, {changed});
    return both(page, shown => limitsShown(shown, limits), shown => entriesShown(shown, pricedApart, offered));
  }), [
    "llm_max_retries: its value in a box shows nothing. In limits.json: \"1\"",
    "Figures that show in part 1 outside the places for a limit: 1. The first: 999",
    `${changed}: the cost of all steps on the page: "$9.99". From the recording:`,
    "The prices that recordings differ on, on the page:",
  ]);

  // The page as served, and its links.
  insist("served with a figure written in a heading, in a template and in an attribute", await withPage(browser, `${base}${ADDRESS}`, {}, async page => {
    await page.evaluateOnNewDocument(plantFigures);
    await page.reload({waitUntil: "load"});
    return (await noFigureServed(page)).problems;
  }), [
    "Figures written in the words of the page as served: 2. The first: 121, 122",
    "Figures written in an attribute of the page as served: 1. The first: title=\"Planted: 120 seconds\"",
  ]);
  insist("with the link to the measured result taken out", await edited(ADDRESS, address => {
    document.querySelector(`#recordings a[href="${address}"]`).remove();
  }, MEASURED, linksOut), [`No link to the measured result of answer review shows in part 2: ${MEASURED}`]);

  // The ways to the page: on each page that must link here, a script first moves the link
  // away from its place, or puts words after it.
  const moved = (way, edit) => withPage(browser, `${base}${way.address}`, {}, async page => {
    await page.waitForSelector(`${way.within} a[href^="${ADDRESS}"]`, {visible: true});
    await page.evaluate(edit, way, ADDRESS);
    return (await leadsHere(page, way)).problems;
  });
  const [home, review, built] = WAYS_IN;
  insist("with the home page's link to it moved above the facts", await moved(home, (way, address) => {
    const place = document.querySelector(way.within);
    place.querySelector(way.under).before(place.querySelector(`a[href^="${address}"]`).closest("p"));
  }), [`The link to the page "Limits and cost" on ${home.address} doesn't stand ${home.where}`]);
  insist("with the link to it on \"Review, if switched on\" moved out of the part on the measured result", await moved(review, (way, address) => {
    document.querySelector("main").append(document.querySelector(`${way.within} a[href^="${address}"]`).closest("p"));
  }), [`No link to the page "Limits and cost" shows ${review.where} on ${review.address}`]);
  insist("with words put after the link to it on \"How DeployDesk is built\"", await moved(built, (way, address) => {
    document.querySelector(`${way.within} a[href^="${address}"]`).closest("p").after(Object.assign(document.createElement("p"), {textContent: "Planted words."}));
  }), [`The link to the page "Limits and cost" on ${built.address} doesn't stand ${built.where}`]);
}

/**
 * Run the checks on the page "Limits and cost", print one line for each, and return true
 * if any failed. Each line holds the check's problems and the policy check's for that
 * visit: each console error, failed request and blocked file. `withPage` comes from
 * check.mjs.
 */
export async function checkCost(browser, base, withPage) {
  let failed = false;
  const {limits, listed, recordings, offered, steps} = await readFacts();
  const report = (label, problems, detail) => {
    if (problems.length) {
      failed = true;
      console.error(`Limits and cost — ${label}: FAILED. ${problems.join(" | ")}`);
    } else {
      console.log(`Limits and cost — ${label}: passed. ${detail}.`);
    }
  };
  const visit = async (label, check, detail) => {
    const result = await withPage(browser, `${base}${ADDRESS}`, {}, withPolicy(check));
    report(label, result.problems, detail(result));
  };
  const onDisk = recordingsListed(listed, recordings);
  report("Recordings that manifest.json lists", onDisk.problems, `Recordings: ${onDisk.listed}`);
  await visit("Limits", page => limitsShown(page, limits),
    result => `Limits: ${result.limits}. Rows with a setting: ${result.set}. Rows set in the code: ${result.coded}. Sums: ${result.sums}. Places for a figure: ${result.places}. Pictures: ${result.pictures}. Groups: ${result.groups}. Terms: ${result.terms}`);
  await visit("Pictures", page => picturesDrawn(page, limits, steps), result => `Parts of the line: ${result.parts}. Steps named: ${result.steps}`);
  // The loops, at each width and each text size. A problem names the visit it was found on.
  const touching = [];
  let loops = 0, measured = 0;
  for (const width of LOOP_WIDTHS) {
    for (const size of TEXT_SIZES) {
      const result = await withPage(browser, `${base}${ADDRESS}`, {width}, withPolicy(page => loopsTouch(page, size.times)));
      touching.push(...result.problems.map(problem => `At ${width} px, ${size.name}: ${problem}`));
      loops = result.loops;
      measured += result.measured;
    }
  }
  report("Loops", touching, `Loops: ${loops}. Words and ways out measured: ${measured}. Widths: ${LOOP_WIDTHS.length}. Text sizes: ${TEXT_SIZES.length}`);
  await visit("Recorded questions", page => entriesShown(page, recordings, offered), result =>
    `Entries: ${result.entries}. Entries that link to the home page: ${result.offered}. Lines of prices: ${result.prices}. Models priced differently: ${result.differences}`);
  await visit("No figure in the page as served", noFigureServed,
    result => `Templates read: ${result.templates}. Attributes read as words: ${result.attributes}`);
  await visit("Links", linksOut, result => `Links: ${result.links}`);
  const ways = [];
  for (const way of WAYS_IN) {
    ways.push(...(await withPage(browser, `${base}${way.address}`, {}, withPolicy(page => leadsHere(page, way)))).problems);
  }
  report("Ways to the page", ways, `Pages that link to it: ${WAYS_IN.length}`);
  return failed;
}
