/**
 * The receipt variation of the flat prototype: each step is a till receipt with a torn, zigzag
 * bottom edge and a header band of its step colour. A done step is stamped. Each arrow is a
 * fine line that starts at a dot.
 */
import {attachDrawing} from "../player.js";
import {arrowhead, svg} from "../drawing.js";
import {closed, drawLook, roundedPath} from "../flat-looks.js";

/** Return one step's shapes: the receipt, the sheet under it, its header and its stamp. */
function box(step, layout) {
  const u = layout.label, depth = u * .25, band = u * .4, right = step.x + step.width, bottom = step.y + step.height;
  // why: An odd number of teeth puts a tooth's point at the middle of the bottom edge, where
  // the arrows leave and arrive, so an arrow touches the paper instead of a gap between teeth.
  const teeth = Math.max(3, Math.round(step.width / (u * .5) / 2) * 2 + 1), tooth = step.width / teeth;
  const edge = [[right, bottom - depth]];
  for (let i = teeth - 1; i >= 0; i--) edge.push([step.x + (i + .5) * tooth, bottom], [step.x + i * tooth, bottom - depth]);
  const paper = [[step.x, step.y], [right, step.y], ...edge], d = closed(paper);
  const tear = step.y + band + u * .25;
  const badge = [right - u * .1, step.y + u * .1], stamp = svg("g", {class: "tick", transform: `rotate(-14 ${badge})`});
  stamp.append(svg("circle", {cx: badge[0], cy: badge[1], r: u * .62, class: "stamp-ink"}), svg("circle", {cx: badge[0], cy: badge[1], r: u * .62, class: "stamp"}), svg("path", {d: `M${badge[0] - u * .26},${badge[1] + u * .02} L${badge[0] - u * .07},${badge[1] + u * .22} L${badge[0] + u * .28},${badge[1] - u * .2}`}));
  return {
    outline: paper,
    face: [[step.x, step.y], [right, step.y], [right, bottom - depth], [step.x, bottom - depth]],
    // The name stays below the tear line under the band.
    stripe: [[step.x, step.y], [right, step.y], [right, tear + 1], [step.x, tear + 1]],
    ground: [svg("path", {d, class: "sheet", transform: `translate(${u * .22} ${u * .22})`})],
    card: [svg("path", {d, class: "ink-edge"}), svg("path", {d, class: "paper"}), svg("path", {d: `M${step.x},${step.y} H${right} V${step.y + band} H${step.x} Z`, class: "band"}), svg("path", {d: `M${step.x + u * .3},${tear} H${right - u * .3}`, class: "tear"}), svg("path", {d, class: "rim"})],
    over: [stamp],
  };
}

/** Return one route's shapes: a fine line with tight bends, a dot where it starts, and a slim head. */
function arrow(points, layout) {
  const u = layout.label, d = roundedPath(points, u * .25);
  const [tip, left, right] = arrowhead(points, u / 3), middle = [(left[0] + right[0]) / 2, (left[1] + right[1]) / 2];
  const slim = corner => [middle[0] + (corner[0] - middle[0]) * .7, middle[1] + (corner[1] - middle[1]) * .7];
  const head = [tip, slim(left), slim(right)];
  return {head, parts: [svg("path", {d, class: "ink"}), svg("path", {d, class: "route"}), svg("circle", {cx: points[0][0], cy: points[0][1], r: u * .2, class: "origin"}), svg("polygon", {points: head.map(point => point.join(",")).join(" ")})]};
}

attachDrawing(board => drawLook(board, {label: "The loop as receipts joined by fine lines", box, arrow}));
