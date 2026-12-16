/**
 * Reads one run, a recording or a live run: which steps the question reached, how long
 * each stays on screen, what each step's model calls cost, and what a search added to the
 * question's words.
 *
 * Nothing here touches the page, so a test can load this module without a browser.
 */

// why: about 1.5 s was chosen on 2026-11-25. Most steps really take a few
// milliseconds, and would flash past at their real times alone. Before changing it, play
// each recorded question again at 1× and at the fastest speed. Check that a visitor can
// read a step's name, and that the fastest still ends within the browser check's 15 s wait.
export const READING_MS = 1500;

// why: the recording's prices are dollars for a million tokens.
const TOKENS_PER_PRICE = 1_000_000;

// The label DeployDesk puts in front of the account facts it adds to a search.
const FACTS_LABEL = /\n*Observed account facts:\s*/;

/**
 * Takes the words of one recorded search. Returns [asked, added]: the words before the
 * account facts that DeployDesk added, and those facts, such as "plan=Growth". `added` is
 * undefined when the search added none.
 */
export function searchParts(query) {
  const [asked, added] = query.split(FACTS_LABEL);
  return [asked, added?.trim()];
}

/**
 * Makes a reader that turns a run's events into visits, one event at a time. A live run
 * gives it each event as it arrives, and `visitsOf` gives it a whole recording's.
 *
 * A visit is one time the question reached a step: "Plan the next step" gets three visits
 * when it runs three times. Each visit holds:
 * - `place`: its place in the run, counted from 1;
 * - `step` and `pass`: the step's id, and which time this step ran;
 * - `arrow`: the arrow_taken event that led here, or null for the first visit;
 * - `tookMs`: the whole milliseconds the step really took;
 * - `tokens`: the input and output tokens of each model call the step made;
 * - `result`: what the step found.
 * A visit joins the list when its step starts. Until the step finishes, its `tookMs`,
 * `tokens` and `result` are null.
 *
 * Returns {visits, read, open}:
 * - `visits`: the visits so far, in order;
 * - `read(event)`: takes the next event. Returns the visit that the event started or
 *   finished, or null for any other event. Throws an Error when a step starts before the
 *   last one finished, or finishes without starting;
 * - `open()`: the visit whose step hasn't finished, or null.
 */
export function visitReader() {
  const visits = [];
  let arrow = null, open = null;
  function read(event) {
    if (event.event === "arrow_taken") {
      arrow = event;
      return null;
    }
    if (event.event === "step_started") {
      if (open) throw new Error(`The recording starts ${event.step} before ${open.step} finished.`);
      open = {place: visits.length + 1, step: event.step, pass: event.pass, startedAt: event.at, arrow,
        tookMs: null, tokens: null, result: null};
      arrow = null;
      visits.push(open);
      return open;
    }
    if (event.event === "step_finished") {
      if (!open || open.step !== event.step || open.pass !== event.pass) {
        throw new Error(`The recording finishes ${event.step} without starting it.`);
      }
      const visit = Object.assign(open, {tookMs: event.at - open.startedAt, tokens: event.tokens, result: event.result});
      open = null;
      return visit;
    }
    return null;
  }
  return {visits, read, open: () => open};
}

/**
 * Takes a recording, and returns its visits in order, as `visitReader` describes them.
 *
 * Throws an Error when a step starts before the last one finished, when a step never
 * finishes, or when the recording holds no step.
 */
export function visitsOf(recording) {
  const reader = visitReader();
  for (const event of recording.events) reader.read(event);
  if (reader.open()) throw new Error(`The recording never finishes ${reader.open().step}.`);
  if (!reader.visits.length) throw new Error("The recording holds no step.");
  return reader.visits;
}

/**
 * Takes a visit and a speed, such as 2 for twice as fast. Returns the milliseconds the
 * visit stays on screen: the reading time plus the time the step really took, both divided
 * by the speed.
 */
export function stayMs(visit, speed) {
  return (READING_MS + visit.tookMs) / speed;
}

/**
 * Takes a recording's visits and a speed. Returns the milliseconds from Play to the last
 * step. The last step's own stay isn't counted, because the question ends as it shows.
 */
export function lengthMs(visits, speed) {
  return visits.slice(0, -1).reduce((sum, visit) => sum + stayMs(visit, speed), 0);
}

/**
 * Takes a step's id and a recording's header. Returns the prices of the model that step
 * calls, as {input, output} in dollars for a million tokens, or null when the header has
 * none.
 * why: answer review is the only step that calls the answer-review model. Every other step
 * that calls a model calls the answer model.
 */
export function pricesFor(step, header) {
  return step === "review" ? header.review_prices : header.answer_prices;
}

/**
 * Takes a visit's `tokens` and that step's prices. Returns the cost in dollars: each call's
 * tokens times the price of a million, added up.
 *
 * Returns 0 for a step that called no model. Returns null when the cost can't be known: a
 * call's tokens are null, or the recording has no prices for this model.
 */
export function costOf(tokens, prices) {
  if (!tokens.length) return 0;
  if (!prices || tokens.some(call => call.input_tokens === null || call.output_tokens === null)) return null;
  const millionths = tokens.reduce(
    (sum, call) => sum + call.input_tokens * prices.input + call.output_tokens * prices.output, 0);
  return millionths / TOKENS_PER_PRICE;
}

/**
 * Takes a recording and its visits. Returns the cost of the whole run in dollars, or null
 * when any step's cost can't be known.
 */
export function runCost(recording, visits) {
  let total = 0;
  for (const visit of visits) {
    const cost = costOf(visit.tokens, pricesFor(visit.step, recording.header));
    if (cost === null) return null;
    total += cost;
  }
  return total;
}
