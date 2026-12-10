/**
 * Fills the deep dive "Check the result" from the site's data files: each worked example's
 * question, the reply that the step checked, the chunks DeployDesk found with those the
 * reply cites, the check's verdict, the way the question took out of the step, and the path
 * the question took.
 *
 * Each worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words;
 * - the chunks found for the question, in order;
 * - the account records that the question's look-ups found;
 * - the visit to this page's step: the last reply it checked, that reply's verdict, the
 *   step's time and its model calls;
 * - the arrow out of that step, and the step it led to.
 *
 * The page's HTML lists the four checks beside each example. Its template "results" holds
 * the page's word for a verdict, on an element marked data-result with the verdict as the
 * recording words it. Each row that holds a place marked data-result-slot gets that word, or
 * nothing when the page has no word for the recorded verdict.
 *
 * The row of the fourth check, which compares a draft's account facts with the record, holds
 * no such place while its recording is older than that check. Its words are the page's own.
 * This script fills only its values: how many look-ups found a record, and each record's plan.
 * It doesn't read the draft's account facts itself.
 * why: the rule for reading them is DeployDesk's code, and a second copy here could differ.
 *
 * What a test can read, besides what example.js and reply.js set:
 * - data-check-verdict: the verdict, as the recording words it;
 * - the fields named "found", "cites" and "cites-found": how many chunks DeployDesk found,
 *   how many the reply cites, and how many of those DeployDesk found;
 * - the fields named "records" and "record-plan": how many look-ups found a record, and the
 *   plan of each record found, with a comma between two.
 */
import {fillDeepDive, loadExamples, showPath, showWay} from "./example.js";
import {loadChunks, showChunks, showDraft, showStepFacts, visitTo} from "./reply.js";
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";
import {count} from "./words.js";

const page = document.querySelector("[data-source-page]");

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Draws one worked example: a recorded question, the reply that this step checked, and
 * what the check found.
 *
 * Throws an Error when the recording never reached this page's step, ended at it, or holds
 * no draft there.
 */
function drawExample({element, recording, visits}, chunks) {
  const [visit, next] = visitTo(visits, page.dataset.step);
  const checked = visit.result.checked_replies?.at(-1);
  if (typeof checked?.reply?.text !== "string") throw new Error("The recording holds no checked draft for an example that shows one.");

  const found = recording.trace.retrieved_chunk_ids, cited = checked.reply.citations.map(held => held.chunk_id);
  setText(marked(element, "data-question"), recording.question.question);
  showDraft(marked(element, "data-draft"), checked.reply, chunks);
  const list = marked(element, "data-chunks-found");
  if (list) showChunks(list, chunks, found, {cited});
  const records = visits.map(held => held.result.look_up_record?.data).filter(Boolean);
  fill(element, {
    found: count(found.length), cites: count(cited.length), "cites-found": count(cited.filter(id => found.includes(id)).length),
    records: count(records.length), "record-plan": records.map(record => record.plan).filter(Boolean).join(", "),
  });
  setText(marked(element, "data-check-verdict"), checked.verdict);
  const result = copy("results").querySelector(`[data-result="${CSS.escape(checked.verdict)}"]`);
  for (const slot of element.querySelectorAll("[data-result-slot]")) slot.replaceChildren(...result ? [result.cloneNode(true)] : []);
  showWay(marked(element, "data-way"), next.arrow.arrow, next.step);
  showStepFacts(element, visit);
  showPath(element, recording, visits, page.dataset.step);
}

fillDeepDive(page, async () => {
  const [chunks, examples] = await Promise.all([loadChunks(), loadExamples(page)]);
  for (const example of examples) drawExample(example, chunks);
});
