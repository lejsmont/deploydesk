/**
 * The browser check of the deep dives that explain a step on worked examples: "Read the
 * question", "Plan the next step" and "Look up the account". A worked example is an element
 * marked data-example, which names its recorded question in data-recording. This check
 * holds everything an example shows of that question to the files in site/data/:
 * - the question, and the facts under "This recording";
 * - the path: the steps the question reached and the arrows it took, in order, and each
 *   step's time and model calls in the path's table;
 * - the way out of the page's step: the arrow taken and the step it led to;
 * - on "Read the question": the ticket request's action, its details and its id;
 * - on "Plan the next step": each pass's arrow, the step it led to, and the look-ups and
 *   searches finished before it;
 * - on "Look up the account": the look-up's id and outcome, each field of the record it
 *   returned, what the search added, the answer, and the count of records in each file.
 * It also follows each link a page makes to the Account records page, and reads the back
 * link that returns to the home page.
 *
 * A deep dive joins this check by sitting in site/steps/ and marking a worked example. The
 * deep dive "Search the policies" marks none, and search.mjs checks it.
 *
 * Each check returns a list of problems, and an empty list means it passed. `proveSteps`
 * first shows that the check fails on each page given planted recordings. `checkSteps`
 * then runs it on the site.
 *
 * The check reads what a page must show from the files in site/data/, never from the
 * page's own code. It takes two things from site/js/words.js: the function that turns a
 * field's key into words, and the words for a step's time.
 */
import {readFile} from "node:fs/promises";

import {WORDS, keyWords} from "../../../site/js/words.js";
import {withPolicy} from "./browser.mjs";
import {readDeepDives} from "./home.mjs";
import {lands, namedBy, readData} from "./sources.mjs";

const DATA = new URL("../../../site/data/", import.meta.url);
const PAGE = "[data-source-page]";
const RECORDS = "/account-records/";
// The recording's facts that an example shows under "This recording": the page's mark for
// each, and what a problem calls it.
const FACTS = [["data-run-date", "Recorded on"], ["data-run-model", "Answer model"], ["data-run-prompt", "Prompt version"], ["data-run-data", "Data version"]];
// The steps whose runs count towards a question's limit of look-ups and searches.
const COUNTED = ["account", "search"];
// The label DeployDesk puts in front of the account facts it adds to a search.
const FACTS_LABEL = /\n*Observed account facts:\s*/;

const same = (first, second) => JSON.stringify(first) === JSON.stringify(second);

/**
 * Return the text a page must show for a value from a data file: a string as it is, and
 * anything else as its JSON text.
 * why: the check states this itself, without site/js/text.js, so the two can be compared.
 */
const shown = value => typeof value === "string" ? value : JSON.stringify(value, null, 2);

/** Return a time in whole milliseconds as a page shows it. */
const timeText = ms => ms === 0 ? WORDS.underOneMs : WORDS.ms(ms);

/** Return the recording of the question `id`, read from site/data/recordings/. */
async function readRecording(id) {
  return JSON.parse(await readFile(new URL(`recordings/${encodeURIComponent(id)}.json`, DATA), "utf8"));
}

/**
 * Return a recording's visits, in order: each time the question reached a step. Each is
 * {step, pass, arrow, took, calls, result}: `arrow` is the id of the arrow that led there,
 * or null for the first, `took` the whole milliseconds the step took, and `calls` its
 * model calls.
 * why: the check reads the events itself, without site/js/run.js, so the two can be compared.
 */
function visitsIn(recording) {
  const visits = [];
  let arrow = null, started = 0;
  for (const event of recording.events) {
    if (event.event === "arrow_taken") arrow = event.arrow;
    if (event.event === "step_started") started = event.at;
    if (event.event === "step_finished") {
      visits.push({step: event.step, pass: event.pass, arrow, took: event.at - started, calls: event.tokens.length, result: event.result});
      arrow = null;
    }
  }
  return visits;
}

/**
 * Wait until the page on show has drawn its examples, and return the id of the step it
 * explains. Throws an Error that names the page when its data couldn't load.
 */
async function filled(page) {
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.pageState, {}, PAGE);
  const shows = await page.$eval(PAGE, element => ({state: element.dataset.pageState, step: element.dataset.step ?? null}));
  if (shows.state !== "ready") throw new Error(`The page couldn't draw its examples at ${page.url()}: its state is "${shows.state}"`);
  return shows.step;
}

/** Read what every worked example on the page shows, by the page's marks. */
function read(page) {
  return page.evaluate((facts, pageSelector) => {
    const text = (root, selector) => root.querySelector(selector)?.textContent ?? null;
    const keyed = (root, mark) => Object.fromEntries([...root.querySelectorAll(`[${mark}]`)].map(cell => [cell.getAttribute(mark), cell.textContent]));
    const way = element => element ? {arrow: element.dataset.arrow ?? null, step: element.dataset.step ?? null} : null;
    const root = document.querySelector(pageSelector);
    return {
      piles: [...root.querySelectorAll("[data-file]")].map(pile => ({file: pile.dataset.file, count: text(pile, '[data-field="count"]')})),
      examples: [...root.querySelectorAll("[data-example]")].map(example => ({
        recording: example.dataset.recording,
        question: text(example, "[data-question]"),
        facts: facts.map(([mark]) => text(example, `[${mark}]`)),
        path: [...example.querySelectorAll("[data-path] > li")].map(stop => ({step: stop.dataset.step, arrow: stop.dataset.arrow ?? null})),
        rows: [...example.querySelectorAll("[data-path-rows] > tr")].map(row => ({step: row.dataset.step, cells: [...row.children].slice(1).map(cell => cell.textContent)})),
        // why: a pass holds a way of its own. The way out of the page's step is the one in no pass.
        way: way([...example.querySelectorAll("[data-way]")].find(element => !element.closest("[data-pass]"))),
        took: text(example, "[data-step-took]"),
        calls: text(example, "[data-step-calls]"),
        runCalls: text(example, "[data-run-calls]"),
        ticket: keyed(example, "data-ticket-field"),
        lookUp: keyed(example, "data-look-up-field"),
        record: keyed(example, "data-record-field"),
        recordLink: example.querySelector("[data-record-link] a")?.getAttribute("href") ?? null,
        passes: [...example.querySelectorAll("li[data-pass]")].map(pass => ({
          pass: pass.dataset.pass, arrow: pass.dataset.arrow, step: pass.dataset.step, used: pass.dataset.used,
          usedShown: text(pass, '[data-field="used"]'), took: text(pass, '[data-field="took"]'), way: way(pass.querySelector("[data-way]")),
          decided: [...pass.querySelectorAll("[data-rule]")].filter(rule => rule.dataset.ruleState === "decided").map(rule => rule.dataset.ruleArrow),
        })),
        passRows: [...example.querySelectorAll("[data-pass-rows] > tr")].map(row => row.dataset.pass),
        usedInAll: example.querySelector("[data-used-in-all]")?.dataset.usedInAll ?? null,
        searchAdded: text(example, "[data-search-added]"),
        answer: text(example, "[data-answer]"),
      })),
    };
  }, FACTS, PAGE);
}

/**
 * Compare one worked example, as `read` returns it, with its recording. `step` is the id
 * of the step that the page explains, and `fixtures` what fixtures.json holds. Returns
 * {problems, arrows, values}: the counts of arrows and of other values it compared.
 */
function compare(on, recording, step, fixtures) {
  const problems = [], id = on.recording, visits = visitsIn(recording);
  let values = 0;
  /** Report a problem unless the page shows `wanted` for the thing a problem calls `name`. */
  const hold = (name, found, wanted) => {
    values += 1;
    if (found !== wanted) problems.push(`${name}, for ${id}: ${found}. In the recording: ${wanted}`);
  };
  if (on.question !== recording.question.question) problems.push(`The question on the page differs from its recording's, for ${id}: "${on.question}"`);
  const {header} = recording;
  const facts = [header.run_at.slice(0, 10), header.answer_model.name, header.prompt_version, header.data_version];
  FACTS.forEach(([, name], index) => hold(`${name} on the page`, on.facts[index], facts[index]));

  // The path, and its table.
  const steps = visits.map(visit => visit.step), arrows = visits.slice(1).map(visit => visit.arrow);
  if (!same(on.path.map(stop => stop.step), steps)) {
    problems.push(`Steps on the path, for ${id}: ${on.path.map(stop => stop.step).join(", ") || "none"}. The recording's steps: ${steps.join(", ")}`);
  }
  const drawn = on.path.slice(1).map(stop => stop.arrow);
  if (!same(drawn, arrows) || on.path[0]?.arrow) {
    problems.push(`Arrows on the path, for ${id}: ${drawn.join(", ") || "none"}. The recording's arrows: ${arrows.join(", ") || "none"}`);
  }
  if (!same(on.rows.map(row => row.step), steps)) problems.push(`The path's table doesn't hold the recording's steps in order, for ${id}`);
  on.rows.forEach((row, index) => {
    const visit = visits[index];
    if (visit && !same(row.cells, [timeText(visit.took), String(visit.calls)])) {
      problems.push(`The path's table, at step ${index + 1}, for ${id}: ${row.cells.join(" | ")}. In the recording: ${timeText(visit.took)} | ${visit.calls}`);
    }
  });

  // The way out of the page's step, with its time and its model calls. A page that shows
  // one pass after another has no single way out.
  const at = visits.findIndex(visit => visit.step === step);
  const here = visits[at], next = visits[at + 1];
  if (!here || !next) return {problems: [...problems, `The recording of ${id} never reached the step ${step}, or ends at it`], arrows: arrows.length, values};
  if (on.way) {
    hold("The arrow out of this step", on.way.arrow, next.arrow);
    hold("The step that the arrow led to", on.way.step, next.step);
    hold("The step's time", on.took, timeText(here.took));
    if (on.calls !== null) hold("The step's model calls", on.calls, String(here.calls));
  } else if (!on.passes.length) {
    problems.push(`The example shows no way out of its step, for ${id}`);
  }
  if (on.runCalls !== null) hold("Model calls in every step together", on.runCalls, String(visits.reduce((sum, visit) => sum + visit.calls, 0)));

  // The ticket request that the first step saved.
  const ticket = step === "read" ? here.result.ticket_request : null;
  if (ticket) {
    const wanted = {action: ticket.action, ...ticket.details, ...recording.answer.proposal_id === null ? {} : {id: recording.answer.proposal_id}};
    for (const [key, value] of Object.entries(wanted)) hold(`The ticket request's ${key}`, on.ticket[key] ?? "not shown", shown(value));
    if (Object.keys(on.ticket).length !== Object.keys(wanted).length) problems.push(`The ticket request shows fields that the recording lacks, for ${id}`);
  } else if (Object.keys(on.ticket).length) {
    problems.push(`The example shows a ticket request, and the recording of ${id} saved none in this step`);
  }

  // Each pass of the planning step.
  if (step === "plan") {
    let used = 0;
    const wanted = [];
    visits.forEach((visit, index) => {
      if (visit.step === step) wanted.push({pass: String(visit.pass), arrow: visits[index + 1]?.arrow, step: visits[index + 1]?.step, used, took: timeText(visit.took)});
      if (COUNTED.includes(visit.step)) used += 1;
    });
    if (on.passes.length !== wanted.length) problems.push(`Passes on the page, for ${id}: ${on.passes.length}. In the recording: ${wanted.length}`);
    on.passes.forEach((pass, index) => {
      const due = wanted[index];
      if (!due) return;
      hold(`The arrow out of pass ${due.pass}`, pass.arrow, due.arrow);
      hold(`The step that pass ${due.pass} led to`, pass.step, due.step);
      hold(`Look-ups and searches before pass ${due.pass}`, pass.used, String(due.used));
      hold(`Look-ups and searches shown in pass ${due.pass}`, pass.usedShown, String(due.used));
      hold(`The time of pass ${due.pass}`, pass.took, due.took);
      if (!same(pass.decided, [due.arrow])) problems.push(`The rule marked as deciding pass ${due.pass}, for ${id}: ${pass.decided.join(", ") || "none"}. The recording's arrow: ${due.arrow}`);
      if (pass.way?.arrow !== due.arrow || pass.way?.step !== due.step) problems.push(`The way drawn out of pass ${due.pass} isn't the recording's, for ${id}`);
    });
    if (!same(on.passRows, wanted.map(pass => pass.pass))) problems.push(`The passes' table doesn't hold the recording's passes in order, for ${id}`);
    hold("Look-ups and searches the question used", on.usedInAll, String(used));
  }

  // The look-up, and the record it returned.
  if (step === "account") {
    const lookUp = recording.tool_evidence[here.pass - 1], record = here.result.look_up_record?.data;
    for (const [key, value] of Object.entries({...lookUp.args, outcome: lookUp.outcome})) {
      hold(key === "outcome" ? "The look-up's outcome" : `The look-up's ${key}`, on.lookUp[key] ?? "not shown", shown(value));
    }
    if (record) {
      for (const [key, value] of Object.entries(record)) hold(`The record's field ${key}`, on.record[key] ?? "not shown", shown(value));
      if (Object.keys(on.record).length !== Object.keys(record).length) problems.push(`The record shows fields that the recording lacks, for ${id}`);
      const linked = on.recordLink ? namedBy(on.recordLink, {policies: [], fixtures})?.record : null;
      if (!same(linked, record)) problems.push(`The record's link doesn't name the record that the look-up returned, for ${id}: ${on.recordLink}`);
    } else if (Object.keys(on.record).length || on.recordLink) {
      problems.push(`The example shows a record, and the look-up of ${id} returned none`);
    }
    if (on.searchAdded !== null) {
      hold("What the search added", on.searchAdded, recording.trace.retrieval_steps[0]?.query.split(FACTS_LABEL)[1]?.trim() ?? "nothing");
    }
    if (on.answer !== null) hold("The answer", on.answer, recording.answer.text);
  }
  return {problems, arrows: arrows.length, values};
}

/**
 * Compare every worked example on the page on show with the files in site/data/. Returns
 * {problems, examples, arrows, values, shows}: the counts of what it compared, and `shows`,
 * the kinds of thing that the page's examples hold: "ticket", "record", "failed" for a
 * look-up that failed, and "passes".
 */
export async function examples(page) {
  const step = await filled(page);
  const on = await read(page), {fixtures} = await readData();
  const problems = [], shows = new Set();
  let arrows = 0, values = 0;
  if (!on.examples.length) problems.push("The page marks no worked example");
  for (const pile of on.piles) {
    const held = fixtures[pile.file]?.length;
    if (Number(pile.count?.replaceAll(",", "")) !== held) problems.push(`Records in ${pile.file}, on the page: ${pile.count}. In fixtures.json: ${held}`);
  }
  for (const example of on.examples) {
    const recording = await readRecording(example.recording);
    const result = compare(example, recording, step, fixtures);
    problems.push(...result.problems);
    arrows += result.arrows;
    values += result.values;
    const visit = visitsIn(recording).find(held => held.step === step);
    if (step === "read" && visit?.result.ticket_request) shows.add("ticket");
    if (step === "plan") shows.add("passes");
    if (step === "account") shows.add(visit?.result.look_up_record ? "record" : "failed");
  }
  return {problems, examples: on.examples.length, arrows, values, shows};
}

/**
 * Follow each link that the page on show makes to the Account records page. A link to a
 * record must land on that record, in view and marked, with the fields that fixtures.json
 * holds. A link to another place there must land on an element with that address, in
 * view, that holds at least one record. Returns {problems, links}.
 */
export async function recordLinks(page) {
  await filled(page);
  const home = page.url(), data = await readData();
  const links = [...new Set(await page.$$eval("main a[href]", (anchors, start) => anchors.map(anchor => anchor.getAttribute("href"))
    .filter(href => href.startsWith(`${start}#`)), RECORDS))];
  const problems = [];
  for (const href of links) {
    const wanted = namedBy(href, data), url = new URL(href, home).href;
    problems.push(...wanted ? await lands(page, url, wanted) : await landsOnRecords(page, url));
  }
  return {problems, links: links.length};
}

/**
 * Load the address `url` afresh, and report a problem unless the element it names is in
 * view, below the menu, and holds at least one record.
 */
async function landsOnRecords(page, url) {
  await page.goto("about:blank");
  await page.goto(url, {waitUntil: "load"});
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.pageState, {}, PAGE);
  const address = decodeURIComponent(new URL(url).hash);
  const found = await page.evaluate(id => {
    const target = document.getElementById(id);
    return target && {
      top: Math.round(target.getBoundingClientRect().top),
      menuBottom: Math.round(document.querySelector("body > header")?.getBoundingClientRect().bottom ?? 0),
      windowHeight: innerHeight,
      records: target.querySelectorAll("[data-record]").length,
    };
  }, address.slice(1));
  if (!found) return [`No element has the address ${address}`];
  const problems = [];
  if (found.top < found.menuBottom - 1 || found.top >= found.windowHeight) {
    problems.push(`Not brought into view: ${address}. Its top is at ${found.top} px, and the window shows ${found.menuBottom} to ${found.windowHeight} px`);
  }
  if (!found.records) problems.push(`The place holds no record: ${address}`);
  return problems;
}

/**
 * Report a problem unless the page's back link returns to the question and the step that
 * the page's address names. `page` shows a deep dive opened as the home page opens it, at
 * ?question=<id>&step=<n>.
 */
export async function backLink(page) {
  const asked = new URL(page.url()).searchParams;
  const wanted = `/?${new URLSearchParams({question: asked.get("question"), step: asked.get("step")})}`;
  const links = await page.$$eval("a[data-back-link]", anchors => anchors.map(anchor => anchor.getAttribute("href")));
  if (!links.length) return ["The page has no back link"];
  return links.filter(href => href !== wanted).map(href => `The back link leads to ${href}, not to ${wanted}`);
}

/**
 * Runs in the page before its scripts. It changes what the page reads from every recording,
 * so the page shows a run that the files in site/data/ don't hold:
 * - the question and the prompt version gain words;
 * - each arrow becomes another arrow that the same page has words for;
 * - a saved ticket request gets another action and another customer id;
 * - the record that a look-up returned gets another plan;
 * - a look-up that failed gets another outcome.
 */
function plantData() {
  const others = {
    "read-plan": "read-ticket", "read-ticket": "read-plan", "tool-it-lacks": "blank-question",
    "plan-account": "plan-search", "plan-search": "plan-draft", "plan-draft": "plan-account",
    "account-plan": "account-check", "account-check": "account-plan",
  };
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    if (!String(request[0]).includes("/data/recordings/")) return response;
    const held = await response.json();
    held.question.question += " Planted words.";
    held.header.prompt_version = "planted";
    for (const event of held.events) {
      if (event.event === "arrow_taken") event.arrow = others[event.arrow] ?? event.arrow;
      const result = event.result ?? {};
      if (result.ticket_request) {
        result.ticket_request.action = "planted_action";
        result.ticket_request.details.customer_id = "cus_planted";
      }
      if (result.look_up_record) result.look_up_record.data.plan = "Planted";
    }
    for (const lookUp of held.tool_evidence) {
      if (lookUp.outcome !== "ok") lookUp.outcome = "planted_outcome";
    }
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

// What the check must report for each kind of thing a page's examples hold, when the page
// is given planted recordings.
const PLANTED = {
  every: ["The question on the page differs", "Prompt version on the page", "Arrows on the path"],
  ticket: ["The ticket request's action", "The ticket request's customer_id", "The arrow out of this step"],
  passes: ["The arrow out of pass 1", "The rule marked as deciding pass 1"],
  record: ["The record's field plan", "The arrow out of this step"],
  failed: ["The look-up's outcome"],
};

/** Return the address of each deep dive in site/steps/ that marks a worked example. */
async function pagesWithExamples(browser, base, withPage) {
  const pages = [];
  for (const address of [...await readDeepDives()].sort()) {
    const marked = await withPage(browser, `${base}${address}`, {}, page => page.$$eval("[data-example]", found => found.length));
    if (marked) pages.push(address);
  }
  return pages;
}

/**
 * Show that the check fails on each page given planted recordings, and throw an Error if
 * it passes or misses a planted difference. Then show that the two smaller checks fail on
 * their plants. `withPage(browser, url, settings, check)` comes from check.mjs.
 *
 * why: no planted page holds the site's data. So the check runs on the site's own pages,
 * each given recordings that differ from the files.
 */
export async function proveSteps(browser, base, withPage) {
  const proven = new Set();
  for (const address of await pagesWithExamples(browser, base, withPage)) {
    const {shows} = await withPage(browser, `${base}${address}`, {}, withPolicy(examples));
    const planted = await withPage(browser, `${base}${address}`, {}, withPolicy(async page => {
      await page.evaluateOnNewDocument(plantData);
      await page.reload({waitUntil: "load"});
      return (await examples(page)).problems;
    }));
    const expected = ["every", ...shows].flatMap(kind => PLANTED[kind]);
    const missed = expected.filter(start => !planted.some(problem => problem.startsWith(start)));
    if (missed.length) {
      throw new Error(`The check of the deep dive at ${address} missed planted data: ${missed.join(" | ")}. It reported: ${planted.join(" | ") || "no failures"}`);
    }
    for (const kind of shows) proven.add(kind);
    console.log(`Deep dive at ${address}, given planted recordings, failed as expected: ${planted.join(" | ")}`);
  }
  // why: the proof above covers only what the pages hold today. If no page showed a ticket
  // request, a record, a failed look-up or a pass, that part of the check would go unproven.
  const unproven = Object.keys(PLANTED).filter(kind => kind !== "every" && !proven.has(kind));
  if (unproven.length) throw new Error(`No deep dive holds an example to prove these parts of the check on: ${unproven.join(", ")}`);

  const nowhere = await withPage(browser, `${base}${RECORDS}`, {}, page => landsOnRecords(page, `${base}${RECORDS}#no-such-place`));
  if (!same(nowhere, ["No element has the address #no-such-place"])) {
    throw new Error(`The check of a link to the Account records page passed or failed for the wrong reason: ${nowhere.join(" | ") || "no failures"}`);
  }
  console.log(`Account records page with an address that no element has failed as expected: ${nowhere.join(" | ")}`);
  const plain = await withPage(browser, `${base}/__plants__/deep-dive-plain.html?question=planted_question&step=2`, {}, backLink);
  if (!same(plain, ["The back link leads to /, not to /?question=planted_question&step=2"])) {
    throw new Error(`The back link check passed or failed for the wrong reason on a plain back link: ${plain.join(" | ") || "no failures"}`);
  }
  console.log(`Plant deep-dive-plain.html, read by the back link check, failed as expected: ${plain.join(" | ")}`);
}

/**
 * Run the checks on each of the site's deep dives that marks a worked example, print one
 * line for each visit, and return true if any failed. Each line holds the check's problems
 * and the policy check's for that visit: each console error, failed request and blocked
 * file.
 *
 * The examples are compared at the narrowest and the widest screen. `widths` are the
 * widths check.mjs opens every page at, and `withPage` comes from it.
 */
export async function checkSteps(browser, base, withPage, widths) {
  let failed = false;
  for (const address of await pagesWithExamples(browser, base, withPage)) {
    let name = address, question = null;
    const visit = (label, query, settings, check, detail = () => "passed") =>
      withPage(browser, `${base}${address}${query}`, settings, async (page, seen) => {
        await filled(page);
        name = await page.$eval("h1", heading => heading.textContent.trim());
        question ??= await page.$eval("[data-example]", example => example.dataset.recording);
        const result = await withPolicy(check)(page, seen);
        const problems = Array.isArray(result) ? result : result.problems;
        if (problems.length) {
          failed = true;
          console.error(`${name} — ${label}: FAILED. ${problems.join(" | ")}`);
        } else {
          console.log(`${name} — ${label}: ${detail(result)}.`);
        }
      });
    for (const width of [widths[0], widths.at(-1)]) {
      await visit(`The worked examples, ${width} px`, "", {width}, examples,
        result => `passed. Examples: ${result.examples}. Arrows compared: ${result.arrows}. Other values compared: ${result.values}`);
    }
    await visit("Links to the Account records page", "", {}, recordLinks, result => `passed. Links: ${result.links}`);
    await visit("Back link", `?question=${question}&step=2`, {}, backLink);
  }
  return failed;
}
