/** Check every wireframe at the agreed widths; report each file and viewport that scrolls sideways. */
import { readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

const require = createRequire(new URL("../skills/mermaid-c4/package.json", import.meta.url));
const puppeteer = require("puppeteer");
const folder = fileURLToPath(new URL("./wireframes/", import.meta.url));
// why: These are the agreed phone, tablet and laptop widths; agree those widths again before changing them.
const WIDTHS = [320, 768, 1440];
// why: one fixed height, a laptop's, so every run measures the same page. A height can change
// sideways scrolling, for example a box sized from the screen's height; check other heights then.
const VIEWPORT_HEIGHT = 900;

/** Load the pages, wait for their fonts, and return failure through the process exit code. */
async function main() {
  const files = (await readdir(folder, { withFileTypes: true }))
    .filter(entry => entry.isFile() && entry.name.endsWith(".html"))
    .map(entry => entry.name).sort();
  if (!files.length) throw new Error("Wireframes found: none. Add an HTML page before checking the layout.");
  const browser = await puppeteer.launch({ args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage", "--disable-gpu"] });
  const results = [];
  try {
    for (const file of files) {
      const page = await browser.newPage();
      try {
        for (const width of WIDTHS) {
          try {
            await page.setViewport({ width, height: VIEWPORT_HEIGHT });
            await page.goto(pathToFileURL(path.join(folder, file)).href);
            await page.evaluate(() => document.fonts.ready);
            const overflow = await page.evaluate(() =>
              document.documentElement.scrollWidth - document.documentElement.clientWidth);
            results.push({ file, width, overflow });
            if (overflow) console.error(`${file}: width: ${width}px. Sideways overflow: ${overflow}px.`);
          } catch (error) {
            results.push({ file, width, error });
            console.error(`${file}: width: ${width}px. Layout check failed: ${error.message}`);
          }
        }
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
  console.log(`Wireframes checked: ${files.length}. Viewport checks: ${results.length}.`);
  if (results.some(result => result.error || result.overflow)) {
    // why: A failed measurement must make Make fail too.
    process.exitCode = 1;
  }
}

main().catch(error => {
  console.error(error.message);
  // why: A missing folder, empty folder or failed browser launch must stop the check.
  process.exitCode = 1;
});
