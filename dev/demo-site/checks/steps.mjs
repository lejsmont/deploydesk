/**
 * The browser check of the deep dives that explain a step on worked examples: "Read the
 * question", "Plan the next step", "Look up the account", "Write a draft", "Check the
 * result", "Review, if switched on", "Answer, or a handoff that the draft wrote", "Decline"
 * and "Hand off". A worked example is an element marked data-example, which names its
 * recorded question in data-recording. This check holds everything an example shows of that
 * question to the files in site/data/:
 * - the question, and the facts under "This recording";
 * - the path: the steps the question reached and the arrows it took, in order, and each
 *   step's time and model calls in the path's table;
 * - the way out of the page's step: the arrow taken and the step it led to;
 * - on "Read the question": the ticket request's action, its details and its id;
 * - on "Plan the next step": each pass's arrow, the step it led to, the rule marked as
 *   deciding it, and the look-ups finished before it;
 * - on "Look up the account": the look-up's id and outcome, each field of the record it
 *   returned, what the search added, the answer, and the count of records in each file;
 * - on "Write a draft": the chunks handed to the answer model, in order, the record that a
 *   look-up returned, the customer's message that one chunk quotes, the draft's words, its
 *   citations, its handoff choice and its confidence, the ticket requests saved, and the
 *   step's tokens;
 * - on "Check the result": the reply's draft, the chunks found with those the reply
 *   cites, the counts beside each check, and the check's verdict. Beside the check of the
 *   draft's account facts: how many look-ups found a record, and each such record's plan;
 * - on "Review, if switched on": the draft, the chunks found with those the draft cites
 *   and those the reason names, the check's verdict, answer review's verdict, its reason
 *   and the chunks it names, the answer-review model, whether the answer is the draft,
 *   the times in the row of bars, and the step's tokens;
 * - on the three pages of the steps that end a question: the arrow into the last step, and
 *   the reply's words, its citations and its handoff choice;
 * - on "Answer, or a handoff that the draft wrote": the draft with its citations and its
 *   handoff choice, the chunks found, the check's verdict, whether answer review was on,
 *   whether the reply is the draft, and the draft's time and tokens;
 * - on "Decline": the chunks found; each draft and its check's verdict; each reading's
 *   verdict, reason, time and tokens; the answer-review model; the times in the row of
 *   bars; and what the question's model calls cost;
 * - on "Hand off": the ticket request's change, its words, its customer id and its id, the
 *   first step's time, the look-ups and searches made, and the cost.
 * A chunk must show as a link to its place on the Policies page, named by its document's
 * title and its number, never by its id.
 * The one id a page may show is an id that a draft cites and no policy document holds. Each
 * page that shows a draft's cited chunks is given recordings whose drafts cite such an id,
 * and must show it as text with no link, beside a note.
 * It also follows each link a page makes to the Account records page and to the Policies
 * page, and reads the back link that returns to the home page.
 * A page that lists the look-up words for a customer id marks those words in a recorded
 * question. Such a page is given a question that holds "plans", "PLAN" and "airplanes", and
 * must mark the first two whole and nothing in the third.
 *
 * A deep dive joins this check by sitting in site/steps/ and marking a worked example. The
 * deep dive "Search the policies" marks none, and search.mjs checks it.
 *
 * Each check returns a list of problems, and an empty list means it passed. `proveSteps`
 * first shows that the check fails on each page given planted recordings. `checkSteps`
 * then runs it on the site.
 *
 * The check reads what a page must show from the files in site/data/, never from the
 * page's own code. It takes five things from site/js/words.js: the function that turns a
 * field's key into words, and the words for a step's time, for a count of tokens, for a
 * chunk's name, and for the note beside an id that names no chunk.
 */
import {readFile} from "node:fs/promises";

import {WORDS, keyWords} from "../../../site/js/words.js";
import {withPolicy} from "./browser.mjs";
import {readDeepDives, readRecordings} from "./home.mjs";
import {lands, namedBy, readData} from "./sources.mjs";

const DATA = new URL("../../../site/data/", import.meta.url);
const PAGE = "[data-source-page]";
const RECORDS = "/account-records/";
const POLICIES = "/policies/";
// A message that a chunk quotes: the words between a pair of straight double quotes.
const QUOTED = /"([^"]+)"/;
// A chunk's id, as a recorded reason writes it.
const CHUNK_ID = /[\w.-]+::chunk-\d+/g;
// The recording's facts that an example shows under "This recording": the page's mark for
// each, and what a problem calls it.
const FACTS = [["data-run-date", "Recorded on"], ["data-run-model", "Answer model"], ["data-run-prompt", "Prompt version"], ["data-run-data", "Data version"]];
// The step whose runs count towards a question's limit on look-ups.
// why: only a look-up spends that limit, and a failed one does too. The search runs at
// most once for each question, and no limit counts it. See `_plan_node` in src/deploydesk/answer.py.
const COUNTED = ["account"];
// The steps that fetch evidence, which "Hand off" counts for its worked example: a count
// of what ran, and no limit.
const FETCHES = ["account", "search"];
// The label DeployDesk puts in front of the account facts it adds to a search.
const FACTS_LABEL = /\n*Observed account facts:\s*/;
// The deep dives of the steps that end a question, by the step each page names: the ids of
// the steps a recording on that page may end at.
// why: the loop's two handoff steps share one deep dive, as the home page's links show.
const ENDS = {answer: ["answer"], decline: ["decline"], handoff: ["handoff", "ticket"]};
// The parts of a ticket request that "Hand off" has a place for.
const TICKET_DETAILS = ["request", "customer_id"];
// why: the recording's prices are dollars for a million tokens.
const TOKENS_PER_PRICE = 1_000_000;

const same = (first, second) => JSON.stringify(first) === JSON.stringify(second);

/**
 * Return the text a page must show for a value from a data file: a string as it is, and
 * anything else as its JSON text.
 * why: the check states this itself, without site/js/text.js, so the two can be compared.
 */
const shown = value => typeof value === "string" ? value : JSON.stringify(value, null, 2);

/** Return a time in whole milliseconds as a page shows it. */
const timeText = ms => ms === 0 ? WORDS.underOneMs : WORDS.ms(ms);

/** Return the tokens of a visit's model calls as a page shows them: all in, then all out. */
const tokensText = visit => WORDS.tokensInOut(...["input_tokens", "output_tokens"].map(key => visit.tokens.reduce((sum, call) => sum + call[key], 0)));

/**
 * Return a Map from each chunk's id to the name a page must show for it: its document's
 * title and its number in the document, counted from 1.
 * why: the check states this itself, without site/js/parts.js, so the two can be compared.
 */
const chunkNames = policies => new Map(policies.flatMap(policy => policy.chunks.map((chunk, index) => [chunk.id, WORDS.chunk(policy.title, index + 1)])));

/**
 * Return what a recording's model calls cost, as a page shows it: each call's tokens times
 * its model's prices, added up. Answer review is the only step that calls the
 * answer-review model.
 * why: the check states this itself, without site/js/run.js, so the two can be compared.
 */
function costText(recording, visits) {
  let millionths = 0;
  for (const visit of visits) {
    const prices = visit.step === "review" ? recording.header.review_prices : recording.header.answer_prices;
    for (const call of visit.tokens) millionths += call.input_tokens * prices.input + call.output_tokens * prices.output;
  }
  return millionths === 0 ? "$0" : `$${(millionths / TOKENS_PER_PRICE).toFixed(6)}`;
}

/** Return the recording of the question `id`, read from site/data/recordings/. */
async function readRecording(id) {
  return JSON.parse(await readFile(new URL(`recordings/${encodeURIComponent(id)}.json`, DATA), "utf8"));
}

/**
 * Return a recording's visits, in order: each time the question reached a step. Each is
 * {step, pass, arrow, took, calls, tokens, result}: `arrow` is the id of the arrow that led
 * there, or null for the first, `took` the whole milliseconds the step took, `calls` its
 * model calls, and `tokens` the tokens of each call.
 * why: the check reads the events itself, without site/js/run.js, so the two can be compared.
 */
function visitsIn(recording) {
  const visits = [];
  let arrow = null, started = 0;
  for (const event of recording.events) {
    if (event.event === "arrow_taken") arrow = event.arrow;
    if (event.event === "step_started") started = event.at;
    if (event.event === "step_finished") {
      visits.push({step: event.step, pass: event.pass, arrow, took: event.at - started, calls: event.tokens.length, tokens: event.tokens, result: event.result});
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
    // Each chunk of a list: the id it is marked with, its tags, and its link's words and address.
    const chunkList = list => [...list?.children ?? []].map(item => ({
      chunk: item.dataset.chunk ?? null, tags: item.dataset.tags ?? null,
      name: item.querySelector("a")?.textContent ?? null, href: item.querySelector("a")?.getAttribute("href") ?? null,
    }));
    const draft = slot => slot && {
      handsOff: slot.dataset.handsOff ?? null, text: text(slot, "[data-draft-text]"), cites: chunkList(slot.querySelector("[data-draft-cites]")),
      citesShown: text(slot, '[data-field="cites"]'), confidence: text(slot, '[data-field="confidence"]'),
    };
    const note = held => held && {
      chunk: held.dataset.chunk ?? null, place: held.dataset.place ?? null, link: chunkList(held.querySelector("[data-note-chunk]")),
      text: text(held, "[data-note-text]"), quote: text(held, '[data-mark="quote"]'),
    };
    const reply = slot => slot && {
      handsOff: slot.dataset.handsOff ?? null, text: text(slot, "[data-reply-text]"), citesShown: text(slot, '[data-field="cites"]'),
      hasCites: Boolean(slot.querySelector("[data-reply-cites]")), cites: chunkList(slot.querySelector("[data-reply-cites]")),
      confidence: text(slot, '[data-field="confidence"]'),
    };
    const review = (example, reason) => reason && {
      verdict: text(example, "[data-review-verdict]"), reason: reason.textContent,
      links: [...reason.querySelectorAll("a")].map(link => link.getAttribute("href")),
      names: chunkList(example.querySelector("[data-review-names]")), namesShown: text(example, '[data-field="names"]'),
      model: text(example, "[data-run-review-model]"), same: example.querySelector("[data-went-out]")?.dataset.same ?? null,
    };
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
          // Two rules lead to Decline on one arrow. Each names the arrow into a pass that it can decide.
          decidedAfter: pass.querySelector('[data-rule][data-rule-state="decided"]')?.dataset.ruleAfter ?? null,
        })),
        passRows: [...example.querySelectorAll("[data-pass-rows] > tr")].map(row => row.dataset.pass),
        usedInAll: example.querySelector("[data-used-in-all]")?.dataset.usedInAll ?? null,
        searchAdded: text(example, "[data-search-added]"),
        answer: text(example, "[data-answer]"),
        chunksFound: chunkList(example.querySelector("[data-chunks-found]")),
        chunksCount: text(example, "[data-chunks-count]"),
        requestQuestion: text(example, "[data-request-question]"),
        recordsCount: text(example, "[data-records-count]"),
        draft: draft(example.querySelector("[data-draft]")),
        note: note(example.querySelector("[data-note]")),
        ticketsSaved: text(example, "[data-tickets-saved]"),
        tokens: text(example, "[data-step-tokens]"),
        verdict: text(example, "[data-check-verdict]"),
        found: text(example, '[data-field="found"]'),
        citesFound: text(example, '[data-field="cites-found"]'),
        records: text(example, '[data-field="records"]'),
        recordPlan: text(example, '[data-field="record-plan"]'),
        review: review(example, example.querySelector("[data-review-reason]")),
        reply: reply(example.querySelector("[data-reply]")),
        wentOut: example.querySelector("[data-went-out]")?.dataset.same ?? null,
        reviewOn: example.querySelector("[data-review-state]")?.dataset.reviewOn ?? null,
        reviewModel: text(example, "[data-run-review-model]"),
        drafted: [...example.querySelectorAll("[data-drafted]")].map(place => ({draft: draft(place.querySelector("[data-draft]")), verdict: text(place, "[data-check-verdict]")})),
        readings: [...example.querySelectorAll("[data-reading]")].map(place => ({
          verdict: place.querySelector("[data-review-verdict]")?.dataset.verdict ?? null, reason: text(place, "[data-review-reason]"),
          links: [...place.querySelectorAll("[data-review-reason] a")].map(link => link.getAttribute("href")),
          took: text(place, "[data-step-took]"), calls: text(place, "[data-step-calls]"), tokens: text(place, "[data-step-tokens]"),
        })),
        runCost: text(example, "[data-run-cost]"),
        runFetches: text(example, "[data-run-fetches]"),
        ticketChange: example.querySelector("[data-ticket-change]")?.dataset.change ?? null,
        ticketWords: text(example, "[data-ticket-words]"),
        ticketId: text(example, "[data-ticket-id]"),
        ticketCustomer: example.querySelector("[data-ticket-customer]")?.dataset.customer ?? null,
        bars: [...example.querySelectorAll("[data-bar-step]")].map(row => ({
          step: row.dataset.barStep, took: row.dataset.took ?? null, shown: text(row, '[data-field="took"]'),
          share: Number(row.querySelector("[data-bar]")?.getAttribute("width")) / Number(row.querySelector("svg")?.getAttribute("viewBox").split(" ")[2]),
        })),
      })),
    };
  }, FACTS, PAGE);
}

/**
 * Compare one worked example, as `read` returns it, with its recording. `step` is the id
 * of the step that the page explains, and `data` what `readData` returns: the policy
 * documents and the account records. Returns {problems, arrows, values}: the counts of
 * arrows and of other values it compared.
 */
function compare(on, recording, step, data) {
  const problems = [], id = on.recording, visits = visitsIn(recording);
  const {fixtures} = data, names = chunkNames(data.policies);
  let values = 0;
  /** Report a problem unless the page shows `wanted` for the thing a problem calls `name`. */
  const hold = (name, found, wanted) => {
    values += 1;
    if (found !== wanted) problems.push(`${name}, for ${id}: ${found}. In the recording: ${wanted}`);
  };
  /**
   * Report a problem unless a list of chunks on the page holds the chunks `ids`, in order,
   * each as a link to its place on the Policies page, named by its title and number.
   * `tags` maps a tag's name to the ids of the chunks that must carry it.
   */
  const holdChunks = (name, shown, ids, tags = {}) => {
    hold(name, shown.map(item => item.chunk).join(", ") || "none", ids.join(", ") || "none");
    for (const item of shown) {
      if (item.name !== names.get(item.chunk) || item.href !== `${POLICIES}#${encodeURI(item.chunk)}`) {
        problems.push(`A chunk isn't a link to its place, named by its title and number, for ${id}: "${item.name}" at ${item.href}`);
      }
      const due = Object.keys(tags).filter(tag => tags[tag].includes(item.chunk)).join(" ");
      if (item.tags !== due) problems.push(`The tags on a chunk, for ${id}: "${item.tags}" on ${item.chunk}. In the recording: "${due}"`);
    }
  };
  /**
   * Report a problem unless the page shows `draft`: its words, its citations and its handoff
   * choice. `drawn` is the draft as the page shows it, and `which` what a problem calls it.
   */
  const holdDraft = (draft, drawn = on.draft, which = "The draft") => {
    if (!drawn || typeof draft?.text !== "string") return problems.push(`The example shows no draft, or its recording holds none, for ${id}`);
    hold(`${which}'s words`, drawn.text, draft.text);
    holdChunks(`${which}'s citations`, drawn.cites, draft.citations.map(cited => cited.chunk_id));
    hold(`${which}'s count of citations`, drawn.citesShown, String(draft.citations.length));
    return hold(`${which}'s handoff choice`, drawn.handsOff, String(draft.needs_handoff));
  };
  /** Report a problem unless the page shows the recording's answer as the reply: its words, its citations and its handoff choice. */
  const holdReply = () => {
    const {answer} = recording, cited = answer.citations.map(held => held.chunk_id);
    if (!on.reply) {
      problems.push(`The example shows no reply, for ${id}`);
      return;
    }
    hold("The reply's words", on.reply.text, answer.text);
    hold("The reply's handoff choice", on.reply.handsOff, String(answer.needs_escalation));
    hold("The reply's count of citations", on.reply.citesShown, String(cited.length));
    if (on.reply.hasCites) holdChunks("The reply's citations", on.reply.cites, cited);
    else if (cited.length) problems.push(`The reply cites chunks, and the page has no place for them, for ${id}`);
    if (on.reply.confidence !== null) hold("The reply's confidence", on.reply.confidence, shown(answer.confidence));
  };
  /** Report a problem unless each bar on the page is as long as its step's time, against the longest of them. */
  const holdBars = () => {
    const tookBy = bar => visits.find(visit => visit.step === bar.step)?.took;
    const longest = Math.max(1, ...on.bars.map(bar => tookBy(bar) ?? 0));
    for (const bar of on.bars) {
      const took = tookBy(bar);
      hold(`The time on the bar of ${bar.step}`, bar.shown, took === undefined ? "no such step" : timeText(took));
      if (Math.abs(bar.share - took / longest) > 0.01) problems.push(`The bar of ${bar.step} isn't as long as its time, for ${id}: ${bar.share} of the row. In the recording: ${took / longest}`);
    }
    if (on.bars.length < 2) problems.push(`The example compares fewer than two steps' times, for ${id}`);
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

  const found = recording.trace.retrieved_chunk_ids, runCalls = String(visits.reduce((sum, visit) => sum + visit.calls, 0));
  // A page that explains a step that ends a question: the way into the last step, the
  // reply, and what its own examples show besides.
  if (ENDS[step]) {
    const last = visits.at(-1);
    if (!ENDS[step].includes(last.step) || visits.length < 2) {
      return {problems: [...problems, `The recording of ${id} doesn't end at a step that this page explains`], arrows: arrows.length, values};
    }
    hold("The arrow into this step", on.way?.arrow ?? "not shown", last.arrow);
    hold("The step that the arrow led to", on.way?.step ?? "not shown", last.step);
    holdReply();

    if (step === "answer") {
      const wrote = visits.findLast(visit => visit.step === "draft");
      const checked = visits.findLast(visit => visit.step === "check")?.result.checked_replies?.at(-1);
      const draft = checked?.reply, cited = draft?.citations?.map(held => held.chunk_id) ?? [], {answer} = recording;
      holdDraft(draft);
      hold("The check's verdict", on.verdict, checked?.verdict);
      hold("Chunks found, as a count", on.found, String(found.length));
      if (on.chunksFound.length) holdChunks("The chunks found", on.chunksFound, found, {cited});
      hold("Whether answer review was on", on.reviewOn, String(recording.header.review_on));
      const isDraft = answer.text === draft?.text && same(answer.citations.map(held => held.chunk_id), cited) && answer.needs_escalation === draft?.needs_handoff;
      hold("Whether the reply is the draft", on.wentOut, String(isDraft));
      hold("The draft's time", on.took, wrote ? timeText(wrote.took) : "no draft");
      hold("The draft's model calls", on.calls, String(wrote?.calls));
      hold("The draft's tokens", on.tokens, wrote ? tokensText(wrote) : "no draft");
    }

    if (step === "decline") {
      const reviews = recording.trace.reviews;
      const checks = visits.filter(visit => visit.step === "check"), readings = visits.filter(visit => visit.step === "review");
      holdChunks("The chunks found", on.chunksFound, found);
      hold("Chunks found, as a count", on.found, String(found.length));
      if (on.drafted.length !== checks.length) problems.push(`Drafts on the page, for ${id}: ${on.drafted.length}. In the recording: ${checks.length}`);
      on.drafted.forEach((drafted, index) => {
        const checked = checks[index]?.result.checked_replies?.at(-1);
        holdDraft(checked?.reply, drafted.draft, `Draft ${index + 1}`);
        hold(`The verdict of check ${index + 1}`, drafted.verdict, checked?.verdict);
      });
      if (on.readings.length !== reviews.length) problems.push(`Readings on the page, for ${id}: ${on.readings.length}. In the recording: ${reviews.length}`);
      on.readings.forEach((reading, index) => {
        const review = reviews[index], visit = readings[index], name = `reading ${index + 1}`;
        if (!review || !visit) return;
        hold(`The verdict of ${name}`, reading.verdict, review.verdict);
        // The reason, with each chunk's id replaced by the chunk's name, and one link for each.
        hold(`The reason of ${name}`, reading.reason, review.reason.replace(CHUNK_ID, named => names.get(named) ?? named));
        hold(`The links in the reason of ${name}`, reading.links.join(", ") || "none",
          [...review.reason.matchAll(CHUNK_ID)].map(([named]) => `${POLICIES}#${encodeURI(named)}`).join(", ") || "none");
        hold(`The time of ${name}`, reading.took, timeText(visit.took));
        hold(`The model calls of ${name}`, reading.calls, String(visit.calls));
        hold(`The tokens of ${name}`, reading.tokens, tokensText(visit));
      });
      hold("The answer-review model", on.reviewModel, recording.header.review_model);
      holdBars();
      hold("Model calls in every step together", on.runCalls, runCalls);
      hold("What every step cost together", on.runCost, costText(recording, visits));
    }

    if (step === "handoff") {
      const ticket = last.result.ticket_request;
      if (!ticket) return {problems: [...problems, `The example shows a ticket request, and the recording of ${id} ends without one`], arrows: arrows.length, values};
      hold("The ticket request's change", on.ticketChange ?? "not shown", ticket.action);
      hold("The ticket request's words", on.ticketWords, ticket.details.request);
      hold("The ticket request's customer id", on.ticketCustomer, ticket.details.customer_id ?? "");
      hold("The ticket request's id", on.ticketId, shown(recording.answer.proposal_id));
      const unshown = Object.keys(ticket.details).filter(key => !TICKET_DETAILS.includes(key));
      if (unshown.length) problems.push(`The ticket request holds details that the page has no place for, for ${id}: ${unshown.join(", ")}`);
      hold("The first step's time", on.took, timeText(visits[0].took));
      hold("Look-ups and searches made", on.runFetches, String(visits.filter(visit => FETCHES.includes(visit.step)).length));
      hold("Model calls in every step together", on.runCalls, runCalls);
      hold("What every step cost together", on.runCost, costText(recording, visits));
    }
    return {problems, arrows: arrows.length, values};
  }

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
  if (on.runCalls !== null) hold("Model calls in every step together", on.runCalls, runCalls);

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
      if (visit.step === step) wanted.push({pass: String(visit.pass), into: visit.arrow, arrow: visits[index + 1]?.arrow, step: visits[index + 1]?.step, used, took: timeText(visit.took)});
      if (COUNTED.includes(visit.step)) used += 1;
    });
    if (on.passes.length !== wanted.length) problems.push(`Passes on the page, for ${id}: ${on.passes.length}. In the recording: ${wanted.length}`);
    on.passes.forEach((pass, index) => {
      const due = wanted[index];
      if (!due) return;
      hold(`The arrow out of pass ${due.pass}`, pass.arrow, due.arrow);
      hold(`The step that pass ${due.pass} led to`, pass.step, due.step);
      hold(`Look-ups before pass ${due.pass}`, pass.used, String(due.used));
      hold(`Look-ups shown in pass ${due.pass}`, pass.usedShown, String(due.used));
      hold(`The time of pass ${due.pass}`, pass.took, due.took);
      if (!same(pass.decided, [due.arrow])) problems.push(`The rule marked as deciding pass ${due.pass}, for ${id}: ${pass.decided.join(", ") || "none"}. The recording's arrow: ${due.arrow}`);
      if (pass.decidedAfter && pass.decidedAfter !== due.into) problems.push(`The rule marked as deciding pass ${due.pass} follows the arrow ${pass.decidedAfter}, for ${id}. The recording's arrow into the pass: ${due.into}`);
      if (pass.way?.arrow !== due.arrow || pass.way?.step !== due.step) problems.push(`The way drawn out of pass ${due.pass} isn't the recording's, for ${id}`);
    });
    if (!same(on.passRows, wanted.map(pass => pass.pass))) problems.push(`The passes' table doesn't hold the recording's passes in order, for ${id}`);
    hold("Look-ups the question made", on.usedInAll, String(used));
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

  // The request for a draft, and the draft.
  if (step === "draft") {
    const draft = here.result.draft;
    holdDraft(draft);
    hold("Chunks handed to the answer model, as a count", on.chunksCount, String(found.length));
    if (on.chunksFound.length) holdChunks("The chunks handed to the answer model", on.chunksFound, found);
    if (on.requestQuestion !== null) hold("The question in the request", on.requestQuestion, recording.question.question);
    // why: the answer's confidence is this draft's only when the draft went out unchanged.
    if (recording.answer.text === draft?.text) hold("The draft's confidence", on.draft?.confidence ?? "not shown", shown(recording.answer.confidence));
    const returned = recording.tool_evidence.filter(lookUp => lookUp.outcome === "ok");
    if (Object.keys(on.record).length || on.recordLink) {
      const record = returned[0]?.data ?? {};
      for (const [key, value] of Object.entries(record)) hold(`The record's field ${key}`, on.record[key] ?? "not shown", shown(value));
      if (returned.length !== 1 || Object.keys(on.record).length !== Object.keys(record).length) problems.push(`The record shown isn't the one record that a look-up returned, for ${id}`);
      const linked = on.recordLink ? namedBy(on.recordLink, {policies: [], fixtures})?.record : null;
      if (!same(linked, record)) problems.push(`The record's link doesn't name the record that the look-up returned, for ${id}: ${on.recordLink}`);
      hold("Records in the request", on.recordsCount, String(returned.length));
    }
    if (on.note) {
      const text = recording.trace.retrieval_steps.flatMap(search => search.hits).find(hit => hit.chunk_id === on.note.chunk)?.text ?? "";
      const paragraph = text.split(/\n\s*\n/).find(words => QUOTED.test(words));
      hold("The quoted message", on.note.quote, paragraph ? QUOTED.exec(paragraph)[1] : "none");
      hold("The paragraph that quotes the message", on.note.text, paragraph ?? "none");
      hold("The place of the chunk that quotes the message", on.note.place, String(found.indexOf(on.note.chunk) + 1));
      holdChunks("The chunk that quotes the message", on.note.link, [on.note.chunk]);
    }
    if (on.ticketsSaved !== null) hold("Ticket requests saved", on.ticketsSaved, String(visits.filter(visit => visit.result.ticket_request).length));
    hold("The step's tokens", on.tokens, tokensText(here));
  }

  // The reply that the check read, and its verdict.
  if (step === "check") {
    const checked = here.result.checked_replies?.at(-1), cited = checked?.reply?.citations?.map(held => held.chunk_id) ?? [];
    holdDraft(checked?.reply);
    hold("The check's verdict", on.verdict, checked?.verdict);
    if (on.chunksFound.length) holdChunks("The chunks found", on.chunksFound, found, {cited});
    if (on.found !== null) hold("Chunks found, as a count", on.found, String(found.length));
    if (on.citesFound !== null) hold("Cited chunks that DeployDesk found", on.citesFound, String(cited.filter(chunk => found.includes(chunk)).length));
    // Beside the check of the draft's account facts: the records that this question's look-ups found.
    const records = visits.map(visit => visit.result.look_up_record?.data).filter(Boolean);
    hold("Look-ups that found a record, as a count", on.records, String(records.length));
    // why: a page shows a plan only for a question with a record, so the row of one without names none.
    if (records.length || on.recordPlan !== null) hold("The plan of each record that a look-up found", on.recordPlan, records.map(record => record.plan).filter(Boolean).join(", "));
  }

  // The draft that answer review read, and what answer review made of it.
  if (step === "review") {
    const review = recording.trace.reviews[here.pass - 1], checked = visits[at - 1]?.result.checked_replies?.at(-1);
    if (!review || !on.review) return {problems: [...problems, `The example shows no answer review, or its recording holds none, for ${id}`], arrows: arrows.length, values};
    const draft = checked?.reply, cited = draft?.citations?.map(held => held.chunk_id) ?? [];
    holdDraft(draft);
    hold("The check's verdict", on.verdict, checked?.verdict);
    holdChunks("The chunks found", on.chunksFound, found, {cited, named: review.cited_chunk_ids});
    hold("Chunks found, as a count", on.found, String(found.length));
    hold("Answer review's verdict", on.review.verdict, review.verdict);
    // The reason, with each chunk's id replaced by the chunk's name, and one link for each.
    hold("Answer review's reason", on.review.reason, review.reason.replace(CHUNK_ID, named => names.get(named) ?? named));
    hold("The links in answer review's reason", on.review.links.join(", ") || "none",
      [...review.reason.matchAll(CHUNK_ID)].map(([named]) => `${POLICIES}#${encodeURI(named)}`).join(", ") || "none");
    holdChunks("The chunks that the reason relies on", on.review.names, review.cited_chunk_ids);
    hold("Chunks that the reason relies on, as a count", on.review.namesShown, String(review.cited_chunk_ids.length));
    hold("The answer-review model", on.review.model, recording.header.review_model);
    const {answer} = recording;
    const isDraft = answer.text === draft?.text && same(answer.citations.map(held => held.chunk_id), cited) && answer.needs_escalation === draft?.needs_handoff;
    hold("Whether the answer is the draft", on.review.same, String(isDraft));
    holdBars();
    hold("The step's tokens", on.tokens, tokensText(here));
  }
  return {problems, arrows: arrows.length, values};
}

/**
 * Compare every worked example on the page on show with the files in site/data/. Returns
 * {problems, examples, arrows, values, shows}: the counts of what it compared, and `shows`,
 * the kinds of thing that the page's examples hold: "ticket", "record", "failed" for a
 * look-up that failed, "passes", "draft" for the request and its draft, "check" for a
 * checked reply, "review" for an answer review, and "answer", "decline" or "handoff" for
 * the end of a question on the page of that step.
 */
export async function examples(page) {
  const step = await filled(page);
  const on = await read(page), data = await readData(), {fixtures} = data;
  const problems = [], shows = new Set();
  let arrows = 0, values = 0;
  if (!on.examples.length) problems.push("The page marks no worked example");
  for (const pile of on.piles) {
    const held = fixtures[pile.file]?.length;
    if (Number(pile.count?.replaceAll(",", "")) !== held) problems.push(`Records in ${pile.file}, on the page: ${pile.count}. In fixtures.json: ${held}`);
  }
  for (const example of on.examples) {
    const recording = await readRecording(example.recording);
    const result = compare(example, recording, step, data);
    problems.push(...result.problems);
    arrows += result.arrows;
    values += result.values;
    const visit = visitsIn(recording).find(held => held.step === step);
    if (step === "read" && visit?.result.ticket_request) shows.add("ticket");
    if (step === "plan") shows.add("passes");
    if (step === "account") shows.add(visit?.result.look_up_record ? "record" : "failed");
    if (["draft", "check", "review"].includes(step) || ENDS[step]) shows.add(step);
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
 * Follow one link to the Policies page. `href` is the link's address, `home` the address of
 * the page that holds it, and `data` what `readData` returns. The link must name a chunk in
 * the data files, and land on that chunk, in view and marked. Returns the problems.
 */
async function chunkLanding(page, home, href, data) {
  const wanted = namedBy(href, data);
  return wanted?.chunk ? lands(page, new URL(href, home).href, wanted) : [`A link names no chunk in the data files: ${href}`];
}

/**
 * Follow each link that the page on show makes to the Policies page. Each must land on the
 * chunk it names. `followed` is a Map from each address already followed to its problems,
 * so an address that several pages share is loaded once. Returns {problems, links}.
 */
export async function chunkLinks(page, followed) {
  await filled(page);
  const home = page.url(), data = await readData();
  const links = [...new Set(await page.$$eval("main a[href]", (anchors, start) => anchors.map(anchor => anchor.getAttribute("href"))
    .filter(href => href.startsWith(`${start}#`)), POLICIES))];
  const problems = [];
  for (const href of links) {
    if (!followed.has(href)) followed.set(href, await chunkLanding(page, home, href, data));
    problems.push(...followed.get(href));
  }
  return {problems, links: links.length};
}

/**
 * Load the address `url` afresh, and report a problem unless the element it names is in
 * view, below the menu, and is a record or holds at least one. The ticket template is a
 * record with an address of its own.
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
      records: Number(target.matches("[data-record]")) + target.querySelectorAll("[data-record]").length,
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
 * - a saved ticket request gets another action and another customer id, and its words gain
 *   some;
 * - the record that a look-up returned gets another plan;
 * - a look-up that failed gets another outcome;
 * - the first two chunks found change places, and a message that a chunk quotes gains a word;
 * - a draft loses its last citation, or gains one when it cites none, and makes the other
 *   choice about a handoff, and each model call gains an output token;
 * - a checked reply gets another verdict;
 * - an answer review gets another verdict, another reason and one chunk fewer, and the
 *   answer-review model another name;
 * - the answer gains words, so it is no longer the draft.
 *
 * `others` lists, for an arrow, the arrows it may become. A page that has words for the
 * arrow takes the first of them that it has words for too, and keeps the arrow when it has
 * words for none: the page could not draw it. A page with no words for the arrow draws it
 * only on a question's path, and takes the first.
 */
function plantData() {
  const others = {
    "read-plan": ["read-ticket"], "read-ticket": ["read-plan", "read-handoff"], "read-handoff": ["blank-question"],
    "plan-account": ["plan-search"], "plan-search": ["plan-draft"], "plan-draft": ["plan-account"],
    "check-review": ["check-decline"], "review-answer": ["review-decline", "review-fails"], "review-decline": ["check-decline"],
  };
  const worded = arrow => Boolean(document.querySelector('template[data-template="ways"]')?.content.querySelector(`[data-arrow="${arrow}"]`));
  const other = arrow => {
    const choices = others[arrow] ?? [];
    return (worded(arrow) ? choices.find(worded) : choices[0]) ?? arrow;
  };
  const otherDraft = (draft, spare) => {
    if (!draft?.citations) return;
    if (draft.citations.length) draft.citations.pop();
    else if (spare) draft.citations.push({doc_id: spare.split("::")[0], chunk_id: spare});
    draft.needs_handoff = !draft.needs_handoff;
  };
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    if (!String(request[0]).includes("/data/recordings/")) return response;
    const held = await response.json();
    held.question.question += " Planted words.";
    held.header.prompt_version = "planted";
    // A chunk that a draft with no citation can cite: one that the question's search found.
    const spare = held.trace.retrieved_chunk_ids[0];
    for (const event of held.events) {
      if (event.event === "arrow_taken") event.arrow = other(event.arrow);
      const result = event.result ?? {};
      if (result.ticket_request) {
        result.ticket_request.action = "planted_action";
        result.ticket_request.details.customer_id = "cus_planted";
        result.ticket_request.details.request += " Planted words.";
      }
      if (result.look_up_record) result.look_up_record.data.plan = "Planted";
      otherDraft(result.draft, spare);
      for (const checked of result.checked_replies ?? []) {
        checked.verdict = "planted";
        otherDraft(checked.reply, spare);
      }
      for (const call of event.tokens ?? []) call.output_tokens += 1;
    }
    for (const lookUp of held.tool_evidence) {
      if (lookUp.outcome !== "ok") lookUp.outcome = "planted_outcome";
      if (lookUp.data) lookUp.data.plan = "Planted";
    }
    const found = held.trace.retrieved_chunk_ids;
    if (found.length > 1) [found[0], found[1]] = [found[1], found[0]];
    for (const hit of held.trace.retrieval_steps.flatMap(search => search.hits)) hit.text = hit.text.replace(/"([^"]+)"/, '"Planted. $1"');
    for (const review of held.trace.reviews) {
      review.verdict = "planted";
      review.reason = `Planted words. ${review.reason}`;
      review.cited_chunk_ids.pop();
    }
    if (held.header.review_model) held.header.review_model = "planted-model";
    held.answer.text += " Planted words.";
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

// An id that no chunk of the policy documents has, for a planted draft to cite.
const UNKNOWN_CHUNK = "outside-search";

/**
 * Runs in the page before its scripts. The page then gets each recording with `chunk` as
 * the first id that every draft cites, also in each reply that "Check the result" read. A
 * draft that cites nothing gets it as its only citation.
 */
function plantCitation(chunk) {
  const cite = draft => {
    if (Array.isArray(draft?.citations)) draft.citations[0] = {doc_id: chunk.split("::")[0], chunk_id: chunk};
  };
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    if (!String(request[0]).includes("/data/recordings/")) return response;
    const held = await response.json();
    for (const event of held.events) {
      cite(event.draft);
      cite(event.result?.draft);
      for (const checked of event.result?.checked_replies ?? []) cite(checked.reply);
    }
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

/**
 * Check that a deep dive shows a draft that cites a chunk the policy documents don't hold.
 * A page that shows no draft's cited chunks is left alone. Any other page is loaded again
 * with recordings whose drafts all cite `chunk` first.
 *
 * Returns {problems, drafts}: how many lists of cited chunks showed the id, and the
 * problems. Each says that:
 * - the page couldn't draw its examples, with the page's state;
 * - no list of a draft's cited chunks shows the id as text, marked data-unknown-chunk;
 * - the id is inside a link;
 * - a list that shows the id doesn't say that the policy documents hold no such chunk.
 */
export async function unknownCitations(page, chunk = UNKNOWN_CHUNK) {
  const lists = "[data-draft-cites]";
  if (!await page.$$eval(lists, found => found.length)) return {problems: [], drafts: 0};
  await page.evaluateOnNewDocument(plantCitation, chunk);
  await page.reload({waitUntil: "load"});
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.pageState, {}, PAGE);
  const shows = await page.evaluate((selector, lists, id) => {
    const text = element => element.textContent.replace(/\s+/g, " ").trim();
    const found = [...document.querySelectorAll(lists)].map(list => ({
      words: text(list),
      marks: [...list.querySelectorAll("[data-unknown-chunk]")].filter(mark => mark.textContent === id).map(mark => Boolean(mark.closest("a"))),
    })).filter(list => list.marks.length);
    return {state: document.querySelector(selector).dataset.pageState, found, all: [...document.querySelectorAll(lists)].map(text)};
  }, PAGE, lists, chunk);
  const named = `Drafts that cite the id ${chunk}`;
  if (shows.state !== "ready") return {problems: [`${named}: the page couldn't draw its examples. Its state is "${shows.state}"`], drafts: 0};
  const problems = [];
  if (!shows.found.length) problems.push(`${named}: no list of a draft's cited chunks shows the id as text. The lists read "${shows.all.join(" / ")}"`);
  for (const list of shows.found) {
    if (list.marks.some(Boolean)) problems.push(`${named}: the id is inside a link: "${list.words}"`);
    if (!list.words.includes(WORDS.noSuchChunk)) problems.push(`${named}: a list doesn't say that the policy documents hold no such chunk: "${list.words}"`);
  }
  return {problems, drafts: shows.found.length};
}

// The kind of id whose look-up words the planted question tests, as a recording names it,
// and the look-up word that the question holds.
const WORD_KIND = "customer_id";
const LOOK_UP_WORD = "plan";
// The words of the planted question that hold the look-up word's letters. Each says whether
// the code counts it as the look-up word. The page must mark it whole if so, and mark
// nothing in it if not.
// why: `_look_up_word_pattern` in src/deploydesk/tools.py counts a look-up word in any case,
// as a whole word or as its plural. "airplanes" only holds the letters.
const PLANTED_WORDS = [["plans", true], ["PLAN", true], ["airplanes", false]];

/** Return the planted question for a look-up of the customer `id`. */
const plantedQuestion = id => `Which plans can ${id} move to? Its PLAN doesn't cover airplanes.`;

/**
 * Runs in the page before its scripts. The page then gets the recording of the question
 * `id` with `question` as the question's words.
 */
function plantQuestion({id, question}) {
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    if (new URL(String(request[0]), location.href).pathname !== `/data/recordings/${encodeURIComponent(id)}.json`) return response;
    const held = await response.json();
    held.question.question = question;
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

/**
 * Check that a deep dive marks a look-up word in a recorded question only where the code
 * counts it. A page that lists no look-up words for a customer id is left alone. Any other
 * page is loaded again. One of its recordings that looked up a customer then holds the
 * planted question, which names that customer.
 *
 * Returns {problems, words}: how many of the planted question's words it read the marks
 * of, and the problems. Each says that:
 * - the page's list doesn't hold the look-up word, or no worked example looked up a
 *   customer, so no question can be planted;
 * - the page couldn't draw its examples, with the page's state;
 * - the page doesn't show the planted question;
 * - a plural or a word in capital letters isn't marked whole;
 * - a word that only holds the look-up word's letters has a mark in it;
 * - another word of the question is marked as a look-up word.
 */
export async function lookUpWords(page) {
  await filled(page);
  const on = await page.evaluate(kind => ({
    words: [...document.querySelectorAll(`[data-word-list="${kind}"] [data-word]`)].map(word => word.textContent.trim()),
    recordings: [...document.querySelectorAll("[data-example]")].map(example => example.dataset.recording),
  }), WORD_KIND);
  if (!on.words.length) return {problems: [], words: 0};
  const named = "Look-up words in the planted question";
  if (!on.words.includes(LOOK_UP_WORD)) return {problems: [`${named}: the page's list for a customer id doesn't hold "${LOOK_UP_WORD}"`], words: 0};
  let planted = null;
  for (const id of new Set(on.recordings)) {
    const customer = (await readRecording(id)).tool_evidence.map(lookUp => lookUp.args[WORD_KIND]).find(Boolean);
    if (customer) planted ??= {id, question: plantedQuestion(customer)};
  }
  if (!planted) return {problems: [`${named}: no worked example on the page looked up a customer, so no question can be planted`], words: 0};
  await page.evaluateOnNewDocument(plantQuestion, planted);
  await page.reload({waitUntil: "load"});
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.pageState, {}, PAGE);
  const shows = await page.evaluate((selector, id) => {
    const box = [...document.querySelectorAll("[data-example]")].find(example => example.dataset.recording === id)?.querySelector("[data-question]");
    // Each mark of a look-up word, with the place of its first letter in the question.
    const marks = [];
    let at = 0;
    for (const part of box?.childNodes ?? []) {
      if (part.nodeName === "MARK" && part.dataset.mark === "word") marks.push({at, text: part.textContent});
      at += part.textContent.length;
    }
    return {state: document.querySelector(selector).dataset.pageState, question: box?.textContent ?? null, marks};
  }, PAGE, planted.id);
  if (shows.state !== "ready") return {problems: [`${named}: the page couldn't draw its examples. Its state is "${shows.state}"`], words: 0};
  if (shows.question !== planted.question) return {problems: [`${named}: the page shows "${shows.question}", not "${planted.question}"`], words: 0};
  const problems = [], read = new Set();
  for (const [word, counts] of PLANTED_WORDS) {
    const from = planted.question.indexOf(word), to = from + word.length;
    const inside = shows.marks.filter(mark => mark.at < to && mark.at + mark.text.length > from);
    inside.forEach(mark => read.add(mark));
    const marked = inside.map(mark => `"${mark.text}"`).join(", ") || "nothing";
    const whole = inside.length === 1 && inside[0].at === from && inside[0].text === word;
    if (counts && !whole) problems.push(`${named}: "${word}" isn't marked whole. Marked in it: ${marked}`);
    if (!counts && inside.length) problems.push(`${named}: "${word}" must hold no mark. Marked in it: ${marked}`);
  }
  const others = shows.marks.filter(mark => !read.has(mark)).map(mark => `"${mark.text}"`);
  if (others.length) problems.push(`${named}: other words are marked as look-up words: ${others.join(", ")}`);
  return {problems, words: PLANTED_WORDS.length};
}

// What the check must report for each kind of thing a page's examples hold, when the page
// is given planted recordings.
const PLANTED = {
  every: ["The question on the page differs", "Prompt version on the page", "Arrows on the path"],
  ticket: ["The ticket request's action", "The ticket request's customer_id", "The arrow out of this step"],
  passes: ["The arrow out of pass 1", "The rule marked as deciding pass 1"],
  record: ["The record's field plan"],
  failed: ["The look-up's outcome"],
  draft: ["The chunks handed to the answer model", "The record's field plan", "The quoted message", "The draft's citations",
    "The draft's handoff choice", "The draft's confidence", "The step's tokens"],
  check: ["The chunks found", "The draft's citations", "The draft's handoff choice", "The check's verdict", "The plan of each record that a look-up found",
    "The arrow out of this step"],
  review: ["The check's verdict", "Answer review's verdict", "Answer review's reason", "The chunks that the reason relies on",
    "The answer-review model", "Whether the answer is the draft", "The step's tokens", "The arrow out of this step"],
  answer: ["The arrow into this step", "The chunks found", "The draft's citations", "The draft's handoff choice", "The check's verdict",
    "The reply's words", "Whether the reply is the draft", "The draft's tokens"],
  decline: ["The arrow into this step", "The chunks found", "Draft 1's citations", "Draft 1's handoff choice", "The verdict of check 1",
    "The verdict of reading 1", "The reason of reading 1", "The tokens of reading 1", "The answer-review model", "The reply's words",
    "What every step cost together"],
  handoff: ["The arrow into this step", "The ticket request's change", "The ticket request's words", "The ticket request's customer id",
    "The reply's words"],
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
  // request, a record, a failed look-up, a pass, a draft, a checked reply, an answer review
  // or the end of a question, that part of the check would go unproven.
  const unproven = Object.keys(PLANTED).filter(kind => kind !== "every" && !proven.has(kind));
  if (unproven.length) throw new Error(`No deep dive holds an example to prove these parts of the check on: ${unproven.join(", ")}`);

  // why: the unknown citation check must read the page. So the drafts of one deep dive are
  // made to cite a chunk that the policy documents hold. The page then shows a link, and
  // the check must say that no list shows the id as text.
  const [held] = (await readData()).policies.flatMap(policy => policy.chunks.map(chunk => chunk.id));
  let linked = null;
  for (const address of await pagesWithExamples(browser, base, withPage)) {
    const result = await withPage(browser, `${base}${address}`, {}, withPolicy(page => unknownCitations(page, held)));
    if (!result.problems.length) continue;
    linked = {address, problems: result.problems};
    break;
  }
  if (!linked?.problems.some(problem => problem.includes("no list of a draft's cited chunks shows the id as text"))) {
    throw new Error(`The unknown citation check passed on drafts that cite a chunk of the policy documents: ${linked?.problems.join(" | ") ?? "no failures"}`);
  }
  console.log(`Deep dive at ${linked.address}, given drafts that cite a chunk of the policy documents, failed as expected: ${linked.problems.join(" | ")}`);

  const nowhere = await withPage(browser, `${base}${RECORDS}`, {}, page => landsOnRecords(page, `${base}${RECORDS}#no-such-place`));
  if (!same(nowhere, ["No element has the address #no-such-place"])) {
    throw new Error(`The check of a link to the Account records page passed or failed for the wrong reason: ${nowhere.join(" | ") || "no failures"}`);
  }
  console.log(`Account records page with an address that no element has failed as expected: ${nowhere.join(" | ")}`);
  const noChunk = await withPage(browser, `${base}${POLICIES}`, {}, async page => chunkLanding(page, `${base}/`, `${POLICIES}#no-such-chunk`, await readData()));
  if (!same(noChunk, [`A link names no chunk in the data files: ${POLICIES}#no-such-chunk`])) {
    throw new Error(`The check of a link to the Policies page passed or failed for the wrong reason: ${noChunk.join(" | ") || "no failures"}`);
  }
  console.log(`A link to the Policies page that names no chunk failed as expected: ${noChunk.join(" | ")}`);
  const plain = await withPage(browser, `${base}/__plants__/deep-dive-plain.html?question=planted_question&step=2`, {}, backLink);
  if (!same(plain, ["The back link leads to /, not to /?question=planted_question&step=2"])) {
    throw new Error(`The back link check passed or failed for the wrong reason on a plain back link: ${plain.join(" | ") || "no failures"}`);
  }
  console.log(`Plant deep-dive-plain.html, read by the back link check, failed as expected: ${plain.join(" | ")}`);

  // why: the plant marks a look-up word wherever its letters stand, as "Plan the next step"
  // did before a look-up word had to be a whole word. The check must refuse both of its
  // wrong marks, and accept "PLAN", which it marks whole.
  const looked = [...(await readRecordings()).values()].find(recording => recording.tool_evidence.some(lookUp => lookUp.args[WORD_KIND]));
  if (!looked) throw new Error("No recording looked up a customer, so the look-up words check can't be shown to fail on its plant");
  const anywhere = await withPage(browser, `${base}/__plants__/look-up-words.html?recording=${encodeURIComponent(looked.question.id)}`, {},
    withPolicy(lookUpWords));
  const wrong = ['"plans" isn\'t marked whole. Marked in it: "plan"', '"airplanes" must hold no mark. Marked in it: "plan"'];
  if (!same(anywhere.problems, wrong.map(mark => `Look-up words in the planted question: ${mark}`))) {
    throw new Error(`The look-up words check passed or failed for the wrong reason on its plant: ${anywhere.problems.join(" | ") || "no failures"}`);
  }
  console.log(`Plant look-up-words.html failed as expected: ${anywhere.problems.join(" | ")}`);
}

/**
 * Run the checks on each of the site's deep dives that marks a worked example, print one
 * line for each visit, and return true if any failed. A visit compares the worked examples,
 * follows the page's links to the Account records page or to the Policies page, reads
 * the back link, gives the page drafts that cite an unknown chunk, or gives it the planted
 * question. Each line holds the check's problems and the policy check's for that visit:
 * each console error, failed request and blocked file.
 *
 * It also fails when no page's look-up word marks were read, so that check can't stop
 * running unseen.
 *
 * The examples are compared at the narrowest and the widest screen. `widths` are the
 * widths check.mjs opens every page at, and `withPage` comes from it.
 */
export async function checkSteps(browser, base, withPage, widths) {
  let failed = false, wordsRead = 0;
  // The links to the Policies page already followed, so a chunk that two pages link is loaded once.
  const followed = new Map();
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
    await visit("Links to the Policies page", "", {}, page => chunkLinks(page, followed), result => `passed. Links: ${result.links}`);
    await visit("Back link", `?question=${question}&step=2`, {}, backLink);
    // why: a visit hands its check a second value, which must not be taken for the id.
    await visit("Drafts that cite an unknown chunk", "", {}, page => unknownCitations(page), result => `passed. Lists of cited chunks that showed the id: ${result.drafts}`);
    await visit("Look-up words in a planted question", "", {}, lookUpWords, result => {
      wordsRead += result.words;
      return `passed. Words whose marks were read: ${result.words}`;
    });
  }
  // why: a page that lists no look-up words is left alone. If "Plan the next step" lost its
  // lists' marks, every page would be left alone, and every line above would say "passed".
  if (!failed && !wordsRead) {
    failed = true;
    console.error("Look-up words in a planted question: FAILED. No deep dive lists the look-up words for a customer id, so no page's marks were read");
  }
  return failed;
}
