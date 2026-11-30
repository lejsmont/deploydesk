/**
 * Fills the deep dive "Hand off" from the site's data files: the worked example's question,
 * the ticket request that the first step saved, the way the question took into its last
 * step, what its steps took together, the reply, and the path the question took.
 *
 * The page explains two steps: "Hand off" and "Hand off, with a saved ticket request". The
 * worked example is one recorded request for a change, which the page's HTML names in
 * data-recording. This script reads from the recording:
 * - the question's words;
 * - the ticket request that the question's last step holds: its action, and its details;
 * - the first step's time;
 * - the arrow into the last step;
 * - how many look-ups and searches ran, each model call's tokens and the recording's prices;
 * - the answer: its words, its citations, its handoff choice and the ticket request's id.
 *
 * A recording names a change as code does. The page's HTML holds its own words for the one
 * change that DeployDesk allows, on the element marked data-allowed-change with that name.
 * A change that the page has no words for shows as the recording names it.
 *
 * What a test can read, besides what example.js and end.js set:
 * - on the element marked data-ticket-change: data-change, the change as the recording
 *   names it;
 * - data-ticket-words and data-ticket-id: the ticket request's words and its id;
 * - on the element marked data-ticket-customer: data-customer, the customer id that the
 *   ticket request keeps, or nothing when it keeps none;
 * - data-step-took: the first step's time;
 * - data-run-fetches: how many look-ups and searches the question's steps made.
 */
import {endOf, showReply, showRun, stepsOf} from "./end.js";
import {fillDeepDive, loadExamples, showPath, showWay} from "./example.js";
import {data} from "./parts.js";
import {copy} from "./templates.js";
import {setText} from "./text.js";
import {count, timeTaken} from "./words.js";

const page = document.querySelector("[data-source-page]");
// The steps that fetch evidence: an account look-up, and a search of the policies.
const FETCHES = ["account", "search"];

/** Returns the element under `root` that the page marks with `mark`, or null. */
const marked = (root, mark) => root.querySelector(`[${mark}]`);

/** Writes a ticket request's change into `place`: the page's words for it, with the recording's name in data-change. */
function showChange(place, action) {
  const worded = page.querySelector(`[data-allowed-change="${CSS.escape(action)}"]`);
  setText(place, worded ? worded.textContent.trim() : action);
  place.dataset.change = action;
}

/**
 * Draws the worked example: a recorded request for a change, the ticket request that
 * DeployDesk saved for it, and the handoff that followed.
 *
 * Throws an Error when the recording doesn't end at one of this page's steps, or holds no
 * ticket request there.
 */
function drawExample({element, recording, visits}) {
  const [last] = endOf(visits, stepsOf(page));
  const ticket = last.result.ticket_request;
  if (!ticket) throw new Error("The recording holds no ticket request for an example that shows one.");
  setText(marked(element, "data-question"), recording.question.question);

  showChange(marked(element, "data-ticket-change"), ticket.action);
  setText(marked(element, "data-ticket-words"), ticket.details.request);
  setText(marked(element, "data-ticket-id"), recording.answer.proposal_id);
  const customer = ticket.details.customer_id, kept = marked(element, "data-ticket-customer");
  kept.replaceChildren(copy("customer").querySelector(`[data-when-customer="${customer !== undefined}"]`));
  if (customer !== undefined) kept.append(data(customer));
  kept.dataset.customer = customer ?? "";

  setText(marked(element, "data-step-took"), timeTaken(visits[0].tookMs));
  setText(marked(element, "data-run-fetches"), count(visits.filter(visit => FETCHES.includes(visit.step)).length));
  showRun(element, recording, visits);
  showWay(marked(element, "data-way"), last.arrow.arrow, last.step);
  showReply(marked(element, "data-reply"), recording.answer);
  showPath(element, recording, visits, last.step);
}

fillDeepDive(page, async () => {
  for (const example of await loadExamples(page)) drawExample(example);
});
