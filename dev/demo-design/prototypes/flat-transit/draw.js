/**
 * The transit-map variation of the flat prototype: each step is a station sign with cut corners
 * and a header band of its step colour, and each arrow is a thick line that turns at 45°.
 */
import {attachDrawing} from "../player.js";
import {arrowhead, svg} from "../drawing.js";
import {closed, cornered, cutBends, drawLook} from "../flat-looks.js";

/** Return one step's shapes: its sign, the header band, and the round tick shown when done. */
function box(step, layout) {
  const u = layout.label, cut = u * .45, band = u * .5, right = step.x + step.width;
  const sign = cornered(step.x, step.y, step.width, step.height, cut), d = closed(sign);
  const header = [[step.x + cut, step.y], [right - cut, step.y], [right, step.y + cut], [right, step.y + band], [step.x, step.y + band], [step.x, step.y + cut]];
  const badge = [right - cut / 2, step.y + cut / 2], tick = svg("g", {class: "tick"});
  tick.append(svg("circle", {cx: badge[0], cy: badge[1], r: u / 2}), svg("path", {d: `M${badge[0] - u * .22},${badge[1] + u * .02} L${badge[0] - u * .05},${badge[1] + u * .2} L${badge[0] + u * .25},${badge[1] - u * .18}`}));
  return {
    outline: sign, face: sign,
    // The name stays below the band and the ink rule under it.
    stripe: [[step.x, step.y], [right, step.y], [right, step.y + band + 1], [step.x, step.y + band + 1]],
    card: [svg("path", {d, class: "ink-edge"}), svg("path", {d, class: "paper"}), svg("path", {d: closed(header), class: "band"}), svg("path", {d: `M${step.x},${step.y + band} L${right},${step.y + band}`, class: "band-rule"}), svg("path", {d, class: "rim"})],
    over: [tick],
  };
}

/** Return one route's shapes: a line whose bends are cut at 45°, its centre line, and a head. */
function arrow(points, layout) {
  const drawn = cutBends(points, layout.label * .9), d = drawn.map((point, index) => `${index ? "L" : "M"}${point}`).join(" ");
  // why: The checks count only the line that the boxes and the head leave showing, and want at
  // least twice the name size. On a phone the shortest arrow shows under 3 px more than that, so
  // there the head keeps flat's size, to keep that margin.
  const head = arrowhead(drawn, layout.label / (layout.narrow ? 3 : 2.4));
  return {head, points: drawn, parts: [svg("path", {d, class: "ink"}), svg("path", {d, class: "route"}), svg("path", {d, class: "core"}), svg("polygon", {points: head.map(point => point.join(",")).join(" ")})]};
}

attachDrawing(board => drawLook(board, {label: "The loop as a transit map", box, arrow}));
