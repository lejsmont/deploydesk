/**
 * The drawing that the flat variations share: flat's loop, with each look's own boxes and arrows.
 *
 * The variations are the flat-<name>/ folders. Each one draws the same steps in the same places
 * as flat, on the same routes, and plays the same run. drawLook() does what never changes: it
 * places the loop, writes the names and tags, and keeps the measurements that
 * tools/measure-prototypes.mjs reads. A look supplies only the shapes: box() for one step and
 * arrow() for one route. Its colours and line widths come from its own tokens.css and look.css.
 */
import {refresh} from "./player.js";
import {geometry, route, svg, fitFace, placeArrowTag, length} from "./drawing.js";

/**
 * Return the point where the line from `from` through `to` first meets `outline`, at or past `to`.
 *
 * route() ends every arrow on its box's rectangle. A box with cut or rounded corners is smaller
 * than that rectangle near a corner, so the arrow carries on until it touches the drawn edge.
 * `outline` is a closed polygon. Returns `to` when nothing is met within `limit` px.
 */
export function meet(from, to, outline, limit) {
  const distance = Math.hypot(to[0] - from[0], to[1] - from[1]) || 1;
  const dx = (to[0] - from[0]) / distance, dy = (to[1] - from[1]) / distance;
  let nearest = null;
  for (let i = 0; i < outline.length; i++) {
    const a = outline[i], b = outline[(i + 1) % outline.length], ex = b[0] - a[0], ey = b[1] - a[1];
    const cross = dx * ey - dy * ex;
    if (Math.abs(cross) < 1e-9) continue;
    const along = ((a[0] - to[0]) * ey - (a[1] - to[1]) * ex) / cross;
    const onEdge = ((a[0] - to[0]) * dy - (a[1] - to[1]) * dx) / cross;
    // why: A port in the middle of a straight edge is already on the outline. Rounding can
    // put it a hair inside, so a hundredth of a pixel behind `to` still counts.
    if (onEdge >= -1e-6 && onEdge <= 1 + 1e-6 && along >= -.01 && along <= limit && (nearest === null || along < nearest)) nearest = along;
  }
  return nearest === null ? to : [to[0] + dx * Math.max(nearest, 0), to[1] + dy * Math.max(nearest, 0)];
}

/**
 * Return `points` with every bend replaced by two points, each `size` px back along its line,
 * so a straight line between them cuts the corner. A bend between two short lines is cut by at
 * most half of the shorter one, so two cuts never overlap.
 */
export function cutBends(points, size) {
  const result = [points[0]];
  for (let i = 1; i < points.length - 1; i++) {
    const before = points[i - 1], corner = points[i], after = points[i + 1];
    const into = Math.hypot(corner[0] - before[0], corner[1] - before[1]), out = Math.hypot(after[0] - corner[0], after[1] - corner[1]);
    const cut = Math.min(size, into / 2, out / 2);
    result.push([corner[0] - (corner[0] - before[0]) / into * cut, corner[1] - (corner[1] - before[1]) / into * cut], [corner[0] + (after[0] - corner[0]) / out * cut, corner[1] + (after[1] - corner[1]) / out * cut]);
  }
  return [...result, points.at(-1)];
}

/** Return an SVG path through `points` with every bend rounded, starting `size` px before it. */
export function roundedPath(points, size) {
  const cut = cutBends(points, size);
  let d = `M${cut[0]}`;
  for (let i = 1; i < points.length - 1; i++) d += ` L${cut[i * 2 - 1]} Q${points[i]} ${cut[i * 2]}`;
  return `${d} L${cut.at(-1)}`;
}

/**
 * Return a rectangle's outline as a polygon, clockwise from the top edge, with each corner cut
 * by `cut` px. With `steps` above 1 each corner is an arc of that many lines; with 1 it is one
 * straight diagonal.
 */
export function cornered(x, y, width, height, cut, steps = 1) {
  const points = [];
  const centres = [[x + width - cut, y + cut, -90], [x + width - cut, y + height - cut, 0], [x + cut, y + height - cut, 90], [x + cut, y + cut, 180]];
  for (const [cx, cy, from] of centres) {
    for (let step = 0; step <= steps; step++) {
      const angle = (from + 90 * step / steps) * Math.PI / 180;
      points.push([cx + cut * Math.cos(angle), cy + cut * Math.sin(angle)]);
    }
  }
  return points;
}

/** Return a closed SVG path through `points`. */
export function closed(points) {
  return points.map((point, index) => `${index ? "L" : "M"}${point}`).join(" ") + " Z";
}

/**
 * Draw the loop in SVG inside #loop with `look`'s shapes, and again whenever its width changes.
 *
 * `look` has:
 * - label: the drawing's accessible name;
 * - box(box, layout): one step's shapes. Returns {outline, face, stripe, ground, under, card,
 *   over}. `outline` is the polygon the box covers as drawn, where arrows end. `face` is the
 *   convex polygon the name must stay inside. fitFace() puts the name on the same side of the
 *   stripe as the face's point at index 2, so that point must lie below the stripe. `stripe` is
 *   4 points; the name stays below the line from its last point to its third. The rest are lists
 *   of SVG elements: `ground` lies on the paper under the arrows, `under` stays still while the
 *   step runs, and `card` and `over` move with the name, below and above it;
 * - arrow(points, layout): one route's shapes. Returns {parts, head, points}: the SVG elements,
 *   the polygon the arrowhead covers, and the line as drawn when it leaves the route, such as
 *   one with cut bends. Without `points`, the route itself is what the checks measure.
 * Each step is a link to its placeholder deep dive. Throws when a name can't fit its face.
 */
export async function drawLook(board, look) {
  const container = document.querySelector("#loop");
  // why: A look's label and tag fonts may appear nowhere else on the page, and a browser only
  // fetches a font once some text uses it. Names measured in a fallback font would be wrapped
  // for the wrong widths.
  const root = getComputedStyle(document.documentElement);
  await Promise.all([`${root.getPropertyValue("--label-weight")} 1em ${root.getPropertyValue("--font-label")}`, `1em ${root.getPropertyValue("--font-mono")}`].map(font => document.fonts.load(font)));
  await document.fonts.ready;
  const draw = () => {
    const width = container.getBoundingClientRect().width;
    // why: A hidden loop measures 0 px wide. Keep the last drawing until it has a width again.
    if (width <= 0) return;
    const layout = geometry(board, width);
    const picture = svg("svg", {viewBox: `0 0 ${layout.width} ${layout.height}`, height: layout.height, role: "group", "aria-label": look.label});
    const shapes = Object.fromEntries(layout.boxes.map(box => [box.id, look.box(box, layout)]));
    const ground = svg("g", {class: "ground"}), routes = svg("g", {class: "routes"});
    for (const arrow of board.arrow) {
      const points = route(arrow, layout).points;
      points[0] = meet(points[1], points[0], shapes[arrow.from].outline, layout.label);
      points[points.length - 1] = meet(points.at(-2), points.at(-1), shapes[arrow.to].outline, layout.label);
      const group = svg("g", {"data-arrow": arrow.id, "data-state": "waiting", class: "edge"});
      const drawn = look.arrow(points, layout);
      group.routePoints = drawn.points ?? points; group.arrowHeadPoints = drawn.head;
      group.append(svg("title", {}, arrow.label || "The draft reaches the check"), ...drawn.parts);
      const tag = svg("foreignObject", {x: 0, y: 0, width: layout.width, height: layout.height, class: "tag-box"});
      const text = document.createElement("div"); text.className = "arrow-tag"; tag.append(text); group.append(tag);
      routes.append(group);
    }
    picture.append(ground, routes);
    const bob = length("--bob-distance");
    for (const box of layout.boxes) {
      const shape = shapes[box.id];
      const link = svg("a", {href: `../../wireframes/deep-dive.html?step=${box.id}`, tabindex: "0", class: "node", "data-step": box.id, "data-kind": box.kind, "data-state": "waiting", "aria-label": box.name});
      const body = svg("g", {class: "node-body"}), card = svg("g", {class: "node-card"});
      const shade = svg("g", {"data-shade": box.id, "data-kind": box.kind}); shade.append(...shape.ground ?? []); ground.append(shade);
      link.paperPolygon = shape.face; link.stepFacePoints = shape.outline; link.stripePolygon = shape.stripe; link.paperOwner = link;
      // why: The running box moves by --bob-distance, up or down. The checks keep tags and
      // other boxes clear of everywhere it reaches.
      link.stepFaceEnvelope = shape.outline.flatMap(([x, y]) => [[x, y - bob], [x, y + bob]]); link.envelopeOwner = link;
      const fitted = fitFace(shape.face, shape.stripe, box.name, layout.label, box.id === "review");
      if (!fitted) throw new Error(`Name does not fit its box: ${box.id}; width: ${layout.width}px.`);
      const holder = svg("foreignObject", {x: fitted.x, y: fitted.y, width: fitted.width, height: fitted.height, class: "face-text"});
      const label = document.createElement("div"); label.className = "step-name"; label.textContent = fitted.wrapped.join("\n"); label.style.lineHeight = `${fitted.lineHeight}px`;
      const off = document.createElement("div"); off.className = "off"; off.textContent = "off"; off.style.lineHeight = `${fitted.lineHeight}px`; off.style.marginTop = `${layout.label / 7}px`;
      holder.append(label, off);
      card.append(...shape.card ?? [], holder, ...shape.over ?? []);
      body.append(...shape.under ?? [], card); link.append(body); picture.append(link);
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
    // why: A shadow on the paper lies under the arrows, outside its step's link, so it can't
    // read the step's state from a parent. Copy the state across.
    for (const shade of container.querySelectorAll("[data-shade]")) shade.dataset.state = container.querySelector(`[data-step="${shade.dataset.shade}"]`).dataset.state;
    placeArrowTag(container.querySelector("[data-arrow][data-state=current]"), container);
  });
  let width = container.getBoundingClientRect().width;
  new ResizeObserver(() => {const next = container.getBoundingClientRect().width; if (next > 0 && next !== width) {width = next; draw();}}).observe(container);
}
