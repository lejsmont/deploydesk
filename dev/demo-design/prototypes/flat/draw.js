/** The flat prototype: the shared loop in 2D SVG, drawn as the chosen direction draws it. */
import {attachDrawing} from "../player.js";
import {drawSVG} from "../drawing.js";
attachDrawing(board => drawSVG(board));
