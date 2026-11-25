/** Read Chrome's layout, focus, motion, accessibility and network results for one page. */
import {brotliCompressSync, constants} from "node:zlib";
import axe from "axe-core";

const SIZE_LIMIT = 150_000;
const BROTLI_OPTIONS = {params: {[constants.BROTLI_PARAM_QUALITY]: 11}};
const FONT = /\.(?:woff2?|ttf|otf)$/i;
const PLAYER = "[data-recording-player]";
const SPEED = "[data-recording-speed]";
const PLAY = "[data-recording-play]";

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
 * Play each [data-recording-player] from ready to finished in its data-recording-state.
 * Choose the largest enabled numeric option in its select[data-recording-speed].
 * Click its [data-recording-play] and report any shift Chrome saw before the last paint.
 */
export async function playback(page) {
  const players = await page.$$(PLAYER);
  const problems = [];
  for (const player of players) {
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
    const shifts = await page.evaluateHandle(() => {
      if (!PerformanceObserver.supportedEntryTypes.includes("layout-shift")) {
        throw new Error("Chrome cannot measure layout shifts");
      }
      const entries = [];
      const observer = new PerformanceObserver(list => entries.push(...list.getEntries()));
      // why: Count shifts after Play even when Chrome marks them as close to a click.
      observer.observe({type: "layout-shift"});
      return {entries, observer};
    });
    try {
      await play.click();
      await page.waitForFunction(element => element.dataset.recordingState === "finished", {}, player);
      const values = await page.evaluate(async ({entries, observer}) => {
        // why: The last event can mark the player finished before Chrome paints it.
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        entries.push(...observer.takeRecords());
        observer.disconnect();
        return entries.filter(entry => entry.value > 0).map(entry => entry.value);
      }, shifts);
      if (values.length) {
        problems.push(`Layout shifts while playing at ${fastest}×: ${values.length} (${values.join(", ")})`);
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
