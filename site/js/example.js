/**
 * What the deep dives' worked examples share. A deep dive explains its step on recorded
 * questions. Each worked example is an element marked data-example, and data-recording
 * names its recorded question. This module loads the recordings, and draws the parts that
 * more than one deep dive shows: the question with its marked words, the way a question
 * took out of a step, the path it took through the loop, a card of facts, and the facts of
 * the recording.
 *
 * Every word comes from the page's own HTML, apart from those that must read as on the
 * home page, which come from words.js: a step's name, a time, and the labels of "This
 * recording". Every value from a data file reaches the page through text.js, so it shows as
 * text and is never read as markup.
 *
 * What a test can read inside a worked example:
 * - data-question: the question's words. A marked word has data-mark, with its kind;
 * - in the list marked data-path: one item for each step the question reached, in order.
 *   Each has data-step, the step's id. All but the first have data-arrow: the id of the
 *   arrow that led there;
 * - data-path-rows: the same steps as a table's rows, each with data-step;
 * - in an element marked data-way: data-arrow, an arrow's id, and data-step, the step it
 *   led to;
 * - data-run-date, data-run-model, data-run-prompt and data-run-data: the recording's facts,
 *   with data-run-review-model when the recording was made with answer review on.
 */
import {dataFile} from "./data.js";
import {block, facts, words} from "./parts.js";
import {visitsOf} from "./run.js";
import {copy} from "./templates.js";
import {appendText, textElement} from "./text.js";
import {LOOP_STEPS, WORDS, count, timeTaken} from "./words.js";

const STEPS = new Map(LOOP_STEPS.map(step => [step.id, step]));

/**
 * Loads the recording of every worked example under `page`, the element that the page
 * marks data-source-page. Returns one {element, recording, visits} for each example, in the
 * page's order. `visits` are the recording's visits, as run.js returns them. A recording
 * that two examples share is fetched once.
 *
 * Throws an Error when a recording can't be fetched or holds no step.
 */
export async function loadExamples(page) {
  const elements = [...page.querySelectorAll("[data-example][data-recording]")];
  const ids = [...new Set(elements.map(element => element.dataset.recording))];
  const recordings = await Promise.all(ids.map(id => dataFile(`/data/recordings/${encodeURIComponent(id)}.json`)));
  const held = new Map(ids.map((id, index) => [id, {recording: recordings[index], visits: visitsOf(recordings[index])}]));
  return elements.map(element => ({element, ...held.get(element.dataset.recording)}));
}

/**
 * Returns where `phrase` stands in `text`, as a list of {at, length, mark, alt} for
 * `writeMarked`: one for each place, whatever its capital letters. `mark` names the kind
 * of word, and `alt` asks for the second mark colour.
 */
export function spansOf(text, phrase, mark = "", alt = false) {
  const spans = [], low = text.toLowerCase(), wanted = phrase.toLowerCase();
  if (!wanted) return spans;
  for (let at = low.indexOf(wanted); at >= 0; at = low.indexOf(wanted, at + wanted.length)) {
    spans.push({at, length: wanted.length, mark, alt});
  }
  return spans;
}

/**
 * Writes `text` into `box`, with each span of `spans` inside a mark element. A span is
 * {at, length, mark, alt}: where it starts, how many characters it has, the kind of word
 * for data-mark, and whether it takes the second mark colour. A span that overlaps an
 * earlier one is left out.
 */
export function writeMarked(box, text, spans) {
  box.replaceChildren();
  let from = 0;
  for (const span of [...spans].sort((a, b) => a.at - b.at)) {
    if (span.at < from) continue;
    if (span.at > from) appendText(box, text.slice(from, span.at));
    const marked = textElement("mark", text.slice(span.at, span.at + span.length));
    if (span.mark) marked.dataset.mark = span.mark;
    if (span.alt) marked.classList.add("alt");
    box.append(marked);
    from = span.at + span.length;
  }
  if (from < text.length) appendText(box, text.slice(from));
}

/**
 * Returns a step of the loop as a station: its name, in its kind's colour. Throws an Error
 * for a step that the loop doesn't have.
 */
export function station(id) {
  const step = STEPS.get(id);
  if (!step) throw new Error(`A recording names a step that the loop doesn't have: ${id}.`);
  const sign = words("span", step.name, "station");
  sign.dataset.kind = step.kind;
  return sign;
}

/**
 * Fills `slot` with the way a question took out of a step: the page's words for the arrow
 * `arrow`, an arrow, and the station of `step`, the step it led to. The page's words are in
 * its template "ways", one element for each arrow, marked data-arrow with the arrow's id.
 * The slot gets data-arrow and data-step, so that a test can read both.
 *
 * Throws an Error when the page has no words for the arrow.
 */
export function showWay(slot, arrow, step) {
  const label = copy("ways").querySelector(`[data-arrow="${CSS.escape(arrow)}"]`);
  if (!label) throw new Error(`The page has no words for the arrow ${arrow}.`);
  label.removeAttribute("data-arrow");
  const way = copy("way");
  way.querySelector('[data-slot="label"]').replaceWith(label);
  way.querySelector('[data-slot="station"]').replaceWith(station(step));
  slot.replaceChildren(way);
  slot.dataset.arrow = arrow;
  slot.dataset.step = step;
}

/** Returns how many model calls the steps `visits` made in all, as the page shows it. */
export const modelCalls = visits => count(visits.reduce((sum, visit) => sum + visit.tokens.length, 0));

/**
 * Makes a list of facts whose values a test can find. `rows` are [name, value, key]: a
 * name in the page's words, a value from a data file, and the value's key in that file.
 * Each value is marked with the attribute `mark`, set to its key.
 */
export function keyedFacts(rows, mark) {
  return block("dl", "facts", rows.map(([name, value, key]) => {
    const cell = words("dd", value);
    cell.setAttribute(mark, key);
    return [words("dt", name), cell];
  }));
}

/**
 * Fills the element marked data-this-recording under `root` with the facts of a recording,
 * from its header, with the home page's labels. A recording made with answer review on
 * names its answer-review model too, as the home page does.
 */
export function showRecording(root, header) {
  const part = root.querySelector("[data-this-recording]");
  part.replaceChildren(words("h3", WORDS.thisRun), facts([
    [WORDS.runDate, header.run_at.slice(0, 10), "data-run-date"],
    [WORDS.runModel, header.answer_model.name, "data-run-model"],
    ...header.review_on ? [[WORDS.runReviewModel, header.review_model, "data-run-review-model"]] : [],
    [WORDS.runPrompt, header.prompt_version, "data-run-prompt"],
    [WORDS.runData, header.data_version, "data-run-data"],
  ]));
  part.hidden = false;
}

/**
 * Fills the part of a worked example marked data-path-part, from the page's template
 * "path": the path the question took, the same path as a table, and the facts of its
 * recording. `here` is the id of the step that the page explains, whose stations are filled.
 * A step that answer review skipped, because it was off, says so.
 */
export function showPath(example, recording, visits, here) {
  const part = example.querySelector("[data-path-part]");
  part.replaceChildren(copy("path"));
  const sign = visit => {
    const made = station(visit.step);
    if (visit.step === here) made.classList.add("is-here");
    if (visit.result.review_on === false) made.append(" ", words("span", WORDS.stepOff, "station-off"));
    return made;
  };
  part.querySelector("[data-path]").replaceChildren(...visits.map(visit => {
    const stop = block("li", "", sign(visit));
    stop.dataset.step = visit.step;
    if (visit.arrow) stop.dataset.arrow = visit.arrow.arrow;
    return stop;
  }));
  part.querySelector("[data-path-rows]").replaceChildren(...visits.map(visit => {
    const head = words("th", STEPS.get(visit.step).name);
    head.scope = "row";
    const row = block("tr", "", head, words("td", timeTaken(visit.tookMs)), words("td", count(visit.tokens.length)));
    row.dataset.step = visit.step;
    return row;
  }));
  showRecording(part, recording.header);
}

/**
 * Runs `draw`, which fills a deep dive from its data files, and sets data-page-state on
 * `page`: "ready" once it has drawn, or "failed" when it threw. When it fails, the page
 * shows the line it marks data-load-error, and each picture keeps the words that describe
 * it. Throws the Error that stopped it, so that the browser's console names it.
 */
export async function fillDeepDive(page, draw) {
  try {
    await draw();
    page.dataset.pageState = "ready";
  } catch (error) {
    page.dataset.pageState = "failed";
    page.querySelector("[data-load-error]").hidden = false;
    throw error;
  }
}
