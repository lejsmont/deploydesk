/**
 * Fills the deep dive "Plan the next step" from the site's data files: each worked
 * example's question, one card for each time the step ran, the look-ups the question made,
 * and the path the question took.
 *
 * Each worked example is one recorded question, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words, and the ids that its look-ups asked for;
 * - each visit to this page's step: its number, its time, and the arrow the question took
 *   out of it, which says which rule decided;
 * - the look-ups finished before each visit;
 * - what a look-up asked for, and what a search added to the question's words.
 *
 * The page's HTML holds the rules, each with the arrow that a question takes when the rule
 * decides. So this script names no rule and no arrow: it finds the rule whose arrow the
 * recording took. Two rules lead to Decline on the same arrow. Each names the arrow into a
 * pass that it can decide, and the script finds the one that the recording took.
 *
 * What a test can read is listed in the page's HTML and in example.js.
 */
import {fillDeepDive, loadExamples, showPath, showWay, spansOf, station, writeMarked} from "./example.js";
import {block, data, recordLink, words} from "./parts.js";
import {searchParts} from "./run.js";
import {copy, fill} from "./templates.js";
import {setText} from "./text.js";
import {count, timeTaken} from "./words.js";

const page = document.querySelector("[data-source-page]");
// The step whose runs count towards a question's limit on look-ups.
// why: only a look-up spends that limit, and a failed one does too. The search runs at
// most once for each question, so no limit counts it. See `_plan_node` in src/deploydesk/answer.py.
const COUNTED = new Set(["account"]);

/**
 * Fills a meter: the element that says how many look-ups a question has made, of how many
 * it may make by default. Its slots come from the page's template "limit", which holds one
 * slot for each, and the first `used` of them are filled.
 */
function showUsed(meter, used) {
  const slots = meter.querySelector("[data-slots]");
  slots.replaceChildren(copy("limit"));
  [...slots.children].slice(0, used).forEach(slot => slot.classList.add("on"));
  fill(meter, {used: count(used), most: count(slots.children.length)});
}

// A letter or number of any alphabet, or "_": what may not stand right before or after a whole
// word.
// why: the code's pattern puts `\b` at both ends of a word. Python counts the letters and
// numbers of every alphabet as part of a word. JavaScript's own `\b` counts only English
// letters, digits and "_", so it would take the "plan" in "éplan" for a whole word. The two
// still differ on a few letters: the Turkish "İ" and "ı", and letters newer than Python's
// Unicode tables.
const WORD_CHARACTER = String.raw`[\p{L}\p{N}_]`;

/**
 * Returns where a look-up word counts in a question, as spans for `writeMarked`. A plural
 * is one span: "plans", not "plan" and then "s".
 */
function wordSpans(question, word) {
  const letters = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const plural = word.endsWith("s") ? "es" : "s";
  const counted = new RegExp(`(?<!${WORD_CHARACTER})${letters}(?:${plural})?(?!${WORD_CHARACTER})`, "giu");
  return [...question.matchAll(counted)].map(found => ({at: found.index, length: found[0].length, mark: "word", alt: false}));
}

/**
 * Returns the spans to mark in a question: each id that a look-up asked for, and each word
 * of the page's list for that kind of id. The page's lists are marked data-word-list with
 * the kind of id, such as customer_id, as a recording names it.
 *
 * An id is marked wherever its letters stand. A word of a list is marked only where the
 * code counts it, by the rule of `_look_up_word_pattern` in src/deploydesk/tools.py:
 * - as a whole word, in capital or small letters. So "plan" isn't marked in "airplanes";
 * - or as its plural: the word with "s", or with "es" for a word that ends in "s".
 */
function lookUpSpans(question, lookUps) {
  return lookUps.flatMap(lookUp => Object.entries(lookUp.args).flatMap(([kind, id]) => [
    ...spansOf(question, id, "id", true),
    ...[...page.querySelectorAll(`[data-word-list="${CSS.escape(kind)}"] [data-word]`)]
      .flatMap(word => wordSpans(question, word.textContent.trim())),
  ]));
}

/**
 * Returns what the rule that decided a pass acted on, or null: the record that a look-up
 * asked for, as a link to it when the look-up found it, what a search added to the
 * question's words, or the reason that a decline's reply gives.
 */
function detailOf(next, recording) {
  if (next.step === "account") {
    const lookUp = recording.tool_evidence[next.pass - 1];
    return recordLink(lookUp) ?? data(Object.values(lookUp.args).join(", "));
  }
  if (next.step === "search") {
    const [, added] = searchParts(recording.trace.retrieval_steps[next.pass - 1].query);
    return added ? document.createTextNode(added) : null;
  }
  const reason = next.step === "decline" ? recording.trace.deficiency?.detail : null;
  return reason ? document.createTextNode(reason) : null;
}

/**
 * Makes the card of one pass: `visit`, a visit to this page's step, which `next` followed.
 * `used` is how many look-ups had finished before it.
 *
 * Throws an Error when the page has no rule for the arrow that the question took.
 */
function passCard(visit, next, used, recording) {
  const card = fill(copy("pass"), {pass: count(visit.pass), took: timeTaken(visit.tookMs)}).firstElementChild;
  card.dataset.pass = visit.pass;
  card.dataset.arrow = next.arrow.arrow;
  card.dataset.step = next.step;
  card.dataset.used = used;
  showUsed(card.querySelector(".meter"), used);
  const fits = rule => rule.dataset.ruleArrow === next.arrow.arrow && [undefined, visit.arrow?.arrow].includes(rule.dataset.ruleAfter);
  const chosen = [...card.querySelectorAll("[data-rule]")].find(fits);
  if (!chosen) throw new Error(`The page has no rule for the arrow ${next.arrow.arrow}.`);
  // why: the limit decides before rule 1 acts, so no rule decided that pass. The card then
  // shows the limit alone. In every other pass the limit didn't decide, and is left out.
  const limited = chosen.hasAttribute("data-rule-limit");
  card.querySelectorAll("[data-rule]").forEach(rule => rule.hasAttribute("data-rule-limit") === limited || rule.remove());
  const rules = [...card.querySelectorAll("[data-rule]")], decided = rules.indexOf(chosen);
  const verdicts = copy("verdicts");
  rules.forEach((rule, index) => {
    const state = index < decided ? "passed" : index === decided ? "decided" : "unreached";
    rule.dataset.ruleState = state;
    rule.querySelector('[data-slot="verdict"]').replaceChildren(verdicts.querySelector(`[data-verdict="${state}"]`).cloneNode(true));
  });
  const detail = detailOf(next, recording), slot = rules[decided].querySelector("[data-detail]");
  if (detail && slot) {
    slot.querySelector('[data-slot="detail"]').replaceChildren(detail);
    slot.hidden = false;
  }
  showWay(card.querySelector("[data-way]"), next.arrow.arrow, next.step);
  return card;
}

/** Makes the row of the passes' table for one pass, from its card. */
function passRow(card, visit, used) {
  const rule = card.querySelector('[data-rule-state="decided"] .rule-says').textContent.trim();
  const row = block("tr", "", words("td", count(visit.pass)), words("td", count(used)), words("td", rule),
    block("td", "", station(card.dataset.step)), words("td", timeTaken(visit.tookMs)));
  row.dataset.pass = visit.pass;
  return row;
}

/** Draws one worked example: a recorded question, and each time this step ran for it. */
function drawExample({element, recording, visits}) {
  const question = recording.question.question;
  writeMarked(element.querySelector("[data-question]"), question, lookUpSpans(question, recording.tool_evidence));
  const cards = [], rows = [];
  let used = 0;
  visits.forEach((visit, index) => {
    if (visit.step === page.dataset.step) {
      const next = visits[index + 1];
      if (!next) throw new Error("A recording ends at this page's step, so no arrow says what it chose.");
      cards.push(passCard(visit, next, used, recording));
      rows.push(passRow(cards.at(-1), visit, used));
    }
    if (COUNTED.has(visit.step)) used += 1;
  });
  element.querySelector("[data-passes]").replaceChildren(...cards);
  element.querySelector("[data-pass-rows]").replaceChildren(...rows);
  const inAll = element.querySelector("[data-used-in-all]");
  showUsed(inAll, used);
  inAll.dataset.usedInAll = used;
  showPath(element, recording, visits, page.dataset.step);
}

fillDeepDive(page, async () => {
  for (const example of await loadExamples(page)) drawExample(example);
});
