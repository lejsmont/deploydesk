/**
 * Fills the deep dive "Answer, or a handoff that the draft wrote" from the site's data
 * files: each worked example's question, the draft that the step sent out, the chunks
 * DeployDesk found, whether answer review was on, the way the question took into the step,
 * the reply, whether the reply is the draft, and the path the question took.
 *
 * Each worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words;
 * - the chunks found for the question, in order;
 * - the last draft that the check passed, and that check's verdict;
 * - the last visit to "Write a draft": its time, its model call and its tokens;
 * - whether the recording was made with answer review on;
 * - the arrow into this page's step, which ends the question;
 * - the answer: its words, its citations, its confidence and its handoff choice.
 * An example shows only the parts that its HTML has a place for.
 *
 * What a test can read, besides what example.js, reply.js and end.js set:
 * - data-check-verdict: the check's verdict, as the recording words it;
 * - on the element marked data-review-state: data-review-on, "true" or "false".
 */
import {endOf, showReply, stepsOf} from "./end.js";
import {fillDeepDive, loadExamples, showPath, showWay} from "./example.js";
import {loadChunks, showChunks, showDraft, showStepFacts, showWentOut} from "./reply.js";
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";
import {count} from "./words.js";

const page = document.querySelector("[data-source-page]");

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Draws one worked example: a recorded question, the checked draft, and the reply that
 * went out.
 *
 * Throws an Error when the recording doesn't end at this page's step, or holds no draft
 * that the check read.
 */
function drawExample({element, recording, visits}, chunks) {
  const [last] = endOf(visits, stepsOf(page));
  const wrote = visits.findLast(visit => visit.step === "draft");
  const checked = visits.findLast(visit => visit.step === "check")?.result.checked_replies?.at(-1);
  if (!wrote || typeof checked?.reply?.text !== "string") throw new Error("The recording holds no checked draft for an example that shows one.");

  const draft = checked.reply, found = recording.trace.retrieved_chunk_ids;
  setText(marked(element, "data-question"), recording.question.question);
  showDraft(marked(element, "data-draft"), draft, chunks);
  showStepFacts(element, wrote);
  setText(marked(element, "data-check-verdict"), checked.verdict);
  fill(element, {found: count(found.length)});
  const list = marked(element, "data-chunks-found");
  if (list) showChunks(list, chunks, found, {cited: draft.citations.map(held => held.chunk_id)});

  const reviewOn = recording.header.review_on, state = marked(element, "data-review-state");
  state.replaceChildren(copy("review-states").querySelector(`[data-when-review-on="${reviewOn}"]`));
  state.dataset.reviewOn = reviewOn;
  showWay(marked(element, "data-way"), last.arrow.arrow, last.step);
  showReply(marked(element, "data-reply"), recording.answer, chunks);
  showWentOut(marked(element, "data-went-out"), recording.answer, draft);
  showPath(element, recording, visits, last.step);
}

fillDeepDive(page, async () => {
  const [chunks, examples] = await Promise.all([loadChunks(), loadExamples(page)]);
  for (const example of examples) drawExample(example, chunks);
});
