/**
 * Live mode's part of the home page: the switch between Recorded and Live, the check of
 * whether live mode is on, the access code's form, and the two forms that send a question.
 * The home page's player plays the run: this module hands it each step as it arrives.
 *
 * The home page's script loads this module only on a host that /data/live.json lists for
 * the switch. `startLive` then copies the switch and the panel from the page's templates.
 * Every word they show is in the page's HTML, so this script writes values and no words of
 * its own.
 *
 * Choosing Live hides the recorded player and asks the gateway, at /live/status on the
 * page's own origin, whether live mode is on. The panel then shows one block at a time:
 * - "checking": while the page waits for that reply;
 * - "off": live mode is switched off, the request was refused or failed, or no reply came
 *   within STATUS_WAIT_MS;
 * - "code": the access code's form;
 * - "blocked": the gateway refused a request with `too_many_attempts`;
 * - "accepted": the allowance left, the answer review switch, the predefined questions, and
 *   a box for a question of the visitor's own.
 *
 * A question goes to /live/run with the code. While its reply arrives, the page sends
 * nothing else. A refusal puts its message beside the button that sent the question, or
 * changes the block: `code_not_accepted` and `allowance_used_up` ask for a code again.
 * After a question sent with answer review on, `allowance_used_up` keeps the code and the
 * questions: its message says to switch answer review off, and offers the code's form. A
 * run that started and gave no answer gets its message under "The answer", from the player.
 * The question and its answer are kept in the page's memory only, as the code is.
 *
 * The access code is kept in one variable in this module, and nowhere else: not in the
 * address or the history's state, a cookie, the browser's storage, or an attribute. So a
 * reload or a new tab asks for it again. The address keeps only that Live is chosen, as
 * mode=live, and the home page's script writes it there.
 *
 * What a test can read:
 * - the element marked data-mode-switch: the switch;
 * - data-live-state on the element marked data-live: the block on show, as named above. It
 *   is absent while Recorded is chosen;
 * - data-message on the element marked data-code-message: which message is beside the box;
 * - data-message on an element marked data-run-message: which message is beside the button
 *   of that form;
 * - data-message on the element marked data-run-stopped, under "The answer": how a run
 *   without an answer stopped.
 */
import {runQuestion} from "./stream.js";
import {copy} from "./templates.js";
import {setText, textElement} from "./text.js";

// How long the page waits for the gateway's reply to one request, in milliseconds.
// why: The deployed gateway keeps no instance running while idle, so its first reply waits for
// an instance to start. On 2026-12-19, a cold gateway answered its status route in 4.4 seconds,
// as dev/reviews/2026-12-19-live-runs.md records. 20 seconds leaves room for a slower start,
// such as the first after a deploy. A wait shorter than a start would show "switched off" for a
// gateway that is only starting. To change it, time a status request after 30 idle minutes.
export const STATUS_WAIT_MS = 20_000;

// The reasons of a `run_failed` line that the page has words for, under "The answer".
// why: a reason comes from the live service, and the page's messages for a reply that broke
// off, dropped or can't be read share the same start. A reason outside this list gets the
// words for a run that failed without saying why, whatever it spells. Adding a reason here
// needs a message "stopped:<reason>" in the page's HTML too.
const RUN_FAILURES = ["answer_dependency_failed", "unexpected_error"];

/**
 * Returns an allowance as the page shows it: 1 gives "$1.00", and 0.990784 gives
 * "$0.990784". It keeps as many of the 6 decimal places as the amount needs, and at least
 * 2, as the gateway's own commands print it. Returns null when `amount` isn't a number of
 * dollars from 0 up.
 * why: the gateway counts money in millionths of a dollar, and rounding would hide part of
 * a run's cost.
 */
export function allowanceText(amount) {
  // why: from 1e21 up, toFixed writes a number with an exponent, which has no decimal places.
  if (typeof amount !== "number" || !(amount >= 0 && amount < 1e21)) return null;
  const [whole, places] = amount.toFixed(6).split(".");
  return `$${whole}.${places.replace(/0+$/, "").padEnd(2, "0")}`;
}

/**
 * Sends one request to the gateway, and waits at most STATUS_WAIT_MS for the whole reply.
 * With `body`, it posts the body as JSON. Without, it asks with GET.
 *
 * Returns {ok, status, reply}: `reply` is the reply's JSON, or null when it isn't JSON.
 * Returns null when no reply came: the request failed, or the wait ran out.
 * why: the address never gets a query string. The gateway refuses one, because a code
 * there would reach a log.
 */
async function ask(path, body) {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), STATUS_WAIT_MS);
  try {
    const response = await fetch(path, {
      cache: "no-store",
      signal: stop.signal,
      ...body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {},
    });
    const reply = await response.json().catch(() => null);
    return {ok: response.ok, status: response.status, reply};
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Puts the switch and live mode's panel into the page, where the template "mode-switch"
 * stands, and runs them.
 *
 * - `settings`: what /data/live.json holds. Its `questions` are the predefined questions,
 *   each {id, question}.
 * - `recorded`: the elements that only recorded mode shows. They are hidden while Live is
 *   chosen.
 * - `picker`: the list of recorded questions, which takes the focus when the visitor goes
 *   back to them from the panel.
 * - `onChange`: called each time the visitor changes the mode, after the page has changed.
 * - `stage`: the player's part of a live run, from home.js: `ready`, `begin`, `event` and
 *   `end`.
 *
 * Live is chosen at the start when the page's address holds mode=live. Returns {isLive}:
 * a function that says whether Live is chosen now.
 * Throws an Error when the page lacks one of the two templates.
 */
export function startLive({settings, recorded, picker, onChange, stage}) {
  const place = document.querySelector('template[data-template="mode-switch"]');
  const parts = copy("mode-switch"), states = copy("live-states");
  const modeSwitch = parts.querySelector("[data-mode-switch]"), live = parts.querySelector("[data-live]");
  const panel = live.querySelector("[data-live-panel]"), said = live.querySelector("[data-live-said]");
  const choice = value => modeSwitch.querySelector(`input[value="${value}"]`);
  // The messages that go beside a box or a button, each by its data-message.
  // why: a refusal's reason comes from the gateway. Looked up here, it can only choose one
  // of the page's own messages, and never reaches the page itself.
  const messages = new Map([...states.querySelectorAll("[data-message]")].map(message => [message.dataset.message, message]));
  // The one place the access code is kept, once the gateway has accepted it.
  let code = null;
  // The allowance that the gateway last reported for the code.
  let allowance = null;
  // How many times the mode has changed. A reply shows only while the mode it was asked in
  // still stands, so a reply that arrives after the visitor chose Recorded changes nothing.
  let changes = 0;
  // Whether a run's reply is still arriving. Until it has ended, the page sends no question.
  let running = false;

  /** Take the block on show out of the panel. */
  function empty() {
    // why: the box is emptied before its form leaves the page, so no code stays in it.
    for (const field of panel.querySelectorAll("[data-code-field]")) field.value = "";
    panel.replaceChildren();
    delete live.dataset.liveState;
    setText(said, "");
  }

  /** Show one block in the panel, and return it. Nothing of the block before stays. */
  function show(state) {
    empty();
    const block = states.querySelector(`[data-live-shows="${state}"]`).cloneNode(true);
    panel.append(block);
    live.dataset.liveState = state;
    for (const button of block.querySelectorAll("[data-live-recorded]")) {
      button.addEventListener("click", () => {
        choose("recorded");
        picker.focus();
      });
    }
    return block;
  }

  /** Have a screen reader say the sentence that the block on show marks data-say. */
  function say() {
    setText(said, panel.querySelector("[data-say]").textContent);
  }

  /**
   * Put the message named `key` into a form: beside the access code's box, or beside the
   * button that sends a question. A key that the page has no message for gets the message
   * for a reply that the page can't read. With `key` null, the form's message is taken away.
   */
  function tell(form, key) {
    const message = key === null ? null : messages.get(key) ?? messages.get("unknown");
    const slot = form.querySelector("[data-code-message], [data-run-message]");
    setText(slot, message?.textContent ?? "");
    if (message) slot.dataset.message = message.dataset.message;
    else delete slot.dataset.message;
    // A message marked data-about-code or data-about-question says that what the box holds is wrong.
    form.querySelector("[data-code-field], [data-own-question]")
      ?.setAttribute("aria-invalid", String(Boolean(message) && ("aboutCode" in message.dataset || "aboutQuestion" in message.dataset)));
    form.querySelector("[data-offer]").hidden = !(message && "offersRecorded" in message.dataset);
    // Only the forms that send a question hold the button that leads to the code's form.
    const anotherCode = form.querySelector("[data-another-code]");
    if (anotherCode) anotherCode.hidden = !(message && "offersCode" in message.dataset);
  }

  /** Mark every button that sends a question as unable to send, or able again. */
  function busy(on) {
    for (const button of panel.querySelectorAll("[data-run-send]")) {
      if (on) button.setAttribute("aria-disabled", "true");
      else button.removeAttribute("aria-disabled");
    }
  }

  /** Returns the element that says, under "The answer", how a run without an answer stopped. */
  function stoppedMessage(key) {
    const message = messages.get(key) ?? messages.get("stopped:failed");
    const element = textElement("p", message.textContent);
    element.dataset.runStopped = "";
    element.dataset.message = message.dataset.message;
    return element;
  }

  /**
   * Show what a refusal of a run asks for: another block, or a message beside the button.
   * `reviewOn` says whether the question was sent with answer review on.
   */
  function refused(form, reason, reviewOn) {
    // why: before a run, the gateway sets aside the most that it may cost, and answer review
    // raises that amount. So a code that can't pay for a question with answer review on may
    // still pay for one with it off, and the page keeps the code and the questions.
    const keepsCode = reason === "allowance_used_up" && reviewOn;
    if (reason === "switched_off") {
      showOff().focus();
    } else if (reason === "too_many_attempts") {
      show("blocked").querySelector("[data-live-recorded]").focus();
      say();
    } else if (!keepsCode && (reason === "code_not_accepted" || reason === "allowance_used_up")) {
      // why: this code can run no more questions, so the page forgets it and asks for one.
      code = null;
      allowance = null;
      showCodeForm(reason === "allowance_used_up" ? reason : `run:${reason}`).focus();
    } else {
      tell(form, keepsCode ? `review:${reason}` : messages.has(`run:${reason}`) ? `run:${reason}` : reason);
      (form.querySelector("[data-own-question]") ?? form.querySelector("[data-run-send]")).focus();
    }
  }

  /**
   * Send one question, and hand its run to the player as it arrives. `form` is the form
   * that sent it, `question` its text, and `reviewOn` whether answer review is on for it.
   */
  async function send(form, question, reviewOn) {
    // why: the page sends nothing while a run's reply still arrives.
    if (running) return;
    const mine = changes;
    running = true;
    busy(true);
    tell(form, "sending");
    let result;
    try {
      await stage.ready;
      let started = false;
      result = await runQuestion({code, question, answerReview: reviewOn}, {
        onStart() {
          // A run that starts after the visitor chose Recorded isn't shown.
          if (mine !== changes) return;
          started = true;
          tell(form, null);
          stage.begin(question, reviewOn);
        },
        onEvent(event) {
          if (started && mine === changes) stage.event(event);
        },
      });
    } catch {
      result = {refused: "page_failed"};
    }
    running = false;
    busy(false);
    // The allowance takes the gateway's new value, whatever the page shows by now.
    const left = allowanceText(result.gateway?.allowance_left_usd);
    if (left !== null && code !== null) {
      allowance = left;
      for (const shown of panel.querySelectorAll("[data-allowance]")) setText(shown, left);
    }
    if (mine !== changes) {
      for (const stale of panel.querySelectorAll('[data-run-message][data-message="still_running"]')) tell(stale.closest("form"), null);
      return;
    }
    if ("refused" in result) {
      refused(form, result.refused, reviewOn);
      return;
    }
    const key = result.ended !== "failed" ? `stopped:${result.ended}`
      : RUN_FAILURES.includes(result.failed.reason) ? `stopped:${result.failed.reason}` : "stopped:failed";
    stage.end({
      finished: result.ended === "finished" ? result.finished : null,
      gateway: result.gateway,
      allowance: left,
      message: result.ended === "finished" ? null : stoppedMessage(key),
      unreadable: stoppedMessage("stopped:unreadable"),
    });
  }

  function showAccepted() {
    const block = show("accepted");
    // The allowance is the gateway's value, so it goes in as text.
    setText(block.querySelector("[data-allowance]"), allowance);
    const list = block.querySelector("[data-live-questions]"), own = block.querySelector("[data-own-question]");
    // why: the switch is off each time this block shows, because the block is a fresh copy
    // of the page's template.
    const review = block.querySelector("[data-answer-review]");
    for (const question of settings.questions) {
      const option = setText(document.createElement("option"), question.question);
      option.value = question.id;
      list.append(option);
    }
    for (const form of block.querySelectorAll("[data-run-form]")) {
      // why: each form sends by script, as the access code's form does.
      form.addEventListener("submit", event => {
        event.preventDefault();
        if (running) return;
        if (form.dataset.runForm === "typed") {
          // An empty box sends nothing.
          if (!own.value.trim()) {
            tell(form, "no_question");
            own.focus();
            return;
          }
          send(form, own.value, review.checked);
        } else {
          // why: the gateway gets the question's text from the site's data, unchanged. The
          // local stack knows a predefined question by its text.
          send(form, settings.questions.find(question => question.id === list.value).question, review.checked);
        }
      });
    }
    for (const button of block.querySelectorAll("[data-another-code]")) {
      button.addEventListener("click", () => {
        // why: the visitor asked to enter another code, so the page forgets this one, as it
        // does after a refusal that ends a code. The code's form shows only without a code.
        code = null;
        allowance = null;
        showCodeForm().focus();
      });
    }
    if (running) {
      // A question sent before the visitor chose Recorded is still running.
      busy(true);
      tell(block.querySelector("[data-run-form]"), "still_running");
    }
    say();
    return list;
  }

  function showOff() {
    const block = show("off");
    say();
    return block.querySelector("[data-live-recorded]");
  }

  /**
   * Show the access code's form, and return its box. With `key`, the form opens with that
   * message: a run's refusal that asks for a code again.
   */
  function showCodeForm(key = null) {
    const form = show("code").querySelector("[data-code-form]");
    const field = form.querySelector("[data-code-field]"), button = form.querySelector("[data-code-send]");
    let waiting = false;
    // why: the form sends by script. The page's content security policy lets no form send
    // itself, and a form that did would put the code in a request the page doesn't control.
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (waiting) return;
      const typed = field.value;
      // An empty box sends nothing.
      if (!typed) {
        tell(form, "empty");
        field.focus();
        return;
      }
      const mine = changes;
      waiting = true;
      button.setAttribute("aria-disabled", "true");
      tell(form, "checking_code");
      const result = await ask("/live/code", {code: typed});
      if (mine !== changes) return;
      waiting = false;
      button.removeAttribute("aria-disabled");
      const left = result?.ok ? allowanceText(result.reply?.allowance_left_usd) : null;
      if (left !== null) {
        code = typed;
        allowance = left;
        showAccepted().focus();
        return;
      }
      const reason = result === null ? "no_answer"
        : typeof result.reply?.reason === "string" ? result.reply.reason
        : result.status === 429 ? "too_many_requests" : "unknown";
      if (reason === "switched_off") {
        showOff().focus();
      } else if (reason === "too_many_attempts") {
        show("blocked").querySelector("[data-live-recorded]").focus();
        say();
      } else {
        tell(form, reason);
        field.focus();
      }
    });
    if (key) tell(form, key);
    say();
    return field;
  }

  /** Ask whether live mode is on, and show the code's form, the questions, or "switched off". */
  async function open() {
    const mine = changes;
    show("checking");
    say();
    const result = await ask("/live/status");
    if (mine !== changes) return;
    if (!(result?.ok && result.reply?.live === true)) showOff();
    else if (code === null) showCodeForm();
    else showAccepted();
  }

  /** Change the page to `mode`, "recorded" or "live". */
  function apply(mode) {
    changes += 1;
    choice(mode).checked = true;
    const isLive = mode === "live";
    for (const element of recorded) element.hidden = isLive;
    live.hidden = !isLive;
    if (isLive) open();
    else empty();
  }

  /** Change the page to the mode that the visitor chose, and tell the home page's script. */
  function choose(mode) {
    apply(mode);
    onChange();
  }

  modeSwitch.addEventListener("change", event => choose(event.target.value));
  place.before(parts);
  // why: the home page's script isn't told of the mode that the address asked for. It reads
  // `isLive` when it first shows a question.
  if (new URLSearchParams(location.search).get("mode") === "live") apply("live");
  return {isLive: () => choice("live").checked};
}
