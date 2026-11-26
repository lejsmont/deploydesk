/**
 * Measure the home page: its frame rate on a slowed phone while the first question plays at
 * 1×, and its download on a first visit. Prints both, and fails neither on a low frame rate
 * nor on a large download: `make demo-site-check` holds the download's limit, and a person
 * reads the frame rate. An error while measuring sets exit code 1.
 *
 * It measures the frame rate as dev/demo-design/tools/measure-prototypes.mjs measured the
 * prototypes, so the numbers compare: the same screen, the same slowed CPU, and a count of
 * the times the page's own code got to draw. It doesn't check that each frame then reached
 * the screen.
 *
 * Run it with `make demo-site-measure`. The first argument is the Python that serves site/.
 */
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createRequire} from "node:module";
import {createInterface} from "node:readline";
import {fileURLToPath} from "node:url";

import {download, observe} from "./browser.mjs";

const require = createRequire(new URL("../../skills/mermaid-c4/package.json", import.meta.url));
const puppeteer = require("puppeteer");
const SERVER = fileURLToPath(new URL("../../demo-design/tools/serve.py", import.meta.url));
// why: the phone the prototypes were measured on: 320 × 640 px, with 2 device pixels for each
// CSS pixel. Measure the prototypes again too after changing it, or the numbers stop comparing.
const PHONE = {width: 320, height: 640, deviceScaleFactor: 2};
// why: agreed at the design kickoff: Chrome with its CPU slowed 4 times stands in for a
// mid-range phone, and the animation stays at 50 frames a second or more in its slowest second.
const CPU_SLOWDOWN = 4;
const FRAME_BAR = 50;
// why: the widest screen the site is checked at, and the one the prototypes' downloads were
// measured at.
const LAPTOP = {width: 1440, height: 900};
// why: the first question plays for about 17 s at 1×. 60 s leaves room for the slowed CPU
// before a page that has stopped counts as failed.
const TIMEOUT_MS = 60_000;
const PLAYER = "[data-recording-player]";

function insist(condition, message) {
  if (!condition) throw new Error(message);
}

/**
 * Print Chrome's graphics renderer. Stop if Chrome draws in software, because a frame rate
 * measured that way doesn't stand for a phone.
 */
async function graphics(browser) {
  const page = await browser.newPage();
  try {
    const renderer = await page.evaluate(() => {
      const gl = document.createElement("canvas").getContext("webgl");
      const names = gl?.getExtension("WEBGL_debug_renderer_info");
      return names ? gl.getParameter(names.UNMASKED_RENDERER_WEBGL) : null;
    });
    insist(renderer, "Chrome has no graphics card to draw with.");
    insist(!/swiftshader|llvmpipe|software/i.test(renderer), `Chrome draws in software: ${renderer}`);
    console.log(`Graphics renderer: ${renderer}.`);
  } finally {
    await page.close();
  }
}

async function ready(page) {
  await page.waitForFunction(selector => document.querySelector(selector)?.dataset.recordingState === "ready", {}, PLAYER);
}

/**
 * Play the first question at 1× on the slowed phone, and count the frames in each whole
 * second between Play and the last step.
 */
async function frameRate(browser, base) {
  const page = await browser.newPage();
  try {
    page.setDefaultTimeout(TIMEOUT_MS);
    await page.setViewport(PHONE);
    const session = await page.createCDPSession();
    await session.send("Emulation.setCPUThrottlingRate", {rate: CPU_SLOWDOWN});
    await page.evaluateOnNewDocument(selector => {
      window.frameMeasure = {times: [], begin: null, end: null};
      const state = () => document.querySelector(selector)?.dataset.recordingState;
      function count(now) {
        const measure = window.frameMeasure, playing = state() === "playing";
        if (playing && measure.begin === null) measure.begin = now;
        if (playing) measure.times.push(now);
        if (state() === "finished" && measure.begin !== null && measure.end === null) measure.end = now;
        requestAnimationFrame(count);
      }
      requestAnimationFrame(count);
    }, PLAYER);
    await page.goto(`${base}/`, {waitUntil: "networkidle0"});
    await ready(page);
    const {question, speed} = await page.$eval(PLAYER, player => ({
      question: player.dataset.recordingQuestion, speed: player.querySelector("[data-recording-speed]").value,
    }));
    insist(speed === "1", `The speed on a first visit is ${speed}×, not 1×.`);
    await page.click("[data-recording-play]");
    await page.waitForFunction(() => window.frameMeasure.end !== null);
    const {times, begin, end} = await page.evaluate(() => window.frameMeasure);
    const wholeSeconds = Math.floor((end - begin) / 1000);
    insist(wholeSeconds >= 1, "The question played for less than one whole second.");
    const seconds = Array(wholeSeconds).fill(0);
    for (const time of times) {
      const second = Math.floor((time - begin) / 1000);
      if (second < wholeSeconds) seconds[second] += 1;
    }
    const slowest = Math.min(...seconds), average = times.length / (end - begin) * 1000;
    console.log(`Question played: ${question}, at 1×. Whole seconds measured: ${wholeSeconds}.`);
    console.log(`Frame rate, average: ${average.toFixed(1)}. Frame rate, slowest second: ${slowest}. `
      + `Reaches ${FRAME_BAR}: ${slowest >= FRAME_BAR ? "yes" : "no"}.`);
  } finally {
    await page.close();
  }
}

/** Print what a first visit to the home page downloads, counted as `make demo-site-check` counts it. */
async function firstVisit(browser, base) {
  const page = await browser.newPage();
  try {
    page.setDefaultTimeout(TIMEOUT_MS);
    await page.setCacheEnabled(false);
    await page.setViewport(LAPTOP);
    const seen = await observe(page);
    await page.goto(`${base}/`, {waitUntil: "networkidle0"});
    await ready(page);
    console.log(`${(await download(seen.responses)).summary}, at ${LAPTOP.width} px. Limit: 150 kB.`);
  } finally {
    await page.close();
  }
}

async function main() {
  const server = spawn(process.argv[2], [SERVER, "--port", "0"], {stdio: ["ignore", "pipe", "inherit"]});
  const lines = createInterface({input: server.stdout});
  const stopped = once(server, "close");
  let browser;
  try {
    const base = await Promise.race([
      once(lines, "line").then(([line]) => line),
      stopped.then(() => {throw new Error("The local site server could not start");}),
    ]);
    browser = await puppeteer.launch({headless: true, args: ["--no-sandbox"]});
    console.log(`Chrome launch: headless, graphics enabled. CPU slowed: ${CPU_SLOWDOWN} times. `
      + `Screen: ${PHONE.width} × ${PHONE.height} px, ${PHONE.deviceScaleFactor} device pixels for each CSS pixel.`);
    await graphics(browser);
    await frameRate(browser, base);
    await firstVisit(browser, base);
  } finally {
    try {
      if (browser) await browser.close();
    } finally {
      lines.close();
      server.kill();
      await stopped;
    }
  }
}

main().catch(error => {console.error(error.message); process.exitCode = 1;});
