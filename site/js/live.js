/**
 * Live mode's part of the home page: the switch between Recorded and Live, the check of
 * whether live mode is on, and the access code's form. It runs no question yet.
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
 * - "blocked": the gateway refused the code's check with `too_many_attempts`;
 * - "accepted": the allowance left, and the predefined questions.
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
 * - data-message on the element marked data-code-message: which message is beside the box.
 */
import {copy} from "./templates.js";
import {setText} from "./text.js";

// How long the page waits for the gateway's reply to one request, in milliseconds.
// why: 20 seconds for now. The deployed gateway keeps no instance running while idle, so its
// first reply waits for an instance to start. The cold start measured on the deployed
// gateway sets this later. A wait shorter than that start would show "switched off" for a
// gateway that is only starting.
export const STATUS_WAIT_MS = 20_000;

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
 *
 * Live is chosen at the start when the page's address holds mode=live. Returns {isLive}:
 * a function that says whether Live is chosen now.
 * Throws an Error when the page lacks one of the two templates.
 */
export function startLive({settings, recorded, picker, onChange}) {
  const place = document.querySelector('template[data-template="mode-switch"]');
  const parts = copy("mode-switch"), states = copy("live-states");
  const modeSwitch = parts.querySelector("[data-mode-switch]"), live = parts.querySelector("[data-live]");
  const panel = live.querySelector("[data-live-panel]"), said = live.querySelector("[data-live-said]");
  const choice = value => modeSwitch.querySelector(`input[value="${value}"]`);
  // The messages that go beside the access code's box, each by its data-message.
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
   * Put the message named `key` beside the access code's box. A key that the page has no
   * message for gets the message for a reply that the page can't read.
   */
  function tell(form, key) {
    const message = messages.get(key) ?? messages.get("unknown");
    const slot = form.querySelector("[data-code-message]");
    setText(slot, message.textContent);
    slot.dataset.message = message.dataset.message;
    // A message marked data-about-code says that what the box holds is wrong.
    form.querySelector("[data-code-field]").setAttribute("aria-invalid", String("aboutCode" in message.dataset));
  }

  function showAccepted() {
    const block = show("accepted");
    // The allowance is the gateway's value, so it goes in as text.
    setText(block.querySelector("[data-allowance]"), allowance);
    const list = block.querySelector("[data-live-questions]");
    for (const question of settings.questions) {
      const option = setText(document.createElement("option"), question.question);
      option.value = question.id;
      list.append(option);
    }
    say();
    return list;
  }

  function showOff() {
    const block = show("off");
    say();
    return block.querySelector("[data-live-recorded]");
  }

  function showCodeForm() {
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
    say();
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
