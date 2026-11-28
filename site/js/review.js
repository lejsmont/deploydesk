/**
 * Fills the deep dive "Review, if switched on" from the site's data files: the worked
 * example's question, the draft that answer review read, the chunks DeployDesk found, the
 * verdict of the answer-review model with its reason and the chunks the reason relies on,
 * whether the draft went out unchanged, the time of the draft and of the review, and the
 * path the question took. It also writes how many policy documents DeployDesk has today.
 *
 * The worked example is one question recorded with answer review on, which the page's HTML
 * names in data-recording. This script reads from the recording:
 * - the question's words;
 * - the chunks found for the question, in order;
 * - the draft that the step before checked, and that check's verdict;
 * - the review: its verdict, its reason and the chunks it names;
 * - the answer, to say whether it is the draft, unchanged;
 * - the visit to this page's step: its time, its model call and its tokens;
 * - the arrow out of that step, and the step it led to.
 * It reads the count of policy documents from manifest.json.
 *
 * The recorded reason names chunks by their ids. A page never shows a chunk's id, so each
 * one becomes a link to that chunk, named by its document's title and its number.
 *
 * What a test can read, besides what example.js and reply.js set:
 * - data-check-verdict and data-review-verdict: the two verdicts, as the recording words them;
 * - data-review-reason: the reason, with a link for each chunk it names;
 * - under data-review-names: one item for each chunk that the review names, with data-chunk;
 * - on the element marked data-went-out: data-same, "true" when the answer is the draft;
 * - data-policy-documents: the count of policy documents.
 */
import {dataFile} from "./data.js";
import {fillDeepDive, loadExamples, showPath, showWay} from "./example.js";
import {chunkLink} from "./parts.js";
import {loadChunks, showBars, showChunks, showDraft, showStepFacts, visitTo} from "./reply.js";
import {copy, fill} from "./templates.js";
import {appendText, setText} from "./text.js";
import {count} from "./words.js";

const page = document.querySelector("[data-source-page]");
// A chunk's id, as a recorded reason writes it: its document's file name, two colons, the
// word "chunk" and its number counted from 0.
// why: policies.json gives every chunk an id of this form. A reason that names a chunk in
// another form would show the id, and the browser check reads the reason for one.
const CHUNK_ID = /[\w.-]+::chunk-\d+/g;

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Writes a recorded reason into `box`, with each chunk id replaced by a link to that chunk.
 * Throws an Error when the reason names a chunk that the policy documents don't hold.
 */
function writeReason(box, reason, chunks) {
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
 * Draws the worked example: a recorded question, the draft that answer review read, and
 * what answer review made of it.
 *
 * Throws an Error when the recording never reached this page's step, ended at it, or holds
 * no review or no checked draft for it.
 */
function drawExample({element, recording, visits}, chunks) {
  const [visit, next] = visitTo(visits, page.dataset.step);
  const review = recording.trace.reviews[visit.pass - 1];
  const checked = visits[visit.place - 2]?.result.checked_replies?.at(-1);
  if (!review || typeof checked?.reply?.text !== "string") {
    throw new Error("The recording holds no answer review, or no checked draft, for an example that shows them.");
  }
  const draft = checked.reply, found = recording.trace.retrieved_chunk_ids;
  const tags = {cited: draft.citations.map(held => held.chunk_id), named: review.cited_chunk_ids};
  setText(marked(element, "data-question"), recording.question.question);
  showDraft(marked(element, "data-draft"), draft, chunks);
  setText(marked(element, "data-check-verdict"), checked.verdict);
  showChunks(marked(element, "data-chunks-found"), chunks, found, tags);

  setText(marked(element, "data-review-verdict"), review.verdict);
  writeReason(marked(element, "data-review-reason"), review.reason, chunks);
  showChunks(marked(element, "data-review-names"), chunks, review.cited_chunk_ids);
  fill(element, {found: count(found.length), names: count(review.cited_chunk_ids.length)});

  const same = isDraft(recording.answer, draft), wentOut = marked(element, "data-went-out");
  wentOut.replaceChildren(copy("went-out").querySelector(`[data-when-same="${same}"]`));
  wentOut.dataset.same = same;
  showBars(marked(element, "data-bars"), visits);
  showWay(marked(element, "data-way"), next.arrow.arrow, next.step);
  showStepFacts(element, visit);
  showPath(element, recording, visits, page.dataset.step);
}

fillDeepDive(page, async () => {
  const [manifest, chunks, examples] = await Promise.all([dataFile("/data/manifest.json"), loadChunks(), loadExamples(page)]);
  for (const place of page.querySelectorAll("[data-policy-documents]")) setText(place, count(manifest.policy_documents));
  for (const example of examples) drawExample(example, chunks);
});
