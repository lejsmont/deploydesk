/**
 * The loop's picture: reads the steps and arrows from the page, draws the arrows over the
 * steps, puts a tag beside an arrow where one fits, and shows each state.
 *
 * The steps are HTML that the stylesheet places. This module measures where each step
 * landed, and draws every arrow from there. So when the loop's width changes, the arrows
 * are drawn again.
 */
import {setText} from "./text.js";

const SVG_SPACE = "http://www.w3.org/2000/svg";
// How a path that the picture leaves out is shown, when it travels another arrow's line:
// "arrow check-decline" names that arrow.
const ON_ANOTHER_ARROW = /^arrow (\S+)$/;
// The order arrows are painted in: a later one lies on top.
const PAINT_ORDER = {waiting: 0, taken: 1, current: 2};

/** Makes an SVG element with the given attributes. */
function svg(name, attributes = {}) {
  const element = document.createElementNS(SVG_SPACE, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  return element;
}

function oneLine(text) {
  return text.replace(/\s+/g, " ").trim();
}

/**
 * Takes the loop's element, and returns what the page's HTML says the loop holds:
 * - `steps`: a Map from each step's id to {id, kind, name, does, element, link, deepDive}.
 *   `deepDive` is the address of the step's deep dive, as the page's HTML gives it. The
 *   player later adds the question and the step on screen to the link's own address;
 * - `arrows`: a Map from each arrow's id to {id, from, to, label, leftOut, takenWhen,
 *   drawnOn, element}. `drawnOn` is the id of the arrow whose line shows this one: its own
 *   id, or another arrow's for a left-out path that travels that arrow's line.
 */
export function readLoop(loop) {
  const steps = new Map(), arrows = new Map();
  for (const element of loop.querySelectorAll("[data-step]")) {
    steps.set(element.dataset.step, {
      id: element.dataset.step,
      kind: element.dataset.kind,
      name: oneLine(element.querySelector(".step-name").textContent),
      does: oneLine(element.querySelector(".step-does").textContent),
      element,
      link: element.querySelector("a"),
      deepDive: element.querySelector("a").getAttribute("href"),
    });
  }
  for (const element of loop.querySelectorAll("[data-arrow]")) {
    const id = element.dataset.arrow;
    arrows.set(id, {
      id,
      from: element.dataset.from,
      to: element.dataset.to,
      label: element.dataset.label ?? "",
      leftOut: element.hasAttribute("data-left-out"),
      takenWhen: element.dataset.takenWhen ?? "",
      drawnOn: ON_ANOTHER_ARROW.exec(element.dataset.shownAs ?? "")?.[1] ?? id,
      element,
    });
  }
  return {steps, arrows};
}

/**
 * Takes each step's box and the loop's sizes, and returns a function from an arrow to the
 * corners of its line, as [x, y] points. The function throws an Error for an arrow that
 * has no route here, so a new arrow in the page can't be left undrawn without notice.
 *
 * `boxes` maps a step's id to {left, right, top, bottom, cx, cy}. `u` is the font size of
 * a step's name, and every offset is a share of it. `rightLane` is where a line can run
 * down the loop's right side, outside the steps.
 *
 * why: every arrow has its own bends, as in the prototype the person chose. When arrows
 * shared a line, a reader couldn't tell which branch the evidence came back along.
 */
function routesFor(boxes, u, rightLane) {
  const b = boxes;
  const top = (id, dx = 0) => [b[id].cx + dx, b[id].top];
  const bottom = (id, dx = 0) => [b[id].cx + dx, b[id].bottom];
  const left = (id, dy = 0) => [b[id].left, b[id].cy + dy];
  const right = (id, dy = 0) => [b[id].right, b[id].cy + dy];
  const row = (...ids) => ({
    top: Math.min(...ids.map(id => b[id].top)),
    bottom: Math.max(...ids.map(id => b[id].bottom)),
  });
  const rows = [row("read", "ticket"), row("account", "plan", "search"), row("draft"), row("decline", "check", "handoff")];
  // A lane is a height between two rows where a line can run sideways. `share` is how far
  // down the space between the rows it lies.
  const lane = (upper, share) => rows[upper].bottom + (rows[upper + 1].top - rows[upper].bottom) * share;
  // why: two lanes in one space keep the lines of two paths apart. The first space holds
  // the line from "Read the question" to a handoff above the line that returns to "Plan
  // the next step".
  const high12 = lane(0, 0.32), low12 = lane(0, 0.62);
  const high23 = lane(1, 0.38), low23 = lane(1, 0.62);
  // The lanes just above the row of "Check the result", measured up from that row.
  const checkOut = rows[3].top - u * 1.5, checkIn = rows[3].top - u * 1.2, high34 = rows[3].top - u * 2.4;
  // The room between the middle and right columns, where a line can run up or down.
  const channel = (b.plan.right + b.search.left) / 2;
  // A step in the first row sits left of the middle column on a narrow screen. Then its
  // arrow down to "Plan the next step" bends along a lane.
  const readToPlan = Math.abs(b.read.cx - b.plan.cx) < 1
    ? [bottom("read"), [b.read.cx, b.plan.top]]
    : [bottom("read"), [b.read.cx, low12], [b.plan.cx, low12], top("plan")];
  const readToHandoff = [bottom("read", u * 1.2), [b.read.cx + u * 1.2, high12], [channel, high12],
    [channel, high34], [b.handoff.cx, high34], top("handoff")];
  const routes = {
    "read-plan": readToPlan,
    "read-ticket": [right("read"), [b.ticket.left, b.read.cy]],
    // why: the two arrows between a pair of steps leave and arrive at different heights, so
    // the two directions never share a line.
    "plan-account": [left("plan", -u * 0.8), [b.account.right, b.plan.cy - u * 0.8]],
    "account-plan": [[b.account.right, b.plan.cy + u * 0.8], left("plan", u * 0.8)],
    "plan-search": [right("plan", -u * 0.8), [b.search.left, b.plan.cy - u * 0.8]],
    "search-plan": [[b.search.left, b.plan.cy + u * 0.8], right("plan", u * 0.8)],
    "plan-draft": [bottom("plan"), [b.plan.cx, b.draft.top]],
    "draft-check": [bottom("draft"), [b.draft.cx, b.check.top]],
    "check-review": [bottom("check"), [b.check.cx, b.review.top]],
    "review-answer": [bottom("review"), [b.review.cx, b.answer.top]],
    "check-decline": [left("check", u * 0.6), [b.decline.right, b.check.cy + u * 0.6]],
    "check-handoff": [right("check", u * 0.6), [b.handoff.left, b.check.cy + u * 0.6]],
    "account-check": [bottom("account"), [b.account.cx, checkIn], [b.check.cx - u * 1.8, checkIn], top("check", -u * 1.8)],
    "review-decline": [left("review"), [b.decline.cx, b.review.cy], bottom("decline")],
    "check-plan": [top("check", u * 1.8), [b.check.cx + u * 1.8, checkOut], [rightLane, checkOut],
      [rightLane, low12], [b.plan.cx + u * 1.8, low12], top("plan", u * 1.8)],
    // The paths the picture leaves out.
    "review-asks-revision": [right("review"), [channel, b.review.cy], [channel, b.draft.cy], right("draft")],
    "review-asks-evidence": [right("review"), [channel, b.review.cy], [channel, low12],
      [b.plan.cx + u * 1.8, low12], top("plan", u * 1.8)],
    // why: the one repair leaves "Check the result" and comes straight back, so it is a
    // small loop under that step, left of the arrow to answer review.
    "check-repair": [bottom("check", -u * 0.8), [b.check.cx - u * 0.8, b.check.bottom + u * 1.3],
      [b.check.cx - u * 2, b.check.bottom + u * 1.3], bottom("check", -u * 2)],
    "fourth-look-up": [bottom("plan", u * 1.8), [b.plan.cx + u * 1.8, high23], [b.handoff.cx, high23], top("handoff")],
    "empty-search": [bottom("search", -u * 1.2), [b.search.cx - u * 1.2, low23],
      [b.decline.cx - u * 1.2, low23], top("decline", -u * 1.2)],
    "blank-question": readToHandoff,
    "tool-it-lacks": readToHandoff,
    "encoded-change": readToHandoff,
  };
  return arrow => {
    const points = routes[arrow.id];
    if (!points) throw new Error(`The loop has no line for the arrow ${arrow.id}.`);
    return points;
  };
}

/**
 * Takes a line's corners, and returns them with every bend replaced by two points, each
 * `size` px back along its line, so a straight cut joins them at 45°. A bend between two
 * short lines is cut by at most half of the shorter one, so two cuts never overlap. A corner
 * that lies on the corner before it is left out.
 */
function cutBends(points, size) {
  const result = [points[0]];
  for (let i = 1; i < points.length - 1; i += 1) {
    const before = points[i - 1], corner = points[i], after = points[i + 1];
    const into = Math.hypot(corner[0] - before[0], corner[1] - before[1]);
    const out = Math.hypot(after[0] - corner[0], after[1] - corner[1]);
    // why: two corners at the same place make no bend, and would divide by zero below.
    if (!into || !out) continue;
    const cut = Math.min(size, into / 2, out / 2);
    result.push(
      [corner[0] - (corner[0] - before[0]) / into * cut, corner[1] - (corner[1] - before[1]) / into * cut],
      [corner[0] + (after[0] - corner[0]) / out * cut, corner[1] + (after[1] - corner[1]) / out * cut],
    );
  }
  return [...result, points.at(-1)];
}

function lengthOf(points) {
  return points.slice(1).reduce((sum, point, i) => sum + Math.hypot(point[0] - points[i][0], point[1] - points[i][1]), 0);
}

/**
 * Takes a line and half the width of its head. Returns {head, line}: the head's three
 * corners at the line's end, and the line cut short so that it ends inside the head.
 */
function headOf(points, size) {
  const end = points.at(-1), before = points.at(-2);
  const distance = Math.hypot(end[0] - before[0], end[1] - before[1]) || 1;
  const dx = (end[0] - before[0]) / distance, dy = (end[1] - before[1]) / distance;
  const head = [end,
    [end[0] - dx * size * 2 + dy * size, end[1] - dy * size * 2 - dx * size],
    [end[0] - dx * size * 2 - dy * size, end[1] - dy * size * 2 + dx * size]];
  // why: a thick line that ran to the tip would show on both sides of the head's point.
  const back = Math.min(size * 1.6, distance);
  return {head, line: [...points.slice(0, -1), [end[0] - dx * back, end[1] - dy * back]]};
}

const fixed = number => number.toFixed(2);
const pathOf = points => points.map(([x, y], index) => `${index ? "L" : "M"}${fixed(x)},${fixed(y)}`).join(" ");

/**
 * Draws the loop's arrows, and keeps them drawn as the loop's width changes.
 *
 * `loop` is the element that holds the steps and the arrows' layer, and `board` is what
 * `readLoop` returned for it. Returns {tag, clearTags, draw, show}:
 * - `tag(arrowId, words)` makes a tag for one arrow the question takes, and returns a key
 *   for it. `words` may come from a data file, and show as text;
 * - `clearTags()` takes every tag off the picture, before another question's tags are made;
 * - `draw()` measures the steps again, gives every arrow its line, and places each tag
 *   beside its arrow if it fits there, clear of every step. Call it after adding tags;
 * - `show({steps, arrows, tag, current})` shows a state. `steps` maps each step's id to
 *   "waiting", "running", "done" or "skipped". `arrows` maps an arrow's id to "taken" or
 *   "current", and every other arrow is waiting. `tag` is the key of the tag to show, or
 *   null. `current` is the id of the step on screen, or null.
 *
 * Throws an Error when the page holds an arrow that this module has no line for.
 */
export function drawLoop(loop, board) {
  const layer = loop.querySelector("svg");
  const drawn = [...board.arrows.values()].filter(arrow => arrow.drawnOn === arrow.id);
  const tags = [];
  for (const arrow of drawn) {
    // why: the current arrow takes the colour of the step it leads to.
    arrow.element.dataset.kind = board.steps.get(arrow.to).kind;
    arrow.element.dataset.state = "waiting";
    arrow.parts = {
      casing: svg("path", {class: "arrow-casing"}),
      line: svg("path", {class: "arrow-line"}),
      core: svg("path", {class: "arrow-core"}),
      head: svg("polygon", {class: "arrow-head"}),
    };
    arrow.element.replaceChildren(...Object.values(arrow.parts));
  }

  /** Measure where each step landed, then give every arrow its line and every tag its place. */
  function draw() {
    const frame = layer.getBoundingClientRect();
    // why: a hidden loop measures 0 px wide. Keep the last drawing until it has a width.
    if (frame.width <= 0) return;
    const boxes = {};
    for (const step of board.steps.values()) {
      // why: the step's list item is measured, not its link. The link of the running step
      // rises and falls, and would give a different place from one moment to the next.
      const box = step.element.getBoundingClientRect();
      const left = box.left - frame.left, top = box.top - frame.top;
      boxes[step.id] = {left, top, right: left + box.width, bottom: top + box.height,
        cx: left + box.width / 2, cy: top + box.height / 2};
    }
    const u = parseFloat(getComputedStyle(board.steps.values().next().value.element).fontSize);
    const rightLane = frame.width - parseFloat(getComputedStyle(loop).paddingRight) / 2;
    const route = routesFor(boxes, u, rightLane);
    for (const arrow of drawn) {
      const corners = cutBends(route(arrow), u * 0.9);
      // why: on a phone, the arrow between two steps in a row is about 2 u long, and the
      // larger head would take most of it. So an arrow under 3 u gets the smaller head. Look at the loop at 320 px again after changing any of the three.
      const {head, line} = headOf(corners, lengthOf(corners) < u * 3 ? u / 3 : u / 2.4);
      const d = pathOf(line);
      for (const part of ["casing", "line", "core"]) arrow.parts[part].setAttribute("d", d);
      arrow.parts.head.setAttribute("points", head.map(point => point.map(fixed).join(",")).join(" "));
      arrow.corners = corners;
    }
    // The straight parts of every arrow that is always drawn, each as the box it covers.
    const lines = drawn.filter(arrow => !arrow.leftOut).map(arrow => ({
      arrow: arrow.id,
      parts: arrow.corners.slice(1).map((end, i) => ({
        left: Math.min(end[0], arrow.corners[i][0]), right: Math.max(end[0], arrow.corners[i][0]),
        top: Math.min(end[1], arrow.corners[i][1]), bottom: Math.max(end[1], arrow.corners[i][1]),
      })),
    }));
    for (const tag of tags) {
      const others = lines.filter(line => line.arrow !== tag.arrow).flatMap(line => line.parts);
      placeTag(tag, board.arrows.get(tag.arrow).corners, boxes, others, frame, u);
    }
  }

  /**
   * Put one tag beside its arrow, or leave it out when it fits nowhere.
   *
   * Tries the middle of the arrow's longest straight part, then a quarter and three
   * quarters along it, then its ends, on either side of the line. A place is used only if
   * the whole tag stays inside the loop and clear of every step. A place that also lies
   * clear of every other arrow's line is tried first.
   * why: the tag is placed by measuring it, never by the screen's width. The caption
   * under the loop always holds the same words, so a tag left out loses nothing.
   */
  function placeTag(tag, corners, boxes, others, frame, u) {
    const text = tag.text.getBBox();
    const width = text.width + u, height = text.height + u * 0.3;
    // The clear space a tag keeps from a step, and from its own arrow's line.
    const gap = u * 0.4, fromLine = u * 0.5;
    const parts = corners.slice(1)
      .map((end, i) => ({from: corners[i], to: end, length: Math.hypot(end[0] - corners[i][0], end[1] - corners[i][1])}))
      .sort((a, b) => b.length - a.length);
    const longest = parts[0];
    const sideways = Math.abs(longest.to[0] - longest.from[0]) >= Math.abs(longest.to[1] - longest.from[1]);
    const apart = (obstacles, margin) => ([x, y]) => obstacles.every(box => x + width + margin <= box.left
      || x - margin >= box.right || y + height + margin <= box.top || y - margin >= box.bottom);
    const inside = ([x, y]) => x >= gap && y >= gap && x + width <= frame.width - gap && y + height <= frame.height - gap;
    const clearOfSteps = apart(Object.values(boxes), gap), clearOfLines = apart(others, gap);
    const candidates = [0.5, 0.25, 0.75, 0, 1].flatMap(share => {
      const x = longest.from[0] + (longest.to[0] - longest.from[0]) * share;
      const y = longest.from[1] + (longest.to[1] - longest.from[1]) * share;
      return sideways
        ? [[x - width / 2, y - height - fromLine], [x - width / 2, y + fromLine]]
        : [[x + fromLine, y - height / 2], [x - width - fromLine, y - height / 2]];
    }).filter(candidate => inside(candidate) && clearOfSteps(candidate));
    const place = candidates.find(clearOfLines) ?? candidates[0] ?? null;
    tag.group.toggleAttribute("data-placed", Boolean(place));
    if (!place) return;
    for (const [name, value] of [["x", place[0]], ["y", place[1]], ["width", width], ["height", height], ["rx", height / 2]]) {
      tag.box.setAttribute(name, fixed(value));
    }
    tag.text.setAttribute("x", fixed(place[0] + width / 2));
    tag.text.setAttribute("y", fixed(place[1] + height / 2));
  }

  function tag(arrowId, words) {
    const group = svg("g", {class: "arrow-tag"}), box = svg("rect");
    const text = svg("text", {"text-anchor": "middle", "dominant-baseline": "central"});
    setText(text, words);
    group.append(box, text);
    layer.append(group);
    tags.push({arrow: board.arrows.get(arrowId).drawnOn, group, box, text});
    return tags.length - 1;
  }

  function clearTags() {
    for (const item of tags) item.group.remove();
    tags.length = 0;
  }

  function show(state) {
    for (const step of board.steps.values()) {
      const now = state.steps.get(step.id) ?? "waiting";
      step.element.dataset.state = now;
      // why: a screen reader that lands on the loop hears which step is on screen.
      if (now === "running" || now === "skipped" && state.current === step.id) step.link.setAttribute("aria-current", "step");
      else step.link.removeAttribute("aria-current");
    }
    for (const arrow of drawn) arrow.element.dataset.state = state.arrows.get(arrow.id) ?? "waiting";
    // why: SVG paints later elements on top. This order puts taken arrows over waiting
    // ones, the current arrow over both, and the tags over every arrow.
    const ordered = [...drawn].sort((a, b) => PAINT_ORDER[a.element.dataset.state] - PAINT_ORDER[b.element.dataset.state]);
    layer.append(...ordered.map(arrow => arrow.element), ...tags.map(item => item.group));
    tags.forEach((item, key) => item.group.toggleAttribute("data-current", key === state.tag));
  }

  draw();
  let queued = false;
  new ResizeObserver(() => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {queued = false; draw();});
  }).observe(loop);
  return {tag, clearTags, show, draw};
}
