/**
 * Fills the deep dive "Write a draft" from the site's data files: each worked example's
 * question, the parts of the request that the answer model got, a customer's message that
 * one chunk quotes, the draft that came back, the way the question took out of the step,
 * and the path the question took.
 *
 * Each worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words;
 * - the chunks handed to the answer model, in order, and the words of one of them;
 * - the record that a look-up returned;
 * - the visit to this page's step: its draft, its time, its model call and its tokens;
 * - the answer's confidence, when the answer is this draft;
 * - how many ticket requests the question's steps saved.
 * An example shows only the parts that its HTML has a place for.
 *
 * What a test can read, besides what example.js and reply.js set:
 * - data-request-question: the question, in its place in the request, from the recording;
 * - data-chunks-count and data-records-count: the chunks and the records in the request;
 * - data-record-field: each field of the record, named by its key; in the element marked
 *   data-record-link: the link to the record's place;
 * - in the element marked data-note: data-chunk, the id of the chunk it quotes from, and
 *   data-place, that chunk's place among those handed over. data-note-text holds the
 *   paragraph, and its mark with data-mark="quote" the customer's message;
 * - data-tickets-saved: the ticket requests that the question's steps saved.
 */
import {fillDeepDive, keyedFacts, loadExamples, showPath, showWay, writeMarked} from "./example.js";
import {recordLink} from "./parts.js";
import {loadChunks, showChunks, showDraft, showStepFacts, visitTo} from "./reply.js";
import {fill} from "./templates.js";
import {setText} from "./text.js";
import {WORDS, count, keyWords, ordinal} from "./words.js";

const page = document.querySelector("[data-source-page]");
// A message that a chunk quotes: the words between the first pair of straight double quotes.
const QUOTED = /"([^"]+)"/;

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/**
 * Shows the record that the question's one look-up returned, with a link to its place.
 * Throws an Error unless exactly one look-up returned a record, because the page's
 * sentences about this example would then be wrong.
 */
function showRecord(element, recording) {
  const returned = recording.tool_evidence.filter(lookUp => lookUp.outcome === "ok");
  if (returned.length !== 1) throw new Error("The recording doesn't hold one record, for an example that shows one.");
  const [lookUp] = returned;
  marked(element, "data-record").replaceChildren(
    keyedFacts(Object.entries(lookUp.data).map(([key, value]) => [keyWords(key), value, key]), "data-record-field"));
  marked(element, "data-record-link").replaceChildren(recordLink(lookUp, WORDS.seeRecord));
  setText(marked(element, "data-records-count"), count(returned.length));
}

/**
 * Shows the paragraph of one chunk that quotes a customer's message, with the message
 * marked. `note` names the chunk by its place among those handed over, in data-note-place.
 *
 * Throws an Error when no chunk has that place, or its words quote nothing.
 */
function showNote(note, recording, handed, chunks) {
  const place = Number(note.dataset.notePlace), id = handed[place - 1];
  const hit = recording.trace.retrieval_steps.flatMap(search => search.hits).find(held => held.chunk_id === id);
  const paragraph = hit?.text.split(/\n\s*\n/).find(words => QUOTED.test(words));
  if (!paragraph) throw new Error("The chunk that the page names quotes no message.");
  const quoted = QUOTED.exec(paragraph);
  writeMarked(marked(note, "data-note-text"), paragraph, [{at: quoted.index + 1, length: quoted[1].length, mark: "quote", alt: true}]);
  showChunks(marked(note, "data-note-chunk"), chunks, [id]);
  fill(note, {place: ordinal(place)});
  note.dataset.chunk = id;
  note.dataset.place = place;
}

/**
 * Draws one worked example: a recorded question, the request for its draft, and the draft.
 *
 * Throws an Error when the recording never reached this page's step, ended at it, or holds
 * no draft there.
 */
function drawExample({element, recording, visits}, chunks) {
  const [visit, next] = visitTo(visits, page.dataset.step);
  const draft = visit.result.draft, question = recording.question.question;
  if (typeof draft?.text !== "string") throw new Error("The recording holds no draft for an example that shows one.");
  const handed = recording.trace.retrieved_chunk_ids;
  setText(marked(element, "data-question"), question);
  setText(marked(element, "data-chunks-count"), count(handed.length));

  const asked = marked(element, "data-request-question");
  if (asked) setText(asked, question);
  const found = marked(element, "data-chunks-found");
  if (found) showChunks(found, chunks, handed);
  if (marked(element, "data-record")) showRecord(element, recording);
  const note = marked(element, "data-note");
  if (note) showNote(note, recording, handed, chunks);
  const saved = marked(element, "data-tickets-saved");
  if (saved) setText(saved, count(visits.filter(held => held.result.ticket_request).length));

  // why: the draft step's result holds no confidence. The answer holds one, and it is this
  // draft's only when the draft went out as the answer, unchanged.
  const wentOut = recording.answer.text === draft.text;
  showDraft(marked(element, "data-draft"), draft, chunks, wentOut ? {confidence: recording.answer.confidence} : {});
  if (!wentOut) marked(element, "data-confidence")?.remove();
  showWay(marked(element, "data-way"), next.arrow.arrow, next.step);
  showStepFacts(element, visit);
  showPath(element, recording, visits, page.dataset.step);
}

fillDeepDive(page, async () => {
  const [chunks, examples] = await Promise.all([loadChunks(), loadExamples(page)]);
  for (const example of examples) drawExample(example, chunks);
});
