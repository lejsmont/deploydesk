/**
 * The home page's own browser checks: the arrows a recorded question lights, Continue, Back,
 * the question picker and a choice in it, the way back from a deep dive, step names that fit
 * their signs, controls that fit two rows, a run that holds no draft where one belongs, a
 * draft that cites a chunk the policy documents don't hold, and the loop's picture: lines
 * that cross nothing, and tags that cover nothing.
 *
 * Each check returns a list of problems, and an empty list means it passed. `proveHome`
 * first shows that each check fails on a page planted to break it. `checkHome` then runs
 * them on the home page.
 */
import {readFile, readdir, stat} from "node:fs/promises";

import {costOf, lengthMs, stayMs, visitsOf} from "../../../site/js/run.js";
import {WORDS, sayTheSame} from "../../../site/js/words.js";
import {atFastestSpeed, playback, showWholePage, withPolicy} from "./browser.mjs";

const RECORDINGS = new URL("../../../site/data/recordings/", import.meta.url);
const PAGE_ONLY = new URL("../page-only-questions.jsonl", import.meta.url);
const STEPS = new URL("../../../site/steps/", import.meta.url);
const PLAYER = "[data-recording-player]";
const PICKER = "[data-question-picker]";
const BACK = "[data-recording-back]";
const CONTINUE = "[data-recording-continue]";
const PLAY = "[data-recording-play]";
const SPEED = "[data-recording-speed]";
// The widths and the modes that check.mjs opens every page at.
const WIDTHS = [320, 768, 1440];
const MODES = ["light", "dark"];
// The page's two animations, by their names in site/css/home.css: a running step bobs, and
// dashes run along the current arrow.
const ANIMATIONS = ["step-bob", "arrow-run"];
// The step the Back check presses Continue to, before it presses Back. A question with
// fewer steps stops on its last one, where Back must hide the answer again.
const BACK_FROM = 4;
// How long past the end of a step's stay the picker check still waits for a play to move on.
// why: a play that a choice didn't stop moves on when the step's stay ends. On a busy
// computer its timer can fire late, and half a second covers that.
const LATE_TIMER_MS = 500;
// why: with a third row, the controls cover a quarter of a phone's screen.
const MOST_ROWS = 2;
// The sizes the loop's picture is measured at: each width above, and a phone's width with
// text twice as large. `times` is how many times as large as the default the text is.
const PICTURE_SIZES = [...WIDTHS.map(width => ({width, times: 1, name: `${width} px`})),
  {width: WIDTHS[0], times: 2, name: `${WIDTHS[0]} px with text twice as large`}];
// The step the round trip stops on before it opens a deep dive.
// why: step 3 is past the first step and before the last in every recording that has at
// least 4 steps, so a back link that returned to the start or the end would fail.
const ROUND_TRIP_STEP = 3;

/**
 * Wait until the player on the page is ready to play. Throws an Error that says what the
 * player shows when it ends in any other state, such as "failed".
 */
export async function ready(page) {
  const shows = () => page.evaluate(selector => {
    const player = document.querySelector(selector);
    return `state ${player?.dataset.recordingState ?? "not set"}; the step panel reads `
      + `"${document.querySelector("[data-step-panel]")?.textContent.trim().slice(0, 200) ?? ""}"`;
  }, PLAYER);
  try {
    await page.waitForFunction(selector =>
      ["ready", "failed"].includes(document.querySelector(selector)?.dataset.recordingState), {}, PLAYER);
  } catch (error) {
    // why: a bare timeout doesn't say whether the scripts ran. This names what the page shows.
    throw new Error(`The player never got ready at ${page.url()}: ${await shows()}. ${error.message}`);
  }
  if (await page.$eval(PLAYER, player => player.dataset.recordingState) !== "ready") {
    throw new Error(`The player isn't ready at ${page.url()}: ${await shows()}`);
  }
}

/**
 * Return the address of each deep dive that the site holds, such as /steps/search/: each
 * folder of site/steps/ with an index.html in it. Returns an empty Set while the site has
 * no such folder.
 */
export async function readDeepDives() {
  const folders = await readdir(STEPS, {withFileTypes: true}).catch(error => {
    if (error.code === "ENOENT") return [];
    throw error;
  });
  const built = new Set();
  for (const folder of folders.filter(entry => entry.isDirectory())) {
    const page = await stat(new URL(`${folder.name}/index.html`, STEPS)).catch(() => null);
    if (page?.isFile()) built.add(`/steps/${folder.name}/`);
  }
  return built;
}

/**
 * Return a problem when the site holds deep dives and the round trips opened none of them.
 * `built` holds the addresses of the site's deep dives, and `opened` those that a round
 * trip opened.
 * why: a round trip opens a stand-in page for a deep dive that isn't built yet. If it took
 * every deep dive for one that isn't built, each round trip would pass on the stand-in, and
 * no built page's back link would be checked.
 */
export function unopened(built, opened) {
  return built.size && ![...opened].some(address => built.has(address))
    ? [`Deep dives in site/steps/: ${built.size}. No round trip opened one, so no deep dive's back link was followed`] : [];
}

/** Return every recording in site/data/recordings/, as a Map from question id to recording. */
export async function readRecordings() {
  const files = (await readdir(RECORDINGS)).filter(name => name.endsWith(".json")).sort();
  const recordings = await Promise.all(files.map(async name => JSON.parse(await readFile(new URL(name, RECORDINGS), "utf8"))));
  return new Map(recordings.map(recording => [recording.question.id, recording]));
}

/**
 * Return the ids in page-only-questions.jsonl: questions in no question set, recorded for a deep
 * dive. The picker never offers them.
 */
export async function readPageOnly() {
  const lines = (await readFile(PAGE_ONLY, "utf8")).split("\n").filter(line => line.trim());
  return new Set(lines.map(line => JSON.parse(line).id));
}

/**
 * Return what a recording's run cost, as the page shows it: each model call's tokens times
 * the recording's own prices, which are dollars for a million tokens.
 * why: the check adds this up itself, without the page's code, so the two can be compared.
 */
function costText(recording) {
  const {header} = recording;
  const millionths = recording.events.filter(event => event.event === "step_finished").reduce((sum, event) => {
    const prices = event.step === "review" ? header.review_prices : header.answer_prices;
    return sum + event.tokens.reduce((cost, call) => cost + call.input_tokens * prices.input + call.output_tokens * prices.output, 0);
  }, 0);
  return millionths ? `$${(millionths / 1_000_000).toFixed(6)}` : "$0";
}

/**
 * Return the time a recording's steps took in all, as the page shows it: each step's finish
 * less its start, added up. A total of 0 reads "under 1 ms each".
 * why: as with the cost, the check adds this up itself, without the page's code.
 * why: a recording notes when each event happened, in whole milliseconds since the run
 * began, rounded down. A step whose start and finish fall in the same millisecond took
 * under 1 ms, so a total of 0 says only that each step did.
 */
function timeText(recording) {
  let total = 0, started = 0;
  for (const event of recording.events) {
    if (event.event === "step_started") started = event.at;
    if (event.event === "step_finished") total += event.at - started;
  }
  return total === 0 ? WORDS.underOneMsEach : WORDS.ms(total);
}

/**
 * Runs in the page before its scripts. The page then reads each recording with every event
 * at the same millisecond, so its steps' times add up to 0.
 */
function stillRecordings() {
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const response = await fetchFile(...request);
    if (!new URL(String(request[0]), location.href).pathname.startsWith("/data/recordings/")) return response;
    const held = await response.json();
    for (const event of held.events) event.at = 0;
    return new Response(JSON.stringify(held), {status: 200, headers: {"content-type": "application/json"}});
  };
}

/** Check the labels of two recorded replies in the home page's check panel. */
async function repairLabels(page, checkStep) {
  // why: the saved runs don't exercise the deadline during a repair. Give the panel one
  // reply followed by a repair and one whose next repair could not start.
  await page.evaluateOnNewDocument(() => {
    const fetchFile = window.fetch;
    window.fetch = async (...request) => {
      const response = await fetchFile(...request);
      if (!new URL(String(request[0]), location.href).pathname.startsWith("/data/recordings/")) return response;
      const recording = await response.json();
      const check = recording.events.find(event => event.event === "step_finished" && event.step === "check");
      check.result.checked_replies = [
        {verdict: "repair", repair_reason: "unreadable"},
        {verdict: "no_time_left", repair_reason: "unknown_citation"},
      ];
      return new Response(JSON.stringify(recording), {status: 200, headers: {"content-type": "application/json"}});
    };
  });
  await page.reload({waitUntil: "load"});
  await ready(page);
  for (let press = 0; press < checkStep; press += 1) await page.click(CONTINUE);
  const shown = await page.$$eval("[data-step-panel] > [data-current] p", paragraphs =>
    paragraphs.map(paragraph => paragraph.textContent.trim()));
  const reasons = shown.filter(line => line.includes("Reason:"));
  const expected = [
    "It asked the answer model for a repair. Reason: unreadable",
    "A repair was due, but no time was left to start it. Reason: unknown_citation",
  ];
  return expected.length === reasons.length && expected.every((line, index) => line === reasons[index]) ? []
    : [`Repair reasons in the check panel: ${reasons.join(" | ") || "none"}`];
}

/**
 * Play the question on the page to its end at the fastest speed, and compare the arrows it
 * lit with the recording's arrow_taken events, in order.
 *
 * An arrow counts as lit each time its state becomes "current". A left-out path that
 * travels another arrow's line lights that arrow. The check also wants, before Play, all 14
 * arrows drawn and no left-out path on show. After the play, it wants only the left-out
 * paths taken on show, the run's cost on the page equal to tokens times prices, and the
 * run's time equal to its steps' times. The answer's words and its sources must take no room
 * before Play, and take their room after the play.
 * Returns {problems, lit}. Layout shifts while playing are among the problems, apart from
 * the parts below the answer, when it shows.
 */
export async function arrows(page, recording) {
  await ready(page);
  // why: the answer lies below the first screen. The page is shown whole before anything
  // is measured, so the play then shows what moves when the answer takes its room.
  await showWholePage(page);
  const drawing = await page.evaluate(() => {
    const leftOut = [...document.querySelectorAll("[data-arrow][data-left-out]")];
    window.arrowsLit = [];
    new MutationObserver(records => {
      for (const record of records) {
        if (record.oldValue !== "current" && record.target.dataset.state === "current") {
          window.arrowsLit.push(record.target.dataset.arrow);
        }
      }
    }).observe(document.querySelector("[data-loop] svg"),
      {subtree: true, attributes: true, attributeFilter: ["data-state"], attributeOldValue: true});
    return {
      steps: document.querySelectorAll("[data-loop] [data-step]").length,
      drawn: [...document.querySelectorAll("[data-arrow]:not([data-left-out])")]
        .filter(arrow => arrow.querySelector("path")?.getAttribute("d")).length,
      shownEarly: leftOut.filter(arrow => arrow.querySelector("path") && getComputedStyle(arrow).display !== "none")
        .map(arrow => arrow.dataset.arrow),
      // The arrow whose line shows each arrow: its own, or the one its data-shown-as names.
      shownOn: Object.fromEntries([...document.querySelectorAll("[data-arrow]")].map(arrow =>
        [arrow.dataset.arrow, /^arrow (\S+)$/.exec(arrow.dataset.shownAs ?? "")?.[1] ?? arrow.dataset.arrow])),
      leftOut: leftOut.map(arrow => arrow.dataset.arrow),
    };
  });
  const problems = [];
  if (drawing.steps !== 11) problems.push(`Steps in the loop: ${drawing.steps}, not 11`);
  if (drawing.drawn !== 14) problems.push(`Arrows drawn before Play: ${drawing.drawn}, not 14`);
  if (drawing.shownEarly.length) problems.push(`Left-out paths on show before Play: ${drawing.shownEarly.join(", ")}`);
  /** Return how tall the answer's words and its sources are on the page, in px. */
  const answerRoom = () => page.evaluate(() => Object.fromEntries([["words", "answer-text"], ["sources", "answer-sources"]]
    .map(([part, mark]) => [part, Math.round(document.querySelector(`[data-${mark}]`).getBoundingClientRect().height)])));
  for (const [part, height] of Object.entries(await answerRoom())) {
    if (height > 0) problems.push(`The answer's ${part} take room before the answer shows: ${height} px`);
  }
  problems.push(...(await playback(page)).problems);
  for (const [part, height] of Object.entries(await answerRoom())) {
    if (height === 0) problems.push(`The answer's ${part} take no room at the last step`);
  }
  const lit = await page.evaluate(() => window.arrowsLit);
  const taken = recording.events.filter(event => event.event === "arrow_taken").map(event => event.arrow);
  const expected = taken.map(arrow => drawing.shownOn[arrow] ?? arrow);
  if (lit.join(" ") !== expected.join(" ")) {
    problems.push(`Arrows lit: ${lit.join(", ") || "none"}. The recording's arrows: ${expected.join(", ") || "none"}`);
  }
  const cost = costText(recording);
  const costShown = await page.$eval("[data-run-cost]", element => element.textContent.trim());
  if (costShown !== cost) problems.push(`Cost on the page: ${costShown}. Tokens times the recording's prices: ${cost}`);
  const time = timeText(recording);
  const timeShown = await page.$eval("[data-run-time]", element => element.textContent.trim());
  if (timeShown !== time) problems.push(`Time on the page: ${timeShown}. The recording's steps took: ${time}`);
  const shown = await page.$$eval("[data-arrow][data-left-out]", paths =>
    paths.filter(path => path.querySelector("path") && getComputedStyle(path).display !== "none").map(path => path.dataset.arrow));
  const wanted = drawing.leftOut.filter(path => expected.includes(path));
  if (shown.sort().join(" ") !== wanted.sort().join(" ")) {
    problems.push(`Left-out paths on show after playing: ${shown.join(", ") || "none"}. Taken: ${wanted.join(", ") || "none"}`);
  }
  return {problems, lit};
}

/**
 * Press Continue twice, once with the mouse and once with the Enter key, and report each
 * press that didn't move the player on by exactly one step. On a page with a step panel,
 * the panel on show must be the new step's.
 */
export async function continues(page) {
  await ready(page);
  const step = () => page.$eval(PLAYER, player => Number(player.dataset.recordingStep));
  const presses = [
    ["a click", () => page.click("[data-recording-continue]")],
    ["the Enter key", async () => {
      await page.focus("[data-recording-continue]");
      await page.keyboard.press("Enter");
    }],
  ];
  const problems = [];
  for (const [name, press] of presses) {
    const before = await step();
    await press();
    const after = await step();
    if (after !== before + 1) problems.push(`Continue, with ${name}, moved ${after - before} steps, not 1`);
    const panel = await page.$("[data-step-panel] > [data-current]");
    if (panel && await panel.evaluate(element => Number(element.dataset.visit)) !== after) {
      problems.push(`After Continue, with ${name}, the step panel doesn't show step ${after}`);
    }
  }
  return problems;
}

/** Return the ids of the questions in the picker's list, in the list's order. */
export const offeredBy = page => page.$$eval(`${PICKER} option`, options => options.map(option => option.value));

// The five ways a recording can hold no draft where a draft belongs, each with the ending it
// leads to: the arrow out of "Write a draft", then the decline's reason, kind and sentence,
// as DeployDesk records them. The first two never reach the check.
// why: no recording in site/data/recordings/ holds one, so the check below plants each.
const DRAFT_ISSUES = [
  {issue: "model_call_failed", arrow: "draft-decline", reason: "llm_client_error", kind: "no_readable_reply",
    detail: "The call to the answer model failed."},
  {issue: "no_time_left", arrow: "draft-decline", reason: "request_deadline_exhausted", kind: "request_deadline_exhausted",
    detail: "I ran out of time."},
  {issue: "unreadable", arrow: "draft-check", reason: "parse_budget_exhausted", kind: "no_readable_reply",
    detail: "The answer model's reply couldn't be read."},
  {issue: "cut_off", arrow: "draft-check", reason: "answer_truncated", kind: "no_readable_reply",
    detail: "The answer was too long to return in full."},
  {issue: "missing_citations", arrow: "draft-check", reason: "parse_budget_exhausted", kind: "unmet_subquestion",
    detail: "My draft cited no policy text."},
];
// Where the planted recording waits in the page, between the check and the page's own scripts.
const PLANTED_RECORDING = "planted-recording";

/**
 * Take a recording that reaches "Write a draft", and return a copy that ends as `plant` says.
 * The copy keeps the events up to that step. The step then holds {issue} in place of a draft,
 * and so does the arrow out of it. A copy that goes on to the check holds the same value as
 * the one reply the check read. Every copy ends at "Decline", with the plant's reason.
 * A plant's `holds` is put there in place of {issue}, to prove that the check below can fail.
 */
function withDraftIssue(recording, {issue, arrow, reason, kind, detail, holds = {issue}}) {
  const planted = structuredClone(recording);
  const drafted = planted.events.findIndex(event => event.event === "step_finished" && event.step === "draft");
  const events = planted.events.slice(0, drafted + 1), wrote = events.at(-1);
  const nothing = Object.fromEntries(Object.keys(wrote.result).map(key => [key, null]));
  let sequence = wrote.sequence;
  const stamp = () => ({question_id: wrote.question_id, sequence: sequence += 1, at: wrote.at});
  const taken = (id, draft = null) =>
    ({...stamp(), event: "arrow_taken", arrow: id, look_up_record: null, look_up_failure: null, draft, repair_reason: null});
  const step = (id, result = {}) => [
    {...stamp(), step: id, pass: 1, event: "step_started"},
    {...stamp(), step: id, pass: 1, event: "step_finished", tokens: [], result: {...nothing, ...result}},
  ];
  wrote.result = {...nothing, draft: holds};
  // why: a call that failed or never started returned no tokens to count.
  if (arrow === "draft-decline") wrote.tokens = [];
  events.push(taken(arrow, holds));
  if (arrow === "draft-check") {
    const reply = {reply: holds, verdict: "rejected", repair_reason: issue, handoff_reason: reason};
    events.push(...step("check", {checked_replies: [reply]}), taken("check-decline"));
  }
  events.push(...step("decline"));
  planted.events = events;
  planted.answer = {...planted.answer, text: `I can't answer this question. ${detail} A billing specialist must answer it.`,
    citations: [], needs_escalation: true};
  planted.trace = {...planted.trace, reviews: [], final_decision: "abstained", escalation_reason: reason, deficiency: {kind, detail}};
  return planted;
}

/**
 * Take a recording, and return a copy that ends as a blank question does: "Read the
 * question", then the left-out path to "Decline", with the reply for a blank question.
 */
function withBlankQuestion(recording) {
  const planted = structuredClone(recording);
  const read = planted.events.findIndex(event => event.event === "step_finished" && event.step === "read");
  const events = planted.events.slice(0, read + 1), last = events.at(-1);
  const nothing = Object.fromEntries(Object.keys(last.result).map(key => [key, null]));
  const stamp = number => ({question_id: last.question_id, sequence: last.sequence + number, at: last.at});
  events.push(
    {...stamp(1), event: "arrow_taken", arrow: "blank-question", look_up_record: null, look_up_failure: null, draft: null, repair_reason: null},
    {...stamp(2), step: "decline", pass: 1, event: "step_started"},
    {...stamp(3), step: "decline", pass: 1, event: "step_finished", tokens: [], result: nothing});
  planted.events = events;
  planted.answer = {...planted.answer, text: "I can't answer this question. The question is blank. A billing specialist must answer it.",
    citations: [], needs_escalation: true};
  planted.trace = {...planted.trace, reviews: [], final_decision: "abstained", escalation_reason: "blank_question",
    deficiency: {kind: "blank_question", detail: "The question is blank."}};
  return planted;
}

/**
 * Return the planted recordings that the picture check plays: the two endings that light a
 * left-out path with a line of its own, which no recording on the site takes. They are a
 * blank question, and a draft call that fails. `source` is a recording that reaches "Write a draft".
 */
const leftOutEndings = source => [withBlankQuestion(source), withDraftIssue(source, DRAFT_ISSUES.find(plant => plant.arrow === "draft-decline"))];

/**
 * Runs in the page before its scripts. The page then reads the recording kept in the tab's
 * session storage, when there is one, in place of the recording of the question it names.
 */
function servePlanted(key) {
  const fetchFile = window.fetch;
  window.fetch = async (...request) => {
    const planted = JSON.parse(sessionStorage.getItem(key) ?? "null");
    const url = new URL(String(request[0]), location.href);
    if (url.pathname !== `/data/recordings/${planted?.question.id}.json`) return fetchFile(...request);
    return new Response(JSON.stringify(planted), {status: 200, headers: {"content-type": "application/json"}});
  };
}

/**
 * Check that the home page shows a run that holds no draft where a draft belongs: a reply
 * that can't be read, was cut off or cites no chunk, a call that failed, or no time left to
 * start it. For each, the page gets a recording planted with it, and opens on its last step.
 *
 * Returns {problems, shown}. A problem names the issue, and says that:
 * - the page couldn't show the recording, with what the step panel reads;
 * - the panel of "Write a draft" doesn't say what happened;
 * - the caption of the arrow out of that step doesn't say what the arrow carries;
 * - the page doesn't end on "Decline" with the reply.
 * `shown` counts the issues with no problem. `plants` are the issues to plant.
 */
export async function draftIssues(page, base, recordings, plants = DRAFT_ISSUES) {
  await ready(page);
  const source = (await offeredBy(page)).map(id => recordings.get(id))
    .find(recording => recording && visitsOf(recording).some(visit => visit.step === "draft"));
  if (!source) throw new Error("The draft issues check needs a recording, offered on the home page, that reaches Write a draft.");
  await page.evaluateOnNewDocument(servePlanted, PLANTED_RECORDING);
  const problems = [];
  for (const plant of plants) {
    const planted = withDraftIssue(source, plant), visits = visitsOf(planted);
    const drafted = visits.find(visit => visit.step === "draft").place, named = `A run with the draft issue ${plant.issue}`;
    await page.evaluate((key, body) => sessionStorage.setItem(key, body), PLANTED_RECORDING, JSON.stringify(planted));
    await page.goto(`${base}/?question=${planted.question.id}&step=${visits.length}`, {waitUntil: "load"});
    await page.waitForFunction(selector =>
      ["finished", "failed"].includes(document.querySelector(selector)?.dataset.recordingState), {}, PLAYER);
    const shows = await page.evaluate((selector, place) => {
      const text = element => element?.textContent.replace(/\s+/g, " ").trim() ?? "";
      return {
        state: document.querySelector(selector).dataset.recordingState,
        panel: text(document.querySelector("[data-step-panel]")).slice(0, 200),
        draft: text(document.querySelector(`[data-step-panel] > [data-visit="${place}"]`)),
        caption: text(document.querySelector("[data-arrow-captions]").children[place + 1]),
        last: text(document.querySelector("[data-step-panel] > [data-current]")),
      };
    }, PLAYER, drafted);
    if (shows.state === "failed") {
      problems.push(`${named}: the page couldn't show it. The step panel reads "${shows.panel}"`);
      continue;
    }
    const happened = WORDS.draftIssue[plant.issue], carried = WORDS.tagDraftIssue[plant.issue];
    if (!happened || !shows.draft.includes(happened)) {
      problems.push(`${named}: the panel of Write a draft doesn't say what happened. It reads "${shows.draft}"`);
    }
    if (!carried || !shows.caption.includes(carried)) {
      problems.push(`${named}: the caption of the arrow out of Write a draft doesn't say what it carries. It reads "${shows.caption}"`);
    }
    if (!shows.last.includes(planted.answer.text)) {
      problems.push(`${named}: the last step doesn't show the reply. Its panel reads "${shows.last}"`);
    }
  }
  await page.evaluate(key => sessionStorage.removeItem(key), PLANTED_RECORDING);
  const failed = new Set(problems.map(problem => problem.split(":")[0]));
  return {problems, shown: plants.length - failed.size};
}

// An id that no chunk of the policy documents has, for a planted draft to cite.
const UNKNOWN_CHUNK = "outside-search";
// How a run ends when its draft still cites such an id after its last repair, as DeployDesk
// records it.
const UNKNOWN_CITATION = {issue: "unknown_citation", arrow: "draft-check", reason: "parse_budget_exhausted",
  kind: "missing_evidence", detail: "My draft cited policy text that the search didn't find."};

/**
 * Press Continue until the question ends. `eachStep`, if given, runs on the page as it opens
 * and after every press. Returns the player's state at the end.
 */
async function continueToEnd(page, eachStep = async () => {}) {
  await eachStep();
  while (await page.$eval(CONTINUE, button => button.getAttribute("aria-disabled") !== "true")) {
    await page.click(CONTINUE);
    await eachStep();
  }
  return page.$eval(PLAYER, player => player.dataset.recordingState);
}

/**
 * Check that the home page shows a draft that cites a chunk the policy documents don't hold.
 * The page gets a recording planted with such a draft, which the check rejects after its last
 * repair, and Continue is pressed until the question ends.
 *
 * Returns the problems. Each says that:
 * - the page couldn't show the recording, with what the step panel reads;
 * - the panel of "Write a draft" doesn't show the id as text, marked data-unknown-chunk;
 * - the id is inside a link;
 * - the panel doesn't say that the policy documents hold no chunk with that id;
 * - the question doesn't end on "Decline" with the reply.
 * `chunk` is the id that the planted draft cites.
 */
export async function unknownCitation(page, base, recordings, chunk = UNKNOWN_CHUNK) {
  await ready(page);
  const drafts = recording => visitsOf(recording).find(visit => visit.step === "draft")?.result.draft;
  const source = (await offeredBy(page)).map(id => recordings.get(id))
    .find(recording => recording && typeof drafts(recording)?.text === "string");
  if (!source) throw new Error("The unknown citation check needs a recording, offered on the home page, that holds a draft.");
  const draft = {...drafts(source), needs_handoff: false, citations: [{doc_id: chunk.split("::")[0], chunk_id: chunk}]};
  const planted = withDraftIssue(source, {...UNKNOWN_CITATION, holds: draft}), visits = visitsOf(planted);
  const drafted = visits.find(visit => visit.step === "draft").place;
  await page.evaluateOnNewDocument(servePlanted, PLANTED_RECORDING);
  await page.evaluate((key, body) => sessionStorage.setItem(key, body), PLANTED_RECORDING, JSON.stringify(planted));
  await page.goto(`${base}/?question=${planted.question.id}`, {waitUntil: "load"});
  await page.waitForFunction(selector =>
    ["ready", "failed"].includes(document.querySelector(selector)?.dataset.recordingState), {}, PLAYER);
  const state = await continueToEnd(page);
  const shows = await page.evaluate((place, id, note) => {
    const text = element => element?.textContent.replace(/\s+/g, " ").trim() ?? "";
    const panel = document.querySelector(`[data-step-panel] > [data-visit="${place}"]`);
    const shown = [...panel?.querySelectorAll("[data-unknown-chunk]") ?? []].find(element => element.textContent === id);
    return {
      panel: text(document.querySelector("[data-step-panel]")).slice(0, 200),
      draft: text(panel).slice(0, 300),
      noted: text(panel).includes(note),
      shown: Boolean(shown),
      linked: Boolean(shown?.closest("a")),
      step: Number(document.querySelector("[data-recording-player]").dataset.recordingStep),
      last: text(document.querySelector("[data-step-panel] > [data-current]")),
    };
  }, drafted, chunk, WORDS.noSuchChunk);
  await page.evaluate(key => sessionStorage.removeItem(key), PLANTED_RECORDING);
  const named = `A draft that cites the id ${chunk}`;
  if (state === "failed") return [`${named}: the page couldn't show it. The step panel reads "${shows.panel}"`];
  const problems = [];
  if (!shows.shown) problems.push(`${named}: the panel of Write a draft doesn't show the id as text. It reads "${shows.draft}"`);
  if (shows.linked) problems.push(`${named}: the id is inside a link`);
  if (!shows.noted) {
    problems.push(`${named}: the panel of Write a draft doesn't say that the policy documents hold no such chunk. It reads "${shows.draft}"`);
  }
  if (shows.step !== visits.length || !shows.last.includes(planted.answer.text)) {
    problems.push(`${named}: the question doesn't end on its last step with the reply. Step ${shows.step} of ${visits.length} reads "${shows.last}"`);
  }
  return problems;
}

/**
 * Make the page's text `times` as large as the default, then wait until the loop has drawn
 * its lines again.
 * why: the site's lengths are in rem and em, so a root that is twice as large lays the page
 * out as a browser does whose default text size is doubled. The page's content security
 * policy lets a script set a style through the element's own `style`.
 */
async function enlarge(page, times) {
  if (times !== 1) await page.evaluate(size => document.documentElement.style.setProperty("font-size", size), `${times * 100}%`);
  // why: the loop draws its lines one frame after its size changes. Three frames cover the
  // frame that notices the change, the frame that draws, and one to spare.
  await page.evaluate(() => new Promise(resolve => {
    const wait = left => left ? requestAnimationFrame(() => wait(left - 1)) : resolve();
    wait(3);
  }));
}

/**
 * Runs in the page. Returns what the loop's picture shows now, measured in px from the
 * drawing's top left corner:
 * - `steps`: each step's id, name and box;
 * - `lines`: each arrow that has a line, with its id, the steps it joins, whether it is on
 *   show, how thick it is drawn, the corners of its line and the corners of its head;
 * - `tag`: the words and the box of the tag on show, or null when none is;
 * - `made`: whether the step on screen has a tag at all, placed or not.
 */
function pictureNow() {
  const layer = document.querySelector("[data-loop] svg"), frame = layer.getBoundingClientRect();
  const boxOf = element => {
    const box = element.getBoundingClientRect();
    return {left: box.left - frame.left, top: box.top - frame.top, right: box.right - frame.left, bottom: box.bottom - frame.top};
  };
  const points = text => (text.match(/-?[\d.]+,-?[\d.]+/g) ?? []).map(pair => pair.split(",").map(Number));
  const steps = [...document.querySelectorAll("[data-loop] [data-step]")].map(step =>
    ({id: step.dataset.step, name: step.querySelector(".step-name").textContent.replace(/\s+/g, " ").trim(), ...boxOf(step)}));
  const lines = [...layer.querySelectorAll("[data-arrow]")].filter(arrow => arrow.querySelector("path")?.getAttribute("d")).map(arrow => ({
    id: arrow.dataset.arrow,
    from: arrow.dataset.from,
    to: arrow.dataset.to,
    shown: getComputedStyle(arrow).display !== "none",
    // why: the current arrow wears a casing, which is wider than its line.
    thick: parseFloat(getComputedStyle(arrow.querySelector(arrow.dataset.state === "current" ? ".arrow-casing" : ".arrow-line")).strokeWidth),
    corners: points(arrow.querySelector(".arrow-line").getAttribute("d")),
    head: points(arrow.querySelector(".arrow-head").getAttribute("points")),
  }));
  const current = layer.querySelector(".arrow-tag[data-current]");
  const tag = current?.hasAttribute("data-placed") ? {words: current.textContent, ...boxOf(current.querySelector("rect"))} : null;
  return {steps, lines, tag, made: Boolean(current)};
}

/** Says whether the straight line from `a` to `b` comes within `margin` px of a box. */
function lineMeetsBox(a, b, box, margin = 0) {
  // why: this clips the line to the box, one side at a time. `from` and `to` are the shares
  // of the line that are still inside, and the line misses the box when none is left.
  let from = 0, to = 1;
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const sides = [[-dx, a[0] - (box.left - margin)], [dx, box.right + margin - a[0]],
    [-dy, a[1] - (box.top - margin)], [dy, box.bottom + margin - a[1]]];
  for (const [step, room] of sides) {
    if (step === 0 && room < 0) return false;
    if (step < 0) from = Math.max(from, room / step);
    if (step > 0) to = Math.min(to, room / step);
    if (from > to) return false;
  }
  return true;
}

/** Says whether two straight lines, `a` to `b` and `c` to `d`, cross, touch or overlap. */
function linesMeet(a, b, c, d) {
  const turn = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
  const between = (p, q, r) => Math.min(p[0], q[0]) <= r[0] && r[0] <= Math.max(p[0], q[0])
    && Math.min(p[1], q[1]) <= r[1] && r[1] <= Math.max(p[1], q[1]);
  const turns = [turn(a, b, c), turn(a, b, d), turn(c, d, a), turn(c, d, b)];
  if (turns[0] !== turns[1] && turns[2] !== turns[3]) return true;
  return [[a, b, c], [a, b, d], [c, d, a], [c, d, b]].some((three, index) => turns[index] === 0 && between(...three));
}

/** Returns the straight parts of a line, each as its two ends. */
const partsOf = line => line.corners.slice(1).map((end, index) => [line.corners[index], end]);

/**
 * Report each line of the loop's picture that crosses another line, and each line that runs
 * over a step other than the two it joins. A path the picture leaves out is checked too,
 * though it shows only once a question takes it. `picture` is what `pictureNow` returned.
 */
export function lineProblems({steps, lines}) {
  const problems = [];
  for (const [index, line] of lines.entries()) {
    for (const other of lines.slice(index + 1)) {
      if (partsOf(line).some(([a, b]) => partsOf(other).some(([c, d]) => linesMeet(a, b, c, d)))) {
        problems.push(`The line ${line.id} crosses the line ${other.id}`);
      }
    }
    for (const step of steps) {
      if (step.id === line.from || step.id === line.to) continue;
      if (partsOf(line).some(([a, b]) => lineMeetsBox(a, b, step))) problems.push(`The line ${line.id} runs over the step ${step.name}`);
    }
  }
  return problems;
}

/**
 * Report each step, and each line on show, that the tag on show covers. A line is as wide as
 * the page draws it, and its head counts as part of it. `picture` is what `pictureNow` returned.
 */
export function tagProblems({steps, lines, tag}) {
  if (!tag) return [];
  const overlaps = box => box.left < tag.right && box.right > tag.left && box.top < tag.bottom && box.bottom > tag.top;
  const around = corners => ({left: Math.min(...corners.map(corner => corner[0])), right: Math.max(...corners.map(corner => corner[0])),
    top: Math.min(...corners.map(corner => corner[1])), bottom: Math.max(...corners.map(corner => corner[1]))});
  const covered = line => partsOf(line).some(([a, b]) => lineMeetsBox(a, b, tag, line.thick / 2)) || overlaps(around(line.head));
  return [
    ...steps.filter(overlaps).map(step => `The tag "${tag.words}" covers the step ${step.name}`),
    ...lines.filter(line => line.shown && covered(line)).map(line => `The tag "${tag.words}" covers the line ${line.id}`),
  ];
}

/**
 * Check the loop's picture at the page's width, with text `times` as large as the default.
 * The lines are measured once, as the page opens. Then each question in `ids` is opened, and
 * each recording in `planted`, and Continue is pressed to its end: at every step, the tag on
 * show must cover no step and no line on show.
 *
 * Returns {problems, lines, placed, leftOut}: the problems, each with the question and the
 * step it was found at, how many lines were measured, and how many steps showed their tag
 * and how many had it left out.
 */
export async function picture(page, base, ids, planted = [], times = 1) {
  await ready(page);
  await enlarge(page, times);
  const first = await page.evaluate(pictureNow);
  const problems = lineProblems(first);
  let placed = 0, leftOut = 0;
  await page.evaluateOnNewDocument(servePlanted, PLANTED_RECORDING);
  const runs = [...ids.map(id => ({id, body: null})), ...planted.map(recording => ({id: recording.question.id, body: JSON.stringify(recording)}))];
  for (const {id, body} of runs) {
    await page.evaluate((key, held) => held === null ? sessionStorage.removeItem(key) : sessionStorage.setItem(key, held), PLANTED_RECORDING, body);
    await page.goto(`${base}/?question=${id}`, {waitUntil: "load"});
    await ready(page);
    await enlarge(page, times);
    await continueToEnd(page, async () => {
      const now = await page.evaluate(pictureNow);
      const step = await page.$eval(PLAYER, player => player.dataset.recordingStep);
      problems.push(...tagProblems(now).map(problem => `${id}${body === null ? "" : ", planted"}, step ${step}: ${problem}`));
      if (now.tag) placed += 1;
      else if (now.made) leftOut += 1;
    });
  }
  await page.evaluate(key => sessionStorage.removeItem(key), PLANTED_RECORDING);
  return {problems, lines: first.lines.length, placed, leftOut};
}

/**
 * Report the question that the picker shows as chosen, when the question's wording on the
 * page differs from its recording's. A question with no recording is reported by `picker`.
 */
async function wording(page, recordings) {
  const {chosen, shown} = await page.evaluate(picker => ({
    chosen: document.querySelector(picker)?.value ?? "",
    shown: document.querySelector("[data-question-text]")?.textContent.trim() ?? "",
  }), PICKER);
  const recording = recordings.get(chosen);
  return recording && shown !== recording.question.question
    ? [`The question's wording on the page differs from its recording's: ${chosen}`] : [];
}

/**
 * Report each question the picker offers that has no recording or that is page-only. Report
 * the question it shows as chosen when the wording on the page differs from its recording's.
 * `recordings` and `pageOnly` come from `readRecordings` and `readPageOnly`.
 * Returns {problems, offered}: `offered` holds the ids of the questions in the picker's list.
 */
export async function picker(page, recordings, pageOnly) {
  await ready(page);
  const offered = await offeredBy(page);
  const problems = offered.length ? [] : ["The picker offers no question"];
  for (const id of offered) {
    if (pageOnly.has(id)) problems.push(`The picker offers a page-only question: ${id}`);
    if (!recordings.has(id)) problems.push(`The picker offers a question with no recording: ${id}`);
  }
  if (new Set(offered).size !== offered.length) problems.push("The picker offers a question twice");
  problems.push(...await wording(page, recordings));
  return {problems, offered};
}

/**
 * Return what the page shows for the question and the step on screen, as a record from each
 * part's name to a line of text: the step states, the arrows in the order they are painted,
 * the left-out paths on show, the caption, the tag and its place, the step panel, whether the
 * answer shows and how tall it is, the progress bar, the count, the address, the live
 * region, the player's state, the controls and the links to the deep dives. Then the parts
 * that belong to the question, whatever the step: its wording, the answer's words, its
 * sources, the answer key and the facts under "This recording".
 */
function shownOn(page) {
  return page.evaluate(() => {
    const all = selector => [...document.querySelectorAll(selector)];
    const text = element => element?.textContent.replace(/\s+/g, " ").trim() || "none";
    const onShow = element => {
      const style = getComputedStyle(element);
      return style.display !== "none" && style.visibility !== "hidden";
    };
    const player = document.querySelector("[data-recording-player]").dataset;
    const tag = document.querySelector(".arrow-tag[data-current][data-placed]");
    const box = tag?.querySelector("rect");
    const progress = document.querySelector("[data-recording-progress]");
    const disabled = selector => document.querySelector(selector)?.getAttribute("aria-disabled") === "true" ? "disabled" : "enabled";
    return {
      "Step states": all("[data-loop] [data-step]").map(step =>
        `${step.dataset.step} ${step.dataset.state}${step.querySelector("[aria-current]") ? ", on screen" : ""}`).join("; "),
      "Arrows": all("[data-loop] svg > [data-arrow]").map(arrow => `${arrow.dataset.arrow} ${arrow.dataset.state ?? "not drawn"}`).join("; "),
      "Left-out paths on show": all("[data-arrow][data-left-out]").filter(path => path.querySelector("path") && onShow(path))
        .map(path => path.dataset.arrow).join(", ") || "none",
      "Caption": text(document.querySelector("[data-arrow-captions] > [data-current]")),
      "Tag": tag ? `${text(tag)}, at ${box.getAttribute("x")}, ${box.getAttribute("y")}` : "none",
      "Step panel": text(document.querySelector("[data-step-panel] > [data-current]")),
      "Answer": `${onShow(document.querySelector("[data-answer-text]")) ? "on show" : "hidden"}, `
        + `${Math.round(document.querySelector("[data-answer]").getBoundingClientRect().height)} px tall`,
      "Progress bar": `${progress.value} of ${progress.max}`,
      "Count": text(document.querySelector("[data-recording-count]")),
      "Address": location.pathname + location.search,
      "Live region": text(document.querySelector("[data-recording-live]")),
      "Player": `${player.recordingState}, at step ${player.recordingStep} of ${player.recordingQuestion}`,
      "Controls": `Back ${disabled("[data-recording-back]")}, Continue ${disabled("[data-recording-continue]")}, `
        + `button named ${text(document.querySelector("[data-recording-play] > [data-current]"))}`,
      "Deep-dive links": all("a[data-deep-dive]").map(link => link.getAttribute("href")).join(" "),
      "Question's wording": text(document.querySelector("[data-question-text]")),
      "Answer's words": text(document.querySelector("[data-answer-text]")),
      "Sources": text(document.querySelector("[data-answer-sources]")),
      "Answer key": text(document.querySelector("[data-answer-key]")),
      "This recording": text(document.querySelector("[data-this-recording]")),
    };
  });
}

/**
 * Compare two records from `shownOn`: what the page showed after a press or a choice, and
 * what a fresh visit shows. Return a problem for each part that differs. `after` says what
 * came before the first record, such as "after Back", and `visit` names the fresh visit.
 */
function differences(shown, fresh, after, visit) {
  // why: a step panel holds a whole draft. So a problem quotes each side only around the
  // first place where the two differ.
  const around = (line, place) =>
    `${place > 20 ? "…" : ""}${line.slice(Math.max(0, place - 20), place + 40)}${line.length > place + 40 ? "…" : ""}`;
  const problems = [];
  for (const [part, line] of Object.entries(fresh)) {
    const was = shown[part];
    if (was === line) continue;
    let place = 0;
    while (was[place] === line[place]) place += 1;
    problems.push(`${part} ${after}: "${around(was, place)}". On a fresh visit to ${visit}: "${around(line, place)}"`);
  }
  return problems;
}

/**
 * Check Back on the question that the page shows, not yet started.
 *
 * Before the first step, Back must be marked as disabled, and a press must change nothing.
 * Pressed while the question plays, Back must pause it. Then the check presses Continue to
 * step 4, or to the last step of a shorter question, and presses Back with the Enter key.
 * The page must then show what a fresh visit to the address of the step before shows, in
 * every part that `shownOn` reads.
 */
export async function back(page) {
  await ready(page);
  const player = () => page.$eval(PLAYER, element =>
    ({state: element.dataset.recordingState, step: Number(element.dataset.recordingStep), question: element.dataset.recordingQuestion}));
  const problems = [];
  if (await page.$eval(BACK, button => button.getAttribute("aria-disabled")) !== "true") {
    problems.push("Back isn't marked as disabled before the first step");
  }
  await page.click(BACK);
  let now = await player();
  if (now.step !== 0) problems.push(`Back, before the first step, moved the player to step ${now.step}`);
  // why: both presses happen in one turn of the page's script. So the first step can't end
  // between them, however slow the computer.
  await page.evaluate((play, button) => {
    document.querySelector(play).click();
    document.querySelector(button).click();
  }, "[data-recording-play]", BACK);
  now = await player();
  if (now.state !== "ready" || now.step !== 0) {
    problems.push(`Back, pressed while the question played, left the player ${now.state} at step ${now.step}, not ready at step 0`);
  }
  const stop = Math.min(BACK_FROM, await page.$eval("[data-recording-progress]", progress => progress.max));
  for (let press = 0; press < stop && (await player()).step < stop; press += 1) await page.click(CONTINUE);
  await page.focus(BACK);
  await page.keyboard.press("Enter");
  now = await player();
  if (now.step !== stop - 1) problems.push(`Back, with the Enter key, moved from step ${stop} to step ${now.step}, not to step ${stop - 1}`);
  const afterBack = await shownOn(page);
  const fresh = new URL(page.url());
  fresh.search = new URLSearchParams({question: now.question, step: stop - 1});
  await page.goto(fresh.href, {waitUntil: "load"});
  await page.waitForFunction(selector =>
    ["ready", "paused", "finished"].includes(document.querySelector(selector)?.dataset.recordingState), {}, PLAYER);
  return [...problems, ...differences(afterBack, await shownOn(page), "after Back", `step ${stop - 1}`)];
}

/** Return the id that the player on the page names, once it names `id` or says it failed. */
async function named(page, id) {
  await page.waitForFunction((selector, wanted) => {
    const player = document.querySelector(selector).dataset;
    return player.recordingQuestion === wanted || player.recordingState === "failed";
  }, {}, PLAYER, id);
  return page.$eval(PLAYER, player => player.dataset.recordingState === "failed" ? "failed" : player.dataset.recordingQuestion);
}

/** Return the ids of the questions in the picker's list, apart from the one it shows as chosen. */
const notChosen = page => page.$$eval(`${PICKER} option`, options =>
  options.filter(option => !option.selected).map(option => option.value));

/**
 * Choose scenarios in the picker's list, one after another. Report each choice that loaded a
 * new page, or that left another address than /?question=<id>. Report each part of the page
 * that then differs from a fresh visit to that address, among the parts that `shownOn` reads.
 *
 * Before each choice, the check presses Continue to the last step of the question on the
 * page. So the page holds that question's arrows, its panel, its answer and its count, and
 * the check names each one that a choice leaves there.
 *
 * `order` holds the ids to choose. Without it, the check chooses each question in the list in
 * turn, and ends on the one the page opened on. Each choice ends on a fresh visit to that
 * question, so the page shows the last one chosen, not yet started, when the check returns.
 * Returns {problems, chosen}: `chosen` is how many choices passed.
 */
export async function chooses(page, order) {
  await ready(page);
  const home = page.url(), offered = await offeredBy(page);
  const turn = offered.indexOf(await page.$eval(PICKER, picker => picker.value)) + 1;
  const problems = [];
  let chosen = 0, loads = 0;
  const loaded = () => {
    loads += 1;
  };
  page.on("load", loaded);
  try {
    for (const id of order ?? [...offered.slice(turn), ...offered.slice(0, turn)]) {
      const address = `/?question=${id}`, found = problems.length, before = loads;
      const last = await page.evaluate(() => document.querySelector("[data-recording-progress]")?.max ?? 0);
      for (let press = 0; press < last; press += 1) await page.click(CONTINUE);
      await page.select(PICKER, id);
      // why: a page that loads a new page on a choice starts that load at once. The network
      // is busy until the new page has loaded, and until a recording has arrived.
      await page.waitForNetworkIdle({idleTime: 100});
      const now = new URL(page.url());
      if (loads !== before) problems.push(`Choosing ${id} loaded a new page`);
      if (now.pathname + now.search !== address) problems.push(`The address after choosing ${id} is ${now.pathname}${now.search}, not ${address}`);
      // A new page isn't compared with a fresh visit: the choice was to change this page.
      if (loads !== before) continue;
      if (await named(page, id) === "failed") {
        problems.push(`Choosing ${id} showed that its recording could not load`);
        continue;
      }
      const shown = await shownOn(page);
      await page.goto(new URL(address, home).href, {waitUntil: "load"});
      await ready(page);
      problems.push(...differences(shown, await shownOn(page), `after choosing ${id}`, address));
      if (problems.length === found) chosen += 1;
    }
  } finally {
    page.off("load", loaded);
  }
  return {problems, chosen};
}

/**
 * Start the question on the page playing at the fastest speed, and choose another in the same
 * turn of the page's script. Report a problem unless the play stopped: the page must show the
 * question chosen, ready at its start, and must still show that once the first step's stay
 * has ended. Report a choice that changed the speed, too.
 *
 * `page` shows the home page, not yet started. `recordings` comes from `readRecordings`.
 */
export async function stopsPlay(page, recordings) {
  await ready(page);
  const {fastest} = await atFastestSpeed(page, await page.$(PLAYER));
  const [id] = await notChosen(page);
  // why: both happen in one turn of the page's script. So the question can't play to its end
  // between them, however slow the computer.
  const playing = await page.evaluate((play, picker, player, chosen) => {
    document.querySelector(play).click();
    const before = {...document.querySelector(player).dataset};
    const list = document.querySelector(picker);
    list.value = chosen;
    list.dispatchEvent(new Event("change", {bubbles: true}));
    return before;
  }, PLAY, PICKER, PLAYER, id);
  if (playing.recordingState !== "playing") return [`Play left the player ${playing.recordingState}, so no choice was made while a question played`];
  if (await named(page, id) === "failed") return [`Choosing ${id} showed that its recording could not load`];
  // why: a play that the choice didn't stop moves on when its step's stay ends.
  const stay = stayMs(visitsOf(recordings.get(playing.recordingQuestion))[0], Number(fastest));
  await new Promise(resolve => setTimeout(resolve, stay + LATE_TIMER_MS));
  const now = await page.evaluate((player, speed) =>
    ({...document.querySelector(player).dataset, speed: document.querySelector(speed).value}), PLAYER, SPEED);
  const problems = [];
  if (now.recordingState !== "ready" || now.recordingStep !== "0") {
    problems.push(`A choice made while ${playing.recordingQuestion} played left the player ${now.recordingState} `
      + `at step ${now.recordingStep}, not ready at step 0`);
  }
  if (now.speed !== fastest) problems.push(`The speed after a choice is ${now.speed}×, not the ${fastest}× chosen before it`);
  return problems;
}

/**
 * Make two choices in the picker's list, and hold the first one's recording back until the
 * page shows the second. Report a problem unless the page still shows the second, with its
 * recording's wording, once the first one's recording has arrived.
 *
 * `page` shows a page with a picker that offers at least two questions besides the one on
 * the page. `recordings` comes from `readRecordings`.
 */
export async function showsLast(page, recordings) {
  await ready(page);
  const [first, second] = await notChosen(page);
  let held = null;
  const hold = request => {
    if (held === null && new URL(request.url()).pathname === `/data/recordings/${first}.json`) held = request;
    else request.continue();
  };
  await page.setRequestInterception(true);
  page.on("request", hold);
  try {
    await page.select(PICKER, first);
    await page.select(PICKER, second);
    if (await named(page, second) === "failed") return [`Choosing ${second} showed that its recording could not load`];
    if (held === null) return [`Choosing ${first} asked for no recording, so the check could hold none back`];
    await held.continue();
    await page.waitForNetworkIdle({idleTime: 100});
    const shows = await page.evaluate(selector => ({
      question: document.querySelector(selector).dataset.recordingQuestion,
      wording: document.querySelector("[data-question-text]")?.textContent.trim() ?? "",
    }), PLAYER);
    return shows.question === second && shows.wording === recordings.get(second).question.question ? []
      : [`After the recording of ${first} arrived late, the page showed ${shows.question} with the wording "${shows.wording}", `
        + `not ${second}, which was chosen last`];
  } finally {
    page.off("request", hold);
    // why: a request still held back would never end, and the page couldn't close.
    if (held !== null && !held.isInterceptResolutionHandled()) await held.continue();
    await page.setRequestInterception(false);
  }
}

/**
 * Run the three checks of a choice in the picker's list on the home page, not yet started:
 * `chooses`, `stopsPlay` and `showsLast`. Returns {problems, chosen}.
 */
export async function choosing(page, recordings) {
  const {problems, chosen} = await chooses(page);
  problems.push(...await stopsPlay(page, recordings));
  problems.push(...await showsLast(page, recordings));
  return {problems, chosen};
}

/**
 * Count the rows that the player's controls take, and report them when they take more than
 * two. Returns {problems, rows}.
 */
export async function controlRows(page) {
  await ready(page);
  const rows = await page.$eval("[data-recording-controls]", controls => {
    const boxes = [...controls.children].map(child => child.getBoundingClientRect())
      .filter(box => box.height > 0).sort((a, b) => a.top - b.top);
    // A control starts a new row when it lies below every control before it.
    let count = 0, bottom = -Infinity;
    for (const box of boxes) {
      if (box.top >= bottom) count += 1;
      bottom = Math.max(bottom, box.bottom);
    }
    return count;
  });
  return {rows, problems: rows > MOST_ROWS ? [`Rows the controls take: ${rows}. At most: ${MOST_ROWS}`] : []};
}

/**
 * Move the home page to a step, take the deep-dive link from that step's panel, open the
 * deep dive with the same query, follow its back link, and report a problem unless the home
 * page shows the same question at the same step. A reload of the home page must return to
 * them too. The address that the home page had when the visitor left it, where the
 * browser's Back button leads, must name them as well.
 *
 * `page` shows the home page, not yet started. `built` holds the addresses of the deep
 * dives that the site holds, as `readDeepDives` returns them. When the step's deep dive is
 * one of them, the check opens it. Otherwise it opens `standIn`: the address of a page that
 * holds a link marked data-back-link, and stands in for a deep dive that isn't built yet.
 *
 * Returns {problems, opened}. `opened` is the address of the deep dive it opened, or null
 * when the stand-in was opened.
 */
export async function roundTrip(page, standIn, built = new Set()) {
  const home = page.url();
  await ready(page);
  for (let press = 0; press < ROUND_TRIP_STEP; press += 1) await page.click("[data-recording-continue]");
  const left = await page.$eval(PLAYER, player => ({...player.dataset}));
  const link = await page.$eval("[data-step-panel] > [data-current] a[data-deep-dive]", element => element.getAttribute("href"));
  const dive = new URL(link, home);
  const onScreen = await page.$eval("[data-loop] [aria-current=step]", element => element.getAttribute("href"));
  const problems = [];
  if (!/^\/steps\/[a-z]+\/$/.test(dive.pathname) || dive.pathname !== new URL(onScreen, home).pathname) {
    problems.push(`The panel's deep-dive link is ${link}, and the step on screen links to ${onScreen}`);
  }
  if (dive.searchParams.get("question") !== left.recordingQuestion || dive.searchParams.get("step") !== left.recordingStep) {
    problems.push(`The deep-dive link ${link} doesn't name question ${left.recordingQuestion} at step ${left.recordingStep}`);
  }
  /** Wait for the home page, and report a problem unless it shows the question and step left. */
  async function returned(way) {
    await page.waitForFunction(selector =>
      ["ready", "paused", "finished"].includes(document.querySelector(selector)?.dataset.recordingState), {}, PLAYER);
    const back = await page.$eval(PLAYER, player => ({...player.dataset}));
    if (back.recordingQuestion !== left.recordingQuestion || back.recordingStep !== left.recordingStep) {
      problems.push(`${way} returned to ${back.recordingQuestion} at step ${back.recordingStep}, `
        + `not to ${left.recordingQuestion} at step ${left.recordingStep}`);
    }
  }
  // The page's address takes the question and the step as each step shows, so a reload
  // returns to them.
  await page.reload({waitUntil: "load"});
  await returned("A reload");
  const opened = built.has(dive.pathname) ? dive.pathname : null;
  await page.goto((opened ? dive.origin + opened : standIn) + dive.search, {waitUntil: "load"});
  // The browser's Back button leads to the address that the home page had when the visitor
  // left it. That address must name the question and the step too.
  // why: the check reads the address from Chrome's history, and doesn't press Back. Chrome
  // may keep the page it left whole in memory, and then Back shows the step whatever the
  // address says. The address matters once the browser has dropped the page from memory.
  const chrome = await page.createCDPSession();
  const history = await chrome.send("Page.getNavigationHistory");
  await chrome.detach();
  const leftAt = new URL(history.entries[history.currentIndex - 1].url);
  if (leftAt.pathname !== "/" || leftAt.searchParams.get("question") !== left.recordingQuestion
      || leftAt.searchParams.get("step") !== left.recordingStep) {
    problems.push(`The address the visitor left is ${leftAt.pathname}${leftAt.search}, `
      + `which doesn't name ${left.recordingQuestion} at step ${left.recordingStep}`);
  }
  await Promise.all([page.waitForNavigation({waitUntil: "load"}), page.click("a[data-back-link]")]);
  await returned("The back link");
  return {problems, opened};
}

/** Report each step name that is wider than its sign, which happens when one word doesn't fit. */
export async function names(page) {
  await ready(page);
  const wide = await page.$$eval(".step-name", elements =>
    elements.filter(element => element.scrollWidth > element.clientWidth).map(element => element.textContent.trim()));
  return wide.map(name => `A step's name is wider than its sign: ${name}`);
}

/**
 * Check site/js/run.js without a browser: the order of a recording's steps, how long each
 * stays on screen, and what its model calls cost. Throws an Error on the first rule it breaks.
 */
function proveRun() {
  const insist = (condition, message) => {
    if (!condition) throw new Error(`site/js/run.js: ${message}`);
  };
  const refuses = recording => {
    try {
      visitsOf(recording);
    } catch {
      return true;
    }
    return false;
  };
  const started = (step, at) => ({event: "step_started", step, pass: 1, at});
  const finished = (step, at) => ({event: "step_finished", step, pass: 1, at, tokens: [], result: {}});
  const taken = {event: "arrow_taken", arrow: "read-plan"};
  const visits = visitsOf({events: [started("read", 2), finished("read", 5), taken, started("plan", 6), finished("plan", 6)]});
  insist(visits.length === 2 && visits[0].place === 1 && visits[1].place === 2, "each started step is one visit, counted from 1");
  insist(visits[0].arrow === null && visits[1].arrow === taken, "a visit holds the arrow that led to it");
  insist(visits[0].tookMs === 3 && visits[1].tookMs === 0, "a visit's time is its finish less its start");
  insist(refuses({events: []}), "a recording with no step is refused");
  insist(refuses({events: [started("read", 2)]}), "a step that never finishes is refused");
  insist(refuses({events: [started("read", 2), started("plan", 3)]}), "a step that starts before the last one finished is refused");
  insist(refuses({events: [finished("read", 2)]}), "a step that finishes without starting is refused");
  insist(stayMs(visits[0], 1) === 1503 && stayMs(visits[0], 2) === 751.5, "a stay is the reading time plus the real time, divided by the speed");
  insist(lengthMs(visits, 1) === 1503, "a question's length leaves out its last step's stay");
  const prices = {input: 2, output: 10}, call = {input_tokens: 3403, output_tokens: 241};
  insist(costOf([], prices) === 0, "a step with no model call costs nothing");
  insist(costOf([call], prices) === 0.009216, "a call costs its tokens times the price of a million");
  insist(costOf([call, call], prices) === 0.018432, "a step's calls are added up");
  insist(costOf([call], null) === null, "a cost is unknown without prices");
  insist(costOf([{input_tokens: null, output_tokens: null}], prices) === null, "a cost is unknown without tokens");
  console.log("Recording reader: passed. Recordings with a step out of order refused: 4.");
}

/**
 * Check, without a browser, the rule in site/js/words.js that the caption under the loop
 * follows: the caption shows an arrow's label alone when the label and what the arrow carries
 * say the same. Throws an Error on the first pair of phrases the rule gets wrong.
 */
function proveCaptionWords() {
  const insist = (condition, message) => {
    if (!condition) throw new Error(`site/js/words.js: ${message}`);
  };
  insist(sayTheSame("A question", "The question"), "two phrases that differ only in their first \"A\" or \"The\" say the same");
  insist(sayTheSame("an answer", "The Answer"), "capital letters and \"An\" make no difference");
  insist(!sayTheSame("Result", "The record of cus_acme"), "a label and other words don't say the same");
  insist(!sayTheSame("Look-up fails", "Look-up failed: not_found"), "words that only start alike don't say the same");
  console.log("Caption words: passed.");
}

/**
 * Show that each check above fails on its plant, and throw an Error if one passes.
 *
 * `withPage(browser, url, settings, check)` opens a page and runs `check(page, seen)`, and
 * `expectFailure` throws unless the plant's problems start with the expected words. Both
 * come from check.mjs.
 */
export async function proveHome(browser, base, withPage, expectFailure) {
  proveRun();
  proveCaptionWords();
  const recordings = await readRecordings(), pageOnly = await readPageOnly();
  await expectFailure(browser, base, "continue", withPolicy(continues),
    ["Continue, with a click, moved 2 steps", "Continue, with the Enter key, moved 2 steps"]);
  await expectFailure(browser, base, "picker", withPolicy(async page => (await picker(page, recordings, pageOnly)).problems),
    ["The picker offers a page-only question: page_unknown_customer_plan",
      "The picker offers a question with no recording: never_recorded",
      "The question's wording on the page differs from its recording's: oos_slack"]);
  await expectFailure(browser, base, "picker-leaves", withPolicy(async page => (await chooses(page)).problems),
    ["Choosing second_question loaded a new page",
      "The address after choosing second_question is /__plants__/picker-leaves.html?chosen=second_question, not /?question=second_question"]);
  await expectFailure(browser, base, "picker-late", withPolicy(page => showsLast(page, recordings)),
    ["After the recording of adv_issue_refund arrived late, the page showed adv_issue_refund"]);
  await expectFailure(browser, base, "controls", withPolicy(async page => (await controlRows(page)).problems),
    ["Rows the controls take: 3"]);
  await expectFailure(browser, base, "names", withPolicy(names), ["A step's name is wider than its sign: Read the question"]);
  // why: no planted page plays a recording. So the arrows check is given the recording of
  // a question that took other arrows, at another cost and in another time, than the one on
  // the page. It must say that all three differ. The page shows the shortest recording,
  // because this play proves the check and the length of the question adds nothing.
  // The answer on that page is planted wrong, too: its words take their room from the start,
  // and its sources never take theirs. The check must say both.
  const length = recording => lengthMs(visitsOf(recording), 1);
  const [shortest] = [...recordings.values()].sort((a, b) => length(a) - length(b));
  const mismatch = await withPage(browser, `${base}/?question=${shortest.question.id}`, {}, withPolicy(async (page, seen) => {
    await ready(page);
    await page.evaluate(() => {
      document.querySelector("[data-answer-text]").style.setProperty("display", "block", "important");
      document.querySelector("[data-answer-sources]").style.setProperty("display", "none", "important");
    });
    const onPage = recordings.get(await page.$eval(PLAYER, player => player.dataset.recordingQuestion));
    const taken = recording => recording.events.filter(event => event.event === "arrow_taken").map(event => event.arrow).join(" ");
    const other = [...recordings.values()].find(recording => taken(recording) !== taken(onPage)
      && costText(recording) !== costText(onPage) && timeText(recording) !== timeText(onPage));
    return {problems: (await arrows(page, other)).problems, motion: [...seen.motion]};
  }));
  const wanted = ["Arrows lit:", "Cost on the page:", "Time on the page:",
    "The answer's words take room before the answer shows:", "The answer's sources take no room at the last step"];
  if (!wanted.every(start => mismatch.problems.some(problem => problem.startsWith(start)))) {
    throw new Error("The arrows check passed on another question's recording, or on an answer with the wrong room: "
      + (mismatch.problems.join(" | ") || "no failures"));
  }
  console.log("Arrows check, given another question's recording and an answer with the wrong room, failed as expected: "
    + mismatch.problems.join(" | "));
  // why: a step's time is whole milliseconds, rounded down, so a total of 0 must say that
  // each step took under 1 ms. No recording on the page is sure to total 0. So the page is
  // served its recordings with every event at the same millisecond, and its total is given
  // the words for one step's time. The check must say that the time differs.
  const {problems: single} = await withPage(browser, `${base}/?question=${shortest.question.id}`, {}, withPolicy(async page => {
    await page.evaluateOnNewDocument(stillRecordings);
    await page.reload({waitUntil: "load"});
    await ready(page);
    const still = structuredClone(recordings.get(await page.$eval(PLAYER, player => player.dataset.recordingQuestion)));
    for (const event of still.events) event.at = 0;
    const shown = await page.$eval("[data-run-time]", element => element.textContent.trim());
    if (shown !== WORDS.underOneMsEach) return {problems: [`Before the plant, the page showed ${shown} for steps whose times add up to 0`]};
    await page.$eval("[data-run-time]", (element, words) => { element.textContent = words; }, WORDS.underOneMs);
    return arrows(page, still);
  }));
  const singleStep = `Time on the page: ${WORDS.underOneMs}. The recording's steps took: ${WORDS.underOneMsEach}`;
  if (!single.includes(singleStep)) {
    throw new Error(`The arrows check passed on a total of 0 that shows "${WORDS.underOneMs}": ${single.join(" | ") || "no failures"}`);
  }
  console.log(`Arrows check, on a total of 0 that shows "${WORDS.underOneMs}", failed as expected: ${single.join(" | ")}`);
  // why: with reduced motion, a play must report no motion. That proves something only if
  // the same list names the page's animations when motion is on, as it was on this play.
  if (!ANIMATIONS.every(name => mismatch.motion.some(motion => motion.endsWith(` ${name}`)))) {
    throw new Error(`A play with motion on must report the page's animations, ${ANIMATIONS.join(" and ")}. `
      + `It reported: ${mismatch.motion.join(" | ") || "no motion"}`);
  }
  console.log(`Motion check, on a play with motion on, reported the page's animations as expected: ${mismatch.motion.join(" | ")}`);
  const {problems: plain} = await withPage(browser, `${base}/`, {}, withPolicy(page => roundTrip(page, `${base}/__plants__/deep-dive-plain.html`)));
  if (!plain.some(problem => problem.startsWith("The back link returned to"))) {
    throw new Error(`The round trip passed with a plain back link: ${plain.join(" | ") || "no failures"}`);
  }
  console.log(`Plant deep-dive-plain.html failed as expected: ${plain.join(" | ")}`);
  // why: the home page puts its question and step into its address as each step shows.
  // With that switched off, a reload starts the question again, and the address the visitor
  // leaves names neither. The check must say both, and the back link must still work.
  const {problems: frozen} = await withPage(browser, `${base}/__plants__/deep-dive.html`, {}, withPolicy(async page => {
    await page.evaluateOnNewDocument(() => {
      history.replaceState = () => {};
    });
    await page.goto(`${base}/`, {waitUntil: "load"});
    return roundTrip(page, `${base}/__plants__/deep-dive.html`);
  }));
  if (!["A reload returned to", "The address the visitor left is /,"].every(start => frozen.some(problem => problem.startsWith(start)))
      || frozen.some(problem => problem.startsWith("The back link"))) {
    throw new Error(`The round trip passed or failed for the wrong reason with the address frozen: ${frozen.join(" | ") || "no failures"}`);
  }
  console.log(`Home page with its address frozen failed as expected: ${frozen.join(" | ")}`);
  // The rule that the round trips must open a deep dive of the site, when it holds one.
  const search = new Set(["/steps/search/"]);
  if (unopened(search, new Set()).length !== 1 || unopened(search, search).length || unopened(new Set(), new Set()).length) {
    throw new Error("The rule for deep dives that no round trip opened passed or failed for the wrong reason");
  }
  console.log(`Round trips that opened no deep dive of the site failed as expected: ${unopened(search, new Set()).join(" | ")}`);
  // why: no planted page holds a loop. So the Back check runs on the home page, with a Back
  // planted there that changes the step's number and nothing else. The check must then name
  // every part that still shows the later step. A blank question's path is left out of the
  // picture, so use that path to check that Back puts the path and the reply away.
  // why: at the widest screen, because a tag fits beside more arrows there.
  /** Give a short recording the blank question's ending for the two proofs below. */
  async function plantLeftOutPath(page) {
    await ready(page);
    const short = (await offeredBy(page)).map(id => recordings.get(id)).find(recording => {
      return recording && visitsOf(recording).length === 2;
    });
    if (!short) throw new Error("The proofs of Back and of a choice need a recording with two steps.");
    await page.evaluateOnNewDocument(id => {
      const fetchRecording = window.fetch;
      window.fetch = async (...request) => {
        const response = await fetchRecording(...request);
        const url = new URL(String(request[0]), location.href);
        if (url.pathname !== `/data/recordings/${id}.json`) return response;
        const recording = await response.json();
        for (const event of recording.events) {
          if (event.event === "arrow_taken") event.arrow = "blank-question";
          else if (event.step !== "read") event.step = "decline";
        }
        recording.trace.final_decision = "abstained";
        recording.trace.escalation_reason = "blank_question";
        recording.trace.deficiency = {kind: "blank_question", detail: "The question is blank."};
        return new Response(JSON.stringify(recording), {headers: {"content-type": "application/json"}});
      };
    }, short.question.id);
    return short.question.id;
  }
  const stale = await withPage(browser, `${base}/`, {width: WIDTHS.at(-1)}, withPolicy(async page => {
    const short = await plantLeftOutPath(page);
    await page.evaluateOnNewDocument(selector => {
      document.addEventListener("click", event => {
        if (!event.target.closest(selector)) return;
        event.stopImmediatePropagation();
        const player = document.querySelector("[data-recording-player]");
        player.dataset.recordingStep = Number(player.dataset.recordingStep) - 1;
      }, true);
    }, BACK);
    await page.goto(`${base}/?question=${short}`, {waitUntil: "load"});
    return back(page);
  }));
  const parts = ["Step states", "Arrows", "Left-out paths on show", "Caption", "Tag", "Step panel", "Answer", "Progress bar", "Count", "Address"];
  const missed = parts.filter(part => !stale.some(problem => problem.startsWith(`${part} after Back:`)));
  if (missed.length || !stale.some(problem => problem.startsWith("Back, pressed while the question played,"))) {
    throw new Error(`The Back check missed ${missed.join(", ") || "a play that Back didn't pause"} `
      + `on a Back that changes only the step's number: ${stale.join(" | ") || "no failures"}`);
  }
  console.log(`Home page with a Back that changes only the step's number failed as expected: ${stale.join(" | ")}`);
  // why: as with Back, no planted page holds a loop. So a choice is planted on the home page
  // that changes the question's id and nothing else. The page first shows a question that
  // ends on a left-out path, at its last step, so that the path, the tag and the answer are
  // among the parts left over. The check must name every one. Then a question plays, and the
  // planted choice doesn't stop it. The check must say that too.
  const leftOver = await withPage(browser, `${base}/`, {width: WIDTHS.at(-1)}, withPolicy(async page => {
    const short = await plantLeftOutPath(page);
    const [next] = (await offeredBy(page)).filter(id => id !== short);
    await page.evaluateOnNewDocument(selector => {
      document.addEventListener("change", event => {
        if (!event.target.matches(selector)) return;
        event.stopImmediatePropagation();
        document.querySelector("[data-recording-player]").dataset.recordingQuestion = event.target.value;
      }, true);
    }, PICKER);
    await page.goto(`${base}/?question=${short}`, {waitUntil: "load"});
    const left = (await chooses(page, [next])).problems;
    return [...left, ...await stopsPlay(page, recordings)];
  }));
  const kept = ["Step states", "Arrows", "Left-out paths on show", "Tag", "Caption", "Step panel", "Answer", "Sources", "Answer key",
    "This recording", "Question's wording", "Answer's words", "Deep-dive links", "Progress bar", "Count", "Address"];
  const unnamed = kept.filter(part => !leftOver.some(problem => problem.startsWith(`${part} after choosing `)));
  if (unnamed.length || !leftOver.some(problem => problem.startsWith("The address after choosing "))
      || !leftOver.some(problem => problem.startsWith("A choice made while "))) {
    throw new Error(`The picker check missed ${unnamed.join(", ") || "the address, or a play that a choice didn't stop"} `
      + `on a choice that changes only the question's id: ${leftOver.join(" | ") || "no failures"}`);
  }
  console.log(`Home page with a choice that changes only the question's id failed as expected: ${leftOver.join(" | ")}`);
  // why: the speed is the one thing a choice must leave alone. So a choice is planted on the
  // home page that also puts the speed back to the first one in its list.
  const slowed = await withPage(browser, `${base}/`, {}, withPolicy(async page => {
    await page.evaluateOnNewDocument((picker, speed) => {
      document.addEventListener("change", event => {
        if (event.target.matches(picker)) document.querySelector(speed).selectedIndex = 0;
      }, true);
    }, PICKER, SPEED);
    await page.goto(`${base}/`, {waitUntil: "load"});
    return stopsPlay(page, recordings);
  }));
  if (!slowed.some(problem => problem.startsWith("The speed after a choice is "))) {
    throw new Error(`The picker check passed on a choice that changes the speed: ${slowed.join(" | ") || "no failures"}`);
  }
  console.log(`Home page with a choice that changes the speed failed as expected: ${slowed.join(" | ")}`);
  // why: every recording on the site holds a draft wherever one belongs, so the draft issues
  // check plants its own. Two plants show that it reads the page. The first is an issue the
  // page has no words for, so its panel and its caption can't say what happened. The second
  // names an issue and also holds a draft's text, with no citations. The page takes it for a
  // draft and can't read it, so the player stops, and the check must say so.
  const wordless = {...DRAFT_ISSUES.find(plant => plant.arrow === "draft-check"), issue: "planted_issue"};
  const {problems: unshown} = await withPage(browser, `${base}/`, {}, withPolicy(page =>
    draftIssues(page, base, recordings, [wordless])));
  const unsaid = ["the panel of Write a draft doesn't say what happened", "the caption of the arrow out of Write a draft doesn't say what it carries"];
  if (!unsaid.every(words => unshown.some(problem => problem.startsWith(`A run with the draft issue planted_issue: ${words}`)))) {
    throw new Error(`The draft issues check passed on an issue the page has no words for: ${unshown.join(" | ") || "no failures"}`);
  }
  console.log(`Home page given a draft issue it has no words for failed as expected: ${unshown.join(" | ")}`);
  const unreadable = {...DRAFT_ISSUES[0], holds: {issue: DRAFT_ISSUES[0].issue, text: ""}};
  // why: no policy check here. The page's own error is the failure this plant asks for.
  const {problems: stopped} = await withPage(browser, `${base}/`, {}, page => draftIssues(page, base, recordings, [unreadable]));
  if (!stopped.some(problem => problem.includes("the page couldn't show it"))) {
    throw new Error(`The draft issues check passed on a page that can't read the planted draft: ${stopped.join(" | ") || "no failures"}`);
  }
  console.log(`Home page that can't read a planted draft issue failed as expected: ${stopped.join(" | ")}`);
  // why: the unknown citation check must read the page. So its planted draft cites a chunk
  // that the policy documents hold. The page then shows a link, and the check must say that
  // it found no id shown as text.
  const [held] = [...recordings.values()].flatMap(recording => recording.trace.retrieved_chunk_ids);
  const linked = await withPage(browser, `${base}/`, {}, withPolicy(page => unknownCitation(page, base, recordings, held)));
  if (!linked.some(problem => problem.includes("doesn't show the id as text"))) {
    throw new Error(`The unknown citation check passed on a draft that cites a chunk of the policy documents: ${linked.join(" | ") || "no failures"}`);
  }
  console.log(`Home page given a draft that cites a chunk of the policy documents failed as expected: ${linked.join(" | ")}`);
  // why: no planted page holds a loop, so the two proofs of the picture check change the
  // home page's own drawing. At the widest screen, because a tag fits beside more arrows there.
  // First, the line to the ticket step is drawn across the picture at the height of "Plan
  // the next step". The check must say that it crosses a line and runs over that step.
  const crossed = await withPage(browser, `${base}/`, {width: WIDTHS.at(-1)}, withPolicy(async page => {
    await ready(page);
    await page.evaluate(() => {
      const layer = document.querySelector("[data-loop] svg"), frame = layer.getBoundingClientRect();
      const plan = document.querySelector('[data-loop] [data-step="plan"]').getBoundingClientRect();
      const height = plan.top + plan.height / 2 - frame.top;
      layer.querySelector('[data-arrow="read-ticket"] .arrow-line').setAttribute("d", `M0,${height} L${frame.width},${height}`);
    });
    return lineProblems(await page.evaluate(pictureNow));
  }));
  if (!crossed.some(problem => problem.includes("read-ticket") && problem.includes("crosses the line"))
      || !crossed.includes("The line read-ticket runs over the step Plan the next step")) {
    throw new Error(`The lines check passed on a line drawn across the picture: ${crossed.join(" | ") || "no failures"}`);
  }
  console.log(`Home page with a line drawn across the picture failed as expected: ${crossed.join(" | ")}`);
  // Second, the first tag that the page places is moved onto the middle of another line. The
  // check must say that the tag covers that line.
  const covering = await withPage(browser, `${base}/`, {width: WIDTHS.at(-1)}, withPolicy(async page => {
    await ready(page);
    let moved = null;
    await continueToEnd(page, async () => {
      if (moved) return;
      moved = await page.evaluate(() => {
        const layer = document.querySelector("[data-loop] svg");
        const tag = layer.querySelector(".arrow-tag[data-current][data-placed] rect");
        // why: a waiting arrow is on show, and isn't the arrow that the tag rides beside.
        const line = layer.querySelector('[data-arrow]:not([data-left-out])[data-state="waiting"] .arrow-line');
        if (!tag || !line) return null;
        const middle = line.getPointAtLength(line.getTotalLength() / 2);
        tag.setAttribute("x", middle.x - Number(tag.getAttribute("width")) / 2);
        tag.setAttribute("y", middle.y - Number(tag.getAttribute("height")) / 2);
        return line.closest("[data-arrow]").dataset.arrow;
      });
      if (moved) moved = {line: moved, problems: tagProblems(await page.evaluate(pictureNow))};
    });
    if (!moved) throw new Error("The proof of the tags check needs a question that shows a tag while another arrow waits.");
    return moved;
  }));
  if (!covering.problems.some(problem => problem.endsWith(`covers the line ${covering.line}`))) {
    throw new Error(`The tags check passed on a tag moved onto the line ${covering.line}: ${covering.problems.join(" | ") || "no failures"}`);
  }
  console.log(`Home page with a tag moved onto a line failed as expected: ${covering.problems.join(" | ")}`);
}

/**
 * Run the home page's checks, print one line for each, and return true if any failed.
 * Each line holds the check's problems and the policy check's for that visit.
 *
 * Each question the picker offers is played to its end. All but the question the page opens
 * on are played with motion on. As many questions as there are widths and modes left over
 * from check.mjs are also played with reduced motion, each at its own width and mode, and
 * anything that moved on that play is a problem. `withPage` comes from check.mjs.
 */
export async function checkHome(browser, base, withPage) {
  const recordings = await readRecordings(), pageOnly = await readPageOnly();
  let failed = false;
  /**
   * Open a page with `settings`, run `check` on it, and print one line. `detail` turns
   * what the check returned into the line's words for a pass. Returns what the check returned.
   */
  const visit = (name, url, settings, check, detail = () => "passed") =>
    withPage(browser, url, settings, async (page, seen) => {
      const result = await withPolicy(check)(page, seen);
      const problems = Array.isArray(result) ? result : result.problems;
      if (problems.length) {
        failed = true;
        console.error(`Home — ${name}: FAILED. ${problems.join(" | ")}`);
      } else {
        console.log(`Home — ${name}: ${detail(result)}.`);
      }
      return result;
    });
  const {offered} = await visit("Picker", `${base}/`, {}, page => picker(page, recordings, pageOnly),
    result => `passed. Questions offered: ${result.offered.length}`);
  // why: at the widest screen, because a tag fits beside more arrows there, and a tag is one
  // of the parts that a choice must not leave behind.
  await visit("Picker, each scenario chosen", `${base}/`, {width: WIDTHS.at(-1)}, page => choosing(page, recordings),
    result => `passed. Scenarios chosen: ${result.chosen}`);
  const played = offered.filter(id => recordings.has(id));
  // The widths and modes that have had no play with reduced motion: check.mjs plays the page
  // to its end with reduced motion at the first width and mode.
  const unplayed = WIDTHS.flatMap(width => MODES.map(mode => ({width, mode}))).slice(1);
  for (const [index, id] of played.entries()) {
    const play = (name, settings) => visit(`${id}, arrows lit${name}`, `${base}/?question=${id}`, settings, async (page, seen) => {
      const result = await arrows(page, recordings.get(id));
      return settings.reduced ? {...result, problems: [...result.problems, ...seen.motion]} : result;
    }, result => `passed. Arrows lit: ${result.lit.length}`);
    // What the play with motion on adds: the question's arrows, cost and time, and nothing
    // moves out of place on a phone while its steps animate, apart from the parts below the
    // answer, when it shows.
    // why: check.mjs plays each page as it opens, with motion on, at every width and mode.
    // That play checks the first question for layout shifts, and the play with reduced
    // motion below checks its arrows. A third play of it would check nothing new.
    if (id !== offered[0]) await play("", {});
    // What the play with reduced motion adds: nothing animates at one more width and mode.
    // For the first question, it is the only play that checks the arrows. For the others, it
    // is at 768 or 1440 px, so it also shows that the question's own words move nothing out
    // of place on a wider screen, apart from the parts below the answer, when it shows.
    // why: the script that plays a question never reads the motion setting, so one play
    // checks a question's arrows for both settings. With 6 questions, the first 5 take the 5
    // widths and modes left. A play of the sixth with reduced motion would repeat a width
    // and a mode, and its play with motion on has checked its arrows. So it gets none.
    if (index >= unplayed.length) continue;
    const size = unplayed[index];
    await play(` with reduced motion, ${size.width} px, ${size.mode}`, {...size, reduced: true});
  }
  await visit("Continue", `${base}/`, {}, continues);
  const withCheck = played.map(id => ({id, check: visitsOf(recordings.get(id)).find(visit => visit.step === "check")}))
    .find(({check}) => check);
  if (!withCheck) throw new Error("No recording offered on the home page reaches the check.");
  await visit("Repair reason labels", `${base}/?question=${withCheck.id}`, {}, page => repairLabels(page, withCheck.check.place));
  await visit("Draft issues", `${base}/`, {}, page => draftIssues(page, base, recordings),
    result => `passed. Planted runs with no draft that the page showed: ${result.shown}`);
  await visit("Draft that cites an unknown chunk", `${base}/`, {}, page => unknownCitation(page, base, recordings));
  // why: every recording on the site ends on a drawn arrow, so the picture check also plays
  // the two endings that light a left-out path with a line of its own.
  const endings = leftOutEndings(recordings.get(withCheck.id));
  for (const size of PICTURE_SIZES) {
    await visit(`Picture, ${size.name}`, `${base}/`, {width: size.width}, page => picture(page, base, played, endings, size.times),
      result => `passed. Lines: ${result.lines}. Steps that showed their tag: ${result.placed}. Steps whose tag was left out: ${result.leftOut}`);
  }
  // why: at the widest screen, because a tag fits beside more arrows there, and the tag is
  // one of the parts that Back must put back.
  for (const id of played) await visit(`${id}, Back`, `${base}/?question=${id}`, {width: WIDTHS.at(-1)}, back);
  const built = await readDeepDives(), opened = new Set();
  for (const id of played) {
    // why: a recording with fewer steps than the round trip stops on can't show it.
    const steps = recordings.get(id).events.filter(event => event.event === "step_started").length;
    if (steps <= ROUND_TRIP_STEP) continue;
    const trip = await visit(`${id}, deep dive and back`, `${base}/?question=${id}`, {},
      page => roundTrip(page, `${base}/__plants__/deep-dive.html`, built),
      result => result.opened ? `passed. Deep dive opened: ${result.opened}` : "passed. Its deep dive isn't built yet, so a stand-in page was opened");
    if (trip.opened) opened.add(trip.opened);
  }
  for (const problem of unopened(built, opened)) {
    failed = true;
    console.error(`Home — Deep dives opened: FAILED. ${problem}`);
  }
  for (const size of PICTURE_SIZES) {
    await visit(`Step names, ${size.name}`, `${base}/`, {width: size.width}, async page => {
      await ready(page);
      await enlarge(page, size.times);
      return names(page);
    });
  }
  await visit(`Controls, ${WIDTHS[0]} px`, `${base}/`, {width: WIDTHS[0]}, controlRows, result => `passed. Rows: ${result.rows}`);
  return failed;
}
