/**
 * Fills the deep dive "Read the question" from the site's data files: each worked example's
 * question, the ticket request that the step saved, the way the question took out of the
 * step, the step's time and model calls, and the path the question took.
 *
 * Each worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words;
 * - the first step, which is this page's: its time, its model calls and, when it saved one,
 *   its ticket request;
 * - the arrow out of that step, and the step it led to;
 * - the id of the saved ticket request, from the answer.
 *
 * The page's HTML holds the step's lists of words. This script marks, in a recorded
 * question, the words that those lists hold, so the lists and the marks can't disagree.
 * An example names the marks it wants in data-marks: "change" for a request followed by a
 * change word, with the customer id, and "tool" for a word that asks for a tool, with the
 * tools' names.
 *
 * What a test can read is listed in the page's HTML and in example.js.
 */
import {fillDeepDive, keyedFacts, loadExamples, modelCalls, showPath, showWay, spansOf, writeMarked} from "./example.js";
import {setText} from "./text.js";
import {WORDS, keyWords, timeTaken} from "./words.js";

const page = document.querySelector("[data-source-page]");

/** Returns the words of the page's list named `name`, such as the change words. */
const listed = name => [...page.querySelectorAll(`[data-word-list="${name}"] [data-word]`)].map(word => word.textContent.trim());

/** Returns `words` as one pattern that finds any of them, whatever their capital letters. */
const anyOf = words => `(?:${words.map(word => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+")).join("|")})`;

/**
 * Returns the spans to mark in a request for a change: the first place where a request
 * word of the page's list is followed by a change word of its list, and each place where
 * the ticket request's customer id stands.
 *
 * Throws an Error when the question holds no such wording, because the page's sentences
 * about this example would then be wrong.
 */
function changeSpans(question, ticket) {
  const wording = new RegExp(`\\b${anyOf(listed("request"))}\\s+${anyOf(listed("change"))}\\b`, "i").exec(question);
  if (!wording) throw new Error("The recorded question holds no request followed by a change word from the page's lists.");
  const customer = ticket?.details.customer_id;
  return [{at: wording.index, length: wording[0].length, mark: "wording"}, ...customer ? spansOf(question, customer, "id", true) : []];
}

/**
 * Returns the spans to mark in a request for a tool: the first of the page's three words
 * that a tool's name follows, and each name after it. A name is words joined by
 * underscores. Names may be set apart by commas, "or" and "and", as DeployDesk reads them.
 *
 * Throws an Error when the question holds no such request.
 */
function toolSpans(question) {
  const name = "[a-z][a-z0-9]*_[a-z0-9_]+";
  const asked = new RegExp(`\\b(${anyOf(listed("ask"))})\\s+(?=${name})`, "i").exec(question);
  if (!asked) throw new Error("The recorded question holds none of the page's three words followed by a tool's name.");
  const spans = [{at: asked.index, length: asked[1].length, mark: "ask"}];
  const next = new RegExp(`^(\\s*,?\\s*(?:(?:or|and)\\s+)?)(${name})`, "i");
  let at = asked.index + asked[0].length;
  for (let found = next.exec(question.slice(at)); found; found = next.exec(question.slice(at))) {
    spans.push({at: at + found[1].length, length: found[2].length, mark: "name", alt: true});
    at += found[0].length;
  }
  return spans;
}

/** Draws one worked example: a recorded question, and what this step did with it. */
function drawExample({element, recording, visits}) {
  const [read, next] = visits;
  if (read.step !== page.dataset.step || !next) throw new Error("A recording doesn't start with this page's step, or ends at it.");
  const question = recording.question.question, ticket = read.result.ticket_request;
  const spans = {change: () => changeSpans(question, ticket), tool: () => toolSpans(question)}[element.dataset.marks]?.() ?? [];
  writeMarked(element.querySelector("[data-question]"), question, spans);

  const held = element.querySelector("[data-ticket]");
  if (held) {
    if (!ticket) throw new Error("The recording holds no ticket request for an example that shows one.");
    const {proposal_id: id} = recording.answer;
    held.replaceChildren(keyedFacts([
      [WORDS.ticketAction, ticket.action, "action"],
      ...Object.entries(ticket.details).map(([key, value]) => [keyWords(key), value, key]),
      ...id === null ? [] : [[WORDS.ticketId, id, "id"]],
    ], "data-ticket-field"));
  }
  showWay(element.querySelector("[data-way]"), next.arrow.arrow, next.step);
  setText(element.querySelector("[data-step-took]"), timeTaken(read.tookMs));
  setText(element.querySelector("[data-step-calls]"), modelCalls([read]));
  showPath(element, recording, visits, page.dataset.step);
}

fillDeepDive(page, async () => {
  for (const example of await loadExamples(page)) drawExample(example);
});
