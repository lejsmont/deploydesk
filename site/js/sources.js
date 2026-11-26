/**
 * What the Policies page and the Account records page share. Each fills itself from the
 * site's data files, lands on the place that its address names, and ends with the data
 * version.
 *
 * What a test or another script can read on the element a page marks data-source-page:
 * - data-page-state: "ready" once the page is filled and has landed, or "failed" when its
 *   data couldn't load. It is not set while the page loads.
 */
import {dataFile} from "./data.js";
import {block, marked, words} from "./parts.js";
import {SOURCE_WORDS} from "./words.js";

/**
 * Brings the element that the page's address names into view, and marks it. The address
 * /policies/#<chunk id> names the element whose id is that chunk's id.
 *
 * why: the browser looks for that element when the page arrives, before the script has
 * made it, and finds nothing. So the script sends the browser to the same address again.
 * The browser then scrolls to the element and makes it the page's target, which the
 * stylesheet marks. When the visitor follows another link on the page, the browser moves
 * the target, so the mark goes with no code here.
 * why: `replace` adds no entry to the browser's history, so Back still leaves the page.
 */
async function land() {
  // An address with no #part, or with "#" alone, names no element.
  if (location.hash.length < 2) return;
  // why: text takes other room once its font arrives, and would move the element after the
  // browser scrolled to it. A font that fails to load must not stop the landing.
  const family = getComputedStyle(document.body).fontFamily;
  await Promise.all([document.fonts.load(`1em ${family}`), document.fonts.load(`700 1em ${family}`)]).catch(() => {});
  location.replace(location.hash);
}

/** Makes the lines that end a page: the data version, and the date of the newest recording. */
function dataNote(manifest) {
  return marked(block("div", "stack gap-s-4 small muted",
    words("p", SOURCE_WORDS.dataVersion(manifest.data_version)),
    words("p", SOURCE_WORDS.sameData),
    words("p", SOURCE_WORDS.newestRecording(manifest.date))), "data-data-note");
}

/**
 * Fills a page from the site's data files, then lands on the place its address names.
 *
 * `page` is the element that the page marks data-source-page. `files` lists the addresses
 * of the data files the page shows. `build` takes what those files hold, in the same order,
 * and returns the blocks that show it. The data version's lines go after those blocks.
 *
 * Throws the Error that stopped it, after it has said on the page that the data couldn't
 * load, and why.
 */
export async function fillPage(page, files, build) {
  try {
    const [manifest, ...held] = await Promise.all(["/data/manifest.json", ...files].map(dataFile));
    page.replaceChildren(...build(...held), dataNote(manifest));
    await land();
    page.dataset.pageState = "ready";
  } catch (error) {
    page.replaceChildren(block("div", "stack gap-s-1", words("h2", SOURCE_WORDS.failed), words("p", error.message)));
    page.dataset.pageState = "failed";
    throw error;
  }
}
