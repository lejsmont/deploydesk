/**
 * Fills the Policies page from policies.json: the counts, a list of links to the documents,
 * and one section for each document, with its chunks. The page's own files hold none of a
 * document's words.
 *
 * Every chunk and every document has an address, which the home page's links use:
 * - a document: /policies/#<document id>;
 * - a chunk: /policies/#<chunk id>.
 *
 * What a test can read on the page, besides what sources.js sets:
 * - data-documents-count and data-chunks-count: the two counts at the top;
 * - data-document-list: the list of links to the documents;
 * - data-document: each document's section, and data-chunk: each chunk;
 * - data-summary-line and data-policy-words: a chunk's summary line, and its words.
 */
import {block, marked, words} from "./parts.js";
import {fillPage} from "./sources.js";
import {POLICY_WORDS, WORDS, count} from "./words.js";

/** Takes the policy documents from policies.json, and returns the blocks that show them. */
function build(policies) {
  const titles = new Map(policies.map(policy => [policy.id, policy.title]));

  /** Makes a link to a document's section, named by the document's title. */
  function documentLink(id) {
    const link = words("a", titles.get(id));
    link.href = `#${encodeURI(id)}`;
    return link;
  }

  /** Says that a document is archived, with a link to the document that replaced it. */
  function archivedNote(policy) {
    if (policy.status === "active") return null;
    if (policy.replaced_by === null) return words("p", WORDS.archived);
    return block("p", "", `${WORDS.archived} ${WORDS.replacedBy} `, documentLink(policy.replaced_by), ".");
  }

  /** Links a document to each document it replaced. */
  function replacesNote(policy) {
    if (!policy.replaces.length) return null;
    const links = policy.replaces.flatMap((id, index) => [index ? ", " : "", documentLink(id)]);
    return block("p", "", `${POLICY_WORDS.replaces} `, links, ".");
  }

  /**
   * Makes one chunk: its number in the document, its summary line, then its words.
   * why: the words go in a pre element, which keeps every line break and space as stored.
   * The search and the answer model read exactly those.
   */
  function chunkBox(policy, chunk, number) {
    const box = block("div", "box stack gap-s-1 place",
      words("h3", WORDS.chunk(policy.title, number), "place-name"),
      block("p", "summary-line",
        words("span", `${POLICY_WORDS.summaryLine} `, "summary-label"), marked(words("span", chunk.summary), "data-summary-line")),
      marked(words("pre", chunk.text, "policy-words"), "data-policy-words"));
    box.id = chunk.id;
    return marked(box, "data-chunk");
  }

  function documentSection(policy) {
    const section = block("section", "stack gap-s0 place",
      words("h2", policy.title, "place-name"), archivedNote(policy), replacesNote(policy),
      policy.chunks.map((chunk, index) => chunkBox(policy, chunk, index + 1)));
    section.id = policy.id;
    return marked(section, "data-document");
  }

  const chunks = policies.reduce((sum, policy) => sum + policy.chunks.length, 0);
  const counts = block("p", "",
    `${POLICY_WORDS.documents} `, marked(words("span", count(policies.length)), "data-documents-count"),
    `. ${POLICY_WORDS.chunks} `, marked(words("span", count(chunks)), "data-chunks-count"), ".");
  const list = block("ul", "grid", policies.map(policy => block("li", "", documentLink(policy.id))));
  // why: a list with no bullets loses its role in some screen readers, so the role is set.
  list.setAttribute("role", "list");
  const contents = marked(block("nav", "document-list", list), "data-document-list");
  contents.setAttribute("aria-label", POLICY_WORDS.documentList);
  return [block("div", "stack gap-s0", counts, contents), ...policies.map(documentSection)];
}

fillPage(document.querySelector("[data-source-page]"), ["/data/policies.json"], build);
