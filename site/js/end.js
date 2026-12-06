/**
 * What three deep dives share: "Answer, or a handoff that the draft wrote", "Decline" and
 * "Hand off". Each explains a step that ends a question. So a worked example shows the way
 * into its step, where the other deep dives show the way out, and the reply that the
 * support agent got. This module finds where a recorded question ended, and draws:
 * - the reply: its words, the chunks it cites, its confidence, and whether a billing
 *   specialist must answer;
 * - what the question's steps took together: their time, their model calls and their cost.
 * A page draws the way into its step with `showWay` from example.js, given the last arrow
 * and the last step.
 *
 * Every word comes from the page's own HTML, apart from those that must read as on the home
 * page, which come from words.js: a time, a count and an amount of dollars. Every value
 * from a data file reaches the page through text.js, so it shows as text and is never read
 * as markup.
 *
 * What a test can read:
 * - on the element that a reply is drawn in: data-hands-off, "true" or "false". Inside it,
 *   data-reply-text holds the reply's words, each item under data-reply-cites has
 *   data-chunk, and the fields named "cites" and "confidence" hold the count of its
 *   citations and its confidence;
 * - data-run-took, data-run-calls and data-run-cost: the time of every step together, the
 *   model calls of every step together, and what those calls cost.
 */
import {modelCalls} from "./example.js";
import {showChunks} from "./reply.js";
import {runCost} from "./run.js";
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";
import {WORDS, count, dollars, runTimeTaken} from "./words.js";

/**
 * Returns the ids of the steps that `page` explains: the one in its data-step, then any in
 * data-shared-step, with a space between.
 * why: the loop's two handoff steps share one deep dive.
 */
export function stepsOf(page) {
  return [page.dataset.step, ...(page.dataset.sharedStep ?? "").split(" ").filter(Boolean)];
}

/**
 * Returns [last, before]: the visit that ended a recorded question, and the visit before
 * it. `steps` are the ids of the steps that the page explains. Throws an Error when the
 * question ended at another step, or no arrow led to its last step.
 */
export function endOf(visits, steps) {
  const last = visits.at(-1), before = visits.at(-2);
  if (!steps.includes(last.step) || !before || !last.arrow) throw new Error("A recording doesn't end at this page's step.");
  return [last, before];
}

/**
 * Draws the reply that the support agent got in `slot`, from the page's template "reply".
 * `answer` is a recording's answer. `chunks` is the Map from `loadChunks` in reply.js, which
 * a page needs only when its template has a list marked data-reply-cites.
 *
 * The template holds one line for a reply that says a billing specialist must answer and
 * one for a reply that doesn't, each marked data-when-hands-off with "true" or "false".
 * Only the line that fits this reply is kept.
 */
export function showReply(slot, answer, chunks) {
  const drawn = fill(copy("reply"), {cites: count(answer.citations.length), confidence: answer.confidence});
  setText(drawn.querySelector("[data-reply-text]"), answer.text);
  const cites = drawn.querySelector("[data-reply-cites]");
  if (cites) showChunks(cites, chunks, answer.citations.map(cited => cited.chunk_id));
  for (const line of drawn.querySelectorAll("[data-when-hands-off]")) {
    if (line.dataset.whenHandsOff !== String(answer.needs_escalation)) line.remove();
  }
  slot.replaceChildren(drawn);
  slot.dataset.handsOff = answer.needs_escalation;
}

/**
 * Writes what a question's steps took together into the elements under `root` that the
 * page marks data-run-took, data-run-calls and data-run-cost. A mark that the page leaves
 * out is skipped. A cost that can't be known shows the home page's words for that. So does
 * a time of 0, which says only that each step took under 1 ms.
 */
export function showRun(root, recording, visits) {
  const cost = runCost(recording, visits);
  const facts = {
    "data-run-took": runTimeTaken(visits.reduce((sum, visit) => sum + visit.tookMs, 0)),
    "data-run-calls": modelCalls(visits),
    "data-run-cost": cost === null ? WORDS.costUnknown : dollars(cost),
  };
  for (const [mark, value] of Object.entries(facts)) {
    const place = root.querySelector(`[${mark}]`);
    if (place) setText(place, value);
  }
}
