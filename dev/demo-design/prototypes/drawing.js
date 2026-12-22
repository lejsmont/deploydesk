/**
 * The loop's shape, shared by the three prototypes, and the SVG drawing two of them use.
 *
 * geometry() places the 11 step boxes, and route() gives each arrow its own path. drawSVG()
 * draws both for the flat and isometric prototypes; the WebGL one has its own renderer.
 * fitFace() and placeArrowTag() keep names and tags readable in all three.
 */
import {refresh} from "./player.js";

// why: The rows follow the README's diagram, with Plan as the hub that the look-up and the
// search leave from and return to. A phone gets its own table, so that three boxes in a row
// still hold 14 px names. Each entry is [column, row, width]:
// - column: the box's centre as a share of the loop's width; 0 and 1 put the box against the
//   left or right edge;
// - row: 0 is the top row;
// - width: a share of the loop's width when under 1, otherwise a number of label sizes.
const WIDE = {
  read: [.5, 0, .24], ticket: [.84, 0, .30],
  plan: [.5, 1, .25], account: [.16, 1, .25], search: [.84, 1, .25],
  draft: [.5, 2, .25], check: [.5, 3, .25], decline: [.16, 3, .25], handoff: [.84, 3, .25],
  review: [.5, 4, .30], answer: [.5, 5, .56],
};
const NARROW = {
  read: [0, 0, 6.5], ticket: [1, 0, 9.8],
  plan: [.5, 1, 4], account: [0, 1, 4.43], search: [1, 1, 4.43],
  draft: [.5, 2, .44], check: [.5, 3, 4], decline: [0, 3, 4.43], handoff: [1, 3, 4.43],
  review: [.5, 4, .46], answer: [.5, 5, .82],
};

/**
 * Return a length token, such as --s2, in CSS pixels.
 * A probe element resolves rem and calc(), which getPropertyValue returns as written.
 */
export function length(name) {
  const probe = document.createElement("i");
  probe.style.cssText = `position:absolute;visibility:hidden;width:var(${name});height:0;`;
  document.body.append(probe);
  const value = parseFloat(getComputedStyle(probe).width);
  probe.remove();
  return value;
}

/**
 * Place the 11 step boxes for a loop `width` CSS pixels wide, before any projection.
 *
 * Each box is as tall as its wrapped name needs, the rows are spaced to leave room for the
 * arrows, and the loop's height follows the rows. Returns {boxes, width, height,
 * contentHeight, label, gap, inset, narrow, room}. Its lengths and positions are in CSS pixels.
 */
export function geometry(board, width) {
  // why: At 40 label sizes (560 px), the wide table left the arrow from Read to the ticket
  // request with under 28 px of visible line. 50 (700 px) clears that, but wasn't searched
  // for. Before changing it, look at the loop at the new width and run make
  // demo-prototype-measure.
  const label = length("--label-size"), narrow = width < label * 50;
  const table = narrow ? NARROW : WIDE;
  // why: On a phone, 49.9 px was the smallest row gap that passed, tried in tenth-pixel steps.
  // At 49.8 px, an isometric arrow showed less than 28 px of line. It was measured with 14 px
  // names, the block sides and the running box's rise; measure again after changing any of
  // those. The wide gap, 4.5 label sizes, was chosen.
  const room = narrow ? label * (49.9 / 14) : label * 4.5;
  const inset = label / 2, allowance = narrow ? .94 : .8;
  // why: Isometric and WebGL tilt each box, so its top face looks smaller than the box. To set a
  // box's height, its name is wrapped to 80% of its width (94% on a phone, where the tilt is
  // smaller), less half a label size of padding. fitFace() chooses the final wrap once tilted.
  const boxes = board.step.map(step => {
    const [column, row, share] = table[step.id], w = share < 1 ? width * share : label * share;
    const nameLines = lines(step.name, w * allowance - label / 2, label).length;
    const off = step.id === "review" ? label * 1.3 + length("--border-thin") * 2 + label / 7 : 0;
    const h = (nameLines * label * 1.3 + label * 1.2 + off + (narrow ? 0 : w * .035)) / (narrow ? .90 : allowance);
    const cx = column === 0 ? inset + w / 2 : column === 1 ? width - inset - w / 2 : width * column;
    return {...step, row, x: cx - w / 2, y: 0, width: w, height: h};
  });
  let bottom = label;
  for (let row = 0; row <= Math.max(...boxes.map(box => box.row)); row++) {
    const members = boxes.filter(box => box.row === row), height = Math.max(...members.map(box => box.height));
    for (const box of members) box.y = bottom + (height - box.height) / 2;
    bottom += height + room;
  }
  return {boxes, width, height: bottom - room + label, contentHeight: bottom - room + label, label, gap: length("--s2"), inset, narrow, room};
}

/**
 * Return {points}: one storyboard arrow's path through the layout, as [x, y] points before any
 * projection.
 *
 * The arrows from Plan to the look-up or the search, and back, leave and enter each box at
 * different heights, so the two directions never share a line. A storyboard arrow with no path
 * below stops the drawing.
 */
export function route(arrow, layout) {
  const box = Object.fromEntries(layout.boxes.map(item => [item.id, item]));
  const u = layout.label, left = u * .45, right = layout.width - left;
  const port = (id, side, offset = 0) => {
    const b = box[id];
    if (side === "top" || side === "bottom") return [b.x + b.width / 2 + offset, b.y + (side === "bottom" ? b.height : 0)];
    return [b.x + (side === "right" ? b.width : 0), b.y + b.height / 2 + offset];
  };
  const read = port("read", "bottom"), plan = port("plan", "top");
  const hubLane = (Math.max(read[1], port("ticket", "bottom")[1]) + plan[1]) / 2;
  const readLane = hubLane, workLane = (port("account", "bottom")[1] + box.draft.y) / 2;
  const readHandoff = port("read", "bottom", u * 1.6);
  const planDecline = port("plan", "bottom", -u * 1.2);
  const handoff = port("handoff", "top"), decline = port("decline", "top");
  const handoffLane = (port("draft", "bottom")[1] + handoff[1]) / 2;
  const readHandoffLane = readLane - u * 1.25;
  // why: Every arrow has its own bends. When arrows shared a lane, a reader couldn't tell which
  // branch the evidence came back along.
  const paths = {
    "read-plan": [read, [read[0], readLane], [plan[0], readLane], plan],
    "read-ticket": [port("read", "right"), port("ticket", "left")],
    "read-handoff": [readHandoff, [readHandoff[0], readHandoffLane], [right, readHandoffLane], [right, handoffLane], [handoff[0], handoffLane], handoff],
    "plan-account": [port("plan", "left", -u * .8), port("account", "right", -u * .8)],
    "account-plan": [port("account", "right", u * .8), port("plan", "left", u * .8)],
    "plan-search": [port("plan", "right", -u * .8), port("search", "left", -u * .8)],
    "search-plan": [port("search", "left", u * .8), port("plan", "right", u * .8)],
    "plan-draft": [port("plan", "bottom"), port("draft", "top")],
    "plan-decline": [planDecline, [planDecline[0], workLane], [decline[0], workLane], decline],
    "draft-check": [port("draft", "bottom"), port("check", "top")],
    "check-review": [port("check", "bottom"), port("review", "top")],
    "review-answer": [port("review", "bottom"), port("answer", "top")],
    "check-decline": [port("check", "left", u * .6), port("decline", "right", u * .6)],
    "review-decline": [port("review", "left", u * .6), [left, port("review", "left", u * .6)[1]], [left, box.decline.y + box.decline.height + u * 1.5], [port("decline", "bottom")[0], box.decline.y + box.decline.height + u * 1.5], port("decline", "bottom")],
  };
  const points = paths[arrow.id].filter((point, index, all) => !index || point.some((value, axis) => value !== all[index - 1][axis]));
  return {points};
}

/** Create an SVG element without interpreting its text as markup. */
export function svg(name, attributes = {}, text) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

let textContext, textFamily, textWeight;
function textWidth(text, size) {
  if (!textContext) {
    textContext = document.createElement("canvas").getContext("2d");
    const style = getComputedStyle(document.documentElement);
    textFamily = style.getPropertyValue("--font-label"); textWeight = style.getPropertyValue("--label-weight");
  }
  textContext.font = `${textWeight} ${size}px ${textFamily}`;
  return textContext.measureText(text).width;
}

/**
 * Return `text` wrapped into lines no wider than `width` CSS pixels, at `font` px.
 * A word wider than `width` still gets a line of its own, so callers check the result.
 */
export function lines(text, width, font) {
  const result = [""];
  for (const word of text.split(" ")) {
    const last = result.length - 1, proposed = `${result[last]} ${word}`.trim();
    if (result[last] && textWidth(proposed, font) > width) result.push(word);
    else result[last] = proposed;
  }
  return result;
}

/**
 * Return the 3 corners of the arrowhead at a route's end, pointing along its last segment.
 * `size` is half the head's width.
 */
export function arrowhead(points, size) {
  const end = points.at(-1), before = points.at(-2);
  const distance = Math.hypot(end[0] - before[0], end[1] - before[1]) || 1;
  const dx = (end[0] - before[0]) / distance, dy = (end[1] - before[1]) / distance;
  return [end, [end[0] - dx * size * 2 + dy * size, end[1] - dy * size * 2 - dx * size], [end[0] - dx * size * 2 - dy * size, end[1] - dy * size * 2 + dx * size]];
}

/**
 * Return a closed SVG path through `points`, with each corner moved up to `rough` px so the
 * outline looks drawn by hand. The offsets are fixed, not random, so the outline never shifts
 * between redraws or under reduced motion.
 */
export function outline(points, rough = 0) {
  return points.map(([x, y], index) => `${index ? "L" : "M"}${x + (index % 2 ? rough : -rough)},${y + (index % 3 ? -rough : rough)}`).join(" ") + " Z";
}

const faceFits = new Map(), tagPositions = new WeakMap();

/**
 * Find where a step's name fits on its top face: upright, inside the face, below the stripe.
 *
 * `polygon` is the face and `stripe` the stripe's outline, as drawn. `label` is the font size;
 * the text keeps a quarter of it clear of each edge. `reserveOff` leaves a line for the "off"
 * tag. Tries the widest wrap first. Returns {x, y, width, height, lineHeight, wrapped}, or null
 * when no wrap fits.
 */
export function fitFace(polygon, stripe, name, label, reserveOff = false) {
  // why: WebGL calls this every frame while the camera eases and the running box rises and
  // falls. Each name keeps its last fit, and reuses it while the font size, the "off" space and
  // the face's and stripe's shapes stay the same to a quarter pixel, wherever the face moves.
  const origin = polygon[0];
  const key = [label, reserveOff, ...polygon.flatMap(p => [Math.round((p[0] - origin[0]) * 4), Math.round((p[1] - origin[1]) * 4)]), ...stripe.flatMap(p => [Math.round((p[0] - origin[0]) * 4), Math.round((p[1] - origin[1]) * 4)])].join(",");
  const cached = faceFits.get(name);
  if (cached?.key === key) return {...cached.fit, x: cached.fit.x + origin[0], y: cached.fit.y + origin[1]};
  const constraints = [];
  const centre = polygon.reduce((sum, p) => [sum[0] + p[0] / polygon.length, sum[1] + p[1] / polygon.length], [0, 0]);
  function edge(a, b, inside, margin) {
    let nx = a[1] - b[1], ny = b[0] - a[0];
    if (nx * (inside[0] - a[0]) + ny * (inside[1] - a[1]) < 0) {nx *= -1; ny *= -1;}
    const norm = Math.hypot(nx, ny); nx /= norm; ny /= norm;
    constraints.push([nx, ny, nx * a[0] + ny * a[1] + margin]);
  }
  for (let i = 0; i < polygon.length; i++) edge(polygon[i], polygon[(i + 1) % polygon.length], centre, label / 4);
  edge(stripe[3], stripe[2], polygon[2], label / 7);
  const xs = polygon.map(p => p[0]), ys = polygon.map(p => p[1]);
  const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
  const lineHeight = label * 1.3, offHeight = reserveOff ? lineHeight + length("--border-thin") * 2 + label / 7 : 0;
  // why: A wrap changes only where a run of words ends, so trying the exact width of every run
  // finds every possible wrap. Stepping through whole pixels could miss one.
  const words = name.split(" "), widths = new Set([maxX - minX]);
  const chipWidth = reserveOff ? textWidth("off", label) + length("--s-5") * 2 + length("--border-thin") * 2 : 0;
  const minimumWidth = Math.max(chipWidth, ...words.map(word => textWidth(word, label)));
  widths.add(minimumWidth + 1 / 64);
  for (let start = 0; start < words.length; start++) for (let end = start + 1; end <= words.length; end++) widths.add(textWidth(words.slice(start, end).join(" "), label) + 1 / 64);
  for (const width of [...widths].filter(w => w <= maxX - minX && w >= minimumWidth).sort((a, b) => b - a)) {
    const wrapped = lines(name, width, label);
    if (wrapped.some(line => textWidth(line, label) > width)) continue;
    const height = wrapped.length * lineHeight + offHeight;
    let feasible = [[minX, minY], [maxX, minY], [maxX, maxY], [minX, maxY]];
    // why: All four corners of the text must stay inside every edge of the face, so each edge
    // rules out some places for the text's centre. Cutting by every edge leaves those that fit.
    for (const [nx, ny, c] of constraints) {
      const limit = c + Math.abs(nx) * width / 2 + Math.abs(ny) * height / 2;
      const clipped = [];
      for (let i = 0; i < feasible.length; i++) {
        const a = feasible[i], b = feasible[(i + 1) % feasible.length];
        const da = nx * a[0] + ny * a[1] - limit, db = nx * b[0] + ny * b[1] - limit;
        if (da >= 0) clipped.push(a);
        if ((da >= 0) !== (db >= 0)) {const t = da / (da - db); clipped.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]);}
      }
      feasible = clipped;
    }
    if (feasible.length) {
      const x = feasible.reduce((sum, p) => sum + p[0] / feasible.length, 0), y = feasible.reduce((sum, p) => sum + p[1] / feasible.length, 0);
      const fit = {x: x - width / 2, y: y - height / 2, width, height, lineHeight, wrapped};
      faceFits.set(name, {key, fit: {...fit, x: fit.x - origin[0], y: fit.y - origin[1]}});
      return fit;
    }
  }
  return null;
}

/** Return the convex hull of `points`: the space a tilted box covers, top and base together. */
function convexFace(points) {
  const sorted = points.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]), cross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const lower = [], upper = [];
  for (const p of sorted) {while (lower.length > 1 && cross(lower.at(-2), lower.at(-1), p) <= 0) lower.pop(); lower.push(p);}
  for (const p of sorted.slice().reverse()) {while (upper.length > 1 && cross(upper.at(-2), upper.at(-1), p) <= 0) upper.pop(); upper.push(p);}
  return lower.slice(0, -1).concat(upper.slice(0, -1));
}

/**
 * Show the current arrow's tag beside the arrow, or leave it only in the caption below the loop.
 *
 * Tries the middle of the arrow's longest segment, then a quarter and three quarters along,
 * then its ends, on either side of the line. A spot is used only if the tag stays inside the
 * loop, at least --s-4 from every box and within --s2 of the line. Sets data-tag-placement to
 * "arrow" or "caption". With `arrow` null, hides every tag.
 */
export function placeArrowTag(arrow, container) {
  if (container.activeTagArrow !== arrow) {
    for (const old of container.querySelectorAll("[data-arrow]")) if (old !== arrow) {
      old.querySelector(".arrow-tag").style.display = "none";
      const foreign = old.querySelector("foreignObject"); if (foreign) foreign.style.display = "none";
    }
    container.activeTagArrow = arrow;
  }
  if (!arrow) return;
  const tag = arrow.querySelector(".arrow-tag"), foreign = tag.closest("foreignObject");
  const key = [tag.textContent, container.clientWidth, ...arrow.routePoints.flatMap(p => p.map(v => Math.round(v * 4))), ...[...container.querySelectorAll("[data-step]")].map(e => e.dataset.state)].join(",");
  if (tagPositions.get(arrow) === key) {
    tag.style.display = arrow.dataset.tagPlacement === "arrow" ? "block" : "none";
    if (foreign) foreign.style.display = arrow.dataset.tagPlacement === "arrow" ? "block" : "none";
    return;
  }
  tagPositions.set(arrow, key);
  const loop = container.getBoundingClientRect(), gap = length("--s-4"), lineGap = length("--border-thin") * 2, reach = length("--s2");
  if (foreign) {foreign.style.display = "block"; foreign.setAttribute("width", loop.width); foreign.setAttribute("height", loop.height);}
  tag.style.display = "block"; tag.style.width = "max-content"; tag.style.maxWidth = `${loop.width - gap * 2}px`;
  const measured = tag.getBoundingClientRect(), w = measured.width, h = measured.height;
  const points = arrow.routePoints.map(point => {
    const p = arrow instanceof SVGElement ? new DOMPoint(...point).matrixTransform(arrow.getScreenCTM()) : {x: loop.left + point[0], y: loop.top + point[1]};
    return [p.x - loop.left, p.y - loop.top];
  });
  const segments = points.slice(1).map((end, i) => ({from: points[i], to: end, length: Math.hypot(end[0] - points[i][0], end[1] - points[i][1])})).sort((a, b) => b.length - a.length);
  const longest = segments[0];
  const faces = [...container.querySelectorAll("[data-step]")].map(step => convexFace((step.dataset.state === "running" ? step.stepFaceEnvelope ?? step.stepFacePoints ?? step.paperPolygon : step.stepFacePoints ?? step.paperPolygon).map(point => {
    const owner = step.dataset.state === "running" ? step.envelopeOwner ?? step.paperOwner ?? step : step.paperOwner ?? step;
    const p = owner instanceof SVGElement ? new DOMPoint(...point).matrixTransform(owner.getScreenCTM()) : {x: loop.left + point[0], y: loop.top + point[1]};
    return [p.x - loop.left, p.y - loop.top];
  })));
  function apart(a, b) {
    return [a, b].some(poly => poly.some((p, i) => {
      const q = poly[(i + 1) % poly.length], nx = p[1] - q[1], ny = q[0] - p[0], norm = Math.hypot(nx, ny);
      const aa = a.map(v => v[0] * nx + v[1] * ny), bb = b.map(v => v[0] * nx + v[1] * ny);
      return Math.max(...aa) + gap * norm <= Math.min(...bb) || Math.max(...bb) + gap * norm <= Math.min(...aa);
    }));
  }
  const clear = (x, y) => x >= gap && y >= gap && x + w <= loop.width - gap && y + h <= loop.height - gap && faces.every(face => apart([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], face));
  let chosen;
  for (const fraction of [.5, .25, .75, 0, 1]) {
    const x = longest.from[0] + (longest.to[0] - longest.from[0]) * fraction, y = longest.from[1] + (longest.to[1] - longest.from[1]) * fraction;
    // why: The tag sits beside the line, never on it, so the flowing dashes stay visible.
    const horizontal = Math.abs(longest.to[0] - longest.from[0]) >= Math.abs(longest.to[1] - longest.from[1]);
    const candidates = horizontal ? [[x - w / 2, y - h - lineGap], [x - w / 2, y + lineGap]] : [[x - w - lineGap, y - h / 2], [x + lineGap, y - h / 2]];
    chosen = candidates.find(([left, top]) => clear(left, top) && Math.hypot(Math.max(left - x, 0, x - left - w), Math.max(top - y, 0, y - top - h)) <= reach);
    if (chosen) break;
  }
  arrow.dataset.tagPlacement = chosen ? "arrow" : "caption";
  if (chosen) {
    if (foreign) {foreign.setAttribute("x", chosen[0]); foreign.setAttribute("y", chosen[1]); foreign.setAttribute("width", w); foreign.setAttribute("height", h);}
    else Object.assign(tag.style, {left: `${chosen[0]}px`, top: `${chosen[1]}px`});
  } else if (foreign) foreign.style.display = "none";
  else tag.style.display = "none";
}

/**
 * Draw the loop in SVG inside #loop, and draw it again whenever the loop's width changes.
 *
 * Without `projectionFactory`, the loop is flat. With it, projectionFactory(layout) returns
 * {point(x, y, z), depth, height}, which turns each box into a block. Each step is a link to its
 * placeholder deep dive. Throws when a name can't fit its face.
 */
export async function drawSVG(board, projectionFactory = null) {
  const container = document.querySelector("#loop");
  await document.fonts.ready;
  const draw = () => {
    const width = container.getBoundingClientRect().width;
    // why: A hidden loop measures 0 px wide. Keep the last drawing until it has a width again.
    if (width <= 0) return;
    const layout = geometry(board, width);
    const projected = projectionFactory ? projectionFactory(layout) : {point: (x, y) => [x, y], depth: 0};
    const p = projected.point, depth = projected.depth;
    const picture = svg("svg", {viewBox: `0 0 ${layout.width} ${projected.height ?? layout.height}`, height: projected.height ?? layout.height, role: "group", "aria-label": projectionFactory ? "The loop on an isometric paper plane" : "The loop as drawn ink on paper"});
    const routes = svg("g", {class: "routes"});
    for (const arrow of board.arrow) {
      const original = route(arrow, layout).points;
      const points = original.map(([x, y]) => p(x, y, 0));
      const group = svg("g", {"data-arrow": arrow.id, "data-state": "waiting", class: "edge"});
      group.routePoints = points;
      group.append(svg("title", {}, arrow.label || "The draft reaches the check"));
      const d = points.map((point, index) => `${index ? "L" : "M"}${point}`).join(" ");
      group.append(svg("path", {d, class: "ink"}), svg("path", {d, class: "route"}));
      group.arrowHeadPoints = arrowhead(points, layout.label / 3);
      group.append(svg("polygon", {points: group.arrowHeadPoints.map(point => point.join(",")).join(" ")}));
      const tag = svg("foreignObject", {x: 0, y: 0, width: layout.width, height: layout.height, class: "tag-box"});
      const text = document.createElement("div"); text.className = "arrow-tag"; tag.append(text); group.append(tag);
      routes.append(group);
    }
    picture.append(routes);
    for (const box of layout.boxes) {
      const link = svg("a", {href: `../../wireframes/deep-dive.html?step=${box.id}`, tabindex: "0", class: "node", "data-step": box.id, "data-kind": box.kind, "data-state": "waiting", "aria-label": box.name});
      const body = svg("g", {class: "node-body"});
      const corners = [[box.x, box.y], [box.x + box.width, box.y], [box.x + box.width, box.y + box.height], [box.x, box.y + box.height]];
      const top = corners.map(([x, y]) => p(x, y, depth));
      const base = corners.map(([x, y]) => p(x, y, 0));
      const shadow = top.map(([x, y]) => [x + length("--border-thin") * 2, y + length("--border-thin") * 2.5]);
      body.append(svg("path", {d: outline(shadow, .5), class: "node-shadow"}));
      if (depth) {
        body.append(svg("path", {d: outline([top[1], base[1], base[2], top[2]]), class: "side"}));
        body.append(svg("path", {d: outline([top[2], base[2], base[3], top[3]]), class: "side front-side"}));
      }
      const d = outline(top, length("--border-thin") * .4);
      body.append(svg("path", {d, class: "ink-edge"}), svg("path", {d, class: "paper"}));
      link.paperPolygon = top; link.stepFacePoints = top.concat(base);
      link.stepFaceEnvelope = link.stepFacePoints.concat(link.stepFacePoints.map(([x, y]) => [x, y - length("--bob-distance")])); link.envelopeOwner = link;
      const stripeY = box.y + layout.label / 2, stripeHalf = length("--border-thin") * 1.5;
      const stripe = [p(box.x + layout.label / 2, stripeY, depth), p(box.x + box.width - layout.label / 2, stripeY, depth)];
      const stripePolygon = [[box.x + layout.label / 2, stripeY - stripeHalf], [box.x + box.width - layout.label / 2, stripeY - stripeHalf], [box.x + box.width - layout.label / 2, stripeY + stripeHalf], [box.x + layout.label / 2, stripeY + stripeHalf]].map(([x, y]) => p(x, y, depth));
      link.stripePolygon = stripePolygon; link.paperOwner = body;
      body.append(svg("path", {d: `M${stripe[0]} L${stripe[1]}`, class: "stripe-ink"}), svg("path", {d: `M${stripe[0]} L${stripe[1]}`, class: "stripe-line"}));
      const fitted = fitFace(top, stripePolygon, box.name, layout.label, box.id === "review");
      if (!fitted) throw new Error(`Name does not fit projected face: ${box.id}; width: ${layout.width}px.`);
      const holder = svg("foreignObject", {x: fitted.x, y: fitted.y, width: fitted.width, height: fitted.height, class: "face-text"});
      const label = document.createElement("div"); label.className = "step-name"; label.textContent = fitted.wrapped.join("\n"); label.style.lineHeight = `${fitted.lineHeight}px`;
      const off = document.createElement("div"); off.className = "off"; off.textContent = "off"; off.style.lineHeight = `${fitted.lineHeight}px`; off.style.marginTop = `${layout.label / 7}px`;
      holder.append(label, off); body.append(holder);
      const badge = svg("g", {class: "tick"});
      badge.append(svg("circle", {cx: top[1][0], cy: top[1][1], r: layout.label / 2}), svg("text", {x: top[1][0], y: top[1][1] + layout.label / 3, "text-anchor": "middle"}, "✓"));
      body.append(badge);
      link.append(body); picture.append(link);
    }
    container.replaceChildren(picture);
    if (document.documentElement.dataset.playback !== "loading") refresh();
  };
  draw();
  document.addEventListener("playbackchange", () => {
    // why: SVG paints later elements on top. This order puts taken arrows over waiting ones, and
    // the current arrow over all of them.
    const routes = container.querySelector(".routes"), order = {waiting: 0, taken: 1, current: 2};
    routes.append(...[...routes.children].sort((a, b) => order[a.dataset.state] - order[b.dataset.state] || board.arrow.findIndex(item => item.id === a.dataset.arrow) - board.arrow.findIndex(item => item.id === b.dataset.arrow)));
    placeArrowTag(container.querySelector("[data-arrow][data-state=current]"), container);
  });
  let width = container.getBoundingClientRect().width;
  new ResizeObserver(() => {const next = container.getBoundingClientRect().width; if (next > 0 && next !== width) {width = next; draw();}}).observe(container);
}
