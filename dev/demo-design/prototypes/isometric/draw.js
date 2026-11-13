/** The isometric prototype: the shared loop as paper blocks on a plane seen from 30° above. */
import {attachDrawing} from "../player.js";
import {drawSVG, length} from "../drawing.js";

/**
 * Return the projection for one layout. point(x, y, z) maps a layout point, z above the plane,
 * to SVG coordinates; depth is each block's thickness; height is the drawing's height.
 * The plane fills the loop's width, and the height follows from it.
 */
function isometric(layout) {
  // why: The plane turns only 2°, and 0.25° on a phone. At the 25° tried first, 14 px names
  // crossed the edges of their tilted faces, so this reads as blocks seen from above.
  // Seen from 30° above, distances down the plane shrink to half; doubling y undoes that. The
  // turn and the scaling to fit the width still change the final gaps a little.
  const elevation = Math.PI / 6, azimuth = (layout.narrow ? .25 : 2) * Math.PI / 180;
  const raw = (x, y, z = 0) => [x * Math.cos(azimuth) + y * 2 * Math.sin(azimuth), -x * Math.sin(azimuth) * Math.sin(elevation) + y * 2 * Math.cos(azimuth) * Math.sin(elevation) - z * Math.cos(elevation)];
  const corners = [[0, 0], [layout.width, 0], [layout.width, layout.height], [0, layout.height]].map(([x, y]) => raw(x, y));
  const xs = corners.map(p => p[0]), ys = corners.map(p => p[1]);
  const minX = Math.min(...xs), minY = Math.min(...ys), scale = layout.width / (Math.max(...xs) - minX);
  const margin = layout.label;
  return {depth: length("--s-2"), height: (Math.max(...ys) - minY) * scale + margin * 2, point: (x, y, z = 0) => {
    const p = raw(x, y, z); return [(p[0] - minX) * scale, margin + (p[1] - minY) * scale];
  }};
}
attachDrawing(board => drawSVG(board, isometric));
