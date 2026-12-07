/**
 * Fills the deep dive "Look up the account" from the site's data files: how many records
 * each file holds, each worked example's question, its look-up, the record the look-up
 * returned, the way the question took out of the step, what the record changed, and the
 * path the question took.
 *
 * Each worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words, and the id that the look-up asked for;
 * - the visit to this page's step: its time, its model calls and the record it returned;
 * - the look-up's name, its id and its outcome;
 * - the arrow out of that step, and the step it led to;
 * - what the search added to the question's words, and the answer.
 * It reads the count of records in each file from fixtures.json.
 *
 * What a test can read is listed in the page's HTML and in example.js.
 */
import {dataFile} from "./data.js";
import {fillDeepDive, keyedFacts, loadExamples, modelCalls, showPath, showWay, spansOf, writeMarked} from "./example.js";
import {recordLink, words} from "./parts.js";
import {searchParts} from "./run.js";
import {fill} from "./templates.js";
import {setText} from "./text.js";
import {MAX_RECORD_AGE_DAYS, WORDS, count, keyWords, timeTaken} from "./words.js";

const page = document.querySelector("[data-source-page]");
// A value of a record is marked in the answer when it has at least this many characters.
// why: a shorter value, such as a seat count of 12, also stands inside other words and
// numbers. Before lowering it, read the marked words of each example on the page.
const SHORTEST_MARKED_VALUE = 4;

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Writes, in each pile of the page, how many records its file holds. A pile names its file
 * of fixtures.json in data-file. Throws an Error when fixtures.json lacks the file.
 */
function drawPiles(fixtures) {
  for (const pile of page.querySelectorAll("[data-file]")) {
    const records = fixtures[pile.dataset.file];
    if (!Array.isArray(records)) throw new Error("The account records lack a file that the page names.");
    fill(pile, {count: count(records.length)});
    pile.dataset.count = records.length;
  }
}

/** Fills the card of a look-up: its name in words, the id it asked for, and its outcome. */
function showLookUp(card, lookUp) {
  const name = words("h5", `${WORDS.lookUp} ${keyWords(lookUp.name)}`);
  name.dataset.lookUpName = "";
  card.replaceChildren(name, keyedFacts([
    ...Object.entries(lookUp.args).map(([key, value]) => [keyWords(key), value, key]),
    [WORDS.outcome, lookUp.outcome, "outcome"],
  ], "data-look-up-field"));
}

/**
 * Returns the spans to mark in the answer: each place where a value of the record stands.
 * Only a value that is text, and long enough to stand out, is marked.
 */
function valueSpans(answer, record) {
  return Object.values(record)
    .filter(value => typeof value === "string" && value.length >= SHORTEST_MARKED_VALUE)
    .flatMap(value => spansOf(answer, value, "value"));
}

/**
 * Draws one worked example: a recorded question, the look-up it needed, and what followed.
 * An example shows only the parts that its HTML has a place for.
 *
 * Throws an Error when the recording never reached this page's step, ended at it, or holds
 * no record for an example that shows one.
 */
function drawExample({element, recording, visits}) {
  const at = visits.findIndex(visit => visit.step === page.dataset.step);
  const visit = visits[at], next = visits[at + 1];
  if (!visit || !next) throw new Error("A recording never reached this page's step, or ends at it.");
  const lookUp = recording.tool_evidence[visit.pass - 1], record = visit.result.look_up_record?.data;
  const question = recording.question.question;
  writeMarked(marked(element, "data-question"), question,
    Object.values(lookUp.args).flatMap(id => spansOf(question, id, "id", true)));
  showLookUp(marked(element, "data-look-up"), lookUp);

  const held = marked(element, "data-record");
  if (held) {
    if (!record) throw new Error("The recording holds no record for an example that shows one.");
    held.replaceChildren(keyedFacts(Object.entries(record).map(([key, value]) => [keyWords(key), value, key]), "data-record-field"));
    marked(element, "data-record-link").replaceChildren(recordLink(lookUp, WORDS.seeRecord));
  }
  showWay(marked(element, "data-way"), next.arrow.arrow, next.step);
  setText(marked(element, "data-step-took"), timeTaken(visit.tookMs));
  const calls = marked(element, "data-step-calls"), runCalls = marked(element, "data-run-calls");
  if (calls) setText(calls, modelCalls([visit]));
  if (runCalls) setText(runCalls, modelCalls(visits));

  const added = marked(element, "data-search-added");
  if (added) {
    const [, facts] = searchParts(recording.trace.retrieval_steps[0]?.query ?? "");
    if (!facts) throw new Error("The recorded search added no account facts for an example that shows them.");
    setText(added, facts);
  }
  const answer = marked(element, "data-answer");
  // why: a look-up that failed returned no record, so its reply holds no value to mark.
  if (answer) writeMarked(answer, recording.answer.text, record ? valueSpans(recording.answer.text, record) : []);
  showPath(element, recording, visits, page.dataset.step);
}

fillDeepDive(page, async () => {
  const [fixtures, examples] = await Promise.all([dataFile("/data/fixtures.json"), loadExamples(page)]);
  drawPiles(fixtures);
  for (const rule of page.querySelectorAll("[data-max-age-days]")) setText(rule, count(MAX_RECORD_AGE_DAYS));
  for (const example of examples) drawExample(example);
});
