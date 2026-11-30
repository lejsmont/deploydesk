/**
 * Fills the deep dive "Decline" from the site's data files: the worked example's question,
 * the chunks that the search found, each draft with its check's verdict, each reading of
 * answer review with its verdict and its reason, the way into the decline, the reply, each
 * draft's and each reading's time, what the question's model calls cost, and the path the
 * question took.
 *
 * The worked example is one question recorded with answer review on, which the page's HTML
 * names in data-recording. This script reads from the recording:
 * - the question's words;
 * - the chunks found for the question, in order;
 * - each visit to "Check the result": the last reply it checked, and that reply's verdict;
 * - each review: its verdict and its reason, with its visit's time, model call and tokens;
 * - the arrow into this page's step;
 * - the answer: its words, its citations and its handoff choice;
 * - each model call's tokens and the recording's prices, for the cost.
 *
 * The page's HTML holds one place for each draft, marked data-drafted with the draft's
 * number, and one for each reading, marked data-reading. A draft here is one that the check
 * read. This script stops when the recording holds more drafts or readings than the page
 * has places for, or fewer, because the page's sentences about the example would then be
 * wrong.
 *
 * A recording words a verdict as code does. The page's template "verdicts" holds its own
 * words for each, and a verdict that the page has no words for shows as the recording
 * words it.
 *
 * What a test can read, besides what example.js, reply.js and end.js set:
 * - in each place marked data-drafted: the draft, as reply.js marks one, and
 *   data-check-verdict, the check's verdict as the recording words it;
 * - in each place marked data-reading: on the element marked data-review-verdict,
 *   data-verdict, the verdict as the recording words it; data-review-reason, the reason;
 *   and the reading's time, model calls and tokens, as reply.js marks them.
 */
import {endOf, showReply, showRun, stepsOf} from "./end.js";
import {fillDeepDive, loadExamples, showPath, showWay} from "./example.js";
import {loadChunks, showBars, showChunks, showDraft, showStepFacts, writeReason} from "./reply.js";
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";
import {count} from "./words.js";

const page = document.querySelector("[data-source-page]");

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Returns the places that the example marks with `mark`, in the order of their numbers.
 * Throws an Error unless the example has exactly `wanted` of them, numbered from 1.
 */
function placesFor(element, mark, wanted) {
  const places = [...element.querySelectorAll(`[${mark}]`)].sort((first, second) => first.getAttribute(mark) - second.getAttribute(mark));
  if (places.length !== wanted || places.some((place, index) => Number(place.getAttribute(mark)) !== index + 1)) {
    throw new Error(`The example has ${places.length} places marked ${mark}, and its recording needs ${wanted}.`);
  }
  return places;
}

/** Writes a verdict of answer review into `place`: the page's words for it, with the recording's word in data-verdict. */
function showVerdict(place, verdict) {
  const worded = copy("verdicts").querySelector(`[data-verdict="${CSS.escape(verdict)}"]`);
  setText(place, worded ? worded.textContent : verdict);
  place.dataset.verdict = verdict;
}

/**
 * Draws the worked example: a recorded question, its drafts, its readings and its decline.
 *
 * Throws an Error when the recording doesn't end at this page's step, or holds another
 * count of answer reviews than of visits to answer review.
 */
function drawExample({element, recording, visits}, chunks) {
  const [last] = endOf(visits, stepsOf(page));
  const found = recording.trace.retrieved_chunk_ids, reviews = recording.trace.reviews;
  const checks = visits.filter(visit => visit.step === "check"), readings = visits.filter(visit => visit.step === "review");
  if (reviews.length !== readings.length) throw new Error("The recording's answer reviews don't match its visits to answer review.");
  setText(marked(element, "data-question"), recording.question.question);
  showChunks(marked(element, "data-chunks-found"), chunks, found);
  fill(element, {found: count(found.length)});

  placesFor(element, "data-drafted", checks.length).forEach((place, index) => {
    const checked = checks[index].result.checked_replies?.at(-1);
    if (typeof checked?.reply?.text !== "string") throw new Error("The recording holds no checked draft for an example that shows one.");
    showDraft(marked(place, "data-draft"), checked.reply, chunks);
    setText(marked(place, "data-check-verdict"), checked.verdict);
  });
  placesFor(element, "data-reading", reviews.length).forEach((place, index) => {
    showVerdict(marked(place, "data-review-verdict"), reviews[index].verdict);
    writeReason(marked(place, "data-review-reason"), reviews[index].reason, chunks);
    showStepFacts(place, readings[index]);
  });

  showWay(marked(element, "data-way"), last.arrow.arrow, last.step);
  showReply(marked(element, "data-reply"), recording.answer, chunks);
  showBars(marked(element, "data-bars"), visits);
  showRun(element, recording, visits);
  showPath(element, recording, visits, last.step);
}

fillDeepDive(page, async () => {
  const [chunks, examples] = await Promise.all([loadChunks(), loadExamples(page)]);
  for (const example of examples) drawExample(example, chunks);
});
