/**
 * Live mode's browser checks, against the local live stack: the gateway's status through
 * the Worker, then the home page's switch between Recorded and Live, its check of whether
 * live mode is on, and the access code's form.
 *
 * Each check returns {problems}, and an empty list means it passed. `proveLiveMode` first
 * shows that each check fails on a page planted to break it. `checkLiveMode` then runs
 * them on the home page. A check plants a reply by answering the page's request itself, so
 * no planted reply reaches the gateway.
 *
 * Wrong codes that reach the stack's gateway, which counts them against 127.0.0.1: 2. One
 * is from `refusals`, and one from its plant. The stack blocks an address at
 * GATEWAY_FAILED_ATTEMPTS_PER_ADDRESS, 5 in .env.example. Count again before adding a check
 * that sends a wrong code: a block would refuse the test code too.
 */
import {readFile} from "node:fs/promises";

import {STATUS_WAIT_MS} from "../../../site/js/live.js";
import {accessibility, keyboard, layout, policy, withPolicy} from "./browser.mjs";
import {offeredBy, ready} from "./home.mjs";

const LIVE_JSON = new URL("../../../site/data/live.json", import.meta.url);
const LIVE_SCRIPT = new URL("../../../site/js/live.js", import.meta.url);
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
const EXPECTED_ERRORS = [/^Request failed: \S*\/live\/(?:status|code) /, /^Console error: Failed to load resource: /];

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
 * load and on each later one: a plant uses it to break the page.
 */
async function open(page, url, planted = {}, prepare = null) {
  if (prepare) await page.evaluateOnNewDocument(prepare);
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
 * Walk the panel through four states on one page: the form with a message, "try again
 * later", the questions, and "switched off". In each, the page must fit its screen and
 * pass the accessibility check. In the state named `tabAt`, "form" or "questions", every
 * keyboard stop must also show its focus ring. `code` is the stack's test code.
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
  await open(page, url, {"/live/status": () => status, "/live/code": () => reply});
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

  status = json(200, {live: false});
  now = await again();
  if (now.state !== "off") return {problems: [...problems, `With the status planted off, the page shows ${now.state}`], states: 3};
  await look("Switched off", false);
  return {problems, states: 4};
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
 * Show that each check above fails on its plant, and throw an Error if one passes.
 *
 * `url` is the local live stack's address, `code` its test code, and `log` the list of its
 * log lines. `withPage(browser, url, settings, check)` comes from check.mjs.
 */
export async function proveLiveMode(browser, url, withPage, {code, log}) {
  const expect = async (name, expected, check, opener = browser) => {
    const {problems} = await withPage(opener, url, {}, check);
    if (!expected.every(start => problems.some(problem => problem.startsWith(start)))) {
      throw new Error(`Live plant, ${name}, passed or failed for the wrong reason: ${problems.join(" | ") || "no failures"}`);
    }
    console.log(`Live plant, ${name}, failed as expected: ${problems.join(" | ")}`);
  };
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
    const result = await check(page);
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
  await visit("No code, then a wrong code", page => refusals(page, url, log),
    result => `passed. Requests to /live/run: 0. Gateway log lines read: ${result.lines}`);
  await visit("The test code, then a new tab and a reload", page => accepts(page, url, code, check => withPage(browser, url, {}, check)),
    result => `passed. Allowance shown: ${result.allowance}. Questions shown: ${result.questions}. The code was in none of: the address, `
      + "the history's state, the cookies, local storage, session storage, the page's markup");
  return failed;
}
