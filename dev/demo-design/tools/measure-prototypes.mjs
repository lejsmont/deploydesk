/**
 * Check and measure every prototype in Chrome, for the person choosing one.
 *
 * It serves dev/demo-design on 127.0.0.1 and opens each prototypes/<way>/index.html. It checks
 * that the arrows light in the sample run's order, that names, tags and arrows stay readable at
 * 320, 768 and 1440 px, that the keyboard reaches every step, and that reduced motion stops all
 * movement. It also measures each page's compressed download and its frame rate on a slowed
 * phone. A failed check sets exit code 1. A large download or a low frame rate never does, but
 * an error while measuring them does.
 */
import {createServer} from "node:http";
import {readFile, readdir, stat, writeFile} from "node:fs/promises";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import path from "node:path";
import {tmpdir} from "node:os";
import {brotliCompressSync, gzipSync, constants} from "node:zlib";

const require = createRequire(new URL("../../skills/mermaid-c4/package.json", import.meta.url));
const puppeteer = require("puppeteer");
const ROOT = fileURLToPath(new URL("../", import.meta.url));
// why: 320 px is the narrowest screen the wireframes are checked at. Run every check again
// after changing it.
const PHONE_WIDTH = 320;
// why: Picked for the phone, not agreed. Measure every frame rate again after changing it.
const PHONE_HEIGHT = 640;
// why: A tablet's width, between the phone and the laptop. Run every check again after
// changing it.
const TABLET_WIDTH = 768;
// why: The widest screen checked, and the one downloads are measured at. Measure every
// download again after changing it.
const LAPTOP_WIDTH = 1440;
// why: A laptop screen's height, picked rather than agreed. Run every check again after
// changing it.
const LAPTOP_HEIGHT = 900;
// why: 2 device pixels per CSS pixel, like a phone's sharp screen, so Chrome paints 4 device
// pixels for each CSS pixel. Picked, not agreed; measure every frame rate again after changing it.
const DEVICE_SCALE = 2;
// why: Agreed at the kickoff: Chrome with its CPU slowed 4 times stands in for a phone. Measure
// every frame rate again after changing it.
const CPU_SLOWDOWN = 4;
// why: Brotli's highest setting, used for every page so that their sizes compare fairly. Measure
// every download again after changing it.
const BROTLI_QUALITY = 11;
// why: gzip's highest setting, for the same reason. Measure every download again after
// changing it.
const GZIP_LEVEL = 9;
const MILLISECONDS = 1000;
const BYTES_PER_KB = 1000;
// why: In half a second, any movement shows between two screenshots: the dashes flow once every
// 1.2 s, and the running box rises and falls once every 1.8 s. Plant a moving page again after
// changing it.
const SNAPSHOT_GAP = 500;
// why: The tokens' --label-size, the smallest text a step name may have. Change both together.
const MINIMUM_LABEL = 14;
// why: Agreed at the kickoff: the animation stays at 50 frames a second or more.
const FRAME_BAR = 50;
// why: A solid outline 2 CSS pixels thick can meet WCAG 2.2's focus-appearance rule, which sets
// a smallest area and a contrast. This check measures the thickness only.
const MINIMUM_OUTLINE = 2;
// why: 8 points on each segment found the planted arrow that ran through a box. Plant it again
// after changing this.
const ROUTE_SAMPLES = 8;
// why: An arrow touches the edges of the boxes it joins. A point 8 px in from every edge is
// really inside a box. Plant a buried arrow again after changing it.
const INTERIOR_INSET = 8;
// why: The most Tab presses the check makes: 2 for each link and button on the page. One pass
// from the top should reach them all, so the second is slack. Plant an unreachable link again
// after changing it.
const TAB_CYCLES = 2;
const DECIMALS = 1;
// why: Playing all 10 steps takes about 16 s, at one step every 1.8 s. 30 s leaves room for the
// slowed CPU before a page that has stopped counts as failed.
const TIMEOUT = 30000;
const HTTP = {ok: 200, missing: 404, forbidden: 403};
const TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml", ".woff2": "font/woff2"};
const TEXT = /\.(html|css|m?js|json|svg)$/i;

function insist(condition, message) {if (!condition) throw new Error(message);}
function pause(milliseconds) {return new Promise(resolve => setTimeout(resolve, milliseconds));}

/** Serve dev/demo-design on 127.0.0.1, on a free port, refusing any path outside it. Returns {server, base}. */
async function serve() {
  const server = createServer(async (request, response) => {
    try {
      const pathname = decodeURIComponent(new URL(request.url, "http://127.0.0.1").pathname);
      let filename = path.resolve(ROOT, `.${pathname}`);
      if (!filename.startsWith(ROOT)) {response.writeHead(HTTP.forbidden).end(); return;}
      if ((await stat(filename)).isDirectory()) filename = path.join(filename, "index.html");
      response.writeHead(HTTP.ok, {"Content-Type": TYPES[path.extname(filename)] ?? "application/octet-stream", "Cache-Control": "no-store"});
      response.end(await readFile(filename));
    } catch {
      response.writeHead(HTTP.missing).end("File not found.");
    }
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  return {server, base: `http://127.0.0.1:${server.address().port}`};
}

/**
 * Print Chrome's WebGL renderer. Stop if WebGL is missing, drawn in software, or turned off
 * with --disable-gpu, because frame rates measured that way don't stand for a phone.
 */
async function graphics(browser) {
  const page = await browser.newPage();
  try {
    const renderer = await page.evaluate(() => {
      const gl = document.createElement("canvas").getContext("webgl");
      if (!gl) return null;
      const extension = gl.getExtension("WEBGL_debug_renderer_info");
      return gl.getParameter(extension ? extension.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
    });
    console.log(`WebGL renderer: ${renderer ?? "missing"}.`);
    insist(!browser.process().spawnargs.includes("--disable-gpu"), "Graphics check failed: Chrome was launched with --disable-gpu.");
    insist(renderer, "Graphics check failed: WebGL is missing. Use Chrome with hardware graphics enabled.");
    insist(!/swiftshader|llvmpipe|softpipe|software|microsoft basic render/i.test(renderer), `Graphics check failed: software renderer ${renderer}.`);
  } finally {await page.close();}
}

async function load(page, url) {
  await page.goto(url, {waitUntil: "networkidle0"});
  await page.evaluate(() => document.fonts.ready);
  await page.waitForFunction(() => ["ready", "paused", "finished"].includes(document.documentElement.dataset.playback));
  insist(!await page.$eval("#step-name", element => element.textContent.includes("could not load")), "Playback failed to load.");
}

function currentFrame(page) {return page.$eval("[role=progressbar]", element => Number(element.getAttribute("aria-valuenow")));}

/**
 * Check that each storyboard step and arrow has exactly one element. Then press Continue through
 * the run: each current arrow must match the sample's order and must not run through a box.
 */
async function arrows(page, run, board) {
  const ids = await page.evaluate(() => ({
    steps: [...document.querySelectorAll("[data-step]")].map(element => element.dataset.step),
    arrows: [...document.querySelectorAll("[data-arrow]")].map(element => element.dataset.arrow),
  }));
  for (const [kind, names] of [["step", ids.steps], ["arrow", ids.arrows]]) {
    const expected = board[kind].map(item => item.id);
    insist(names.length === expected.length && expected.every(id => names.filter(name => name === id).length === 1), `${kind} ids: every storyboard id must have exactly one element.`);
  }
  const linked = await page.$$eval("[data-step]", elements => elements.every(element => element.matches("a[href]") && element.getAttribute("href").includes("../../wireframes/deep-dive.html?step=" + element.dataset.step)));
  insist(linked, "Step links must point to their placeholder deep dive.");
  const expected = run.events.filter(event => event.event === "arrow_taken").map(event => event.arrow);
  const observed = [];
  for (const _expected of expected) {
    const before = await currentFrame(page);
    await page.click("#continue");
    insist(await currentFrame(page) === before + 1, "Continue did not advance one frame.");
    const current = await page.$$eval('[data-arrow][data-state="current"]', elements => elements.map(element => element.dataset.arrow));
    insist(current.length === 1, "Current arrows: expected exactly one after Continue.");
    const buried = await page.evaluate((samples, inset) => {
      const arrow = document.querySelector('[data-arrow][data-state="current"]');
      const loop = document.querySelector("#loop").getBoundingClientRect();
      const project = (point, owner) => owner instanceof SVGElement ? new DOMPoint(...point).matrixTransform(owner.getScreenCTM()) : {x: loop.left + point[0], y: loop.top + point[1]};
      const boxes = [...document.querySelectorAll("[data-step]")].map(element => ({id: element.dataset.step, polygon: element.paperPolygon.map(point => project(point, element))}));
      function distance(point, from, to) {
        const dx = to.x - from.x, dy = to.y - from.y;
        const t = Math.max(0, Math.min(1, ((point.x - from.x) * dx + (point.y - from.y) * dy) / (dx * dx + dy * dy || 1)));
        return Math.hypot(point.x - from.x - t * dx, point.y - from.y - t * dy);
      }
      for (let segment = 1; segment < arrow.routePoints.length; segment++) {
        const from = project(arrow.routePoints[segment - 1], arrow), to = project(arrow.routePoints[segment], arrow);
        for (let sample = 1; sample <= samples; sample++) {
          const fraction = sample / (samples + 1), point = {x: from.x + (to.x - from.x) * fraction, y: from.y + (to.y - from.y) * fraction};
          for (const box of boxes) {
            let inside = false;
            for (let i = 0, j = box.polygon.length - 1; i < box.polygon.length; j = i++) {
              const a = box.polygon[i], b = box.polygon[j];
              if ((a.y > point.y) !== (b.y > point.y) && point.x < (b.x - a.x) * (point.y - a.y) / (b.y - a.y) + a.x) inside = !inside;
            }
            if (inside && box.polygon.every((a, i) => distance(point, a, box.polygon[(i + 1) % box.polygon.length]) > inset)) return `${arrow.dataset.arrow} crosses ${box.id}`;
          }
        }
      }
      return null;
    }, ROUTE_SAMPLES, INTERIOR_INSET);
    insist(!buried, `Arrow hidden inside a step: ${buried}.`);
    observed.push(current[0]);
  }
  insist(await page.$eval("html", element => element.dataset.playback === "finished"), "Playback did not finish after the saved arrows.");
  insist(JSON.stringify(observed) === JSON.stringify(expected), `Arrow order differs: expected ${expected.join(", ")}; saw ${observed.join(", ")}.`);
  console.log(`Arrows lit: ${observed.join(", ")}.`);
}

/**
 * Press Tab until every step link and Play, Back and Continue have had focus, each with a
 * visible ring. Enter on Continue must move one step on.
 */
async function keyboard(page, board) {
  await page.click("#continue");
  await page.evaluate(() => {document.activeElement.blur(); window.scrollTo({top: 0});});
  const steps = new Set(), controls = new Set();
  const limit = await page.$$eval("a, button", (elements, cycles) => elements.length * cycles, TAB_CYCLES);
  let usedEnter = false;
  for (let tab = 0; tab < limit; tab += 1) {
    await page.keyboard.press("Tab");
    const focused = await page.evaluate(() => {
      const element = document.activeElement, style = getComputedStyle(element);
      return {step: element.dataset.step, id: element.id, outline: parseFloat(style.outlineWidth), outlineStyle: style.outlineStyle, shadow: style.boxShadow};
    });
    if (focused.step || ["play", "continue", "back"].includes(focused.id)) {
      insist((focused.outline >= MINIMUM_OUTLINE && focused.outlineStyle !== "none") || focused.shadow !== "none", `Focus ring missing: ${focused.step || focused.id}.`);
      if (focused.step) steps.add(focused.step); else controls.add(focused.id);
    }
    if (focused.id === "continue" && !usedEnter) {
      const before = await currentFrame(page);
      await page.keyboard.press("Enter");
      insist(await currentFrame(page) === before + 1, "Enter on Continue did not advance one frame.");
      usedEnter = true;
    }
    if (steps.size === board.step.length && controls.size === ["play", "continue", "back"].length && usedEnter) break;
  }
  insist(steps.size === board.step.length, `Step links not reached by Tab: ${board.step.filter(step => !steps.has(step.id)).map(step => step.id).join(", ")}.`);
  insist(["play", "continue", "back"].every(id => controls.has(id)) && usedEnter, "Playback controls were not all reached by Tab and Enter.");
  console.log(`Steps: ${board.step.length}. Reached by Tab: ${steps.size}. Controls reached: ${controls.size}.`);
}

/** Fail when two arrows run within 2 × --edge-width of each other for more than --s2. Crossing is allowed. */
async function separatedRoutes(page) {
  const result = await page.evaluate(() => {
    const loop = document.querySelector("#loop"), box = loop.getBoundingClientRect();
    const style = getComputedStyle(document.documentElement);
    const radius = parseFloat(style.getPropertyValue("--edge-width")) * 2;
    const probe = document.createElement("i"); probe.style.cssText = "position:absolute;width:var(--s2)"; document.body.append(probe);
    const limit = parseFloat(getComputedStyle(probe).width); probe.remove();
    const routes = [...loop.querySelectorAll("[data-arrow]")].map(element => ({id: element.dataset.arrow, points: element.routePoints.map(point => {
      const p = element instanceof SVGElement ? new DOMPoint(...point).matrixTransform(element.getScreenCTM()) : {x: box.left + point[0], y: box.top + point[1]};
      return [p.x, p.y];
    })}));
    function distance(point, a, b) {
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const t = Math.max(0, Math.min(1, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
      return Math.hypot(point[0] - a[0] - t * dx, point[1] - a[1] - t * dy);
    }
    function closeLength(a, b) {
      let close = 0;
      for (let segment = 1; segment < a.length; segment++) {
        const from = a[segment - 1], to = a[segment], length = Math.hypot(to[0] - from[0], to[1] - from[1]);
        const samples = Math.max(1, Math.ceil(length / (radius / 4)));
        for (let sample = 0; sample < samples; sample++) {
          const fraction = (sample + .5) / samples, point = [from[0] + (to[0] - from[0]) * fraction, from[1] + (to[1] - from[1]) * fraction];
          if (b.slice(1).some((end, index) => distance(point, b[index], end) <= radius)) close += length / samples;
        }
      }
      return close;
    }
    let longest = 0, pair = "none";
    for (let i = 0; i < routes.length; i++) for (let j = i + 1; j < routes.length; j++) {
      const shared = Math.max(closeLength(routes[i].points, routes[j].points), closeLength(routes[j].points, routes[i].points));
      if (shared > longest) {longest = shared; pair = `${routes[i].id} / ${routes[j].id}`;}
    }
    return {longest, pair, limit};
  });
  insist(result.longest <= result.limit, `Arrows run together: ${result.pair}; close length: ${result.longest.toFixed(DECIMALS)}px; limit: ${result.limit.toFixed(DECIMALS)}px.`);
  return result;
}

/**
 * Measure, as drawn, the smallest gap between two boxes and the shortest visible arrow: the part
 * of its line outside every box and its own arrowhead.
 */
async function projectedRoom(page) {
  return page.evaluate(() => {
    const loop = document.querySelector("#loop").getBoundingClientRect();
    const project = (p, owner) => {const q = owner instanceof SVGElement ? new DOMPoint(...p).matrixTransform(owner.getScreenCTM()) : {x: loop.left + p[0], y: loop.top + p[1]}; return [q.x, q.y];};
    const cross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    function hull(points) {
      const sorted = points.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]), lower = [], upper = [];
      for (const p of sorted) {while (lower.length > 1 && cross(lower.at(-2), lower.at(-1), p) <= 0) lower.pop(); lower.push(p);}
      for (const p of sorted.slice().reverse()) {while (upper.length > 1 && cross(upper.at(-2), upper.at(-1), p) <= 0) upper.pop(); upper.push(p);}
      return lower.slice(0, -1).concat(upper.slice(0, -1));
    }
    function pointDistance(p, a, b) {
      const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
      return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
    }
    function separate(a, b) {
      return [a, b].some(poly => poly.some((p, i) => {
        const q = poly[(i + 1) % poly.length], nx = p[1] - q[1], ny = q[0] - p[0];
        const aa = a.map(v => nx * v[0] + ny * v[1]), bb = b.map(v => nx * v[0] + ny * v[1]);
        return Math.max(...aa) < Math.min(...bb) || Math.max(...bb) < Math.min(...aa);
      }));
    }
    function polygonDistance(a, b) {
      if (!separate(a, b)) return 0;
      return Math.min(...a.flatMap(p => b.map((q, i) => pointDistance(p, q, b[(i + 1) % b.length]))), ...b.flatMap(p => a.map((q, i) => pointDistance(p, q, a[(i + 1) % a.length]))));
    }
    function covered(from, to, polygon, margin = 0) {
      if (polygon.length < 3) return null;
      const area = polygon.reduce((sum, p, i) => {const q = polygon[(i + 1) % polygon.length]; return sum + p[0] * q[1] - p[1] * q[0];}, 0), sign = Math.sign(area);
      let enter = 0, exit = 1;
      for (let i = 0; i < polygon.length; i++) {
        const a = polygon[i], b = polygon[(i + 1) % polygon.length], start = cross(a, b, from) * sign + margin * Math.hypot(b[0] - a[0], b[1] - a[1]), end = cross(a, b, to) * sign + margin * Math.hypot(b[0] - a[0], b[1] - a[1]), delta = end - start;
        if (Math.abs(delta) < 1e-9) {if (start < 0) return null; continue;}
        const at = -start / delta;
        if (delta > 0) enter = Math.max(enter, at); else exit = Math.min(exit, at);
        if (enter > exit) return null;
      }
      return [Math.max(0, enter), Math.min(1, exit)];
    }
    const rootStyle = getComputedStyle(document.documentElement), border = parseFloat(rootStyle.getPropertyValue("--border-thin")), stroke = parseFloat(rootStyle.getPropertyValue("--node-stroke"));
    const faces = [...document.querySelectorAll("[data-step]")].map(step => ({id: step.dataset.step, margin: step instanceof SVGElement ? stroke * 1.5 + border * .4 : 0, points: hull((step.dataset.state === "running" ? step.stepFaceEnvelope ?? step.stepFacePoints ?? step.paperPolygon : step.stepFacePoints ?? step.paperPolygon).map(p => project(p, step.dataset.state === "running" ? step.envelopeOwner ?? step.paperOwner ?? step : step.paperOwner ?? step)))}));
    let closest = Infinity, pair = "none", shortest = Infinity, arrowId = "none";
    for (let i = 0; i < faces.length; i++) for (let j = i + 1; j < faces.length; j++) {
      const distance = Math.max(0, polygonDistance(faces[i].points, faces[j].points) - faces[i].margin - faces[j].margin);
      if (distance < closest) {closest = distance; pair = `${faces[i].id} / ${faces[j].id}`;}
    }
    for (const arrow of document.querySelectorAll("[data-arrow]")) {
      const points = arrow.routePoints.map(p => project(p, arrow));
      const head = hull(arrow.arrowHeadPoints.map(p => project(p, arrow)));
      let visible = 0;
      for (let i = 1; i < points.length; i++) {
        const from = points[i - 1], to = points[i], length = Math.hypot(to[0] - from[0], to[1] - from[1]);
        const intervals = [...faces.map(face => covered(from, to, face.points, face.margin)), covered(from, to, head, arrow instanceof SVGElement ? border / 2 : 0)].filter(interval => interval && interval[1] >= interval[0]).sort((a, b) => a[0] - b[0]);
        let last = 0, hidden = 0;
        for (const [a, b] of intervals) {if (b > last) {hidden += b - Math.max(a, last); last = b;}}
        visible += Math.max(0, 1 - hidden) * length;
      }
      if (visible < shortest) {shortest = visible; arrowId = arrow.dataset.arrow;}
    }
    const probe = document.createElement("i"); probe.style.cssText = "position:absolute;width:var(--s1)"; document.body.append(probe);
    const minimumGap = parseFloat(getComputedStyle(probe).width); probe.remove();
    return {closest, pair, shortest, arrowId, minimumGap, minimumLine: parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--label-size")) * 2};
  });
}

function requireRoom(room) {
  insist(room.closest >= room.minimumGap, `Step faces too close: ${room.pair}; gap: ${room.closest.toFixed(DECIMALS)}px; minimum: ${room.minimumGap}px.`);
  insist(room.shortest >= room.minimumLine, `Arrow line too short outside faces: ${room.arrowId}; visible: ${room.shortest.toFixed(DECIMALS)}px; minimum: ${room.minimumLine}px.`);
}

/**
 * At 320, 768 and 1440 px: no sideways scrolling, boxes and arrows with room, step names at
 * 14 px or more as drawn, and the loop's height printed.
 */
async function phones(page) {
  let smallest = Infinity, overlap = 0;
  for (const width of [PHONE_WIDTH, TABLET_WIDTH, LAPTOP_WIDTH]) {
    await page.setViewport({width, height: width === PHONE_WIDTH ? PHONE_HEIGHT : LAPTOP_HEIGHT});
    await page.evaluate(() => document.fonts.ready);
    // why: The drawing redraws a frame after the resize, so wait 2 frames before measuring.
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const measured = await page.evaluate(() => {
      const sizes = [...document.querySelectorAll(".step-name")].map(element => {
        const size = parseFloat(getComputedStyle(element).fontSize);
        if (element instanceof SVGElement) {
          const matrix = element.getScreenCTM();
          return size * Math.hypot(matrix.c, matrix.d);
        }
        return size;
      });
      return {overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth, smallest: Math.min(...sizes), loopHeight: document.querySelector("#loop").getBoundingClientRect().height};
    });
    const room = await projectedRoom(page);
    console.log(`Width: ${width}px. Closest boxes: ${room.closest.toFixed(DECIMALS)} px. Shortest visible arrow: ${room.shortest.toFixed(DECIMALS)} px (${room.arrowId}).`);
    requireRoom(room);
    overlap = Math.max(overlap, (await separatedRoutes(page)).longest);
    insist(measured.overflow <= 0, `Width: ${width}px. Sideways overflow: ${measured.overflow}px.`);
    if (width === PHONE_WIDTH) {
      console.log(`Loop height at ${PHONE_WIDTH} × ${PHONE_HEIGHT}: ${measured.loopHeight.toFixed(DECIMALS)} px.`);
      smallest = measured.smallest;
      insist(smallest >= MINIMUM_LABEL, `Width: ${width}px. Smallest step name: ${smallest}px; needs ${MINIMUM_LABEL}px.`);
    } else console.log(`Loop height at ${width}px: ${measured.loopHeight.toFixed(DECIMALS)} px.`);
  }
  console.log(`Arrows, longest close stretch: ${overlap.toFixed(DECIMALS)} px.`);
  console.log(`Widths checked: ${[PHONE_WIDTH, TABLET_WIDTH, LAPTOP_WIDTH].join(", ")} px. Smallest phone step name: ${smallest.toFixed(DECIMALS)} px.`);
}

/**
 * At each width, in light and dark mode, play every step. Each name and "off" tag must sit inside
 * its box's face, below the stripe. A tag beside its arrow must cover no box. Prints how many
 * tags fell back to the caption below the loop.
 */
async function textPlacement(page, url, frameCount, board) {
  await page.emulateMediaFeatures([{name: "prefers-reduced-motion", value: "reduce"}]);
  for (const width of [PHONE_WIDTH, TABLET_WIDTH, LAPTOP_WIDTH]) {
    await page.setViewport({width, height: width === PHONE_WIDTH ? PHONE_HEIGHT : LAPTOP_HEIGHT});
    const worstRoom = {closest: Infinity, shortest: Infinity, arrowId: "none"};
    for (const theme of ["light", "dark"]) {
      await load(page, url);
      await page.evaluate(theme => {
        document.documentElement.dataset.theme = theme;
        document.dispatchEvent(new Event("themechange"));
      }, theme);
      const inside = new Set(), outside = new Set(), offInside = new Set(), beside = new Set(), caption = new Set(), failures = [];
      for (let frame = 0; frame < frameCount; frame++) {
        await (await page.$("#loop")).scrollIntoView();
        await page.evaluate(() => {const tag = document.querySelector("[data-arrow][data-state=current] .arrow-tag"); if (tag?.getBoundingClientRect().height) tag.scrollIntoView({block: "center"});});
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        const room = await projectedRoom(page);
        requireRoom(room);
        worstRoom.closest = Math.min(worstRoom.closest, room.closest);
        if (room.shortest < worstRoom.shortest) {worstRoom.shortest = room.shortest; worstRoom.arrowId = room.arrowId;}
        const checked = await page.evaluate(expectedCount => {
          const loop = document.querySelector("#loop"), bounds = loop.getBoundingClientRect();
          const project = (point, owner) => owner instanceof SVGElement ? new DOMPoint(...point).matrixTransform(owner.getScreenCTM()) : {x: bounds.left + point[0], y: bounds.top + point[1]};
          const corners = rect => [[rect.left, rect.top], [rect.right, rect.top], [rect.right, rect.bottom], [rect.left, rect.bottom]];
          function inside(point, polygon) {
            const crosses = polygon.map((a, i) => {const b = polygon[(i + 1) % polygon.length]; return (b.x - a.x) * (point[1] - a.y) - (b.y - a.y) * (point[0] - a.x);});
            return crosses.every(c => c >= 0) || crosses.every(c => c <= 0);
          }
          const good = [], bad = [], offGood = [], issues = [];
          for (const step of loop.querySelectorAll("[data-step]")) {
            const name = step.querySelector(".step-name"), off = step.querySelector(".off");
            const visible = element => element && getComputedStyle(element).display !== "none" && getComputedStyle(element).visibility !== "hidden" && Number(getComputedStyle(element).opacity) > 0 && element.getBoundingClientRect().height > 0;
            if (step.querySelectorAll(".step-name").length !== 1 || !visible(name)) {bad.push(step.dataset.step); issues.push(`Step name missing or hidden: ${step.dataset.step}.`);}
            if (step.dataset.state === "skipped" && !visible(off)) {bad.push(step.dataset.step + " off"); issues.push(`Skipped step has no visible off tag: ${step.dataset.step}.`);}
            const owner = step.paperOwner ?? step, face = step.paperPolygon.map(p => project(p, owner)), stripe = step.stripePolygon.map(p => project(p, owner));
            const a = stripe[3], b = stripe[2], lower = face[2];
            const side = (b.x - a.x) * (lower.y - a.y) - (b.y - a.y) * (lower.x - a.x);
            for (const element of step.querySelectorAll(".step-name, .off")) {
              const style = getComputedStyle(element), off = element.classList.contains("off");
              if (off && (style.display === "none" || Number(style.opacity) === 0)) continue;
              const box = element.getBoundingClientRect(), range = document.createRange(); range.selectNodeContents(element);
              const ink = range.getBoundingClientRect();
              const rect = {left: Math.min(box.left, ink.left), top: Math.min(box.top, ink.top), right: Math.max(box.right, ink.right), bottom: Math.max(box.bottom, ink.bottom), width: box.width, height: box.height};
              const points = corners(rect);
              const fits = rect.width > 0 && rect.height > 0 && points.every(p => inside(p, face));
              const below = points.every(p => ((b.x - a.x) * (p[1] - a.y) - (b.y - a.y) * (p[0] - a.x)) * side >= 0);
              if (!fits || !below) {
                bad.push(step.dataset.step + (off ? " off" : ""));
                issues.push(`${off ? "Off tag" : "Step name"} outside its face or crossing stripe: ${step.dataset.step}.`);
              } else if (off) offGood.push(step.dataset.step); else good.push(step.dataset.step);
            }
          }
          if (good.length !== expectedCount) issues.push(`Visible names inside faces: ${good.length}; expected: ${expectedCount}.`);
          const arrow = loop.querySelector("[data-arrow][data-state=current]");
          let placement = null;
          if (arrow) {
            const tag = arrow.querySelector(".arrow-tag"), style = getComputedStyle(tag), rect = tag.getBoundingClientRect();
            const visible = style.display !== "none" && style.visibility !== "hidden" && rect.width > 0 && rect.height > 0;
            placement = {id: arrow.dataset.arrow, beside: visible};
            if (!visible) {
              if (document.querySelector("#arrow-caption").textContent !== tag.textContent) issues.push(`Caption omitted current tag: ${arrow.dataset.arrow}.`);
            } else {
              if (rect.left < bounds.left || rect.right > bounds.right || rect.top < bounds.top || rect.bottom > bounds.bottom) issues.push(`Tag outside loop: ${arrow.dataset.arrow}.`);
              for (const name of loop.querySelectorAll(".step-name, [data-state=skipped] .off")) {
                const r = name.getBoundingClientRect();
                if (rect.left < r.right && rect.right > r.left && rect.top < r.bottom && rect.bottom > r.top) issues.push(`Tag covers step name: ${arrow.dataset.arrow} / ${name.closest("[data-step]").dataset.step}.`);
              }
              const tagCorners = corners(rect);
              for (const step of loop.querySelectorAll("[data-step]")) {
                const raw = (step.dataset.state === "running" ? step.stepFaceEnvelope ?? step.stepFacePoints ?? step.paperPolygon : step.stepFacePoints ?? step.paperPolygon).map(p => project(p, step.dataset.state === "running" ? step.envelopeOwner ?? step.paperOwner ?? step : step.paperOwner ?? step)).map(p => [p.x, p.y]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
                const cross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
                const lower = [], upper = [];
                for (const p of raw) {while (lower.length > 1 && cross(lower.at(-2), lower.at(-1), p) <= 0) lower.pop(); lower.push(p);}
                for (const p of raw.slice().reverse()) {while (upper.length > 1 && cross(upper.at(-2), upper.at(-1), p) <= 0) upper.pop(); upper.push(p);}
                const face = lower.slice(0, -1).concat(upper.slice(0, -1));
                const separated = [face, tagCorners].some(poly => poly.some((a, i) => {
                  const b = poly[(i + 1) % poly.length], nx = a[1] - b[1], ny = b[0] - a[0];
                  const aa = face.map(p => nx * p[0] + ny * p[1]), bb = tagCorners.map(p => nx * p[0] + ny * p[1]);
                  return Math.max(...aa) < Math.min(...bb) || Math.max(...bb) < Math.min(...aa);
                }));
                if (!separated) issues.push(`Tag covers step face: ${arrow.dataset.arrow} / ${step.dataset.step}.`);
              }
              const foreign = tag.closest("foreignObject"), prior = tag.style.pointerEvents, parentPrior = foreign?.style.pointerEvents;
              tag.style.pointerEvents = "auto"; if (foreign) foreign.style.pointerEvents = "auto";
              const probes = [[(rect.left + rect.right) / 2, (rect.top + rect.bottom) / 2], [rect.left + 3, rect.top + 3], [rect.right - 3, rect.bottom - 3]];
              let probed = 0;
              for (const [x, y] of probes) if (x >= 0 && y >= 0 && x < innerWidth && y < innerHeight) {
                probed++;
                if (!tag.contains(document.elementFromPoint(x, y))) issues.push(`Tag obscured by drawing: ${arrow.dataset.arrow}.`);
              }
              if (!probed) issues.push(`Tag has no visible occlusion probe: ${arrow.dataset.arrow}.`);
              tag.style.pointerEvents = prior; if (foreign) foreign.style.pointerEvents = parentPrior;
              const points = arrow.routePoints.map(p => project(p, arrow));
              const segments = points.slice(1).map((b, i) => ({a: points[i], b, length: Math.hypot(b.x - points[i].x, b.y - points[i].y)})).sort((a, b) => b.length - a.length);
              const segment = segments[0];
              function distance(p) {
                const dx = segment.b.x - segment.a.x, dy = segment.b.y - segment.a.y;
                const t = Math.max(0, Math.min(1, ((p[0] - segment.a.x) * dx + (p[1] - segment.a.y) * dy) / (dx * dx + dy * dy)));
                return Math.hypot(p[0] - segment.a.x - t * dx, p[1] - segment.a.y - t * dy);
              }
              const endpointDistance = p => Math.hypot(Math.max(rect.left - p.x, 0, p.x - rect.right), Math.max(rect.top - p.y, 0, p.y - rect.bottom));
              const nearest = Math.min(...corners(rect).map(distance), endpointDistance(segment.a), endpointDistance(segment.b));
              const probe = document.createElement("i"); probe.style.cssText = "position:absolute;width:var(--s2)"; document.body.append(probe);
              const reach = parseFloat(getComputedStyle(probe).width); probe.remove();
              if (nearest > reach) issues.push(`Tag too far from longest segment: ${arrow.dataset.arrow}; distance: ${nearest.toFixed(1)}px; limit: ${reach}px.`);
            }
          }
          return {good, bad, offGood, issues, placement};
        }, board.step.length);
        for (const id of checked.good) inside.add(id);
        for (const id of checked.bad) outside.add(id);
        for (const id of checked.offGood) offInside.add(id);
        failures.push(...checked.issues);
        if (checked.placement) (checked.placement.beside ? beside : caption).add(checked.placement.id);
        if (failures.length) break;
        if (frame < frameCount - 1) await page.click("#continue");
      }
      console.log(`Width: ${width}px. Theme: ${theme}. Names inside their box: ${inside.size}. Outside: ${outside.size}.`);
      console.log(`Off tags inside their box: ${offInside.size}.`);
      console.log(`Tags beside their arrow: ${beside.size}. Tags in the caption: ${caption.size}.`);
      console.log(`Caption arrows: ${[...caption].join(", ") || "none"}.`);
      insist(!failures.length, `Width: ${width}px. Theme: ${theme}. ${[...new Set(failures)].join(" ")}`);
    }
    console.log(`Width: ${width}px, worst over playback. Closest boxes: ${worstRoom.closest.toFixed(DECIMALS)} px. Shortest visible arrow: ${worstRoom.shortest.toFixed(DECIMALS)} px (${worstRoom.arrowId}).`);
  }
  await page.emulateMediaFeatures([{name: "prefers-reduced-motion", value: "no-preference"}]);
  await load(page, url);
}

async function snapshots(page, saveDifference = false) {
  const loop = await page.$("#loop");
  // why: An element screenshot scrolls the page first, which can move the drawing between the
  // two shots. Scrolling once beforehand keeps both shots in the same place.
  await loop.scrollIntoView();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const before = await loop.screenshot({scrollIntoView: false});
  await pause(SNAPSHOT_GAP);
  const after = await loop.screenshot({scrollIntoView: false});
  if (saveDifference && !before.equals(after)) {
    await writeFile(path.join(tmpdir(), "deploydesk-loop-before.png"), before);
    await writeFile(path.join(tmpdir(), "deploydesk-loop-after.png"), after);
  }
  return before.equals(after);
}

/**
 * With reduced motion on, two screenshots of the loop taken 0.5 s apart must match at every
 * step. With it off, some pair must differ, which shows the check can see movement.
 */
async function motion(page, url, frameCount) {
  await page.emulateMediaFeatures([{name: "prefers-reduced-motion", value: "reduce"}]);
  await load(page, url);
  for (let frame = 1; frame <= frameCount; frame += 1) {
    insist(await snapshots(page, true), `Reduced motion changed the loop at frame ${frame}.`);
    if (frame < frameCount) await page.click("#continue");
  }
  await page.emulateMediaFeatures([{name: "prefers-reduced-motion", value: "no-preference"}]);
  await load(page, url);
  let differs = false;
  for (let frame = 1; frame <= frameCount && !differs; frame += 1) {
    differs = !await snapshots(page);
    if (!differs && frame < frameCount) await page.click("#continue");
  }
  insist(differs, "Normal motion never changed the loop; the reduced-motion comparison cannot detect animation.");
  console.log(`Reduced-motion frames checked: ${frameCount}. Normal motion detected: yes.`);
}

/**
 * Play the whole run on the slowed phone and count requestAnimationFrame callbacks. Prints the
 * average and the slowest whole second. A low rate never fails the run; a measuring error does.
 * The count shows whether the page's own code kept up. It doesn't show whether each frame then
 * reached the screen.
 */
async function frameRate(page, url) {
  await page.setViewport({width: PHONE_WIDTH, height: PHONE_HEIGHT, deviceScaleFactor: DEVICE_SCALE});
  const session = await page.createCDPSession();
  await session.send("Emulation.setCPUThrottlingRate", {rate: CPU_SLOWDOWN});
  await page.evaluateOnNewDocument(() => {
    window.__frameMeasure = {times: [], begin: null, end: null};
    document.addEventListener("playbackchange", () => {
      if (document.documentElement.dataset.playback === "playing" && window.__frameMeasure.begin === null) window.__frameMeasure.begin = performance.now();
      if (document.documentElement.dataset.playback === "finished") window.__frameMeasure.end = performance.now();
    });
    function count(now) {
      if (document.documentElement?.dataset.playback === "playing") window.__frameMeasure.times.push(now);
      requestAnimationFrame(count);
    }
    requestAnimationFrame(count);
  });
  await load(page, url);
  await page.click("#play");
  await page.waitForFunction(() => document.documentElement.dataset.playback === "finished", {timeout: TIMEOUT});
  const values = await page.evaluate(() => window.__frameMeasure);
  const elapsed = values.end - values.begin, wholeSeconds = Math.floor(elapsed / MILLISECONDS);
  insist(wholeSeconds >= 1, "Frame-rate measurement has no whole second of playback.");
  const buckets = Array(wholeSeconds).fill(0);
  for (const timestamp of values.times) {
    const bucket = Math.floor((timestamp - values.begin) / MILLISECONDS);
    if (bucket >= 0 && bucket < wholeSeconds) buckets[bucket] += 1;
  }
  const average = values.times.length / elapsed * MILLISECONDS, slowest = Math.min(...buckets);
  console.log(`Frame rate, average: ${average.toFixed(DECIMALS)}. Frame rate, slowest second: ${slowest}. Reaches ${FRAME_BAR}: ${slowest >= FRAME_BAR ? "yes" : "no"}.`);
  await session.send("Emulation.setCPUThrottlingRate", {rate: 1});
  await session.detach();
}

/**
 * Measure one prototype: its download at 1440 px, then each check in turn, then its frame rate.
 * Throws on the first failed check, or on any error the page raised.
 */
async function measure(browser, base, folder, run, board) {
  console.log(`\nPrototype: ${folder}.`);
  const page = await browser.newPage();
  page.setDefaultTimeout(TIMEOUT);
  const responses = [], pending = [], errors = [], forbidden = [];
  page.on("pageerror", error => errors.push(error.stack ?? error.message));
  page.on("response", response => {
    pending.push((async () => {
      const url = new URL(response.url());
      if (![base, "https://cdn.jsdelivr.net"].includes(url.origin)) forbidden.push(response.url());
      const bytes = await response.buffer();
      responses.push({bytes, external: url.origin !== base, text: TEXT.test(url.pathname)});
      insist(response.ok(), `${response.url()}: HTTP ${response.status()}.`);
    })());
  });
  const url = `${base}/prototypes/${folder}/`;
  try {
    await page.setViewport({width: LAPTOP_WIDTH, height: LAPTOP_HEIGHT});
    await load(page, url);
    await Promise.all(pending);
    page.removeAllListeners("response");
    insist(!forbidden.length, `Unexpected network requests: ${forbidden.join(", ")}.`);
    let brotli = 0, gzip = 0, outsideBrotli = 0, outsideGzip = 0;
    for (const response of responses) {
      const br = response.text ? brotliCompressSync(response.bytes, {params: {[constants.BROTLI_PARAM_QUALITY]: BROTLI_QUALITY}}).length : response.bytes.length;
      const gz = response.text ? gzipSync(response.bytes, {level: GZIP_LEVEL}).length : response.bytes.length;
      brotli += br; gzip += gz;
      if (response.external) {outsideBrotli += br; outsideGzip += gz;}
    }
    console.log(`Responses: ${responses.length}. Download, Brotli: ${(brotli / BYTES_PER_KB).toFixed(DECIMALS)} kB. Download, gzip: ${(gzip / BYTES_PER_KB).toFixed(DECIMALS)} kB.`);
    console.log(`Other sites, Brotli: ${(outsideBrotli / BYTES_PER_KB).toFixed(DECIMALS)} kB. Other sites, gzip: ${(outsideGzip / BYTES_PER_KB).toFixed(DECIMALS)} kB.`);
    await phones(page);
    await arrows(page, run, board);
    await load(page, url);
    await keyboard(page, board);
    const frameCount = run.events.filter(event => event.event === "step_started").length;
    await textPlacement(page, url, frameCount, board);
    await motion(page, url, frameCount);
    await frameRate(page, url);
    insist(!errors.length, `Page errors: ${errors.join("; ")}.`);
  } finally {await page.close();}
}

/**
 * Measure every folder under prototypes/ that has an index.html. A failure in one prototype is
 * printed, the others still run, and the exit code becomes 1.
 */
async function main() {
  const folders = (await readdir(path.join(ROOT, "prototypes"), {withFileTypes: true})).filter(entry => entry.isDirectory()).map(entry => entry.name).sort();
  const pages = [];
  for (const folder of folders) {
    try {await stat(path.join(ROOT, "prototypes", folder, "index.html")); pages.push(folder);} catch { /* A directory with no page isn't a prototype. */ }
  }
  insist(pages.length, "Prototypes found: none. Add an index.html before measuring.");
  const run = JSON.parse(await readFile(path.join(ROOT, "prototypes/sample-run.json")));
  const board = JSON.parse(await readFile(path.join(ROOT, "prototypes/storyboard.json")));
  const {server, base} = await serve();
  let browser;
  try {
    browser = await puppeteer.launch({headless: true, args: ["--no-sandbox"]});
    console.log("Chrome launch: headless, graphics enabled. Arguments: --no-sandbox.");
    await graphics(browser);
    for (const folder of pages) {
      try {await measure(browser, base, folder, run, board);}
      catch (error) {console.error(`${folder}: ${error.message}`); process.exitCode = 1;}
    }
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
}

main().catch(error => {console.error(error.message); process.exitCode = 1;});
