/**
 * Makes a deep dive's back link return to the question and the step that the visitor came
 * from. Every deep dive loads this script.
 *
 * The home page opens a deep dive at /steps/<step>/?question=<id>&step=<n>. This script
 * copies that question and step onto each link marked data-back-link, so the link leads to
 * /?question=<id>&step=<n>. Without a question in the address, the link keeps the address
 * the page gave it.
 *
 * From a live run, the home page opens a deep dive at /steps/<step>/?from=live. A live run
 * is kept only in the home page's memory, so no address can lead back to it. The link then
 * asks the browser to go back to the home page as it was. A browser that kept that page
 * shows the same run at the same step. One that didn't loads /?mode=live, which asks for
 * the access code again.
 */

// why: a question's id holds only these characters. Anything else in the address is left
// off the link. The home page still checks the id against its own list of questions.
const QUESTION_ID = /^[a-z0-9_]+$/;

const params = new URLSearchParams(location.search);
const question = params.get("question"), step = Number(params.get("step"));
const links = document.querySelectorAll("a[data-back-link]");

/**
 * Asks the browser to go back to the home page that this tab came from, in live mode.
 * Returns false when this tab's history holds no such page before this one.
 */
function backToLiveRun() {
  const isHome = address => {
    const url = new URL(address, location.href);
    return url.origin === location.origin && url.pathname === "/" && url.searchParams.get("mode") === "live";
  };
  // why: a link on this page to one of its own headings adds an entry to the history. So
  // where the browser can list this tab's entries, the link goes to the home page's own
  // entry, however many came after it.
  if (window.navigation?.entries) {
    const entries = navigation.entries().slice(0, navigation.currentEntry.index);
    const home = entries.findLast(entry => entry.url !== null && isHome(entry.url));
    if (!home) return false;
    navigation.traverseTo(home.key);
    return true;
  }
  if (history.length < 2 || !document.referrer || !isHome(document.referrer)) return false;
  history.back();
  return true;
}

if (params.get("from") === "live") {
  for (const link of links) {
    link.href = "/?mode=live";
    link.addEventListener("click", event => {
      // why: a click that opens a new tab or a new window can't go back in this one.
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      if (backToLiveRun()) event.preventDefault();
    });
  }
} else if (question !== null && QUESTION_ID.test(question)) {
  const back = new URLSearchParams({question});
  if (Number.isInteger(step) && step >= 1) back.set("step", step);
  for (const link of links) link.href = `/?${back}`;
}
