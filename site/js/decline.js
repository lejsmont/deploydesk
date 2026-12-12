/**
 * Fills the deep dive "Decline" from the site's data files: the worked example's question,
 * the way into the decline, the reason that DeployDesk recorded, the reply as its three
 * parts and whole, what the question's model calls cost, and the path the question took.
 *
 * The worked example is one question that DeployDesk declined, which the page's HTML names
 * in data-recording. This script reads from the recording:
 * - the question's words;
 * - the arrow into this page's step, and the step that it came from;
 * - the decline's reason: the sentence that the trace keeps as the deficiency's detail;
 * - the answer: its words, its count of citations and its handoff choice;
 * - each model call's tokens and the recording's prices, for the cost.
 *
 * The page's sentences about the example hold only for a question that was declined before
 * any search, and whose reply is the fixed start, the recorded reason and the fixed end. So
 * this script stops when:
 * - the recording holds chunks that a search found, a visit to "Write a draft" or a reading
 *   of answer review, and the example has no place for it. A place is an element marked
 *   data-chunks-found, data-drafted or data-reading. The example has none of them today;
 * - the recording keeps no reason, or its reply doesn't hold that reason with words before
 *   it and after it.
 *
 * What a test can read, besides what example.js and end.js set:
 * - data-decline-reason: the recorded reason;
 * - on the element marked data-way: data-from, the id of the step that the question came
 *   from;
 * - under data-reply-parts: the reply's three parts, each marked data-reply-part with
 *   "start", "reason" or "end".
 */
import {endOf, showReply, showRun, stepsOf} from "./end.js";
import {fillDeepDive, loadExamples, showPath, showWay, station} from "./example.js";
import {copy} from "./templates.js";
import {setText} from "./text.js";

const page = document.querySelector("[data-source-page]");

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Throws an Error unless the example has as many places as its recording needs, for each
 * thing a recording can hold that the page's sentences depend on. `needs` maps the mark of
 * a place to the count that the recording needs.
 */
function holdPlaces(element, needs) {
  for (const [mark, wanted] of Object.entries(needs)) {
    const places = element.querySelectorAll(`[${mark}]`).length;
    if (places !== wanted) throw new Error(`The example has ${places} places marked ${mark}, and its recording needs ${wanted}.`);
  }
}

/**
 * Returns a decline's reply as {start, reason, end}: the words before `reason`, the reason,
 * and the words after it. Throws an Error when the reply doesn't hold the reason, or has
 * no words before it or after it.
 */
function partsOf(reply, reason) {
  const at = reason ? reply.indexOf(reason) : -1;
  const parts = {start: reply.slice(0, Math.max(at, 0)).trim(), reason, end: at < 0 ? "" : reply.slice(at + reason.length).trim()};
  if (at < 0 || !parts.start || !parts.end) throw new Error("The recorded reply isn't a start, the recorded reason and an end.");
  return parts;
}

/**
 * Draws the worked example: a recorded question, the way into its decline, the reason and
 * the reply.
 *
 * Throws an Error when the recording doesn't end at this page's step, when it holds a
 * search's chunks, a draft or a reading that the example has no place for, or when its
 * reply isn't a start, the recorded reason and an end.
 */
function drawExample({element, recording, visits}) {
  const [last, before] = endOf(visits, stepsOf(page));
  const {trace, answer} = recording;
  holdPlaces(element, {
    "data-chunks-found": trace.retrieved_chunk_ids.length ? 1 : 0,
    "data-drafted": visits.filter(visit => visit.step === "draft").length,
    "data-reading": trace.reviews.length,
  });
  const reason = trace.deficiency?.detail, parts = partsOf(answer.text, reason);
  setText(marked(element, "data-question"), recording.question.question);

  const way = marked(element, "data-way");
  showWay(way, last.arrow.arrow, last.step);
  way.querySelector('[data-slot="from"]').replaceWith(station(before.step));
  way.dataset.from = before.step;

  setText(marked(element, "data-decline-reason"), reason);
  const drawn = copy("reply-parts");
  for (const part of drawn.querySelectorAll("[data-reply-part]")) setText(part, parts[part.dataset.replyPart]);
  marked(element, "data-reply-parts").replaceChildren(drawn);
  showReply(marked(element, "data-reply"), answer);

  showRun(element, recording, visits);
  showPath(element, recording, visits, last.step);
}

fillDeepDive(page, async () => {
  for (const example of await loadExamples(page)) drawExample(example);
});
