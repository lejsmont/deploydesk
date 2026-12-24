/**
 * Make the site's preview image again: save preview.html, beside this file, as a PNG.
 *
 * Usage, from the repository's root:
 *   node dev/demo-design/preview-image/render.mjs            writes site/preview.png
 *   node dev/demo-design/preview-image/render.mjs <file>     writes the PNG to <file> instead
 *
 * The page draws itself with the site's token file and the site's copy of Overpass, so run this
 * again after changing either, or the lists of steps in the page. It prints the file it wrote.
 * It stops with exit code 1, and writes nothing, when Overpass didn't load: the browser would
 * then draw the words in another font without saying so.
 */
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import path from "node:path";

const require = createRequire(new URL("../../skills/mermaid-c4/package.json", import.meta.url));
const puppeteer = require("puppeteer");
const PAGE = new URL("./preview.html", import.meta.url);
const DEFAULT_FILE = fileURLToPath(new URL("../../../site/preview.png", import.meta.url));
// why: 1200 × 630 is the size milestone 14 chose for the image, and the size the test of the
// preview tags expects. Change the page's own width and height with these.
const WIDTH = 1200;
const HEIGHT = 630;
// why: the page uses Overpass in two weights, regular and bold. Count them again after the page
// uses another weight.
const FONT_FILES = 2;

/** Open the page, wait until it has drawn itself, and save it as a PNG. */
async function main() {
  const file = path.resolve(process.argv[2] ?? DEFAULT_FILE);
  const browser = await puppeteer.launch({headless: true});
  try {
    const page = await browser.newPage();
    // why: one device pixel for each pixel of the page, so the PNG is exactly 1200 × 630.
    await page.setViewport({width: WIDTH, height: HEIGHT, deviceScaleFactor: 1});
    await page.goto(PAGE.href);
    // The page marks itself ready once its fonts have loaded and it has drawn every part.
    await page.waitForSelector("html[data-ready]");
    const loaded = await page.evaluate(
      () => [...document.fonts].filter(font => font.family.includes("Overpass") && font.status === "loaded").length,
    );
    if (loaded < FONT_FILES) {
      console.error(`Overpass files loaded: ${loaded}. Needed: ${FONT_FILES}. No image written.`);
      process.exitCode = 1;
      return;
    }
    await page.screenshot({path: file, type: "png", clip: {x: 0, y: 0, width: WIDTH, height: HEIGHT}});
    console.log(`Image written: ${file}`);
  } finally {
    await browser.close();
  }
}

await main();
