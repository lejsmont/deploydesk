/** Read Chrome's layout, focus, motion, accessibility and network results for one page. */
import {brotliCompressSync, constants} from "node:zlib";
import axe from "axe-core";

const SIZE_LIMIT = 150_000;
const BROTLI_OPTIONS = {params: {[constants.BROTLI_PARAM_QUALITY]: 11}};
const FONT = /\.(?:woff2?|ttf|otf)$/i;
const PLAYER = "[data-recording-player]";
const SPEED = "[data-recording-speed]";
const PLAY = "[data-recording-play]";
// The menu: the nav in the page's header, with a link for each page it leads to.
const MENU = "body > header nav";
// why: the header stays in view while the page scrolls, so every screen of a page gives up
// the room the menu takes. Measured at 320 px: with two rows the header is 93 px tall, and
// with three 137 px, over a fifth of a phone's screen 640 px tall.
const MOST_MENU_ROWS = 2;

/** Start listening before navigation so errors and quick animations cannot go unnoticed. */
export async function observe(page) {
  const errors = [], motion = new Set(), responses = new Map();
  page.on("pageerror", error => errors.push(`Page error: ${error.message}`));
  page.on("console", message => {
    if (message.type() === "error") errors.push(`Console error: ${message.text()}`);
  });
  page.on("requestfailed", request => {
    errors.push(`Request failed: ${request.url()} (${request.failure()?.errorText})`);
  });
  page.on("response", response => {
    const url = new URL(response.url());
    if (response.status() >= 400) errors.push(`Request failed: ${url.pathname} (HTTP ${response.status()})`);
    if (url.protocol.startsWith("http") && response.ok()) responses.set(response.url(), response);
  });
  await page.evaluateOnNewDocument(() => {
    window.sitePolicyErrors = [];
    document.addEventListener("securitypolicyviolation", event => {
      window.sitePolicyErrors.push(`Blocked resource: ${event.blockedURI} (${event.effectiveDirective})`);
    });
  });
  const chrome = await page.createCDPSession();
  await chrome.send("Network.enable");
  chrome.on("Network.loadingFailed", event => {
    const reason = event.blockedReason ?? event.corsErrorStatus?.corsError;
    if (reason) errors.push(`Blocked resource: ${reason}`);
  });
  await chrome.send("Animation.enable");
  chrome.on("Animation.animationStarted", ({animation}) => {
    const {source, pausedState, playbackRate, type, name} = animation;
    if (source?.duration > 0 && source.iterations !== 0 && !pausedState && playbackRate !== 0) {
      motion.add(`Motion ran: ${type} ${name || "(unnamed)"}`);
    }
  });
  return {errors, motion, responses};
}

/** Return an empty list if the page fits, or the number of pixels it extends past the screen. */
export async function layout(page) {
  const overflow = await page.evaluate(() =>
    document.documentElement.scrollWidth - document.documentElement.clientWidth);
  return overflow > 0 ? [`Sideways overflow: ${overflow} px`] : [];
}

/**
 * Count the rows that an element's children take on screen. `selector` names the element,
 * and the first one that matches is read. A child that takes no room isn't counted. Throws
 * an Error when no element matches.
 */
export async function rowsOf(page, selector) {
  return page.$eval(selector, parent => {
    const boxes = [...parent.children].map(child => child.getBoundingClientRect())
      .filter(box => box.height > 0).sort((a, b) => a.top - b.top);
    // A child starts a new row when it lies below every child before it.
    let count = 0, bottom = -Infinity;
    for (const box of boxes) {
      if (box.top >= bottom) count += 1;
      bottom = Math.max(bottom, box.bottom);
    }
    return count;
  });
}

/**
 * Count the rows that the links of the page's menu take, and report them when they take
 * more than MOST_MENU_ROWS. Returns {summary, problems}: `summary` is the line to print,
 * with the count and the most allowed. The check sets the screen's width before it opens
 * the page.
 */
export async function menuRows(page) {
  const rows = await rowsOf(page, MENU);
  const summary = `Rows the menu takes: ${rows}. At most: ${MOST_MENU_ROWS}`;
  return {summary, problems: rows > MOST_MENU_ROWS ? [summary] : []};
}

/** Tab through the page and report every stop with no visible change in its outline or shadow. */
export async function keyboard(page) {
  const state = await page.evaluateHandle(() => {
    const before = new WeakMap(), visited = new Set();
    function transparent(colour) {
      return /\btransparent\b|rgba\((?:[^,]+,){3}\s*0\s*\)|\/\s*0(?:%|\.0+)?\s*\)/i.test(colour);
    }
    function paint(element) {
      const css = getComputedStyle(element);
      const outline = parseFloat(css.outlineWidth) > 0
        && !["none", "hidden"].includes(css.outlineStyle) && !transparent(css.outlineColor)
        ? [css.outlineStyle, css.outlineWidth, css.outlineColor, css.outlineOffset].join(" ") : "";
      const shadows = css.boxShadow.split(/,(?![^()]*\))/).map(layer => layer.trim())
        .filter(layer => layer !== "none" && !transparent(layer)
          && /(?:^|\s)-?(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9])px(?:\s|$)/.test(layer));
      return {outline, shadows};
    }
    function active() {
      let element = document.activeElement;
      while (element?.shadowRoot?.activeElement) element = element.shadowRoot.activeElement;
      return element;
    }
    function snapshot(root = document) {
      const focused = active();
      for (const element of root.querySelectorAll("*")) {
        if (element !== focused) before.set(element, paint(element));
        if (element.shadowRoot) snapshot(element.shadowRoot);
      }
    }
    function stop() {
      const element = active();
      if (!element || [document.body, document.documentElement].includes(element)) return null;
      const name = element.id ? `#${element.id}` : `<${element.localName}> ${element.textContent.trim()}`;
      if (visited.has(element)) return {repeated: true, name};
      visited.add(element);
      const old = before.get(element), now = paint(element);
      const rect = element.getBoundingClientRect();
      const visible = element.checkVisibility({opacityProperty: true, visibilityProperty: true})
        && rect.width > 0 && rect.height > 0 && rect.right > 0 && rect.bottom > 0
        && rect.left < innerWidth && rect.top < innerHeight;
      const ring = old && ((now.outline && now.outline !== old.outline)
        || now.shadows.some(layer => !old.shadows.includes(layer)));
      return {name, ring: visible && ring};
    }
    return {snapshot, stop};
  });
  const errors = [];
  try {
    // why: A page can trap Tab or keep creating stops. Stop before it hangs the gate.
    for (let tab = 0; tab < 1000; tab += 1) {
      await page.evaluate(check => check.snapshot(), state);
      await page.keyboard.press("Tab");
      const stop = await page.evaluate(check => check.stop(), state);
      if (!stop) return errors;
      if (stop.repeated) return [...errors, `Tab returned to ${stop.name} before leaving the page`];
      if (!stop.ring) errors.push(`Focus ring missing: ${stop.name}`);
    }
    return [...errors, "Tab did not reach the end of the page"];
  } finally {
    await state.dispose();
  }
}

/** Return each axe-core violation and the selectors where it occurred. */
export async function accessibility(page) {
  // why: the content security policy would block axe-core added as a script. Run through
  // DevTools, it needs no change to the policy.
  await page.evaluate(axe.source);
  const violations = await page.evaluate(async () => (await window.axe.run()).violations);
  return violations.map(rule => `${rule.id}: ${rule.nodes.map(node => node.target.join(" ")).join(", ")}`);
}

/**
 * Make the window as tall as the page, and wait two frames for the page to settle.
 * why: Chrome reports a layout shift only for what is on screen. So a check that plays a
 * recording calls this first, and a shift below the first screen is then reported too.
 */
export async function showWholePage(page) {
  await page.setViewport({...page.viewport(), height: await page.evaluate(() => document.documentElement.scrollHeight)});
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

/**
 * Wait until a player is ready, and choose the largest enabled numeric option in its
 * select[data-recording-speed]. Returns {play, fastest}: its [data-recording-play] control
 * and the speed chosen. Throws an Error when the player lacks a control or a numeric speed.
 */
export async function atFastestSpeed(page, player) {
  await page.waitForFunction(element => element.dataset.recordingState === "ready", {}, player);
  const speed = await player.$(SPEED), play = await player.$(PLAY);
  if (!speed || !play) throw new Error("A recording player needs speed and play controls");
  const fastest = await speed.evaluate(select => {
    if (!(select instanceof HTMLSelectElement) || select.disabled) return null;
    const available = [...select.options].filter(option => !option.matches(":disabled"));
    const value = Math.max(...available.map(option => Number(option.value)));
    return value > 0 && Number.isFinite(value)
      ? available.find(option => Number(option.value) === value).value : null;
  });
  if (fastest === null) throw new Error("A recording player's speed control needs numeric speeds");
  await speed.select(fastest);
  await page.waitForFunction(element => element.dataset.recordingState === "ready", {}, player);
  return {play, fastest};
}

/**
 * Press Play on each [data-recording-player] at its fastest speed, and return once its
 * data-recording-state has left "ready". It doesn't wait for the recording to finish, so it
 * suits a check of what starts when Play is pressed. Returns the number of players.
 */
export async function startPlayback(page) {
  const players = await page.$$(PLAYER);
  for (const player of players) {
    const {play} = await atFastestSpeed(page, player);
    await play.click();
    await page.waitForFunction(element => element.dataset.recordingState !== "ready", {}, player);
  }
  return players.length;
}

/**
 * Play each [data-recording-player] from ready to finished in its data-recording-state, at
 * its fastest speed. Report each shift Chrome saw before the last paint, apart from the
 * parts below the answer, when it shows. A page with a player is first shown whole, in a
 * window as tall as the page, so that a shift below the first screen is among them.
 *
 * The one shift allowed comes while the player shows its last step, when its state is
 * "finished". In it, every element that moved lay below the top of the element marked
 * data-answer in the player, before it moved. The answer itself must stay where it was. A
 * page with no element marked data-answer is allowed no shift.
 * why: an element's place is read from the screen, not from the page's source. The home
 * page's controls come first in its source, and sit below its answer.
 */
export async function playback(page) {
  const players = await page.$$(PLAYER);
  const problems = [];
  if (players.length) await showWholePage(page);
  for (const player of players) {
    const {play, fastest} = await atFastestSpeed(page, player);
    const shifts = await page.evaluateHandle(element => {
      if (!PerformanceObserver.supportedEntryTypes.includes("layout-shift")) {
        throw new Error("Chrome cannot measure layout shifts");
      }
      // `early` holds the shifts from before the player showed its last step, and `late`
      // those since.
      const seen = {early: [], late: [], ended: false};
      const observer = new PerformanceObserver(list => (seen.ended ? seen.late : seen.early).push(...list.getEntries()));
      // why: Count shifts after Play even when Chrome marks them as close to a click.
      observer.observe({type: "layout-shift"});
      // why: the shifts are split by their order, not by their times. Chrome hands over a
      // shift in the frame that moved something. So each shift it holds when the state
      // becomes "finished" came before the last step, and each later one came with it.
      const state = new MutationObserver(() => {
        if (seen.ended || element.dataset.recordingState !== "finished") return;
        seen.early.push(...observer.takeRecords());
        seen.ended = true;
      });
      state.observe(element, {attributes: true, attributeFilter: ["data-recording-state"]});
      return {seen, observer, state, element};
    }, player);
    try {
      await play.click();
      await page.waitForFunction(element => element.dataset.recordingState === "finished", {}, player);
      const found = await page.evaluate(async ({seen, observer, state, element}) => {
        // why: The last event can mark the player finished before Chrome paints it.
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        (seen.ended ? seen.late : seen.early).push(...observer.takeRecords());
        observer.disconnect();
        state.disconnect();
        const answer = element.querySelector("[data-answer]");
        const answerTop = answer?.getBoundingClientRect().top;
        // why: Chrome names at most five elements for one shift, the ones that cover the
        // most of the screen. An element that holds the answer moved the answer with it.
        const belowAnswer = shift => Boolean(answer) && shift.sources.length > 0 && shift.sources.every(source =>
          source.node !== null && !source.node.contains(answer) && source.previousRect.top > answerTop);
        const name = node => {
          const moved = node?.nodeType === Node.ELEMENT_NODE ? node : node?.parentElement;
          if (!moved) return "an element no longer on the page";
          return `${moved.localName}${moved.id ? `#${moved.id}` : moved.classList.length ? `.${moved.classList[0]}` : ""}`;
        };
        const late = seen.late.filter(shift => shift.value > 0);
        const allowed = late.findIndex(belowAnswer);
        return [...seen.early.filter(shift => shift.value > 0), ...late.filter((_shift, index) => index !== allowed)]
          .map(shift => `${shift.value.toPrecision(3)}, moved: ${shift.sources.map(source => name(source.node)).join(", ") || "not named"}`);
      }, shifts);
      if (found.length) {
        problems.push(`Layout shifts while playing at ${fastest}×, apart from the parts below the answer when it shows: `
          + `${found.length} (${found.join("; ")})`);
      }
    } finally {
      await shifts.dispose();
    }
  }
  return {players: players.length, problems};
}

/** Measure the files Chrome loaded on a fresh visit, counting each file once. */
export async function download(responses) {
  const files = new Map();
  for (const response of responses.values()) {
    const url = new URL(response.url());
    const key = url.origin + url.pathname;
    if (files.has(key)) continue;
    const bytes = await response.buffer();
    files.set(key, FONT.test(url.pathname) ? bytes.length : brotliCompressSync(bytes, BROTLI_OPTIONS).length);
  }
  const total = [...files.values()].reduce((sum, bytes) => sum + bytes, 0);
  const summary = `Download, Brotli: ${(total / 1000).toFixed(3)} kB across ${files.size} files`;
  return {summary, problems: total > SIZE_LIMIT ? [`${summary} (limit: 150 kB)`] : []};
}

/** Return any console error, page error, failed request or blocked resource. */
export async function policy(page, errors) {
  const blocked = await page.evaluate(() => window.sitePolicyErrors);
  return [...new Set([...errors, ...blocked])];
}

/**
 * Wrap a check so that its problems end with the policy check's problems for the visit:
 * each console error, failed request and blocked file. A check that throws gets them in its
 * message.
 * why: a file that fails to load breaks a check that has nothing to do with it. The arrows
 * check fails when a stylesheet is missing, and no player gets ready without its script.
 * These lines name the file.
 */
export function withPolicy(check) {
  return async (page, seen) => {
    let result;
    try {
      result = await check(page, seen);
    } catch (error) {
      // why: a page that never got ready may not respond. Then report what Chrome said so far.
      const heard = await policy(page, seen.errors).catch(() => seen.errors);
      if (heard.length) error.message += ` On this visit: ${heard.join(" | ")}`;
      throw error;
    }
    const heard = await policy(page, seen.errors);
    return Array.isArray(result) ? [...result, ...heard] : {...result, problems: [...result.problems, ...heard]};
  };
}

/** Return a problem if rendering created elements, ran code or changed the record's text. */
export async function accountText(page) {
  const result = await page.$eval("#account-field", field => ({
    expected: window.accountRecord.name, text: field.textContent,
    children: field.querySelectorAll("*").length, ran: window.accountMarkupRan,
  }));
  const problems = [];
  if (result.text !== result.expected) problems.push("The account field changed the markup's text");
  if (result.children !== 0) problems.push("The account field made an element");
  if (result.ran !== 0) problems.push("The account field ran code");
  return problems;
}
