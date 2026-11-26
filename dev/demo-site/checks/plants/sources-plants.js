/**
 * Break the rules of a link's landing on the matching plant. The page's address names a
 * chunk, as /__plants__/landing.html#<chunk id>, and the script makes that chunk after the
 * browser has looked for it. The address's query chooses what goes wrong:
 * - no query: the chunk lies below the window, unmarked, with other words than its own;
 * - ?stuck: the chunk holds its own words, comes into view and is marked, but the mark
 *   stays when the visitor follows another link;
 * - ?element: the chunk lands as it should, but its words sit inside an element that the
 *   script made, as they would if the page read them as markup.
 */
import {setText} from "/js/text.js";

const page = document.querySelector("[data-source-page]");
if (page) {
  const variant = location.search.slice(1);
  const id = decodeURIComponent(location.hash.slice(1));
  const policies = await (await fetch("/data/policies.json")).json();
  const chunk = policies.flatMap(policy => policy.chunks).find(held => held.id === id);
  const own = variant !== "" && chunk;

  /** Make a chunk: a name, a summary line and its words, each marked as the site marks it. */
  const place = (summary, words) => {
    const box = document.createElement("div");
    box.className = "planted-place";
    const name = setText(document.createElement("h2"), "A chunk");
    const line = setText(document.createElement("p"), summary);
    const text = setText(document.createElement("pre"), words);
    box.toggleAttribute("data-chunk", true);
    line.toggleAttribute("data-summary-line", true);
    text.toggleAttribute("data-policy-words", true);
    box.append(name, line, text);
    return box;
  };
  const tall = document.createElement("div");
  tall.className = "tall";
  const named = place(own ? chunk.summary : "Another summary line.", own ? chunk.text : "Other words than the chunk's.");
  named.id = id;
  page.append(tall, named, place("A neighbour's summary line.", "A neighbour's words."));
  if (variant === "stuck") {
    named.scrollIntoView();
    named.classList.add("stuck-mark");
  }
  if (variant === "element") {
    const words = named.querySelector("[data-policy-words]");
    const made = setText(document.createElement("b"), words.textContent);
    words.replaceChildren(made);
    location.replace(location.hash);
  }
  page.dataset.pageState = "ready";
}
