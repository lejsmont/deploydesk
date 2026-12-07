/**
 * What the deep dives that show a draft share: "Write a draft", "Check the result",
 * "Review, if switched on", "Answer, or a handoff that the draft wrote" and "Decline". Each
 * shows a draft that the answer model wrote, beside the chunks that DeployDesk found for
 * the question. This module loads the policy documents, so that a chunk shows as its
 * document's title and its number, and draws:
 * - a list of chunks, each a link to its place on the Policies page, with the page's tags;
 * - a draft: its words, the chunks it cites, and whether it hands the question off;
 * - a reason that the answer-review model gave, with a link for each chunk it names;
 * - whether the answer that went out is a draft, unchanged;
 * - a step's time, its model calls and its tokens;
 * - a row of bars, one for each step whose time the page compares.
 *
 * Every word comes from the page's own HTML, apart from those that must read as on the home
 * page, which come from words.js: a chunk's name, a time and a count of tokens. Every value
 * from a data file reaches the page through text.js, so it shows as text and is never read
 * as markup. A chunk's id sits in data-chunk, where a test can read it. The page shows an id
 * only when a draft cites it and the policy documents hold no chunk with it.
 *
 * What a test can read:
 * - on each item of a list of chunks: data-chunk, the chunk's id, and data-tags, the names
 *   of the page's tags on it, with a space between;
 * - on the element that a draft is drawn in: data-hands-off, "true" or "false". Inside it,
 *   data-draft-text holds the draft's words, and each item under data-draft-cites has
 *   data-chunk. An id that the policy documents don't hold is marked data-unknown-chunk;
 * - on the element that says whether the answer is a draft: data-same, "true" or "false";
 * - data-step-took, data-step-calls and data-step-tokens: a step's time, its model calls
 *   and its tokens;
 * - on each bar's row: data-bar-step, the step's id, and data-took, its milliseconds.
 */
import {dataFile} from "./data.js";
import {block, chunkIndex, chunkLink, citedChunk} from "./parts.js";
import {copy, fill} from "./templates.js";
import {appendText, setText} from "./text.js";
import {WORDS, count, timeTaken} from "./words.js";

// A chunk's id, as a recorded reason writes it: its document's file name, two colons, the
// word "chunk" and its number counted from 0.
// why: policies.json gives every chunk an id of this form. A reason that names a chunk in
// another form would show the id, and the browser check reads the reason for one.
const CHUNK_ID = /[\w.-]+::chunk-\d+/g;

/** Loads the policy documents, and returns the Map from each chunk's id that parts.js makes. */
export async function loadChunks() {
  return chunkIndex(await dataFile("/data/policies.json"));
}

/**
 * Returns [visit, next]: the first visit to `step` among a recording's `visits`, and the
 * visit after it. Throws an Error when the question never reached the step, or ended at it.
 */
export function visitTo(visits, step) {
  const at = visits.findIndex(visit => visit.step === step);
  if (at < 0 || !visits[at + 1]) throw new Error("A recording never reached this page's step, or ends at it.");
  return [visits[at], visits[at + 1]];
}

/**
 * Returns the names of the tags that the chunk `id` carries. `tags` maps a tag's name to
 * the ids of the chunks that carry it.
 */
const tagsOn = (id, tags) => Object.keys(tags).filter(name => tags[name].includes(id));

/**
 * Fills `list` with one item for each chunk id in `ids`, in order: a link to the chunk,
 * then each of the page's tags that it carries. `chunks` is the Map from `loadChunks`.
 * `tags` maps a tag's name to the ids of the chunks that carry it. The words of each tag
 * are in the page's template "chunk-tags", on the element marked data-tag with its name.
 * `shown` makes what an item shows for its chunk: `chunkLink`, or `citedChunk` for the ids
 * that a draft cites.
 *
 * Throws an Error when the page has no words for a tag. With `chunkLink`, it also throws when
 * the policy documents don't hold a chunk.
 */
export function showChunks(list, chunks, ids, tags = {}, shown = chunkLink) {
  const tagWords = Object.keys(tags).length ? copy("chunk-tags") : null;
  list.replaceChildren(...ids.map(id => {
    const names = tagsOn(id, tags);
    const item = block("li", "", shown(chunks, id), names.map(name => {
      const tag = tagWords.querySelector(`[data-tag="${CSS.escape(name)}"]`);
      if (!tag) throw new Error(`The page has no words for the tag ${name}.`);
      // why: a space keeps the tag's words apart from the chunk's name when a screen reader reads the item.
      return [" ", tag.cloneNode(true)];
    }));
    item.dataset.chunk = id;
    item.dataset.tags = names.join(" ");
    return item;
  }));
}

/**
 * Draws a draft in `slot`, from the page's template "draft". `draft` is {text, citations,
 * needs_handoff}, as a recording holds a draft. `values` fills any other field of the
 * template, by the field's name.
 *
 * The template holds one line for a draft that hands the question off and one for a draft
 * that doesn't, each marked data-when-hands-off with "true" or "false". Only the line that
 * fits this draft is kept.
 *
 * A draft may cite an id that the policy documents don't hold. It shows as `citedChunk` in
 * parts.js makes it: the id with no link, and a note.
 */
export function showDraft(slot, draft, chunks, values = {}) {
  const drawn = fill(copy("draft"), {cites: count(draft.citations.length), ...values});
  setText(drawn.querySelector("[data-draft-text]"), draft.text);
  showChunks(drawn.querySelector("[data-draft-cites]"), chunks, draft.citations.map(cited => cited.chunk_id), {}, citedChunk);
  for (const line of drawn.querySelectorAll("[data-when-hands-off]")) {
    if (line.dataset.whenHandsOff !== String(draft.needs_handoff)) line.remove();
  }
  slot.replaceChildren(drawn);
  slot.dataset.handsOff = draft.needs_handoff;
}

/**
 * Writes a recorded reason into `box`, with each chunk id replaced by a link to that chunk.
 * A page never shows a chunk's id. Throws an Error when the reason names a chunk that the
 * policy documents don't hold.
 */
export function writeReason(box, reason, chunks) {
  box.replaceChildren();
  let from = 0;
  for (const named of reason.matchAll(CHUNK_ID)) {
    if (named.index > from) appendText(box, reason.slice(from, named.index));
    box.append(chunkLink(chunks, named[0]));
    from = named.index + named[0].length;
  }
  if (from < reason.length) appendText(box, reason.slice(from));
}

/** Says whether the answer that went out is `draft`: the same words, citations and handoff choice. */
function isDraft(answer, draft) {
  const ids = cited => JSON.stringify(cited.map(held => held.chunk_id));
  return answer.text === draft.text && ids(answer.citations) === ids(draft.citations) && answer.needs_escalation === draft.needs_handoff;
}

/**
 * Writes into `slot` whether the answer that went out is `draft`, unchanged. The page's
 * template "went-out" holds one line for each case, marked data-when-same with "true" or
 * "false". The slot gets data-same, so that a test can read it.
 */
export function showWentOut(slot, answer, draft) {
  const same = isDraft(answer, draft);
  slot.replaceChildren(copy("went-out").querySelector(`[data-when-same="${same}"]`));
  slot.dataset.same = same;
}

/** Returns the tokens of a visit's model calls as a page shows them, or the home page's words for "not known". */
function tokensOf(visit) {
  if (visit.tokens.some(call => call.input_tokens === null || call.output_tokens === null)) return WORDS.tokensUnknown;
  const sum = key => visit.tokens.reduce((total, call) => total + call[key], 0);
  return WORDS.tokensInOut(sum("input_tokens"), sum("output_tokens"));
}

/**
 * Writes a step's time, its model calls and its tokens into the elements under `root` that
 * the page marks data-step-took, data-step-calls and data-step-tokens. A mark that the page
 * leaves out is skipped.
 */
export function showStepFacts(root, visit) {
  const facts = {"data-step-took": timeTaken(visit.tookMs), "data-step-calls": count(visit.tokens.length), "data-step-tokens": tokensOf(visit)};
  for (const [mark, value] of Object.entries(facts)) {
    const place = root.querySelector(`[${mark}]`);
    if (place) setText(place, value);
  }
}

/**
 * Fills a row of bars: each item of `list` names a step in data-bar-step, and holds a
 * drawing whose rectangle marked data-bar is as long as the step's time, against the
 * longest of them. The field named "took" gets the time in words.
 *
 * Throws an Error when the question never reached one of the steps.
 */
export function showBars(list, visits) {
  const rows = [...list.querySelectorAll("[data-bar-step]")].map(row => {
    const visit = visits.find(held => held.step === row.dataset.barStep);
    if (!visit) throw new Error(`The recording never reached the step ${row.dataset.barStep}.`);
    return [row, visit];
  });
  const longest = Math.max(1, ...rows.map(([, visit]) => visit.tookMs));
  for (const [row, visit] of rows) {
    const bar = row.querySelector("[data-bar]"), room = Number(bar.closest("svg").getAttribute("viewBox").split(" ")[2]);
    bar.setAttribute("width", (room * visit.tookMs / longest).toFixed(2));
    fill(row, {took: timeTaken(visit.tookMs)});
    row.dataset.took = visit.tookMs;
  }
}
