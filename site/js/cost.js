/**
 * Fills the page "Limits and cost" from the site's data files. The page's HTML holds its
 * words and no figure. This script writes every number, date, price, setting and model's
 * name, and each question's words.
 *
 * Part 1 comes from limits.json. It is two groups, each a picture with one box under it. A
 * picture or a box marks a place for a limit's value, and the script fills each place in
 * the same way. Each limit has a row in a box. Beside the limit's name, the row gives its
 * setting and default, or its value in the code. A limit whose setting has a ceiling also
 * gives the ceiling's own setting and its default.
 * The script works out the time a model call needs before it may start. The picture also takes its
 * proportions: the question's time, one wait, and the tries of one model call.
 *
 * Part 2 holds one entry for each recording that manifest.json lists. For each recording:
 * - the question's words, the date it was recorded, and its models;
 * - its model calls by purpose, from the recording's own counts. Each count must equal the
 *   model calls that the recording's step for that purpose holds, or the page stops;
 * - the time and the cost of all its steps, worked out as the home page does. A time of 0
 *   shows the home page's words for it: each step took under 1 ms;
 * - for each role it called a model in and has prices for, the home page's note on that
 *   model's prices;
 * - a link to the home page, when the home page's list of questions offers the question.
 *   The script reads that list from the home page itself.
 * The entries stand in order, from the cheapest to the most expensive.
 *
 * It sets data-page-state on the element that the page marks data-source-page: "ready"
 * once the page is filled, or "failed" when a file couldn't load, limits.json and the
 * page's words differ, or a recording disagrees with itself.
 *
 * What a test can read:
 * - data-limit-value: a limit's value. It names its limit, or stands in an element marked
 *   data-limit that does;
 * - data-limit-sum: the time a model call needs before starting, marked "call-allowance";
 * - data-by-default-for: left on the page only when a setting changes a limit it names;
 * - in an element marked data-limit, a limit's row: the lines marked data-when-setting. Those
 *   marked "true" are left when a setting changes the limit, and the one marked "false"
 *   when none does. data-limit-setting is the setting's name;
 * - in a row, the lines marked data-when-ceiling: left when the limit's setting has a
 *   ceiling. data-ceiling-setting is the name of the ceiling's own setting, and
 *   data-ceiling-value the ceiling's default;
 * - data-ceilings-for: left on the page only when a limit it names has a ceiling;
 * - data-ceiling-error: the error for the limit it names, set one above its ceiling;
 * - in the line marked data-line: one part marked data-line-part="open", then one marked
 *   "wait" for each try of a model call. Their widths are to scale;
 * - each example of a call, marked data-lane. One marked data-needs-open is left only
 *   when the line has a part where a call may start;
 * - in the list marked data-entries: one item for each recording, marked data-recording
 *   with its question's id. In it: data-entry-question, data-run-date, data-run-model,
 *   data-run-review-model, data-entry-calls for each purpose, data-run-time and
 *   data-run-cost. Under data-entry-prices, one item for each role, with data-price-role,
 *   data-price-model and data-price-note. data-home-link is the link to the home page;
 * - under data-price-differences: one element marked data-price-difference for each
 *   answer-review model that two recordings priced differently. data-review-model is the
 *   model's name, and each item under data-difference-prices holds a date and two prices.
 */
import {dataFile} from "./data.js";
import {fillDeepDive} from "./example.js";
import {loadManifest} from "./manifest.js";
import {block} from "./parts.js";
import {pricesFor, runCost, visitsOf} from "./run.js";
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";
import {WORDS, count, dollars, runTimeTaken} from "./words.js";

const page = document.querySelector("[data-source-page]");

// The purposes that a recording counts its model calls by, in the order the page lists
// them, each with the step whose events hold those calls.
// why: DeployDesk counts a call by its purpose where it makes the call, and records the
// call's tokens on the step that was running. A draft is called for in the step "draft",
// and so is a revision that answer review asked for. A repair is called for in the step
// "check", and a review in the step "review". See `STORYBOARD` in
// src/deploydesk/step_events.py, and the three calls of `generate` in
// src/deploydesk/answer.py and src/deploydesk/reviewer.py.
const PURPOSES = [["draft", "draft"], ["repair", "check"], ["review", "review"]];

// The two roles that a recording has prices for, each with the home page's word for it in
// words.js, and a step that calls its model, by which `pricesFor` finds its prices.
const ROLES = [
  {word: "runModel", step: "draft", model: header => header.answer_model.name},
  {word: "runReviewModel", step: "review", model: header => header.review_model},
];

/**
 * Return the call allowance from limits.json under the name the page uses for it.
 */
function limitSums(limits) {
  return {
    // why: a model call is one first try, then its retries. DeployDesk starts a call only
    // when the wait for a reply fits once for each of them. See `_call_allowance_seconds`
    // in src/deploydesk/request_calls.py.
    "call-allowance": limits.llm_timeout_seconds.value * (limits.llm_max_retries.value + 1),
  };
}

/**
 * Writes part 1 from `limits`, which is what limits.json holds: each limit's value in every
 * place that a picture or a box marks for it, the call allowance, and in each row the
 * name of its setting. A row keeps only the lines that fit its limit: those for a limit
 * with a setting, or the one for a limit that only the code sets. It keeps its lines for a
 * ceiling only when the limit has one, and a box keeps its words on ceilings only when one
 * of its limits has one.
 *
 * Throws an Error when a limit has no row, when a ceiling has no place in its limit's row,
 * or when the page names a limit, a sum or a ceiling that limits.json can't give.
 */
function showLimits(limits) {
  const held = name => {
    if (!Object.hasOwn(limits, name)) throw new Error(`limits.json holds no limit named ${name}.`);
    return limits[name];
  };
  const rows = [...page.querySelectorAll("[data-limit]")];
  const worded = new Set(rows.map(row => row.dataset.limit));
  const unworded = Object.keys(limits).filter(name => !worded.has(name));
  if (unworded.length) throw new Error(`The page has no words for a limit in limits.json: ${unworded.join(", ")}.`);

  for (const place of page.querySelectorAll("[data-limit-value]")) {
    const name = place.dataset.limitValue || place.closest("[data-limit]")?.dataset.limit;
    if (!name) throw new Error("The page marks a place for a limit's value, and names no limit.");
    setText(place, count(held(name).value));
  }
  for (const row of rows) {
    const {setting} = held(row.dataset.limit), fits = String(setting !== null);
    for (const line of row.querySelectorAll("[data-when-setting]")) {
      if (line.dataset.whenSetting !== fits) line.remove();
    }
    if (setting !== null) for (const place of row.querySelectorAll("[data-limit-setting]")) setText(place, setting);
    showCeiling(row, held(row.dataset.limit).ceiling ?? null);
  }
  for (const words of page.querySelectorAll("[data-ceilings-for]")) {
    if (!words.dataset.ceilingsFor.split(" ").some(name => held(name).ceiling)) words.remove();
  }
  for (const place of page.querySelectorAll("[data-ceiling-error]")) {
    const {setting, ceiling} = held(place.dataset.ceilingError);
    if (!setting || !ceiling?.error) throw new Error(`The page gives a ceiling error that limits.json doesn't hold: ${place.dataset.ceilingError}.`);
    setText(place, ceiling.error);
  }
  // why: "by default" is true only of a number that a setting can change. A sum is such a
  // number when a setting changes any limit it is worked out from.
  for (const words of page.querySelectorAll("[data-by-default-for]")) {
    if (!words.dataset.byDefaultFor.split(" ").some(name => held(name).setting !== null)) words.remove();
  }
  for (const name of ["llm_timeout_seconds", "llm_max_retries"]) held(name);
  const sums = limitSums(limits);
  for (const place of page.querySelectorAll("[data-limit-sum]")) {
    if (!Object.hasOwn(sums, place.dataset.limitSum)) throw new Error(`The page asks for a sum that this script doesn't work out: ${place.dataset.limitSum}.`);
    setText(place, count(sums[place.dataset.limitSum]));
  }
}

/**
 * Writes a ceiling into `row`, a limit's row: the name of the ceiling's own setting, and
 * the ceiling's default. `ceiling` is what limits.json holds for the limit, or null. A row
 * whose limit has no ceiling loses its lines for one.
 *
 * Throws an Error when the limit has a ceiling and the row has no place for its setting
 * or for its default, because the page would then hide a limit on the setting.
 */
function showCeiling(row, ceiling) {
  if (ceiling === null) {
    for (const line of row.querySelectorAll("[data-when-ceiling]")) line.remove();
    return;
  }
  const places = [["[data-ceiling-setting]", ceiling.setting], ["[data-ceiling-value]", count(ceiling.value)]];
  for (const [mark, value] of places) {
    const found = [...row.querySelectorAll(`[data-when-ceiling] ${mark}`)];
    if (!found.length) throw new Error(`The row of ${row.dataset.limit} has no place for its ceiling, marked ${mark}.`);
    for (const place of found) setText(place, value);
  }
}

/**
 * Draws the picture of the time limits to scale, from `limits`. It sets three numbers on
 * the element marked data-timeline, which the stylesheet works every width out from: the
 * seconds a question has, the seconds of one wait, and the tries of one model call. It
 * adds one part to the line for each try, and takes the key's words for a retry away when
 * a call gets none. When a question's time equals what one model call may need, it takes
 * away each example whose call starts, marked data-needs-open.
 *
 * Throws an Error when one model call would need more time than a question has, because
 * the line could not show that.
 */
function drawTimeline(limits) {
  const whole = limits.request_deadline_seconds.value, wait = limits.llm_timeout_seconds.value;
  // why: a model call is one first try, then its retries.
  const tries = limits.llm_max_retries.value + 1;
  if (wait * tries > whole) throw new Error("limits.json gives a question less time than one model call may need.");
  const timeline = page.querySelector("[data-timeline]");
  // why: the content security policy blocks a style attribute in the page's HTML, and
  // lets a script set a property.
  for (const [name, value] of [["--whole", whole], ["--wait", wait], ["--tries", tries]]) timeline.style.setProperty(name, value);
  const line = timeline.querySelector("[data-line]");
  for (let attempt = 0; attempt < tries; attempt += 1) {
    const part = block("span", attempt === 0 ? "wait first" : "wait retry");
    part.dataset.linePart = "wait";
    line.append(part);
  }
  if (tries === 1) for (const words of timeline.querySelectorAll("[data-when-retries]")) words.remove();
  // why: the part of the line where a call may start then has no width. An example call
  // drawn there would stand in the waits, where no call can start. See the time check in
  // `generate`, in src/deploydesk/request_calls.py.
  if (wait * tries === whole) for (const example of timeline.querySelectorAll("[data-needs-open]")) example.remove();
}

/**
 * Returns the ids of the questions that the home page offers: the values of its list of
 * questions, read from the home page as the site serves it.
 * why: the home page's HTML is the one place that list is kept, so this page copies none
 * of it.
 *
 * Throws an Error when the home page can't be fetched or offers no question.
 */
async function questionsOffered() {
  const response = await fetch("/");
  if (!response.ok) throw new Error(`The home page: HTTP ${response.status}`);
  const home = new DOMParser().parseFromString(await response.text(), "text/html");
  const offered = new Set([...home.querySelectorAll("select[data-question-picker] option")].map(option => option.value));
  if (!offered.size) throw new Error("The home page offers no question in a list marked data-question-picker.");
  return offered;
}

/**
 * Takes a question's id and its recording. Returns what the entry shows:
 * {id, recording, date, calls, took, cost, priced}. `calls` are the model calls for each
 * of PURPOSES, in that order. `took` is the whole milliseconds of all steps, and `cost`
 * their cost in dollars, or null when it can't be known. `priced` holds one {word, model,
 * prices} for each of ROLES that the recording called a model in and has prices for.
 *
 * Throws an Error when the recording's count of calls for a purpose differs from the calls
 * that its step for that purpose holds, or when another step holds a model call.
 */
function entryOf(id, recording) {
  const {header, trace} = recording, visits = visitsOf(recording);
  const heldBy = step => visits.reduce((sum, visit) => sum + (visit.step === step ? visit.tokens.length : 0), 0);
  const calls = PURPOSES.map(([purpose, step]) => {
    const counted = trace.model_calls[purpose].application_calls;
    if (counted !== heldBy(step)) {
      throw new Error(`The recording of ${id} disagrees with itself: it counts ${counted} model calls for the purpose ${purpose}, and its step ${step} holds ${heldBy(step)}.`);
    }
    return counted;
  });
  const calling = new Set(PURPOSES.map(([, step]) => step));
  const stray = visits.find(visit => visit.tokens.length && !calling.has(visit.step));
  if (stray) throw new Error(`The recording of ${id} holds a model call on the step ${stray.step}, which calls no model.`);

  // why: answer review is the only step that calls the answer-review model, as `pricesFor`
  // in run.js has it. So a role was called when a step of its kind holds a model call.
  const called = role => visits.some(visit => visit.tokens.length && (visit.step === "review") === (role.step === "review"));
  const priced = ROLES.filter(role => called(role) && pricesFor(role.step, header))
    .map(role => ({word: role.word, model: role.model(header), prices: pricesFor(role.step, header)}));
  return {
    id, recording, calls, priced,
    date: header.run_at.slice(0, 10),
    took: visits.reduce((sum, visit) => sum + visit.tookMs, 0),
    cost: runCost(recording, visits),
  };
}

/** Takes the name of one of words.js's words. Returns it, or throws an Error when words.js has none by that name. */
function homeWord(name) {
  if (typeof WORDS[name] !== "string") throw new Error(`words.js has no words named ${name}.`);
  return WORDS[name];
}

/**
 * Makes one item of the page's list from an entry, as `entryOf` returns it. `offered` are
 * the ids that the home page offers: the item links to the home page only for one of them.
 */
function drawEntry({id, recording, date, calls, took, cost, priced}, offered) {
  const {header} = recording, entry = copy("entry");
  const write = (mark, value) => setText(entry.querySelector(mark), value);
  for (const name of entry.querySelectorAll("[data-home-word]")) setText(name, homeWord(name.dataset.homeWord));
  write("[data-entry-question]", recording.question.question);
  write("[data-run-date]", date);
  write("[data-run-model]", header.answer_model.name);
  if (header.review_on) write("[data-run-review-model]", header.review_model);
  else for (const row of entry.querySelectorAll("[data-when-review]")) row.remove();
  PURPOSES.forEach(([purpose], index) => write(`[data-entry-calls="${purpose}"]`, count(calls[index])));
  write("[data-run-time]", runTimeTaken(took));
  write("[data-run-cost]", cost === null ? WORDS.costUnknown : dollars(cost));

  const prices = entry.querySelector("[data-entry-prices]");
  for (const {word, model, prices: held} of priced) {
    const line = copy("price");
    setText(line.querySelector("[data-price-role]"), homeWord(word));
    setText(line.querySelector("[data-price-model]"), model);
    setText(line.querySelector("[data-price-note]"), WORDS.priceNote(date, held.input, held.output));
    prices.append(line);
  }
  if (!priced.length) prices.remove();

  const home = entry.querySelector("[data-when-on-home]");
  if (offered.has(id)) home.querySelector("[data-home-link]").href = `/?${new URLSearchParams({question: id})}`;
  else home.remove();
  const item = block("li", "box card stack gap-s-1", entry);
  item.dataset.recording = id;
  return item;
}

/**
 * Says which answer-review models the recordings priced differently. For each such model,
 * it adds a block from the template "difference", with each differing price and its date.
 * A model that every recording priced the same gets none.
 */
function showDifferences(entries) {
  const byModel = new Map();
  for (const {recording, date} of entries) {
    const {review_on: on, review_model: model, review_prices: prices} = recording.header;
    if (!on || !prices) continue;
    const held = byModel.get(model) ?? [];
    if (!held.some(one => one.date === date && one.input === prices.input && one.output === prices.output)) {
      held.push({date, input: prices.input, output: prices.output});
    }
    byModel.set(model, held);
  }
  const place = page.querySelector("[data-price-differences]");
  place.replaceChildren();
  for (const [model, held] of byModel) {
    if (new Set(held.map(one => `${one.input} ${one.output}`)).size < 2) continue;
    const difference = block("div", "stack gap-s-2", fill(copy("difference"), {model}));
    difference.toggleAttribute("data-price-difference", true);
    difference.dataset.reviewModel = model;
    const byDate = [...held].sort((first, second) => first.date.localeCompare(second.date));
    difference.querySelector("[data-difference-prices]").append(...byDate.map(one => fill(copy("difference-price"), one)));
    place.append(difference);
  }
}

/**
 * Puts entries in the page's order: the cheapest first. An entry whose cost can't be known
 * comes last, and entries that cost the same keep the order of manifest.json.
 */
function cheapestFirst(entries) {
  const rank = entry => entry.cost ?? Number.POSITIVE_INFINITY;
  return [...entries].sort((first, second) => rank(first) === rank(second) ? 0 : rank(first) < rank(second) ? -1 : 1);
}

fillDeepDive(page, async () => {
  const [limits, manifest, offered] = await Promise.all([dataFile("/data/limits.json"), loadManifest(), questionsOffered()]);
  if (!Array.isArray(manifest.recordings)) throw new Error("manifest.json holds no list of recordings.");
  const recordings = await Promise.all(manifest.recordings.map(id => dataFile(`/data/recordings/${encodeURIComponent(id)}.json`)));
  // why: every entry is worked out before the page changes, because a recording that
  // disagrees with itself must stop the page before it shows a figure.
  const entries = cheapestFirst(manifest.recordings.map((id, index) => entryOf(id, recordings[index])));
  showLimits(limits);
  drawTimeline(limits);
  showDifferences(entries);
  page.querySelector("[data-entries]").replaceChildren(...entries.map(entry => drawEntry(entry, offered)));
});
