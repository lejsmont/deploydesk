/**
 * The keycap variation of the flat prototype: each step is a rounded key sitting on a base of
 * its step colour, and each arrow is a string of beads with rounded bends.
 */
import {attachDrawing} from "../player.js";
import {arrowhead, length, svg} from "../drawing.js";
import {closed, cornered, drawLook, roundedPath} from "../flat-looks.js";

/** Return one step's shapes: its base, its key, and the tick shown when it is done. */
function box(step, layout) {
  const u = layout.label, lip = length("--lip");
  // why: On a phone the boxes are as narrow as their longest word allows. A rounder corner
  // there would cut into the room the name needs.
  const radius = u * (layout.narrow ? .5 : .9);
  const key = cornered(step.x, step.y, step.width, step.height - lip, radius, 6);
  const top = [step.x, step.y], right = [step.x + step.width, step.y];
  const d = closed(key), badge = [right[0] - radius * .3, right[1] + radius * .3];
  const tick = svg("g", {class: "tick"});
  tick.append(svg("circle", {cx: badge[0], cy: badge[1], r: u / 2}), svg("path", {d: `M${badge[0] - u * .22},${badge[1] + u * .02} L${badge[0] - u * .05},${badge[1] + u * .2} L${badge[0] + u * .25},${badge[1] - u * .18}`}));
  return {
    outline: cornered(step.x, step.y, step.width, step.height, radius, 6),
    // why: The name must stay inside the key's curved corners. A straight cut from one end of
    // each curve to the other lies wholly inside the curve.
    face: cornered(step.x, step.y, step.width, step.height - lip, radius),
    stripe: [top, right, right, top],
    under: [svg("path", {d: closed(key.map(([x, y]) => [x, y + lip])), class: "base"})],
    card: [svg("path", {d, class: "ink-edge"}), svg("path", {d, class: "paper"})],
    over: [tick],
  };
}

/** Return one route's shapes: a line with rounded bends, and a triangular head. */
function arrow(points, layout) {
  const d = roundedPath(points, layout.label), head = arrowhead(points, layout.label / 3);
  return {head, parts: [svg("path", {d, class: "ink"}), svg("path", {d, class: "route"}), svg("polygon", {points: head.map(point => point.join(",")).join(" ")})]};
}

attachDrawing(board => drawLook(board, {label: "The loop as keys joined by strings of beads", box, arrow}));
