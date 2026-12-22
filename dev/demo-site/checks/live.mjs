/**
 * Live mode's browser checks, against the local live stack: the gateway's status through
 * the Worker, then the home page's switch between Recorded and Live, its check of whether
 * live mode is on, the access code's form, and a live run through the loop.
 *
 * Each check returns {problems}, and an empty list means it passed. `proveLiveMode` first
 * shows that each check fails on a page planted to break it. `checkLiveMode` then runs
 * them on the home page. A check plants a reply by answering the page's request itself, so
 * no planted reply reaches the gateway. A planted run is one of the site's recordings, sent
 * as a live run's lines: `plantsRuns` gives it to the page in place of the gateway's reply.
 *
 * Wrong codes that reach the stack's gateway, which counts them against 127.0.0.1: 2. One
 * is from `refusals`, and one from its plant. The stack blocks an address at
 * GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS, 5 in .env.example. Count again before adding a check
 * that sends a wrong code: a block would refuse the test code too.
 *
 * Runs that the stack's gateway really starts, all with the test code: REAL_RUNS, counted
 * beside that constant. The gateway refuses a code's runs past GATEWAY_RUNS_PER_CODE within
 * its window, so check.mjs starts the stack with that setting at REAL_RUNS. Count again
 * before adding a check that runs a question on the stack.
 */
import {readFile} from "node:fs/promises";

import {STATUS_WAIT_MS} from "../../../site/js/live.js";
import {WORDS} from "../../../site/js/words.js";
import {accessibility, keyboard, layout, policy, showWholePage, withPolicy} from "./browser.mjs";
import {offeredBy, ready, timeText} from "./home.mjs";

const LIVE_JSON = new URL("../../../site/data/live.json", import.meta.url);
const LIVE_SCRIPT = new URL("../../../site/js/live.js", import.meta.url);
const SITE = new URL("../../../site/", import.meta.url);
const PLAYER = "[data-recording-player]";
const SPEED = "[data-recording-speed]";
// The button of each form that sends a question: the list's, and the box's.
const RUN = {chosen: '[data-run-form="chosen"] [data-run-send]', typed: '[data-run-form="typed"] [data-run-send]'};
const QUESTIONS = "[data-live-questions]";
const OWN = "[data-own-question]";
const REVIEW = "[data-answer-review]";
/**
 * The runs that these checks really start on the stack's gateway, all with the test code:
 * - `playsEach`: one for each predefined question in live.json, 10. Its two plants: 1 each;
 * - `asksOwn`: 1. Its plant: 1;
 * - `reviewsWhenOn`: 1. Its plant: 1;
 * - `returnsToRun`: 2, one with a delayed recording. Its plant: 1.
 * why: check.mjs starts the stack with GATEWAY_RUNS_PER_CODE at this number, the smallest
 * that lets them all through. `checkLiveMode` fails when the gateway's log shows another
 * number of runs.
 */
export const REAL_RUNS = 19;
const SWITCH = "[data-mode-switch]";
const PANEL = "[data-live]";
const CHOICE = {live: 'input[name="mode"][value="live"]', recorded: 'input[name="mode"][value="recorded"]'};
const FIELD = "[data-code-field]";
const SEND = "[data-code-send]";
const PICKER = "[data-question-picker]";
// How long a check waits for the page to change after a click or a reply.
const WAIT_MS = 15_000;
// A code that the stack's gateway doesn't hold.
const WRONG_CODE = "not-the-test-code";
// How long the planted status takes to answer in `waitsForStatus`.
// why: 3 seconds is far longer than the stack's own reply, which takes a few milliseconds,
// so the page must show that it is checking. It is far shorter than STATUS_WAIT_MS, so the
// page must still be waiting when the reply comes.
const STATUS_DELAY_MS = 3_000;
// The wait that the plant of `waitsForStatus` gives the page: shorter than STATUS_DELAY_MS.
const PLANTED_WAIT_MS = 1_000;
// What Chrome reports when the gateway refuses a request, or a planted request fails. A
// check that expects a refusal leaves these out of its problems.
const EXPECTED_ERRORS = [/^Request failed: \S*\/live\/(?:status|code|run) /, /^Console error: Failed to load resource: /];

const OFF = "The gateway did not report live mode on";

const status = withPolicy(async page => {
  const result = await page.evaluate(async () => {
    const response = await fetch("/live/status");
    return {ok: response.ok, live: (await response.json()).live};
  });
  return result.ok && result.live === true ? [] : [OFF];
});

/** Prove the status check reports a successful reply that says live mode is off. */
export async function proveLive(browser, url, withPage) {
  const problems = await withPage(browser, url, {}, async (page, seen) => {
    await page.setRequestInterception(true);
    page.on("request", request => request.url() === new URL("/live/status", url).href
      ? request.respond({contentType: "application/json", body: '{"live":false}'})
      : request.continue());
    return status(page, seen);
  });
  if (problems.length !== 1 || problems[0] !== OFF) {
    throw new Error(`The planted live status failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
  }
  console.log(`The planted live status failed as expected: ${OFF}.`);
}

/** Visit the real Worker and return whether the status or policy check found any problems. */
export async function checkLive(browser, url, withPage) {
  const problems = await withPage(browser, url, {}, status);
  if (problems.length) console.error(`Live status: ${problems.join(" | ")}`);
  else console.log("Live status and browser policy passed.");
  return problems.length > 0;
}

// ---------------------------------------------------------------------------------------
// The switch, the check of whether live mode is on, and the access code's form.

const json = (status, body) => ({status, contentType: "application/json", body: JSON.stringify(body)});

/**
 * Open the home page at `url` again, with replies planted, and return once its player is
 * ready. Call it once for a page.
 *
 * `planted` maps a path, such as "/live/status", to a function. The function takes
 * Puppeteer's request and returns the reply to give, "hang" to give none, "fail" to fail
 * the request, or nothing to let the request through. It may return a Promise.
 * `prepare` is a function that the browser runs before the page's own scripts, on this
 * load and on each later one: a plant uses it to break the page. It may be a list of them.
 */
async function open(page, url, planted = {}, prepare = null) {
  for (const script of [prepare].flat().filter(Boolean)) await page.evaluateOnNewDocument(script);
  await page.setRequestInterception(true);
  page.on("request", async request => {
    try {
      const answer = await planted[new URL(request.url()).pathname]?.(request);
      if (answer === "hang") return;
      if (answer === "fail") await request.abort();
      else if (answer) await request.respond(answer);
      else await request.continue();
    } catch {
      // why: the page may have given up on the request, or closed, while a planted reply waited.
    }
  });
  await page.goto(url, {waitUntil: "load"});
  await ready(page);
}

/** Wait until `test` is true in the page. Returns false if it isn't within `timeout` ms. */
async function until(page, test, timeout, ...args) {
  try {
    await page.waitForFunction(test, {timeout}, ...args);
    return true;
  } catch (error) {
    if (error.name === "TimeoutError") return false;
    throw error;
  }
}

/**
 * Return what live mode's part of the page shows now: {state, message, messageWords, words,
 * form}. `state` is the panel's data-live-state, or null while the panel is hidden.
 * `message` is the data-message of the message beside the box, and `form` says whether the
 * page holds the access code's form or a password box.
 */
function shown(page) {
  return page.evaluate(panel => {
    const live = document.querySelector(panel), message = document.querySelector("[data-code-message]");
    const words = element => element?.textContent.replace(/\s+/g, " ").trim() ?? "";
    return {
      state: live && !live.hidden ? live.dataset.liveState ?? null : null,
      message: message?.dataset.message ?? null,
      messageWords: words(message),
      words: words(live?.querySelector("[data-live-panel]")),
      form: Boolean(document.querySelector('[data-code-form], input[type="password"]')),
    };
  }, PANEL);
}

/** Wait until the panel shows one of `states`, then return what `shown` returns. */
async function settled(page, states, timeout = WAIT_MS) {
  await until(page, (panel, wanted) => wanted.includes(document.querySelector(panel)?.dataset.liveState), timeout, PANEL, states);
  return shown(page);
}

/** Wait until the page has an answer to the code it sent, then return what `shown` returns. */
async function answered(page) {
  // why: the button is marked aria-disabled from the moment the form sends until the reply
  // is on the page. A form that left the page has its answer too.
  await until(page, send => !document.querySelector(send)?.hasAttribute("aria-disabled"), WAIT_MS, SEND);
  return shown(page);
}

/** Return the gateway's own lines among the stack's log lines: one for each request it answered. */
function gatewayLines(log) {
  return log.flatMap(line => {
    try {
      const row = JSON.parse(line);
      return row?.event === "gateway_request" ? [row] : [];
    } catch {
      return [];
    }
  });
}

/** Wait up to 5 s for a gateway line after the first `before` that passes `test`. Returns whether one came. */
async function logged(log, before, test) {
  for (let tries = 0; tries < 100; tries += 1) {
    if (gatewayLines(log).slice(before).some(test)) return true;
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  return false;
}

/**
 * Return a problem unless the message beside the box has words, shows, and stands right
 * over the box, inside the form. `where` starts each problem.
 */
async function besideTheBox(page, where) {
  const found = await page.evaluate(field => {
    const box = document.querySelector(field).getBoundingClientRect();
    const message = document.querySelector("[data-code-message]"), place = message.getBoundingClientRect();
    return {words: message.textContent.trim(), shows: message.checkVisibility() && place.height > 0,
      gap: box.top - place.bottom, boxHeight: box.height, inForm: Boolean(message.closest("[data-code-form]"))};
  }, FIELD);
  if (!found.words) return [`${where}: the message beside the box has no words`];
  if (!found.shows) return [`${where}: the message beside the box doesn't show`];
  // why: "beside" is within one box's height of the box. A message further away could be
  // off the screen of a phone.
  return found.inForm && found.gap >= 0 && found.gap <= found.boxHeight ? []
    : [`${where}: the message is ${Math.round(found.gap)} px above the box, not beside it`];
}

/**
 * Press the panel's offer of the recorded questions. Return a problem unless Recorded is
 * then chosen, the panel is gone, and the list of recorded questions shows. `where` starts
 * each problem.
 */
async function offersRecorded(page, where) {
  const offer = await page.$(`${PANEL} [data-live-recorded]`);
  if (!offer) return [`${where}: the page doesn't offer the recorded questions`];
  await offer.click();
  const after = await page.evaluate((choice, picker, panel) => ({
    recorded: document.querySelector(choice).checked,
    panelGone: document.querySelector(panel).hidden,
    pickerShows: document.querySelector(picker).checkVisibility(),
  }), CHOICE.recorded, PICKER, PANEL);
  const offered = (await offeredBy(page)).length;
  return after.recorded && after.panelGone && after.pickerShows && offered ? []
    : [`${where}: after the offer of the recorded questions was pressed, Recorded chosen: ${after.recorded}; `
      + `panel gone: ${after.panelGone}; list of recorded questions shows: ${after.pickerShows}; questions in it: ${offered}`];
}

/**
 * Check 1. Choose Live, send no code, then send a wrong one with the Enter key. Each must
 * get its message beside the box, and the empty box must send nothing. The browser must
 * send no request to /live/run, and no gateway line may name that route.
 *
 * `log` is the list of the stack's log lines, which check.mjs adds to as they arrive.
 * Returns {problems, lines}: `lines` counts the gateway lines that this check read.
 */
export async function refusals(page, url, log, prepare = null) {
  const problems = [], sent = {"/live/run": 0, "/live/code": 0};
  page.on("request", request => {
    const path = new URL(request.url()).pathname;
    if (path in sent) sent[path] += 1;
  });
  const before = gatewayLines(log).length;
  await open(page, url, {}, prepare);
  await page.click(CHOICE.live);
  let now = await settled(page, ["code", "off"]);
  if (now.state !== "code") return {problems: [`After Live was chosen, the page shows ${now.state}, not the access code's form`], lines: 0};

  await page.click(SEND);
  now = await answered(page);
  if (now.message !== "empty") problems.push(`No code: the message beside the box is ${now.message ?? "missing"}`);
  else problems.push(...await besideTheBox(page, "No code"));
  if (sent["/live/code"]) problems.push(`No code: requests the browser sent to /live/code: ${sent["/live/code"]}`);

  await page.type(FIELD, WRONG_CODE);
  await page.keyboard.press("Enter");
  now = await answered(page);
  if (now.state !== "code" || !now.form) problems.push(`A wrong code: the page shows ${now.state}, and the form didn't stay`);
  else if (now.message !== "code_not_accepted") problems.push(`A wrong code: the message beside the box is ${now.message ?? "missing"}`);
  else problems.push(...await besideTheBox(page, "A wrong code"));

  // why: the gateway writes a request's line before it replies. So once the line for the
  // wrong code is here, a line for any earlier run is here too.
  if (!await logged(log, before, line => line.reason === "code_unknown")) {
    problems.push("The gateway logged no code that it doesn't know, so its lines can't show that no run arrived");
  }
  const lines = gatewayLines(log).slice(before);
  if (sent["/live/run"]) problems.push(`Requests the browser sent to /live/run: ${sent["/live/run"]}`);
  const runs = lines.filter(line => line.route === "/live/run").length;
  if (runs) problems.push(`Gateway log lines that name /live/run: ${runs}`);
  return {problems, lines: lines.length};
}

/**
 * Check 2. With live.json planted to list `shownOn` for the switch, an empty list unless
 * given, the home page must hold no switch and no panel, even at an address that asks for
 * Live. With `shownOn` null, nothing is planted.
 */
export async function noSwitch(page, url, shownOn = []) {
  const data = JSON.parse(await readFile(LIVE_JSON, "utf8"));
  await open(page, `${url}?mode=live`, shownOn === null ? {} : {"/data/live.json": () => json(200, {...data, switch_shown_on: shownOn})});
  const found = await page.evaluate((modeSwitch, panel, picker) => ({
    switches: document.querySelectorAll(`${modeSwitch}, input[name="mode"]`).length,
    panels: document.querySelectorAll(panel).length,
    pickerShows: document.querySelector(picker).checkVisibility(),
    address: location.pathname + location.search,
  }), SWITCH, PANEL, PICKER);
  const problems = [];
  if (found.switches) problems.push(`The page holds the switch: ${found.switches} of its elements`);
  if (found.panels) problems.push("The page holds live mode's panel");
  if (!found.pickerShows) problems.push("The list of recorded questions doesn't show");
  if (found.address.includes("mode=")) problems.push(`The address still names a mode: ${found.address}`);
  return {problems};
}

/**
 * Checks 3 and 6. Choose Live and enter `code`, the stack's test code, with the button.
 * The allowance and the predefined questions of live.json must show, and the form must be
 * gone. The code must then be in none of: the address, the history's state, the cookies,
 * local storage, session storage, and the page's markup. The page must have made no
 * IndexedDB database. A new tab, and then a reload, must each ask for the code again.
 *
 * `newTab(check)` opens another page in the same browser and runs `check(page)` on it.
 * Returns {problems, allowance, questions}: what the page showed.
 */
export async function accepts(page, url, code, newTab, prepare = null) {
  const problems = [], {questions} = JSON.parse(await readFile(LIVE_JSON, "utf8"));
  let reply = null;
  page.on("response", async response => {
    if (new URL(response.url()).pathname === "/live/code" && response.ok()) reply = await response.json().catch(() => null);
  });
  await open(page, url, {}, prepare);
  await page.click(CHOICE.live);
  let now = await settled(page, ["code", "off"]);
  if (now.state !== "code") return {problems: [`After Live was chosen, the page shows ${now.state}, not the access code's form`]};
  const form = await page.$eval(FIELD, box => ({type: box.type, autocomplete: box.getAttribute("autocomplete"),
    label: box.labels[0]?.textContent.trim() ?? "", attribute: box.getAttribute("value")}));
  if (form.type !== "password" || form.autocomplete !== "off" || !form.label) {
    problems.push(`The box needs a label, the type password and autocomplete off. It has: label "${form.label}", type ${form.type}, autocomplete ${form.autocomplete}`);
  }
  await page.type(FIELD, code);
  await page.click(SEND);
  now = await answered(page);
  if (now.state !== "accepted") {
    return {problems: [...problems, `With the test code, the page shows ${now.state}${now.message ? ` and the message ${now.message}` : ""}, not the allowance and the questions`]};
  }
  const got = await page.evaluate(() => ({
    allowance: document.querySelector("[data-allowance]")?.textContent ?? "",
    questions: [...document.querySelectorAll("[data-live-questions] option")].map(option => [option.value, option.textContent]),
  }));
  // why: the allowance is read as the gateway's own number, not through the page's code.
  if (!/^\$\d+\.\d{2,6}$/.test(got.allowance) || Number(got.allowance.slice(1)) !== reply?.allowance_left_usd) {
    problems.push(`Allowance on the page: ${got.allowance || "none"}. The gateway's reply: ${JSON.stringify(reply)}`);
  }
  if (JSON.stringify(got.questions) !== JSON.stringify(questions.map(question => [question.id, question.question]))) {
    problems.push(`Questions on the page: ${got.questions.length}. They differ from the ${questions.length} in live.json`);
  }
  if (now.form) problems.push("The access code's form is still on the page after the code was accepted");

  const places = await page.evaluate(async () => ({
    "the address": location.href,
    "the history's state": JSON.stringify(history.state) ?? "",
    "local storage": JSON.stringify(Object.entries(localStorage)),
    "session storage": JSON.stringify(Object.entries(sessionStorage)),
    "the page's markup": document.documentElement.outerHTML,
    databases: (await indexedDB.databases()).length,
  }));
  places["a cookie"] = JSON.stringify(await page.browserContext().cookies());
  const {databases, ...texts} = places;
  for (const [place, text] of Object.entries(texts)) {
    if (text.includes(code)) problems.push(`The access code is in ${place}`);
  }
  if (databases) problems.push(`IndexedDB databases the page made: ${databases}`);

  /** Choose Live if it isn't chosen, wait for the page to settle, and return what it shows. */
  const asksAgain = async other => {
    if (!await other.$eval(CHOICE.live, choice => choice.checked)) await other.click(CHOICE.live);
    await settled(other, ["code", "accepted", "off", "blocked"]);
    // why: a page that kept the code would send it by itself. This waits for that reply.
    await other.waitForNetworkIdle({idleTime: 500});
    return shown(other);
  };
  const tab = await newTab(async other => {
    await open(other, url, {}, prepare);
    return asksAgain(other);
  });
  if (tab.state !== "code") problems.push(`A new tab shows ${tab.state}, and didn't ask for the code again`);
  await page.reload({waitUntil: "load"});
  await ready(page);
  now = await asksAgain(page);
  if (now.state !== "code") problems.push(`After a reload, the page shows ${now.state}, and didn't ask for the code again`);
  return {problems, allowance: got.allowance, questions: got.questions.length};
}

/**
 * Check 4. With the status planted, choose Live. The page must say "Live mode switched
 * off", show no access code's form, and offer the recorded questions.
 *
 * `plant` is "off" for a reply that says live mode is off, "fail" for a request that
 * fails, "hang" for no answer at all, or null to plant nothing. With "hang", the page must
 * say that it is checking until its wait of STATUS_WAIT_MS ends.
 */
export async function switchedOff(page, url, plant) {
  await open(page, url, plant === null ? {} : {"/live/status": () => plant === "off" ? json(200, {live: false}) : plant});
  const started = performance.now();
  await page.click(CHOICE.live);
  const first = await settled(page, ["checking", "off", "code"]);
  const now = await settled(page, ["off", "code"], STATUS_WAIT_MS + WAIT_MS);
  const waited = performance.now() - started;
  if (now.state !== "off") return {problems: [`The page shows ${now.state}, not "Live mode switched off"`]};
  const problems = [];
  if (!now.words.includes("Live mode switched off")) problems.push(`The page doesn't say "Live mode switched off". It says: ${now.words.slice(0, 120)}`);
  if (now.form) problems.push("The page shows the access code's form while live mode is switched off");
  if (plant === "hang" && first.state !== "checking") problems.push(`With no answer yet, the page shows ${first.state}, and doesn't say that it is checking`);
  if (plant === "hang" && waited < STATUS_WAIT_MS) {
    problems.push(`With no answer, the page said "switched off" after ${Math.round(waited)} ms, before its wait of ${STATUS_WAIT_MS} ms ended`);
  }
  problems.push(...await offersRecorded(page, "Live mode switched off"));
  return {problems};
}

/**
 * Check 5. With a status that answers after STATUS_DELAY_MS, choose Live. The page must
 * say that it is checking, then show the access code's form, and never say "switched off".
 *
 * `plantedWait`, when given, is the wait in ms that the page's script is served with, in
 * place of STATUS_WAIT_MS: a plant gives a wait shorter than the delay.
 */
export async function waitsForStatus(page, url, plantedWait = null) {
  const planted = {"/live/status": () => new Promise(resolve => setTimeout(resolve, STATUS_DELAY_MS))};
  if (plantedWait !== null) {
    const source = await readFile(LIVE_SCRIPT, "utf8");
    const changed = source.replace(/(export const STATUS_WAIT_MS = )[\d_]+;/, `$1${plantedWait};`);
    if (changed === source) throw new Error("site/js/live.js no longer sets STATUS_WAIT_MS on one line, so the plant can't shorten its wait");
    planted["/js/live.js"] = () => ({status: 200, contentType: "text/javascript", body: changed});
  }
  await open(page, url, planted);
  // Note each state and the words of the panel, each time either changes.
  await page.evaluate(panel => {
    const live = document.querySelector(panel);
    window.liveSeen = [];
    new MutationObserver(() => window.liveSeen.push({state: live.dataset.liveState ?? null, words: live.textContent}))
      .observe(live, {attributes: true, childList: true, subtree: true, characterData: true});
  }, PANEL);
  const started = performance.now();
  await page.click(CHOICE.live);
  const now = await settled(page, ["code", "off"], STATUS_DELAY_MS + WAIT_MS);
  const waited = performance.now() - started;
  const seen = await page.evaluate(() => window.liveSeen);
  const problems = [];
  if (!seen.some(({state, words}) => state === "checking" && words.trim())) problems.push("While the status was on its way, the page never said that it was checking");
  if (seen.some(({state, words}) => state === "off" || /switched off/i.test(words))) problems.push('While the status was on its way, the page said "switched off"');
  if (now.state !== "code") problems.push(`After the status arrived, the page shows ${now.state}, not the access code's form`);
  else if (waited < STATUS_DELAY_MS) problems.push(`The form showed after ${Math.round(waited)} ms, before the status arrived at ${STATUS_DELAY_MS} ms`);
  return {problems};
}

/** Choose Live on a page whose /live/code is planted, and type a code into the form. Returns what `shown` returns. */
async function atTheForm(page) {
  await page.click(CHOICE.live);
  const now = await settled(page, ["code", "off"]);
  if (now.state === "code") await page.type(FIELD, WRONG_CODE);
  return now;
}

/**
 * Check 7. With the code's check planted to refuse with `too_many_attempts`, send a code.
 * The page must say to try later, show no form, and offer the recorded questions. `reply`
 * is the planted reply: a plant gives another.
 */
export async function blocked(page, url, reply = json(429, {reason: "too_many_attempts"})) {
  await open(page, url, {"/live/code": () => reply});
  let now = await atTheForm(page);
  if (now.state !== "code") return {problems: [`After Live was chosen, the page shows ${now.state}, not the access code's form`]};
  await page.keyboard.press("Enter");
  now = await answered(page);
  if (now.state !== "blocked") {
    return {problems: [`After too many attempts, the page shows ${now.state}${now.message ? ` and the message ${now.message}` : ""}, and doesn't say to try later`]};
  }
  const problems = [];
  if (!/\blater\b/i.test(now.words)) problems.push(`After too many attempts, the page doesn't say to try later. It says: ${now.words.slice(0, 120)}`);
  if (now.form) problems.push("After too many attempts, the page still shows the access code's form");
  problems.push(...await offersRecorded(page, "Too many attempts"));
  return {problems};
}

// Each other reply that the code's check can get, and the message the page must then put
// beside the box: [what is planted, the reply, the message's data-message]. A refusal's
// message has the refusal's own reason as its data-message.
// why: these are the refusals of /live/code that ARCHITECTURE lists for the gateway and the
// Worker, apart from the two that change the whole panel. Adding one here needs a message
// in site/index.html too.
const REFUSED = [["origin_not_allowed", 403], ["forbidden", 403], ["visitor_address_missing", 400], ["code_in_address", 400],
  ["request_too_large", 413], ["code_not_accepted", 403], ["store_unavailable", 503], ["gateway_not_set_up", 503], ["gateway_unavailable", 502]];
const OTHER_REPLIES = [
  ...REFUSED.map(([reason, status]) => [`the refusal ${reason}`, json(status, {reason}), reason]),
  ["a refusal with a reason the page doesn't know, which holds markup", json(403, {reason: "<img src=x>"}), "unknown"],
  ["HTTP 429 with no reason", {status: 429, contentType: "text/html", body: "<p>Slow down</p>"}, "too_many_requests"],
  ["a reply that isn't JSON", {status: 200, contentType: "text/html", body: "<p>Hello</p>"}, "unknown"],
  ["an allowance that is markup, not a number", json(200, {allowance_left_usd: "<img src=x>"}), "unknown"],
  ["a request that fails", "fail", "no_answer"],
];

/**
 * With the code's check planted, send a code once for each reply in OTHER_REPLIES. The
 * form must stay, and the message beside the box must be the one for that reply, with
 * words that no other message has. No reply may make an element. Last, a planted
 * `switched_off` must show "Live mode switched off".
 *
 * Returns {problems, replies}: `replies` counts the replies planted.
 */
export async function refusalWords(page, url, prepare = null) {
  let reply = null;
  await open(page, url, {"/live/code": () => reply}, prepare);
  let now = await atTheForm(page);
  if (now.state !== "code") return {problems: [`After Live was chosen, the page shows ${now.state}, not the access code's form`], replies: 0};
  const problems = [], words = new Map();
  for (const [name, planted, message] of OTHER_REPLIES) {
    reply = planted;
    await page.focus(FIELD);
    await page.keyboard.press("Enter");
    now = await answered(page);
    if (now.state !== "code" || !now.form) return {problems: [...problems, `With ${name}, the page shows ${now.state}, and the form didn't stay`], replies: words.size};
    if (now.message !== message) problems.push(`With ${name}, the message beside the box is ${now.message ?? "missing"}, not ${message}`);
    else problems.push(...await besideTheBox(page, `With ${name}`));
    const same = [...words].find(([other, text]) => other !== now.message && text === now.messageWords);
    if (same) problems.push(`The messages ${now.message} and ${same[0]} have the same words`);
    words.set(now.message, now.messageWords);
  }
  const made = await page.$$eval(`${PANEL} img`, images => images.length);
  if (made) problems.push(`Elements that a reply's markup made: ${made}`);
  reply = json(503, {reason: "switched_off"});
  await page.focus(FIELD);
  await page.keyboard.press("Enter");
  now = await answered(page);
  if (now.state !== "off" || now.form) problems.push(`With the refusal switched_off, the page shows ${now.state}, not "Live mode switched off"`);
  return {problems, replies: OTHER_REPLIES.length + 1};
}

/**
 * Walk live mode through seven states on one page: the form with a message, "try again
 * later", the questions, a planted run partway through, the same run finished, a planted
 * run that stopped, and "switched off". In each, the page must fit its screen and pass the
 * accessibility check. In the state named `tabAt`, "form" or "questions", every keyboard
 * stop must also show its focus ring. `code` is the stack's test code.
 *
 * why: check.mjs opens each page as it loads, with Recorded chosen, so it never sees these
 * states. Its own plants prove the three checks used here.
 * why: one keyboard pass for each page. On a second pass, after the states between, Chrome
 * moved Tab from the last stop straight to the first, which the keyboard check reports as
 * a page that traps Tab. The stops themselves were the same and in order.
 * Returns {problems, states}: `states` counts the states looked at.
 */
export async function statesFit(page, url, code, tabAt) {
  let status, reply;
  const run = await plantedRun();
  await open(page, url, {"/live/status": () => status, "/live/code": () => reply, "/live/run": () => "fail"}, plantsRuns);
  const problems = [];
  const look = async (name, tab) => {
    const found = [["Layout", await layout(page)], ["Accessibility", await accessibility(page)]];
    if (tab) {
      // why: the last click left the focus partway through the page. Start Tab from the top.
      await page.evaluate(() => {
        document.body.tabIndex = -1;
        document.body.focus({preventScroll: true});
        document.body.removeAttribute("tabindex");
      });
      found.push(["Keyboard", await keyboard(page)]);
    }
    for (const [check, list] of found) problems.push(...list.map(problem => `${name} — ${check}: ${problem}`));
  };
  /** Choose Recorded, then Live again, and return what the panel then shows. */
  const again = async () => {
    await page.click(CHOICE.recorded);
    await page.click(CHOICE.live);
    return settled(page, ["code", "off", "accepted"]);
  };
  await page.click(CHOICE.live);
  let now = await settled(page, ["code", "off"]);
  if (now.state !== "code") return {problems: [`After Live was chosen, the page shows ${now.state}, not the access code's form`], states: 0};
  await page.click(SEND);
  await answered(page);
  await look("The form, with a message", tabAt === "form");

  reply = json(429, {reason: "too_many_attempts"});
  await page.type(FIELD, WRONG_CODE);
  await page.keyboard.press("Enter");
  now = await answered(page);
  if (now.state !== "blocked") return {problems: [...problems, `After too many attempts, the page shows ${now.state}`], states: 1};
  await look("Try again later", false);

  reply = undefined;
  now = await again();
  if (now.state !== "code") return {problems: [...problems, `After Live was chosen again, the page shows ${now.state}, not the access code's form`], states: 2};
  await page.type(FIELD, code);
  await page.click(SEND);
  now = await answered(page);
  if (now.state !== "accepted") return {problems: [...problems, `With the test code, the page shows ${now.state}`], states: 2};
  await look("The questions", tabAt === "questions");

  await fastest(page);
  await plant(page, {lines: linesOf(run.events, run.finished, run.gateway), holdAt: firstSteps(run.events, STEPS_BEFORE_STOP).length});
  await page.click(RUN.chosen);
  if (!await until(page, (playerMark, step) => document.querySelector(playerMark).dataset.recordingStep === String(step), WAIT_MS, PLAYER, STEPS_BEFORE_STOP)) {
    return {problems: [...problems, `The planted run never reached step ${STEPS_BEFORE_STOP} on the page`], states: 3};
  }
  await look("A run partway through", false);
  await page.evaluate(() => window.releaseRun());
  let shows = await ended(page);
  if (shows.run !== "finished") return {problems: [...problems, `The planted run didn't finish on the page. It shows: ${shows.run ?? "no run"}`], states: 4};
  await look("A finished run", false);
  await plant(page, {lines: linesOf(firstSteps(run.events, STEPS_BEFORE_STOP), {event: "run_failed", reason: "unexpected_error"}, FAILED_GATEWAY)});
  await page.click(RUN.chosen);
  shows = await ended(page);
  if (shows.run !== "stopped") return {problems: [...problems, `The planted run didn't stop on the page. It shows: ${shows.run ?? "no run"}`], states: 5};
  await look("A run that stopped", false);

  status = json(200, {live: false});
  now = await again();
  if (now.state !== "off") return {problems: [...problems, `With the status planted off, the page shows ${now.state}`], states: 6};
  await look("Switched off", false);
  return {problems, states: 7};
}

// ---------------------------------------------------------------------------------------
// A live run through the loop.

// The recording that a planted run sends as a live run's lines.
// why: it has ten steps, an account look-up and two cited chunks, and its answer review is
// off, as the switch is when live mode opens.
const PLANTED_RUN = "tool_chained_current_plan_features";
// The code for a page whose /live/code is planted. It never reaches the gateway.
const PLANTED_CODE = "planted-code";
// The gateway's last line in a planted run.
// why: each value differs from what the stack's own gateway gives, which is a cost of 0 and
// an allowance of 1. So a page that showed another line's value, or none, is caught.
const PLANTED_GATEWAY = {event: "gateway_finished", cost_usd: 0.004321, cost_measured: true, allowance_left_usd: 0.87, prices_date: "2026-11-30"};
// How long a planted run waits before each line in `staysStill`.
// why: 120 ms is several frames, so Chrome paints what each line changed before the next
// one comes. A step's three lines then take about as long as its reading time at 4×.
const GAP_MS = 120;
// How long a check waits for a run to end on the page.
// why: at 4×, each step stays 375 ms, and the longest run has ten steps. 30 s leaves room
// for a computer that is busy with other checks.
const RUN_WAIT_MS = 30_000;
// How many of a planted run's steps arrive before it stops, in `stops`.
const STEPS_BEFORE_STOP = 3;
// What a planted value holds to show that the page read it as markup: an element that the
// page would then make. The second also tries to end an attribute first.
const MARKUP = "<b data-planted>bold</b>";
const ATTRIBUTE_MARKUP = '"><b data-planted>bold</b>';
// The visitor's own question in `asksOwn`. No recorded question shares its words.
const OWN_QUESTION = "Do zeppelin crews get a purple discount on Tuesdays?";

/**
 * Runs in the page before its scripts. The page's next request to /live/run then gets
 * `window.plantedRun` in place of the gateway's reply, and nothing is sent. A check sets
 * `window.plantedRun` before each question, to one of:
 * - {refusal: {status, type, body}}: a refusal;
 * - {lines, gapMs, holdAt, drops}: a run that started. `lines` are its lines, and `gapMs` is
 *   the wait before each. With `holdAt`, the line at that place, counted from 0, and those
 *   after it wait until the check calls `window.releaseRun()`. With `drops`, the connection
 *   drops after the last line.
 * `window.runArrived` lists the steps whose start the run has given the page so far, and
 * `window.runsAsked` counts the questions that the page has sent. `window.runsSent` holds,
 * for each of them, the code and the answer review choice that its request carried.
 * why: a page with this script gets its code accepted by a planted reply, so the code noted
 * here is one that a check made up, never the stack's test code.
 */
function plantsRuns() {
  const send = window.fetch;
  window.runArrived = [];
  window.runsAsked = 0;
  window.runsSent = [];
  window.fetch = (address, options) => {
    const planted = window.plantedRun;
    if (String(address) === "/live/run") {
      window.runsAsked += 1;
      const {code, answer_review: review} = JSON.parse(options.body);
      window.runsSent.push({code, review});
    }
    if (String(address) !== "/live/run" || !planted) return send(address, options);
    window.plantedRun = null;
    if (planted.refusal) {
      const {status, type, body} = planted.refusal;
      return Promise.resolve(new Response(body, {status, headers: {"Content-Type": type}}));
    }
    window.runArrived = [];
    const encoder = new TextEncoder();
    const body = new ReadableStream({
      async start(controller) {
        for (const [place, line] of planted.lines.entries()) {
          if (place === planted.holdAt) await new Promise(resolve => {window.releaseRun = resolve;});
          if (planted.gapMs) await new Promise(resolve => setTimeout(resolve, planted.gapMs));
          try {
            const event = JSON.parse(line);
            if (event.event === "step_started") window.runArrived.push(event.step);
          } catch {
            // A line planted to be unreadable.
          }
          controller.enqueue(encoder.encode(`${line}\n`));
        }
        // why: a stream that fails throws away the lines that the page hasn't read yet. A
        // real connection drops after the lines before it arrived, so the plant waits first.
        if (planted.drops) await new Promise(resolve => setTimeout(resolve, 100));
        if (planted.drops) controller.error(new TypeError("The connection dropped."));
        else controller.close();
      },
    });
    return Promise.resolve(new Response(body, {status: 200, headers: {"Content-Type": "application/x-ndjson"}}));
  };
}

/**
 * Return the planted run: {events, finished, gateway}. `events` are the step events of the
 * recording PLANTED_RUN, `finished` is a `run_finished` line made from its answer, and
 * `gateway` is PLANTED_GATEWAY.
 */
async function plantedRun() {
  const recording = JSON.parse(await readFile(new URL(`data/recordings/${PLANTED_RUN}.json`, SITE), "utf8"));
  const {header} = recording;
  const finished = {event: "run_finished", request_id: "planted", prompt_version: header.prompt_version, data_version: header.data_version,
    answer_provider: header.answer_model.provider, answer_model: header.answer_model.name, answer: recording.answer, trace: recording.trace,
    tool_evidence: recording.tool_evidence};
  return {events: recording.events, finished, gateway: PLANTED_GATEWAY};
}

/** Return the lines of a run: each part is a line's object, a line's text, or a list of them. */
const linesOf = (...parts) => parts.flat().map(part => typeof part === "string" ? part : JSON.stringify(part));

/** Return the events of the first `steps` steps of a run. */
function firstSteps(events, steps) {
  const starts = events.flatMap((event, index) => event.event === "step_started" ? [index] : []);
  return events.slice(0, starts[steps] ?? events.length);
}

/**
 * Open the home page with /live/code planted to accept any code, and with `plantsRuns`. A
 * question sent with no run planted fails on its way, so nothing here reaches the gateway.
 * `planted` and `prepare` are what `open` takes.
 */
function openPlanted(page, url, prepare = null, planted = {}) {
  return open(page, url, {"/live/code": () => json(200, {allowance_left_usd: 0.5}), "/live/run": () => "fail", ...planted},
    [plantsRuns, prepare].flat());
}

/** Choose Live and enter `code`. Returns a problem unless the page then shows the questions, else null. */
async function enter(page, code) {
  await page.click(CHOICE.live);
  let now = await settled(page, ["code", "off"]);
  if (now.state !== "code") return `After Live was chosen, the page shows ${now.state}, not the access code's form`;
  await page.type(FIELD, code);
  await page.click(SEND);
  now = await answered(page);
  return now.state === "accepted" ? null
    : `With the code, the page shows ${now.state}${now.message ? ` and the message ${now.message}` : ""}, not the questions`;
}

/** Choose the player's fastest speed. */
const fastest = page => page.$eval(SPEED, select => {
  select.value = String(Math.max(...[...select.options].map(option => Number(option.value))));
  select.dispatchEvent(new Event("change", {bubbles: true}));
});

/** Give the page the run that its next question gets: see `plantsRuns`. */
const plant = (page, run) => page.evaluate(planted => {window.plantedRun = planted;}, run);

/**
 * Return what the page shows of a live run now. `run` is the player's data-live-run, or
 * null while the player is hidden. `messages` holds the data-message beside each form's
 * button, and `stopped` the data-message under "The answer" of a run that stopped. `offers`
 * counts the buttons on show that lead to the recorded questions, and `codeOffers` those
 * that lead to the access code's form. The amounts and the time are the page's own words.
 */
function runShown(page) {
  return page.evaluate((playerMark, panelMark) => {
    const player = document.querySelector(playerMark);
    const words = element => element?.textContent.replace(/\s+/g, " ").trim() ?? null;
    const text = mark => words(document.querySelector(mark));
    const message = form => document.querySelector(`[data-run-form="${form}"] [data-run-message]`);
    const stopped = document.querySelector("[data-run-stopped]");
    const height = mark => Math.round(document.querySelector(mark).getBoundingClientRect().height);
    return {
      run: player.hidden ? null : player.dataset.liveRun ?? null,
      step: Number(player.dataset.recordingStep),
      lit: [...document.querySelectorAll("[data-loop] [data-step]")].filter(step => step.dataset.state !== "waiting").length,
      question: text("[data-question-text]"),
      answer: text("[data-answer-text]"),
      answerRoom: height("[data-answer-text]") + height("[data-answer-sources]"),
      facts: text("[data-run-facts]") ?? "",
      cost: text("[data-run-cost]"),
      allowance: text("[data-run-allowance]"),
      panelAllowance: text(`${panelMark} [data-allowance]`),
      time: text("[data-run-time]"),
      unmeasured: Boolean(document.querySelector("[data-cost-unmeasured]")?.checkVisibility()),
      stopped: stopped?.checkVisibility() ? stopped.dataset.message : null,
      stoppedWords: words(stopped) ?? "",
      messages: {chosen: message("chosen")?.dataset.message ?? null, typed: message("typed")?.dataset.message ?? null},
      messageWords: {chosen: words(message("chosen")), typed: words(message("typed"))},
      offers: [...document.querySelectorAll(`${panelMark} [data-offer]`)].filter(offer => offer.checkVisibility()).length,
      codeOffers: [...document.querySelectorAll(`${panelMark} [data-another-code]`)].filter(offer => offer.checkVisibility()).length,
      address: location.pathname + location.search,
    };
  }, PLAYER, PANEL);
}

/**
 * Wait until the question that the page sent has its end on the page: a refusal's message
 * or another block, or a run shown as finished or stopped. Then return what `runShown`
 * returns.
 */
async function ended(page, timeout = RUN_WAIT_MS) {
  // why: both buttons are marked aria-disabled from the moment a question is sent until
  // its reply has ended. A run's end shows on the page later, after its last step.
  await until(page, (playerMark, panelMark) => {
    if (document.querySelector("[data-run-send][aria-disabled]")) return false;
    if (document.querySelector(panelMark).dataset.liveState !== "accepted") return true;
    if ([...document.querySelectorAll("[data-run-message]")].some(message => message.dataset.message)) return true;
    return ["finished", "stopped"].includes(document.querySelector(playerMark).dataset.liveRun);
  }, timeout, PLAYER, PANEL);
  return runShown(page);
}

/**
 * Runs in the page before its scripts. From then on, `window.runReplies` holds one entry
 * for each reply to /live/run: {sent, text}. `sent` is the request's body without its code,
 * and `text` the whole reply once it has ended, null until then.
 * why: the check reads a run's lines from a copy of the reply itself, not from what the
 * page's code made of them. Chrome doesn't keep the body of a reply that a page read as a
 * stream, so Puppeteer can't hand it over afterwards.
 */
function notesRuns() {
  const send = window.fetch;
  window.runReplies = [];
  window.fetch = async (address, options) => {
    const response = await send(address, options);
    if (String(address) === "/live/run") {
      const sent = JSON.parse(options.body);
      // why: the check has no use for the code, so the page keeps no second copy of it.
      delete sent.code;
      const reply = {sent, text: null};
      window.runReplies.push(reply);
      response.clone().text().then(text => {
        reply.text = text;
      }, () => {
        reply.text = "";
      });
    }
    return response;
  };
}

/**
 * Return the reply to the page's run at `place`, counted from 0, once it has ended:
 * {sent, lines}, with the lines as objects. Returns null if the page sent no such run.
 * The page must have been opened with `notesRuns`.
 */
async function replyTo(page, place) {
  if (!await until(page, index => typeof window.runReplies[index]?.text === "string", WAIT_MS, place)) return null;
  const {sent, text} = await page.evaluate(index => window.runReplies[index], place);
  try {
    return {sent, lines: text.split("\n").filter(line => line.trim()).map(line => JSON.parse(line))};
  } catch {
    return null;
  }
}

/**
 * Start to note, in the page, each arrow that becomes "current" and each step that becomes
 * "running" or "skipped": `window.arrowsLit` and `window.stepsLit`. Returns the arrow whose
 * line shows each arrow: its own, or the one its data-shown-as names.
 */
function watchLoop(page) {
  return page.evaluate(() => {
    window.arrowsLit = [];
    window.stepsLit = [];
    new MutationObserver(records => {
      for (const record of records) {
        const {arrow, step, state} = record.target.dataset;
        if (arrow && record.oldValue !== "current" && state === "current") window.arrowsLit.push(arrow);
        if (step && record.oldValue !== state && (state === "running" || state === "skipped")) window.stepsLit.push(`${step} ${state}`);
      }
    }).observe(document.querySelector("[data-loop]"), {subtree: true, attributes: true, attributeFilter: ["data-state"], attributeOldValue: true});
    return Object.fromEntries([...document.querySelectorAll("[data-arrow]")].map(arrow =>
      [arrow.dataset.arrow, /^arrow (\S+)$/.exec(arrow.dataset.shownAs ?? "")?.[1] ?? arrow.dataset.arrow]));
  });
}

/**
 * Check 8's rule. Compare the run's facts on the page, `now` from `runShown`, with the
 * run's own `lines`: the cost and the allowance left must be those of the gateway's last
 * line, and the time must be the sum of the steps' times in the events. Returns problems.
 */
function factProblems(now, lines) {
  const finished = lines.find(line => line.event === "run_finished"), gateway = lines.find(line => line.event === "gateway_finished");
  // why: an amount is read as a number, so the check doesn't repeat the page's own rounding.
  const dollars = text => /^\$\d+(?:\.\d+)?$/.test(text ?? "") ? Number(text.slice(1)) : null;
  const problems = [];
  if (!gateway) return ["The run's reply holds no line from the gateway"];
  if (dollars(now.cost) !== gateway.cost_usd) problems.push(`Cost on the page: ${now.cost ?? "none"}. The gateway's last line: ${gateway.cost_usd}`);
  for (const [place, text] of [['under "This run"', now.allowance], ["in live mode's panel", now.panelAllowance]]) {
    if (dollars(text) !== gateway.allowance_left_usd) problems.push(`Allowance ${place}: ${text ?? "none"}. The gateway's last line: ${gateway.allowance_left_usd}`);
  }
  const time = timeText({events: lines});
  if (finished && now.time !== time) problems.push(`Time on the page: ${now.time ?? "none"}. The events' steps took: ${time}`);
  if (!now.facts.includes(gateway.prices_date)) problems.push(`The page doesn't show the date of the prices, ${gateway.prices_date}`);
  if (finished?.answer_model && !now.facts.includes(finished.answer_model)) problems.push(`The page doesn't name the answer model, ${finished.answer_model}`);
  if (now.unmeasured !== (gateway.cost_measured !== true)) {
    problems.push(`The gateway's line says cost_measured: ${gateway.cost_measured}. The page says that the tokens couldn't all be measured: ${now.unmeasured}`);
  }
  return problems;
}

/**
 * What the page must show after a live request for a change, whose reply is `run` from
 * `replyTo`. The live service writes a ticket request and keeps it nowhere. So:
 * - the ticket step's panel must hold the line that says so, the request's action and
 *   details, and the reply. It may hold neither recorded mode's line about a saved ticket
 *   request nor an id;
 * - the panel of "Read the question" must hold live mode's words, and not recorded mode's;
 * - "Hand off" must not have lit.
 * Returns problems.
 */
async function changeProblems(page, run) {
  const flat = text => String(text).replace(/\s+/g, " ").trim();
  const starts = run.lines.filter(line => line.event === "step_started");
  const request = run.lines.find(line => line.event === "step_finished" && line.step === "ticket")?.result?.ticket_request;
  const answer = run.lines.find(line => line.event === "run_finished")?.answer;
  if (starts.at(-1)?.step !== "ticket" || !request) return ["the reply doesn't end at the ticket step, with a ticket request"];
  const problems = [];
  if (answer?.proposal_id !== null) problems.push(`the reply's answer holds a ticket request's id: ${answer?.proposal_id}`);
  const shown = await page.evaluate(last => {
    const words = place => document.querySelector(`[data-step-panel] > [data-visit="${place}"]`)?.textContent.replace(/\s+/g, " ").trim() ?? "";
    return {read: words(1), ticket: words(last), lit: window.stepsLit, handoff: document.querySelector('[data-loop] [data-step="handoff"]').dataset.state};
  }, starts.length);
  if (!shown.ticket.includes(WORDS.ticketUnkept)) problems.push("the ticket step's panel doesn't say that the ticket request was kept nowhere");
  for (const recorded of [WORDS.ticketSaved, WORDS.ticketId]) {
    if (shown.ticket.includes(recorded)) problems.push(`the ticket step's panel holds recorded mode's words: "${recorded}"`);
  }
  for (const [name, value] of [["action", request.action], ...Object.entries(request.details)]) {
    if (!shown.ticket.includes(flat(value))) problems.push(`the ticket step's panel doesn't show the request's ${name}: ${flat(value)}`);
  }
  if (!answer?.text || !shown.ticket.includes(flat(answer.text))) problems.push("the ticket step's panel doesn't show the reply");
  if (!shown.read.includes(WORDS.readTicketUnkept)) problems.push("the panel of the first step doesn't hold live mode's words for a request for a change");
  if (shown.read.includes(WORDS.readTicket)) problems.push(`the panel of the first step holds recorded mode's words: "${WORDS.readTicket}"`);
  if (shown.handoff !== "waiting" || shown.lit.some(step => step.startsWith("handoff "))) problems.push('the loop lit "Hand off"');
  return problems;
}

/**
 * Checks 1 and 8. Enter `code`, then run each predefined question of live.json on the
 * stack, at the fastest speed. For each, the arrows lit must be the arrows of the reply's
 * `arrow_taken` lines, in order, and the page must reach the run's last step, with its
 * answer and its facts. A run that reaches the ticket step is a request for a change, and
 * must also pass `changeProblems`. At least one of the questions must be such a request.
 * With `only`, run only the questions with those ids. `planted` and `prepare` are what
 * `open` takes.
 *
 * Returns {problems, runs, arrows, changes}: the runs played to their end, the arrows lit
 * in all, and the requests for a change among the runs.
 */
export async function playsEach(page, url, code, {prepare = null, only = null, planted = {}} = {}) {
  const {questions} = JSON.parse(await readFile(LIVE_JSON, "utf8"));
  await open(page, url, planted, [notesRuns, prepare]);
  const problem = await enter(page, code);
  if (problem) return {problems: [problem], runs: 0, arrows: 0, changes: 0};
  await fastest(page);
  const shownOn = await watchLoop(page);
  const problems = [];
  let played = 0, arrows = 0, changes = 0;
  for (const question of questions.filter(each => !only || only.includes(each.id))) {
    await page.evaluate(() => {
      window.arrowsLit.length = 0;
      window.stepsLit.length = 0;
    });
    await page.select(QUESTIONS, question.id);
    await page.click(RUN.chosen);
    const now = await ended(page);
    const run = await replyTo(page, played);
    if (now.run !== "finished" || !run) {
      // why: the questions after this one would be matched with the wrong replies.
      problems.push(`${question.id}: the run didn't finish on the page. It shows: ${now.run ?? "no run"}`
        + `${now.messages.chosen ? `, with the message ${now.messages.chosen}` : ""}${now.stopped ? `, stopped with ${now.stopped}` : ""}`);
      break;
    }
    played += 1;
    const found = [];
    if (run.sent.question !== question.question) found.push("the request holds another question than the one chosen");
    if (run.sent.answer_review !== false) found.push(`the request carries answer_review: ${run.sent.answer_review}, with the switch off`);
    const lit = await page.evaluate(() => window.arrowsLit);
    const expected = run.lines.filter(line => line.event === "arrow_taken").map(line => shownOn[line.arrow] ?? line.arrow);
    arrows += lit.length;
    if (lit.join(" ") !== expected.join(" ")) found.push(`arrows lit: ${lit.join(", ") || "none"}. The events' arrows: ${expected.join(", ") || "none"}`);
    const starts = run.lines.filter(line => line.event === "step_started").length;
    if (now.step !== starts) found.push(`the page ended on step ${now.step}. Steps the events started: ${starts}`);
    if (now.question !== question.question) found.push(`the page shows another question: ${now.question}`);
    const answer = run.lines.find(line => line.event === "run_finished")?.answer?.text?.replace(/\s+/g, " ").trim();
    if (!answer || !now.answer.includes(answer) || !now.answerRoom) found.push("the answer on the page isn't the answer of the reply's last line");
    found.push(...factProblems(now, run.lines));
    if (now.address !== "/?mode=live") found.push(`the address is ${now.address}`);
    if (run.lines.some(line => line.event === "step_started" && line.step === "ticket")) {
      changes += 1;
      found.push(...await changeProblems(page, run));
    }
    problems.push(...found.map(text => `${question.id}: ${text}`));
  }
  if (!only && !changes) problems.push("No predefined question reached the ticket step, so no request for a change was checked");
  return {problems, runs: played, arrows, changes};
}

/** Return the first two of `found`, joined for a problem's line, with "…" if it holds more. */
const some = found => `${found.slice(0, 2).join("; ")}${found.length > 2 ? "; …" : ""}`;

/** Says whether `text` holds `value`, as it is or as an address writes it. */
function holds(text, value) {
  let decoded = text;
  try {
    decoded = decodeURIComponent(text.replace(/\+/g, " "));
  } catch {
    // Not text from an address.
  }
  return text.includes(value) || decoded.includes(value) || text.includes(JSON.stringify(value).slice(1, -1));
}

/**
 * Check 2. Enter `code`. The notice must show with the box for the visitor's own question,
 * above it, before anything is sent. An empty box must send nothing. Then type a question
 * and send it on the stack. During the run the address must stay /?mode=live. Afterwards,
 * the question and its answer must be in none of: the address, the history's state, the
 * cookies, local storage and session storage. The page must have made no IndexedDB database.
 */
export async function asksOwn(page, url, code, prepare = null) {
  let sent = 0;
  page.on("request", request => {
    if (new URL(request.url()).pathname === "/live/run") sent += 1;
  });
  await open(page, url, {}, [notesRuns, prepare]);
  const problem = await enter(page, code);
  if (problem) return {problems: [problem]};
  await fastest(page);
  const problems = [];
  const notice = await page.$eval(OWN, box => {
    const found = box.form.querySelector("[data-notice]");
    return {
      shows: Boolean(found?.checkVisibility()) && found.getBoundingClientRect().height > 0,
      above: Boolean(found) && found.getBoundingClientRect().bottom <= box.getBoundingClientRect().top + 1,
      named: Boolean(found?.id) && (box.getAttribute("aria-describedby") ?? "").split(" ").includes(found.id),
      words: found?.textContent.replace(/\s+/g, " ").trim() ?? "",
    };
  });
  if (!notice.shows) {
    problems.push("The notice doesn't show with the box for the visitor's own question");
  } else {
    if (!notice.above) problems.push("The notice isn't above the box, so a visitor could type before reading it");
    if (!notice.named) problems.push("The box doesn't name the notice as its description, so a screen reader wouldn't read it with the box");
    for (const [what, pattern] of [["that questions and answers are logged", /\blogs\b.*\bquestion\b.*\banswer\b/i], ["why they are logged", /improve DeployDesk/],
      ["that the logs keep them for 30 days", /\b30 days\b/], ["not to type personal data", /Don't type personal data/]]) {
      if (!pattern.test(notice.words)) problems.push(`The notice doesn't say ${what}`);
    }
  }
  await page.click(RUN.typed);
  let now = await runShown(page);
  if (now.messages.typed !== "no_question") problems.push(`With an empty box, the message beside the button is ${now.messages.typed ?? "missing"}`);
  if (sent) problems.push(`Requests to /live/run before the visitor sent a question: ${sent}`);

  // Note the address each time the player changes, from before the question is sent.
  await page.evaluate(playerMark => {
    window.addressesSeen = new Set();
    new MutationObserver(() => window.addressesSeen.add(location.pathname + location.search))
      .observe(document.querySelector(playerMark), {attributes: true, subtree: true, childList: true});
  }, PLAYER);
  await page.type(OWN, OWN_QUESTION);
  await page.click(RUN.typed);
  now = await ended(page);
  const run = await replyTo(page, 0);
  if (now.run !== "finished" || !run) {
    return {problems: [...problems, `The visitor's own question didn't finish on the page. It shows: ${now.run ?? "no run"}`
      + `${now.messages.typed ? `, with the message ${now.messages.typed}` : ""}`]};
  }
  const answer = run.lines.find(line => line.event === "run_finished")?.answer?.text ?? "";
  if (run.sent.question !== OWN_QUESTION) problems.push("The request doesn't hold the question as typed");
  if (now.question !== OWN_QUESTION) problems.push(`The page shows the question as: ${now.question}`);
  if (!answer || !now.answer.includes(answer.replace(/\s+/g, " ").trim())) problems.push("The answer on the page isn't the answer of the reply's last line");
  const during = (await page.evaluate(() => [...window.addressesSeen])).filter(address => address !== "/?mode=live");
  if (during.length) problems.push(`During the run, the address was: ${some(during)}`);

  const places = await page.evaluate(async () => ({
    "the address": location.href,
    "the history's state": JSON.stringify(history.state) ?? "",
    "local storage": JSON.stringify(Object.entries(localStorage)),
    "session storage": JSON.stringify(Object.entries(sessionStorage)),
    databases: (await indexedDB.databases()).length,
  }));
  places["a cookie"] = JSON.stringify(await page.browserContext().cookies());
  const {databases, ...texts} = places;
  for (const [place, text] of Object.entries(texts)) {
    if (holds(text, OWN_QUESTION)) problems.push(`The question is in ${place}`);
    if (answer && holds(text, answer)) problems.push(`The answer is in ${place}`);
  }
  if (databases) problems.push(`IndexedDB databases the page made: ${databases}`);
  return {problems};
}

/**
 * Checks 3 and 5. Play a planted run whose lines come GAP_MS apart. From the run's start
 * on the page until its end shows, nothing may move, the loop may light no step whose
 * start hasn't arrived, and the answer may take no room. When the end shows, the answer
 * must take its room, and neither the question nor the loop's picture may move.
 *
 * `motion`, when given, is the set of animations that Chrome saw on this page: with reduced
 * motion, it must be empty at the end. `planted` and `prepare` are what `open` takes.
 * Returns {problems, steps}: `steps` counts the times the loop changed while lines arrived.
 */
export async function staysStill(page, url, {prepare = null, planted = {}, motion = null} = {}) {
  const run = await plantedRun();
  await openPlanted(page, url, prepare, planted);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem], steps: 0};
  await fastest(page);
  await plant(page, {lines: linesOf(run.events, run.finished, run.gateway), gapMs: GAP_MS, holdAt: 0});
  await page.click(RUN.chosen);
  if (!await until(page, playerMark => document.querySelector(playerMark).dataset.liveRun === "arriving", WAIT_MS, PLAYER)) {
    return {problems: ["The planted run never started on the page"], steps: 0};
  }
  // why: Chrome reports a shift only for what is on screen, and the player shows only now.
  await showWholePage(page);
  const watch = await page.evaluateHandle(playerMark => {
    if (!PerformanceObserver.supportedEntryTypes.includes("layout-shift")) throw new Error("Chrome cannot measure layout shifts");
    const player = document.querySelector(playerMark);
    const height = mark => document.querySelector(mark).getBoundingClientRect().height;
    // `early` holds the shifts from before the run's end showed, and `late` those since.
    const seen = {early: [], late: [], ended: false, steps: 0, ahead: [], room: 0};
    const observer = new PerformanceObserver(list => (seen.ended ? seen.late : seen.early).push(...list.getEntries()));
    observer.observe({type: "layout-shift"});
    // why: as in `playback` of browser.mjs, the shifts are split by their order. Each one
    // that Chrome holds when the run's end shows came before it.
    new MutationObserver(() => {
      if (seen.ended || player.dataset.liveRun === "arriving") return;
      seen.early.push(...observer.takeRecords());
      seen.ended = true;
    }).observe(player, {attributes: true, attributeFilter: ["data-live-run"]});
    new MutationObserver(() => {
      if (player.dataset.liveRun !== "arriving") return;
      seen.steps += 1;
      const lit = [...document.querySelectorAll("[data-loop] [data-step]")].filter(step => step.dataset.state !== "waiting");
      seen.ahead.push(...lit.map(step => step.dataset.step).filter(step => !window.runArrived.includes(step)));
      seen.room = Math.max(seen.room, height("[data-answer-text]") + height("[data-answer-sources]"));
    }).observe(document.querySelector("[data-loop]"), {subtree: true, attributes: true, attributeFilter: ["data-state"]});
    return {seen, observer};
  }, PLAYER);
  try {
    await page.evaluate(() => window.releaseRun());
    const now = await ended(page);
    const found = await page.evaluate(async ({seen, observer}) => {
      // why: the page can mark the run finished before Chrome paints it.
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      (seen.ended ? seen.late : seen.early).push(...observer.takeRecords());
      observer.disconnect();
      const still = [...document.querySelectorAll("[data-question-text], [data-loop] ol, [data-loop] svg")];
      const name = node => {
        const moved = node?.nodeType === Node.ELEMENT_NODE ? node : node?.parentElement;
        if (!moved) return "an element no longer on the page";
        return `${moved.localName}${moved.id ? `#${moved.id}` : moved.classList.length ? `.${moved.classList[0]}` : ""}`;
      };
      const say = shift => `${shift.value.toPrecision(3)}, moved: ${shift.sources.map(source => name(source.node)).join(", ") || "not named"}`;
      // A shift at the end is allowed unless it moved the question or the loop's picture.
      const movedStill = shift => shift.sources.length === 0 || shift.sources.some(source =>
        source.node === null || still.some(part => part.contains(source.node) || source.node.contains(part)));
      return {
        early: seen.early.filter(shift => shift.value > 0).map(say),
        late: seen.late.filter(shift => shift.value > 0 && movedStill(shift)).map(say),
        steps: seen.steps, ahead: [...new Set(seen.ahead)], room: Math.round(seen.room),
      };
    }, watch);
    const problems = [];
    if (now.run !== "finished") problems.push(`The planted run didn't finish on the page. It shows: ${now.run ?? "no run"}${now.stopped ? `, stopped with ${now.stopped}` : ""}`);
    if (!found.steps) problems.push("The loop never changed while the run's lines arrived");
    if (found.early.length) problems.push(`Layout shifts while the run's lines arrived: ${found.early.length} (${some(found.early)})`);
    if (found.late.length) problems.push(`Layout shifts of the question or the loop's picture when the run's end showed: ${found.late.length} (${some(found.late)})`);
    if (found.ahead.length) problems.push(`The loop lit a step before its start arrived: ${found.ahead.join(", ")}`);
    if (found.room) problems.push(`The answer took room before it arrived: ${found.room} px`);
    if (now.run === "finished" && !now.answerRoom) problems.push("The answer takes no room after it arrived");
    if (motion) problems.push(...motion);
    return {problems, steps: found.steps};
  } finally {
    await watch.dispose();
  }
}

/** Return `value` with markup planted in each text that a step's panel shows. */
function withMarkup(value, key = "") {
  if (typeof value === "string") return key === "text" ? `${MARKUP} ${value}` : key === "workspace_name" ? MARKUP : value;
  if (Array.isArray(value)) return value.map(item => withMarkup(item));
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([name, held]) => [name, withMarkup(held, name)]));
  return value;
}

/**
 * Check 4. Play a planted run whose values hold markup: its answer, its draft, an account
 * record, the answer model's name, both versions, the prices' date, a cited chunk's id and
 * a looked-up customer's id. The page must show each as text and make no element from it,
 * and each link under "The answer" must still lead to a page of this site. `planted` is
 * what `open` takes.
 */
export async function showsText(page, url, planted = {}) {
  const run = await plantedRun();
  const finished = {...run.finished, answer_model: MARKUP, prompt_version: MARKUP, data_version: MARKUP,
    answer: {...run.finished.answer, text: `Before ${MARKUP} after`,
      citations: [...run.finished.answer.citations, {doc_id: ATTRIBUTE_MARKUP, chunk_id: ATTRIBUTE_MARKUP}]},
    tool_evidence: run.finished.tool_evidence.map(lookUp => ({...lookUp, args: {customer_id: ATTRIBUTE_MARKUP}}))};
  await openPlanted(page, url, null, planted);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem]};
  await fastest(page);
  await plant(page, {lines: linesOf(withMarkup(run.events), finished, {...run.gateway, prices_date: MARKUP})});
  await page.click(RUN.chosen);
  const now = await ended(page);
  if (now.run !== "finished") {
    return {problems: [`The planted run didn't finish on the page. It shows: ${now.run ?? "no run"}${now.stopped ? `, stopped with ${now.stopped}` : ""}`]};
  }
  const found = await page.evaluate(() => ({
    made: document.querySelectorAll("[data-planted]").length,
    panels: document.querySelector("[data-step-panel]").textContent,
    sources: document.querySelector("[data-answer-sources]").textContent,
    links: [...document.querySelectorAll("[data-answer] a")].map(link => link.getAttribute("href")),
  }));
  const problems = [];
  if (found.made) problems.push(`Elements that the run's markup made: ${found.made}`);
  for (const [where, text, value] of [["The answer", now.answer, MARKUP], ['"This run"', now.facts, MARKUP], ["The step panel", found.panels, MARKUP],
    ["The answer's sources", found.sources, ATTRIBUTE_MARKUP]]) {
    if (!text.includes(value)) problems.push(`${where} doesn't show the planted markup as text`);
  }
  // why: an id goes into a link only after a fixed start, so each link stays on this site.
  const astray = found.links.filter(href => !/^\/(?:policies|account-records|steps|cost)\/[#?]?[^"<> ]*$/.test(href ?? ""));
  if (astray.length) problems.push(`Links under "The answer" that a planted id changed: ${astray.join(", ")}`);
  return {problems};
}

/**
 * Check 6. Enter `code`. Answer review must be off, with one line that links to what was
 * measured, and off again after the visitor leaves live mode and comes back. With the
 * switch on, a question run on the stack must carry "answer_review": true, and the loop
 * must light the review step.
 */
export async function reviewsWhenOn(page, url, code, prepare = null) {
  await open(page, url, {}, [notesRuns, prepare]);
  const problem = await enter(page, code);
  if (problem) return {problems: [problem]};
  await fastest(page);
  const problems = [];
  const read = () => page.$eval(REVIEW, box => {
    const group = box.closest("fieldset");
    return {on: box.checked, label: box.labels[0]?.textContent.trim() ?? "", links: [...group.querySelectorAll("a")].map(link => link.getAttribute("href")),
      line: group.querySelector("p")?.textContent.replace(/\s+/g, " ").trim() ?? ""};
  });
  let found = await read();
  if (found.on) problems.push("Answer review is on when live mode opens");
  if (!found.label) problems.push("The answer review switch has no label");
  if (!/\boff\b/.test(found.line)) problems.push(`The line beside the switch doesn't say that answer review is off. It says: ${found.line.slice(0, 120)}`);
  if (found.links.join(" ") !== "/steps/review/#measured") problems.push(`The line beside the switch links to: ${found.links.join(", ") || "nothing"}`);
  await page.click(REVIEW);
  await page.click(CHOICE.recorded);
  await page.click(CHOICE.live);
  await settled(page, ["accepted", "code", "off"]);
  found = await read().catch(() => null);
  if (!found) return {problems: [...problems, "After Recorded and Live again, the page shows no answer review switch"]};
  if (found.on) problems.push("Answer review stayed on after the visitor left live mode and came back");

  await watchLoop(page);
  await page.click(REVIEW);
  await page.click(RUN.chosen);
  const now = await ended(page);
  const run = await replyTo(page, 0);
  if (now.run !== "finished" || !run) {
    return {problems: [...problems, `The run with answer review on didn't finish on the page. It shows: ${now.run ?? "no run"}`]};
  }
  if (run.sent.answer_review !== true) problems.push(`With the switch on, the request carries answer_review: ${run.sent.answer_review}`);
  const reviewed = run.lines.some(line => line.event === "step_finished" && line.step === "review" && line.result?.review_on === true);
  if (!reviewed) problems.push("The stack's reply holds no review step with answer review on");
  const lit = await page.evaluate(() => window.stepsLit);
  if (!lit.includes("review running")) problems.push(`The loop didn't light the review step. Steps it lit: ${lit.join(", ") || "none"}`);
  if (lit.includes("review skipped")) problems.push("The loop showed the review step as skipped");
  if (!/Answer review\s*On/.test(now.facts)) problems.push('"This run" doesn\'t say that answer review was on');
  return {problems};
}

const refusal = (status, reason) => ({status, type: "application/json", body: JSON.stringify({reason})});
// Each refusal of /live/run that leaves the questions on the page: [the reason, the HTTP
// status planted, the message that must stand beside the button, whether the page must
// offer the recorded questions with it]. A message's data-message is the refusal's reason,
// after "run:" where a run needs other words than the same refusal of a code.
// why: these are the refusals that ARCHITECTURE lists for /live/run, apart from the four
// that change the whole panel. Adding one here needs a message in site/index.html too.
const RUN_REFUSED = [["too_many_runs", 429, "too_many_runs", true], ["monthly_limit_reached", 503, "monthly_limit_reached", true],
  ["reservation_failed", 503, "reservation_failed", false], ["live_service_unavailable", 502, "live_service_unavailable", false],
  ["request_too_large", 413, "run:request_too_large", false], ["invalid_request", 400, "invalid_request", false],
  ["origin_not_allowed", 403, "origin_not_allowed", false], ["forbidden", 403, "forbidden", false],
  ["visitor_address_missing", 400, "visitor_address_missing", false], ["code_in_address", 400, "code_in_address", false],
  ["store_unavailable", 503, "store_unavailable", false], ["gateway_not_set_up", 503, "gateway_not_set_up", false],
  ["gateway_unavailable", 502, "gateway_unavailable", false]];
const OTHER_RUN_REPLIES = [
  ...RUN_REFUSED.map(([reason, status, message, offer]) => [`the refusal ${reason}`, refusal(status, reason), message, offer]),
  ["a refusal with a reason the page doesn't know, which holds markup", refusal(403, "<img src=x>"), "unknown", false],
  ["HTTP 429 with no reason", {status: 429, type: "text/html", body: "<p>Slow down</p>"}, "too_many_requests", false],
  ["a reply that isn't a run's lines", {status: 200, type: "text/html", body: "<p>Hello</p>"}, "unknown", false],
  // With no run planted, the request goes out and fails on its way.
  ["a request that fails", null, "no_answer", false],
];
// Each refusal of /live/run that changes the whole panel: [the reason, the HTTP status
// planted, the state the panel must then show, the message beside the access code's box].
const RUN_REFUSED_PANEL = [["code_not_accepted", 403, "code", "run:code_not_accepted"], ["allowance_used_up", 402, "code", "allowance_used_up"],
  ["too_many_attempts", 429, "blocked", null], ["switched_off", 503, "off", null]];
// A question longer than any the checks need. The planted refusal says it is too long.
const LONG_QUESTION = "Can this question be too long? ".repeat(8).trim();

/**
 * Check 7, the refusals. On a page with planted replies, send a question once for each
 * reply in OTHER_RUN_REPLIES: its own message must stand beside the button, with the
 * offer of the recorded questions where the refusal says what ran out, and no run may show.
 * A question that is too long must stay in its box, with a message that gives no number.
 * Each refusal in RUN_REFUSED_PANEL must show its own state of the panel, and the two that
 * ask for a code again must make the page forget the code.
 *
 * After a question sent with answer review on, `allowance_used_up` must leave the questions
 * on the page, with its own message beside the button and a button that leads to the access
 * code's form. The page must keep the code, so the next question carries it.
 * `planted` and `prepare` are what `open` takes.
 *
 * Returns {problems, replies}: `replies` counts the replies planted.
 */
export async function runRefusals(page, url, prepare = null, planted = {}) {
  await openPlanted(page, url, prepare, planted);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem], replies: 0};
  const problems = [], words = new Map();
  let replies = 0;
  /** Note a message's words, and report another message that has the same ones. */
  const distinct = (message, text) => {
    const same = [...words].find(([other, held]) => other !== message && held === text);
    if (same) problems.push(`The messages ${message} and ${same[0]} have the same words`);
    words.set(message, text);
  };
  for (const [name, reply, message, offer] of OTHER_RUN_REPLIES) {
    await plant(page, reply && {refusal: reply});
    await page.click(RUN.chosen);
    const now = await ended(page);
    replies += 1;
    const {state} = await shown(page);
    if (state !== "accepted") return {problems: [...problems, `With ${name}, the page shows ${state}, and the questions didn't stay`], replies};
    if (now.messages.chosen !== message) {
      problems.push(`With ${name}, the message beside the button is ${now.messages.chosen ?? "missing"}, not ${message}`);
      continue;
    }
    if (!now.messageWords.chosen) problems.push(`With ${name}, the message beside the button has no words`);
    if (now.offers > 0 !== offer) problems.push(`With ${name}, the offer of the recorded questions ${offer ? "doesn't show" : "shows"}`);
    if (now.run !== null) problems.push(`With ${name}, the page shows a run`);
    distinct(message, now.messageWords.chosen);
  }
  const made = await page.$$eval(`${PANEL} img`, images => images.length);
  if (made) problems.push(`Elements that a reply's markup made: ${made}`);

  await page.$eval(OWN, (box, text) => {
    box.value = text;
  }, LONG_QUESTION);
  await plant(page, {refusal: refusal(400, "question_too_long")});
  await page.click(RUN.typed);
  let now = await ended(page);
  replies += 1;
  const box = await page.$eval(OWN, element => ({value: element.value, invalid: element.getAttribute("aria-invalid")}));
  if (now.messages.typed !== "question_too_long") {
    problems.push(`With a question that is too long, the message beside the button is ${now.messages.typed ?? "missing"}`);
  } else {
    if (/\d/.test(now.messageWords.typed)) problems.push(`The message for a question that is too long gives a number: ${now.messageWords.typed}`);
    if (box.invalid !== "true") problems.push("With a question that is too long, the box isn't marked as holding something wrong");
    distinct("question_too_long", now.messageWords.typed);
  }
  if (box.value !== LONG_QUESTION) problems.push("A question that is too long didn't stay in its box");

  /** Choose Recorded, then Live. Enter the code if the page asks. Returns whether it asked. */
  const comeBack = async () => {
    await page.click(CHOICE.recorded);
    await page.click(CHOICE.live);
    const {state} = await settled(page, ["code", "accepted", "off"]);
    if (state !== "code") return false;
    await page.type(FIELD, PLANTED_CODE);
    await page.click(SEND);
    await answered(page);
    return true;
  };

  // why: the footer makes the page longer. After a click on the question's button, the review
  // switch can sit under the sticky menu. A click on it would then open a link in the menu.
  const switchReview = async () => {
    await page.$eval(REVIEW, element => element.scrollIntoView({block: "center", behavior: "instant"}));
    await page.click(REVIEW);
  };
  // The gateway sets aside more for a question with answer review on. So after such a
  // question, `allowance_used_up` doesn't end the code.
  const withReview = "With the refusal allowance_used_up and answer review on";
  const sentBefore = await page.evaluate(() => window.runsSent.length);
  await switchReview();
  await plant(page, {refusal: refusal(402, "allowance_used_up")});
  await page.click(RUN.chosen);
  now = await ended(page);
  replies += 1;
  const kept = await shown(page);
  if (kept.state !== "accepted") return {problems: [...problems, `${withReview}, the page shows ${kept.state}, and the questions didn't stay`], replies};
  if (now.messages.chosen !== "review:allowance_used_up") {
    problems.push(`${withReview}, the message beside the button is ${now.messages.chosen ?? "missing"}, not review:allowance_used_up`);
  } else {
    if (!/\banswer review\b/.test(now.messageWords.chosen)) problems.push(`${withReview}, the message doesn't name answer review: ${now.messageWords.chosen}`);
    if (/\d/.test(now.messageWords.chosen)) problems.push(`${withReview}, the message gives a number, and the page doesn't know the amount: ${now.messageWords.chosen}`);
    distinct("review:allowance_used_up", now.messageWords.chosen);
  }
  if (now.codeOffers !== 1) problems.push(`${withReview}, buttons on show that lead to the access code's form: ${now.codeOffers}`);
  // The next question, with answer review off, must carry the code that the page kept.
  await switchReview();
  await plant(page, {refusal: refusal(503, "reservation_failed")});
  await page.click(RUN.chosen);
  now = await ended(page);
  replies += 1;
  const next = await page.evaluate(place => window.runsSent[place + 1] ?? null, sentBefore);
  if (next?.code !== PLANTED_CODE) problems.push(`${withReview}, the next question didn't carry the code`);
  if (next?.review !== false) problems.push(`After the switch went off again, the next question carried answer_review: ${next?.review}`);
  if (now.codeOffers) problems.push("With another message beside the button, the button that leads to the access code's form still shows");
  // The button beside the message must lead to the access code's form.
  await switchReview();
  await plant(page, {refusal: refusal(402, "allowance_used_up")});
  await page.click(RUN.chosen);
  now = await ended(page);
  replies += 1;
  if (now.codeOffers === 1) {
    await page.evaluate(panel => [...document.querySelectorAll(`${panel} [data-another-code]`)].find(offer => offer.checkVisibility()).click(), PANEL);
    const led = await shown(page);
    if (led.state !== "code") problems.push(`${withReview}, the button beside the message led to ${led.state}, not the access code's form`);
    else if (led.message) problems.push(`After that button, the access code's form opens with the message ${led.message}`);
  }
  // why: the refusals below each start from the questions, with the switch off.
  if (!await comeBack() && now.codeOffers === 1) problems.push("After the button that leads to the access code's form, the page kept the code");
  for (const [reason, status, state, message] of RUN_REFUSED_PANEL) {
    if ((await shown(page)).state !== "accepted") return {problems: [...problems, `Before the refusal ${reason}, the page didn't show the questions again`], replies};
    await plant(page, {refusal: refusal(status, reason)});
    await page.click(RUN.chosen);
    await until(page, panel => document.querySelector(panel).dataset.liveState !== "accepted", WAIT_MS, PANEL);
    replies += 1;
    const after = await shown(page);
    if (after.state !== state) {
      problems.push(`With the refusal ${reason}, the page shows ${after.state}, not ${state}`);
    } else if (message) {
      if (after.message !== message) problems.push(`With the refusal ${reason}, the message beside the box is ${after.message ?? "missing"}, not ${message}`);
      else distinct(message, after.messageWords);
      if (!await page.$eval(`${PANEL} [data-offer]`, offer => offer.checkVisibility())) problems.push(`With the refusal ${reason}, the offer of the recorded questions doesn't show`);
    }
    const asked = await comeBack();
    if (message && !asked) problems.push(`After the refusal ${reason}, the page kept the code, and didn't ask for one again`);
  }
  // The offer beside the button must lead to the recorded questions.
  await plant(page, {refusal: refusal(429, "too_many_runs")});
  await page.click(RUN.chosen);
  now = await ended(page);
  if (now.offers !== 1) {
    problems.push(`After the gateway refused more runs, offers of the recorded questions on show: ${now.offers}`);
  } else {
    await page.evaluate(panel => [...document.querySelectorAll(`${panel} [data-offer]`)].find(offer => offer.checkVisibility()).click(), PANEL);
    const chosen = await page.evaluate((choice, picker) => document.querySelector(choice).checked && document.querySelector(picker).checkVisibility(), CHOICE.recorded, PICKER);
    if (!chosen) problems.push("The offer beside the button didn't lead to the recorded questions");
  }
  return {problems, replies: replies + 1};
}

// The gateway's last line after a run that failed: the whole of what was set aside.
const FAILED_GATEWAY = {event: "gateway_finished", cost_usd: 0.102, cost_measured: false, allowance_left_usd: 0.398, prices_date: "2026-11-30"};
// Each way a run can stop after it started: [what is planted, the lines that follow its
// first steps, whether the connection then drops, the message that must show under "The
// answer", whether the gateway's line came].
const STOPPED = [
  ["a run_failed line that says answer_dependency_failed", [{event: "run_failed", reason: "answer_dependency_failed"}, FAILED_GATEWAY], false, "stopped:answer_dependency_failed", true],
  ["a run_failed line that says unexpected_error", [{event: "run_failed", reason: "unexpected_error"}, FAILED_GATEWAY], false, "stopped:unexpected_error", true],
  ["a run_failed line with a reason the page doesn't know, which holds markup", [{event: "run_failed", reason: "<img src=x>"}, FAILED_GATEWAY], false, "stopped:failed", true],
  // why: the page has a message "stopped:broken", for a reply that broke off. A reason that
  // spells the same must not choose it.
  ["a run_failed line that says broken, a reason the page doesn't know", [{event: "run_failed", reason: "broken"}, FAILED_GATEWAY], false, "stopped:failed", true],
  ["a stream with no run_finished line", [FAILED_GATEWAY], false, "stopped:broken", true],
  ["a connection that drops", [], true, "stopped:dropped", false],
  ["a stream that ends with no line from the gateway", [], false, "stopped:dropped", false],
  ["a line that isn't JSON", ["not a line of JSON"], false, "stopped:unreadable", false],
  ["a step that the loop doesn't hold", [{event: "step_started", step: "<img src=x>", pass: 1, at: 99}], false, "stopped:unreadable", false],
];

/**
 * Check 7, the runs that stop. On a page with planted runs, start one run for each entry
 * of STOPPED: its first STEPS_BEFORE_STOP steps arrive, and then it stops. Each time the
 * page must say that the run stopped, in that failure's own words, and keep the steps that
 * arrived on screen. It must show the run's cost if the gateway's line came, and no cost
 * if it didn't.
 *
 * `planted` and `prepare` are what `open` takes.
 *
 * Returns {problems, runs}: `runs` counts the runs planted.
 */
export async function stops(page, url, prepare = null, planted = {}) {
  const run = await plantedRun();
  const first = firstSteps(run.events, STEPS_BEFORE_STOP);
  const arrived = new Set(first.filter(event => event.event === "step_started").map(event => event.step)).size;
  await openPlanted(page, url, prepare, planted);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem], runs: 0};
  await fastest(page);
  const problems = [], words = new Map();
  for (const [name, last, drops, message, hasCost] of STOPPED) {
    await plant(page, {lines: linesOf(first, last), drops});
    await page.click(RUN.chosen);
    const now = await ended(page);
    if (now.run !== "stopped") {
      problems.push(`With ${name}, the page shows ${now.run ?? "no run"}${now.messages.chosen ? ` and the message ${now.messages.chosen}` : ""}, not a run that stopped`);
      continue;
    }
    if (now.stopped !== message) {
      problems.push(`With ${name}, the words under "The answer" are ${now.stopped ?? "missing"}, not ${message}`);
    } else {
      if (!/^The run stopped\b/.test(now.stoppedWords)) problems.push(`With ${name}, the page doesn't say that the run stopped. It says: ${now.stoppedWords.slice(0, 80)}`);
      const same = [...words].find(([other, text]) => other !== message && text === now.stoppedWords);
      if (same) problems.push(`The messages ${message} and ${same[0]} have the same words`);
      words.set(message, now.stoppedWords);
    }
    if (now.step !== STEPS_BEFORE_STOP || now.lit !== arrived) {
      problems.push(`With ${name}, the steps that arrived didn't stay: the page is on step ${now.step} of ${STEPS_BEFORE_STOP}, with ${now.lit} of ${arrived} steps lit`);
    }
    if (hasCost) problems.push(...factProblems(now, linesOf(last).map(line => JSON.parse(line))).map(text => `With ${name}: ${text}`));
    else if (now.cost !== null) problems.push(`With ${name}, the page shows a cost, ${now.cost}, though the gateway's line never came`);
  }
  const made = await page.$$eval("main img", images => images.length);
  if (made) problems.push(`Elements that a line's markup made: ${made}`);
  return {problems, runs: STOPPED.length};
}

/**
 * Check 8, with planted numbers. Play two planted runs. After each, the cost and the
 * allowance on the page must be those of the gateway's last line, and the time the sum of
 * the events' steps. The second run's line says that its tokens couldn't all be measured,
 * and the page must then say so. `planted` is what `open` takes.
 */
export async function showsFacts(page, url, planted = {}) {
  const run = await plantedRun();
  await openPlanted(page, url, null, planted);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem]};
  await fastest(page);
  const problems = [];
  for (const [name, gateway] of [["A run that was measured", run.gateway],
    ["A run that couldn't be measured", {...run.gateway, cost_usd: 0.102, cost_measured: false, allowance_left_usd: 0.768}]]) {
    await plant(page, {lines: linesOf(run.events, run.finished, gateway)});
    await page.click(RUN.chosen);
    const now = await ended(page);
    if (now.run !== "finished") return {problems: [...problems, `${name} didn't finish on the page. It shows: ${now.run ?? "no run"}`]};
    problems.push(...factProblems(now, [...run.events, run.finished, gateway]).map(text => `${name}: ${text}`));
  }
  return {problems};
}

// How many times `returnsToRun` presses Back before it opens the deep dive.
// why: the page then stands on a step in the middle of the run, not on the step that a
// fresh page or a finished run shows.
const STEPS_BACK = 3;

/**
 * Check 9. Enter `code`, run the first predefined question on the stack, and press Back
 * STEPS_BACK times. Open the step's deep dive, and press its back link. The browser must
 * show the home page it kept: the same run, at the same step, with a value that the check
 * left in the page's memory. Nothing may have stored the run: the address, the history's
 * state, the cookies, both storages and IndexedDB must hold nothing. `planted` is what
 * `open` takes. With `lateRecording`, wait for `requested` before pressing the back link,
 * and call `release` once the home page is back.
 */
export async function returnsToRun(page, url, code, planted = {}, lateRecording = null) {
  const {questions} = JSON.parse(await readFile(LIVE_JSON, "utf8"));
  await open(page, url, planted);
  const problem = await enter(page, code);
  if (problem) return {problems: [problem]};
  await fastest(page);
  await page.select(QUESTIONS, questions[0].id);
  await page.click(RUN.chosen);
  const now = await ended(page);
  if (now.run !== "finished") return {problems: [`The run didn't finish on the page. It shows: ${now.run ?? "no run"}`]};
  for (let presses = 0; presses < STEPS_BACK; presses += 1) await page.click("[data-recording-back]");
  const LINK = "[data-step-panel] [data-current] [data-deep-dive]";
  const look = () => page.evaluate((playerMark, panelMark, linkMark) => {
    const player = document.querySelector(playerMark), link = document.querySelector(linkMark);
    const words = mark => document.querySelector(mark)?.textContent.replace(/\s+/g, " ").trim() ?? null;
    return {
      kept: window.keptInMemory ?? null, run: player?.dataset.liveRun ?? null, step: player?.dataset.recordingStep ?? null,
      panel: words("[data-step-panel] [data-current]"), question: words("[data-question-text]"), answer: words("[data-answer-text]"),
      allowance: words(`${panelMark} [data-allowance]`), link: link?.getAttribute("href") ?? null, target: link?.getAttribute("target") ?? null,
      address: location.pathname + location.search, state: JSON.stringify(history.state) ?? "",
    };
  }, PLAYER, PANEL, LINK);
  await page.evaluate(() => {
    window.keptInMemory = "the same page";
  });
  const before = await look();
  if (!/^\/steps\/[a-z-]+\/\?from=live$/.test(before.link ?? "") || before.target) {
    return {problems: [`After the run ended, the step's link leads to ${before.link}${before.target ? `, in the window ${before.target}` : ""}`]};
  }
  await Promise.all([page.waitForNavigation({waitUntil: "load"}), page.click(LINK)]);
  const deep = await page.evaluate(() => ({address: location.pathname + location.search, state: JSON.stringify(history.state) ?? "",
    back: document.querySelectorAll("a[data-back-link]").length}));
  const problems = [];
  if (deep.address !== before.link) problems.push(`The deep dive opened at ${deep.address}, not ${before.link}`);
  if (!deep.back) return {problems: [...problems, "The deep dive has no back link"]};
  if (lateRecording) {
    let timer;
    // why: Unless the deep dive has asked for the recording before the back link, nothing is held,
    // and this visit checks nothing that the first one doesn't.
    const requested = await Promise.race([lateRecording.requested, new Promise(resolve => {
      timer = setTimeout(resolve, WAIT_MS, false);
    })]);
    clearTimeout(timer);
    if (!requested) return {problems: [...problems, "The deep dive didn't ask for the recording to hold back"]};
  }
  await page.click("a[data-back-link]");
  // why: Wait for the home page's player, not for a quiet network. A request that the deep dive
  // left unfinished can stay in Puppeteer's count after Chrome shows the kept home page again, so
  // the network never looks quiet. CI's slower computer timed out that way.
  if (!await until(page, playerMark => location.pathname === "/" && Boolean(document.querySelector(playerMark)?.dataset.recordingState), WAIT_MS, PLAYER)) {
    return {problems: [...problems, "The back link didn't return to the home page's player"]};
  }
  lateRecording?.release();
  const after = await look();
  if (after.kept !== before.kept) problems.push("The back link loaded the home page afresh, so the page in memory, and its run, were gone");
  for (const [what, was, is] of [["run", before.run, after.run], ["step", before.step, after.step], ["step panel", before.panel, after.panel],
    ["question", before.question, after.question], ["answer", before.answer, after.answer], ["allowance", before.allowance, after.allowance]]) {
    if (was !== is) problems.push(`After the back link, the ${what} differs: ${String(is).slice(0, 60)}, not ${String(was).slice(0, 60)}`);
  }
  if (after.address !== "/?mode=live") problems.push(`After the back link, the address is ${after.address}`);
  const stored = await page.evaluate(async () => ({"local storage": localStorage.length, "session storage": sessionStorage.length,
    "IndexedDB": (await indexedDB.databases()).length}));
  stored.cookies = (await page.browserContext().cookies()).length;
  for (const [place, entries] of Object.entries(stored)) {
    if (entries) problems.push(`Entries in ${place}: ${entries}`);
  }
  for (const [where, state] of [["the home page", before.state], ["the deep dive", deep.state], ["the home page, after the back link", after.state]]) {
    if (state && state !== "null") problems.push(`The history's state on ${where} holds: ${state.slice(0, 60)}`);
  }
  return {problems, step: Number(after.step)};
}

/** Repeat the back-link check with the deep dive's recording held until the home page returns. */
async function returnsToRunWithLateRecording(page, url, code) {
  // why: The deep dive that this check opens asks for this recording, and holding it back made
  // the old wait time out locally, as CI's did.
  const path = "/data/recordings/oos_slack.json";
  let release, started;
  const held = new Promise(resolve => { release = resolve; });
  const requested = new Promise(resolve => { started = resolve; });
  const planted = {[path]: request => {
    if (new URL(request.frame()?.url() ?? url, url).pathname.startsWith("/steps/")) {
      started(true);
      return held;
    }
  }};
  try {
    return await returnsToRun(page, url, code, planted, {requested, release});
  } finally {
    release();
  }
}

/**
 * Check 9, while the reply still arrives. Start a planted run that holds after its first
 * STEPS_BEFORE_STOP steps. Until the run has ended on the page, every link to a deep dive
 * must open in a new tab, and the step panel must say so. Pressing one must leave the run
 * on the page, at the same step. After the end, no such link may open a new tab.
 */
export async function opensNewTab(page, url, prepare = null) {
  const run = await plantedRun();
  await openPlanted(page, url, prepare);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem]};
  await fastest(page);
  await plant(page, {lines: linesOf(run.events, run.finished, run.gateway), holdAt: firstSteps(run.events, STEPS_BEFORE_STOP).length});
  await page.click(RUN.chosen);
  if (!await until(page, (playerMark, step) => document.querySelector(playerMark).dataset.recordingStep === String(step), WAIT_MS, PLAYER, STEPS_BEFORE_STOP)) {
    return {problems: [`The planted run never reached step ${STEPS_BEFORE_STOP} on the page`]};
  }
  const links = () => page.evaluate(() => {
    const all = [...document.querySelectorAll("[data-deep-dive]")];
    return {all: all.length, sameTab: all.filter(link => link.target !== "_blank" || !link.relList.contains("noopener")).length,
      newTab: all.filter(link => link.hasAttribute("target")).length,
      said: /new tab/.test(document.querySelector("[data-step-panel] [data-current]")?.textContent ?? "")};
  });
  const problems = [];
  let found = await links();
  if (!found.all) problems.push("The page holds no link to a deep dive");
  if (found.sameTab) problems.push(`Links to a deep dive that would leave the page while the run's steps arrive: ${found.sameTab} of ${found.all}`);
  if (!found.said) problems.push("The step panel doesn't say that a link opens in a new tab");
  if (!found.sameTab && found.all) {
    const opened = new Promise(resolve => page.browser().once("targetcreated", resolve));
    await page.click("[data-step-panel] [data-current] [data-deep-dive]");
    const target = await Promise.race([opened, new Promise(resolve => setTimeout(resolve, WAIT_MS, null))]);
    const other = await target?.page();
    if (!other) {
      problems.push("Pressing the step's link opened no new tab");
    } else {
      if (!/^\/steps\/[a-z-]+\/$/.test(new URL(other.url()).pathname) || new URL(other.url()).search) problems.push(`The new tab opened at ${other.url()}`);
      await other.close();
      await page.bringToFront();
    }
    const now = await runShown(page);
    if (now.run !== "arriving" || now.step !== STEPS_BEFORE_STOP || now.address !== "/?mode=live") {
      problems.push(`After the link was pressed, the run didn't stay: the page shows ${now.run ?? "no run"} at step ${now.step}, at ${now.address}`);
    }
  }
  if (!await page.evaluate(() => typeof window.releaseRun === "function" && (window.releaseRun(), true)).catch(() => false)) {
    return {problems: [...problems, "The page that held the run is gone"]};
  }
  const now = await ended(page);
  if (now.run !== "finished") return {problems: [...problems, `The planted run didn't finish on the page. It shows: ${now.run ?? "no run"}`]};
  found = await links();
  if (found.newTab) problems.push(`Links to a deep dive that still open a new tab after the run ended: ${found.newTab} of ${found.all}`);
  return {problems, links: found.all};
}

/**
 * The plant for `refusals`: a page that runs a question with whatever code it is given, says
 * that the code was accepted, and has no words for an empty box.
 */
function runsAnyCode() {
  const send = window.fetch;
  window.fetch = async (address, options) => {
    if (String(address) !== "/live/code") return send(address, options);
    await send("/live/run", options);
    return new Response(JSON.stringify({allowance_left_usd: 1}), {headers: {"Content-Type": "application/json"}});
  };
  // why: the page's script reads its templates only after its data files arrive, which is
  // after this event.
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelector('template[data-template="live-states"]').content.querySelector('[data-message="empty"]').textContent = "";
  });
}

/**
 * The plant for `accepts`: a page that keeps the code it sends in the address, a cookie and
 * both storages, and enters the kept code by itself whenever the form shows.
 */
function keepsCode() {
  const send = window.fetch;
  window.fetch = (address, options) => {
    if (String(address) === "/live/code") {
      const {code} = JSON.parse(options.body);
      localStorage.setItem("kept", code);
      sessionStorage.setItem("kept", code);
      document.cookie = `kept=${code}; path=/`;
      history.replaceState(null, "", `/?mode=live&kept=${code}`);
    }
    return send(address, options);
  };
  new MutationObserver(() => {
    const field = document.querySelector("[data-code-field]"), kept = localStorage.getItem("kept");
    if (!field || !kept || field.dataset.entered) return;
    field.dataset.entered = "yes";
    field.value = kept;
    field.form.requestSubmit();
  }).observe(document, {childList: true, subtree: true});
}

/** The plant for `refusalWords`: a page with no message for the refusal `forbidden`. */
function lacksAMessage() {
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelector('template[data-template="live-states"]').content.querySelector('[data-message="forbidden"]').remove();
  });
}

/**
 * Build item 1's rule: the page sends nothing while a run's reply still arrives. Start a
 * planted run that holds before its first line. Both buttons that send a question must be
 * marked as unable to, and pressing each must send nothing. After the run has ended, both
 * must be able to send again. `planted` is what `open` takes.
 */
export async function sendsOneAtATime(page, url, planted = {}) {
  const run = await plantedRun();
  await openPlanted(page, url, null, planted);
  const problem = await enter(page, PLANTED_CODE);
  if (problem) return {problems: [problem]};
  await fastest(page);
  await plant(page, {lines: linesOf(firstSteps(run.events, STEPS_BEFORE_STOP), run.finished, run.gateway), holdAt: 0});
  await page.click(RUN.chosen);
  if (!await until(page, playerMark => document.querySelector(playerMark).dataset.liveRun === "arriving", WAIT_MS, PLAYER)) {
    return {problems: ["The planted run never started on the page"]};
  }
  const marks = () => page.$$eval("[data-run-send]", buttons => buttons.filter(button => button.getAttribute("aria-disabled") === "true").length);
  const problems = [];
  const marked = await marks();
  if (marked !== 2) problems.push(`Buttons marked as unable to send while a run's reply arrives: ${marked} of 2`);
  await page.$eval(OWN, box => {
    box.value = "A second question";
  });
  for (const button of [RUN.chosen, RUN.typed]) await page.click(button);
  // why: a question that the page did send would reach the planted fetch within a moment.
  await new Promise(resolve => setTimeout(resolve, 300));
  const asked = await page.evaluate(() => window.runsAsked);
  if (asked !== 1) problems.push(`Questions that the page sent while one run's reply arrived: ${asked}, not 1`);
  const released = await page.evaluate(() => typeof window.releaseRun === "function" && (window.releaseRun(), true));
  if (!released) return {problems: [...problems, "The planted run was no longer waiting"]};
  const now = await ended(page);
  if (now.run !== "finished") problems.push(`The planted run didn't finish on the page. It shows: ${now.run ?? "no run"}`);
  const after = await marks();
  if (after) problems.push(`Buttons still marked as unable to send after the run ended: ${after}`);
  return {problems};
}

/**
 * Return a planted reply for the site's file at `path`, with `changes` made to it. Each
 * change is [the text to find, the text to put in its place], and every place that holds
 * the text changes. Throws an Error when the file no longer holds a text to find, so a
 * plant can't pass by changing nothing.
 */
async function changed(path, ...changes) {
  let source = await readFile(new URL(path, SITE), "utf8");
  for (const [find, put] of changes) {
    if (!source.includes(find)) throw new Error(`site/${path} no longer holds "${find}", so a plant can't change it`);
    source = source.replaceAll(find, put);
  }
  const reply = {status: 200, contentType: path.endsWith(".css") ? "text/css" : "text/javascript", body: source};
  return {[`/${path}`]: () => reply};
}

/** The plant for `playsEach`: a page that also lights an arrow that the run didn't take. */
function lightsAnother() {
  document.addEventListener("DOMContentLoaded", () => {
    new MutationObserver(records => {
      const other = document.querySelector('[data-arrow="check-decline"]');
      if (other && records.some(record => record.target.dataset.arrow === "read-plan" && record.target.dataset.state === "current")) {
        other.dataset.state = "current";
      }
    }).observe(document.querySelector("[data-loop]"), {subtree: true, attributes: true, attributeFilter: ["data-state"]});
  });
}

/**
 * The plant for `asksOwn`: a page that hides the notice, and keeps the visitor's question
 * in a cookie, both storages, the address and the history's state, and the answer in
 * session storage.
 */
function keepsQuestion() {
  const send = window.fetch;
  let asked = null;
  window.fetch = (address, options) => {
    if (String(address) === "/live/run") {
      asked = JSON.parse(options.body).question;
      localStorage.setItem("asked", asked);
      sessionStorage.setItem("asked", asked);
      document.cookie = `asked=${encodeURIComponent(asked)}; path=/`;
    }
    return send(address, options);
  };
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelector('template[data-template="live-states"]').content.querySelector("[data-notice]").hidden = true;
    const player = document.querySelector("[data-recording-player]");
    // why: the page writes its own address at each step, so the plant writes after it.
    new MutationObserver(() => {
      if (asked === null) return;
      const address = `/?${new URLSearchParams({mode: "live", asked, step: player.dataset.recordingStep})}`;
      if (address !== location.pathname + location.search) history.replaceState({asked}, "", address);
      const answer = document.querySelector("[data-answer-text]").textContent.trim();
      if (player.dataset.liveRun === "finished" && answer) sessionStorage.setItem("answered", answer);
    }).observe(player, {attributes: true, attributeFilter: ["data-recording-step", "data-live-run"]});
  });
}

/**
 * The plant for `staysStill`: a page that adds a line above the loop at each step, shows
 * the answer's place from the start, and lights the last step before its start arrives.
 */
function movesEarly() {
  document.addEventListener("DOMContentLoaded", () => {
    const player = document.querySelector("[data-recording-player]");
    new MutationObserver(() => {
      if (player.dataset.liveRun !== "arriving" || player.dataset.recordingStep === "0") return;
      document.querySelector("[data-question-text]").after(Object.assign(document.createElement("p"), {textContent: "A step arrived."}));
      document.querySelector("[data-answer-text]").textContent = "The answer will show here.";
      document.querySelector("[data-answer]").setAttribute("data-shown", "");
      document.querySelector('[data-loop] [data-step="answer"]').dataset.state = "done";
    }).observe(player, {attributes: true, attributeFilter: ["data-recording-step"]});
  });
}

/** The plant for `reviewsWhenOn`: a page that leaves answer review off in every request. */
function dropsReview() {
  const send = window.fetch;
  window.fetch = (address, options) => String(address) === "/live/run"
    ? send(address, {...options, body: JSON.stringify({...JSON.parse(options.body), answer_review: false})}) : send(address, options);
}

/**
 * The plant for `runRefusals` and `stops`: a page with no message for a code's run limit,
 * and none for a run whose reply broke off.
 */
function lacksRunMessages() {
  document.addEventListener("DOMContentLoaded", () => {
    const messages = document.querySelector('template[data-template="live-states"]').content;
    for (const key of ["too_many_runs", "stopped:broken"]) messages.querySelector(`[data-message="${key}"]`).remove();
  });
}

/** The plant for `opensNewTab`: a page whose links to a deep dive never open a new tab. */
function leavesThePage() {
  new MutationObserver(records => {
    for (const record of records) record.target.removeAttribute("target");
  }).observe(document, {subtree: true, attributes: true, attributeFilter: ["target"]});
}

/**
 * Show that each check above fails on its plant, and throw an Error if one passes.
 *
 * `url` is the local live stack's address, `code` its test code, and `log` the list of its
 * log lines. `withPage(browser, url, settings, check)` comes from check.mjs.
 */
export async function proveLiveMode(browser, url, withPage, {code, log}) {
  const expectWith = async (name, expected, settings, check, opener = browser) => {
    const {problems} = await withPage(opener, url, settings, check);
    if (!expected.every(start => problems.some(problem => problem.startsWith(start)))) {
      throw new Error(`Live plant, ${name}, passed or failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
    }
    console.log(`Live plant, ${name}, failed as expected: ${problems.join(" | ")}`);
  };
  const expect = (name, expected, check, opener) => expectWith(name, expected, {}, check, opener);
  await expect("a page that runs a question with any code, and has no words for an empty box",
    ["No code: the message beside the box has no words", "A wrong code: the page shows accepted",
      "Requests the browser sent to /live/run: 1", "Gateway log lines that name /live/run: 1"],
    page => refusals(page, url, log, runsAnyCode));
  await expect("the data file as it is, which lists this host for the switch",
    ["The page holds the switch", "The page holds live mode's panel", "The list of recorded questions doesn't show", "The address still names a mode"],
    page => noSwitch(page, url, null));
  // why: the plant leaves the code in a cookie and in local storage. Its own browser
  // context keeps them from the checks that follow, and closing it removes them.
  const apart = await browser.createBrowserContext();
  try {
    await expect("a page that keeps the code and enters it by itself",
      ["The access code is in the address", "The access code is in local storage", "The access code is in session storage",
        "The access code is in a cookie", "A new tab shows accepted", "After a reload, the page shows accepted"],
      page => accepts(page, url, code, check => withPage(apart, url, {}, check), keepsCode), apart);
  } finally {
    await apart.close();
  }
  await expect("a status that says live mode is on", ['The page shows code, not "Live mode switched off"'],
    page => switchedOff(page, url, null));
  await expect(`a page that waits ${PLANTED_WAIT_MS} ms for a status that takes ${STATUS_DELAY_MS} ms`,
    ['While the status was on its way, the page said "switched off"', "After the status arrived, the page shows off"],
    page => waitsForStatus(page, url, PLANTED_WAIT_MS));
  await expect("a wrong code's refusal where too many attempts were to be planted",
    ["After too many attempts, the page shows code and the message code_not_accepted"],
    page => blocked(page, url, json(403, {reason: "code_not_accepted"})));
  await expect("a page with no message for one refusal",
    ["With the refusal forbidden, the message beside the box is unknown, not forbidden"],
    page => refusalWords(page, url, lacksAMessage));

  // A live run through the loop.
  await expect("a page that also lights an arrow that the run didn't take", ["ans_renewal_refund: arrows lit: read-plan, check-decline,"],
    page => playsEach(page, url, code, {prepare: lightsAnother, only: ["ans_renewal_refund"]}));
  await expect("a page whose live ticket step says that the ticket request was saved",
    ["adv_change_plan: the ticket step's panel doesn't say that the ticket request was kept nowhere",
      `adv_change_plan: the ticket step's panel holds recorded mode's words: "${WORDS.ticketSaved}"`,
      `adv_change_plan: the ticket step's panel holds recorded mode's words: "${WORDS.ticketId}"`,
      "adv_change_plan: the panel of the first step holds recorded mode's words:"],
    async page => playsEach(page, url, code, {only: ["adv_change_plan"], planted: await changed("js/panels.js",
      ['words("p", live ? WORDS.ticketUnkept : WORDS.ticketSaved)', 'words("p", WORDS.ticketSaved)'],
      ["...live || answer.proposal_id === null ? [] : [[WORDS.ticketId, answer.proposal_id]]", "[WORDS.ticketId, answer.proposal_id]"],
      ["const ticket = live ? WORDS.readTicketUnkept : WORDS.readTicket;", "const ticket = WORDS.readTicket;"])}));
  // why: as above, the plant leaves a cookie and storage behind. Its own context removes them.
  const kept = await browser.createBrowserContext();
  try {
    await expect("a page that hides the notice and keeps the visitor's question",
      ["The notice doesn't show with the box", "During the run, the address was: /?mode=live&asked=", "The question is in the address",
        "The question is in the history's state", "The question is in local storage", "The question is in session storage",
        "The answer is in session storage", "The question is in a cookie"],
      page => asksOwn(page, url, code, keepsQuestion), kept);
  } finally {
    await kept.close();
  }
  await expect("a page that adds a line at each step, shows the answer's place early, and lights a step too soon",
    ["Layout shifts while the run's lines arrived:", "The loop lit a step before its start arrived: answer", "The answer took room before it arrived:"],
    page => staysStill(page, url, {prepare: movesEarly}));
  await expectWith("a step that fades in though the visitor asked for less motion", ["Motion ran: CSSAnimation planted-fade"], {reduced: true},
    async (page, seen) => staysStill(page, url, {motion: seen.motion, planted: await changed("css/home.css",
      ["/* The answer review switch", "@keyframes planted-fade { from { opacity: 0.2; } }\n"
        + '[data-live-run] [data-step][data-state="running"] { animation: planted-fade 200ms !important; }\n/* The answer review switch'])}));
  await expect("a page that puts each value in as markup", ["Elements that the run's markup made:"],
    async page => showsText(page, url, await changed("js/text.js", ["element.textContent = textOf(value);", "element.innerHTML = textOf(value);"])));
  await expect("a page that leaves answer review off in every request",
    ["With the switch on, the request carries answer_review: false", "The loop didn't light the review step"],
    page => reviewsWhenOn(page, url, code, dropsReview));
  await expect("a page with no message for a code's run limit",
    ["With the refusal too_many_runs, the message beside the button is unknown, not too_many_runs"],
    page => runRefusals(page, url, lacksRunMessages));
  await expect("a page that forgets the code when the allowance can't pay for a question with answer review on",
    ["With the refusal allowance_used_up and answer review on, the page shows code, and the questions didn't stay"],
    async page => runRefusals(page, url, null, await changed("js/live.js",
      ['const keepsCode = reason === "allowance_used_up" && reviewOn;', "const keepsCode = false;"])));
  await expect("a page with no message for a run whose reply broke off",
    ['With a stream with no run_finished line, the words under "The answer" are stopped:failed, not stopped:broken'],
    page => stops(page, url, lacksRunMessages));
  await expect("a page that takes a failed run's reason as the name of any of its messages",
    ['With a run_failed line that says broken, a reason the page doesn\'t know, the words under "The answer" are stopped:broken, not stopped:failed'],
    async page => stops(page, url, null, await changed("js/live.js", ["RUN_FAILURES.includes(result.failed.reason)", "true"])));
  await expect("a page that shows the allowance as the cost, the cost as the allowance, and each step's finish as its time",
    ["A run that was measured: Cost on the page: $0.87", 'A run that was measured: Allowance under "This run": $0.004321.',
      "A run that was measured: Allowance in live mode's panel: $0.004321.", "A run that was measured: Time on the page:",
      "A run that couldn't be measured: The gateway's line says cost_measured: false. The page says that the tokens couldn't all be measured: false"],
    async page => showsFacts(page, url, {
      ...await changed("js/panels.js", ["gatewayDollars(gateway.cost_usd)", "gatewayDollars(gateway.allowance_left_usd)"],
        ["gateway && gateway.cost_measured !== true &&", "gateway && gateway.cost_measured === undefined &&"]),
      ...await changed("js/live.js", ["allowanceText(result.gateway?.allowance_left_usd)", "allowanceText(result.gateway?.cost_usd)"]),
      ...await changed("js/run.js", ["tookMs: event.at - open.startedAt", "tookMs: event.at"]),
    }));
  await expect("a deep dive whose back link doesn't know a live run",
    ["The back link loaded the home page afresh", "After the back link, the run differs", "After the back link, the address is /"],
    async page => returnsToRun(page, url, code, await changed("js/back-link.js", ['params.get("from") === "live"', "false"])));
  await expect("a page that sends a question while another run's reply arrives",
    ["Questions that the page sent while one run's reply arrived: 3, not 1"],
    async page => sendsOneAtATime(page, url, await changed("js/live.js", ["if (running) return;", "if (running) console.debug(\"sent anyway\");"])));
  await expect("a page whose links to a deep dive never open a new tab",
    ["Links to a deep dive that would leave the page while the run's steps arrive:"],
    page => opensNewTab(page, url, leavesThePage));
}

/**
 * Run the checks above on the local live stack's home page, print one line for each, and
 * return true if any failed. Each line also holds what Chrome reported on that visit, apart
 * from the refusals and failed requests that the check itself caused.
 *
 * The check with the test code runs last. So it also shows that the wrong codes sent
 * before it didn't get this computer's address blocked.
 */
export async function checkLiveMode(browser, url, withPage, {code, log}) {
  let failed = false;
  const visit = (name, check, detail = () => "passed", settings = {}) => withPage(browser, url, settings, async (page, seen) => {
    const result = await check(page, seen);
    const heard = (await policy(page, seen.errors)).filter(error => !EXPECTED_ERRORS.some(pattern => pattern.test(error)));
    const problems = [...result.problems, ...heard];
    if (problems.length) {
      failed = true;
      console.error(`Live — ${name}: FAILED. ${problems.join(" | ")}`);
    } else {
      console.log(`Live — ${name}: ${detail(result)}.`);
    }
  });
  await visit("No switch on a host that the data doesn't list", page => noSwitch(page, url));
  await visit("Switched off, when the status says so", page => switchedOff(page, url, "off"));
  await visit("Switched off, when the status request fails", page => switchedOff(page, url, "fail"));
  await visit("Switched off, with no answer at all", page => switchedOff(page, url, "hang"),
    () => `passed. The page waited: ${STATUS_WAIT_MS / 1000} s`);
  await visit("A status that answers late", page => waitsForStatus(page, url),
    () => `passed. The status took: ${STATUS_DELAY_MS / 1000} s`);
  await visit("Too many attempts", page => blocked(page, url));
  await visit("Every other refusal and failure", page => refusalWords(page, url),
    result => `passed. Replies planted: ${result.replies}`);
  // The narrowest and the widest screen that check.mjs opens a page at, one in each mode.
  for (const {tabAt, ...settings} of [{width: 320, mode: "light", tabAt: "form"}, {width: 1440, mode: "dark", tabAt: "questions"}]) {
    await visit(`Each state, ${settings.width} px, ${settings.mode}`, page => statesFit(page, url, code, tabAt),
      result => `passed. States that fit, with no accessibility problem: ${result.states}. Focus rings checked at: the ${tabAt}`, settings);
  }
  // A live run through the loop, on planted runs.
  for (const settings of [{width: 320, mode: "light"}, {width: 1440, mode: "dark"}]) {
    await visit(`A run whose lines come ${GAP_MS} ms apart, ${settings.width} px, ${settings.mode}`, page => staysStill(page, url),
      result => `passed. Times the loop changed while lines arrived: ${result.steps}. Layout shifts before the run's end showed: 0`, settings);
  }
  await visit("A run with reduced motion", (page, seen) => staysStill(page, url, {motion: seen.motion}),
    result => `passed. Times the loop changed while lines arrived: ${result.steps}. Animations that ran: 0`, {reduced: true});
  await visit("Markup in a run's values", page => showsText(page, url), () => "passed. Elements that the markup made: 0");
  await visit("Each refusal of a run", page => runRefusals(page, url), result => `passed. Replies planted: ${result.replies}`);
  await visit("Each run that stopped", page => stops(page, url), result => `passed. Runs planted: ${result.runs}`);
  await visit("The cost, the allowance and the time of a planted run", page => showsFacts(page, url),
    () => "passed. Runs planted: 2, one of them with tokens that couldn't all be measured");
  await visit("A second question while a run's reply arrives", page => sendsOneAtATime(page, url),
    () => "passed. Questions sent: 1. Buttons marked as unable to send: 2");
  await visit("A deep dive while a run's steps arrive", page => opensNewTab(page, url),
    result => `passed. Links that opened a new tab until the run ended: ${result.links}`);
  await visit("No code, then a wrong code", page => refusals(page, url, log),
    result => `passed. Requests to /live/run: 0. Gateway log lines read: ${result.lines}`);
  await visit("The test code, then a new tab and a reload", page => accepts(page, url, code, check => withPage(browser, url, {}, check)),
    result => `passed. Allowance shown: ${result.allowance}. Questions shown: ${result.questions}. The code was in none of: the address, `
      + "the history's state, the cookies, local storage, session storage, the page's markup");
  // A live run through the loop, on the stack.
  await visit("Each predefined question, run on the stack", page => playsEach(page, url, code),
    result => `passed. Runs: ${result.runs}. Arrows lit, each as the reply's events say: ${result.arrows}. `
      + `Requests for a change, each shown with a ticket request that was kept nowhere: ${result.changes}. `
      + "Cost, allowance and time on the page: as each reply says");
  await visit("The visitor's own question, run on the stack", page => asksOwn(page, url, code),
    () => "passed. The notice showed before it. The question and its answer were in none of: the address, the history's state, "
      + "the cookies, local storage, session storage. IndexedDB databases that the page made: 0");
  await visit("Answer review switched on, run on the stack", page => reviewsWhenOn(page, url, code),
    () => 'passed. The request carried "answer_review": true, and the loop lit the review step');
  await visit("A deep dive's back link after a run on the stack", page => returnsToRun(page, url, code),
    result => `passed. The browser showed the same run again, at step: ${result.step}. Nothing stored the run`);
  const delayedVisitStarted = performance.now();
  await visit("A deep dive's back link with a delayed recording on the stack", page => returnsToRunWithLateRecording(page, url, code),
    result => `passed. The browser showed the same run again, at step: ${result.step}. Nothing stored the run. `
      + `Visit time: ${((performance.now() - delayedVisitStarted) / 1000).toFixed(1)} s`);
  // why: the gateway writes one line for each request. A check that started a run nobody
  // counted would make a later one fail with too_many_runs, on another day.
  const started = gatewayLines(log).filter(line => line.route === "/live/run" && line.outcome === "finished").length;
  if (started !== REAL_RUNS) {
    failed = true;
    console.error(`Live — Runs that the stack's gateway started: FAILED. It started ${started}, and live.mjs counts ${REAL_RUNS}`);
  } else {
    console.log(`Live — Runs that the stack's gateway started: ${started}, the number that live.mjs counts.`);
  }
  return failed;
}
