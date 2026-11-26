/**
 * Makes a deep dive's back link return to the question and the step that the visitor came
 * from. Every deep dive loads this script.
 *
 * The home page opens a deep dive at /steps/<step>/?question=<id>&step=<n>. This script
 * copies that question and step onto each link marked data-back-link, so the link leads to
 * /?question=<id>&step=<n>. Without a question in the address, the link keeps the address
 * the page gave it.
 */

// why: a question's id holds only these characters. Anything else in the address is left
// off the link. The home page still checks the id against its own list of questions.
const QUESTION_ID = /^[a-z0-9_]+$/;

const params = new URLSearchParams(location.search);
const question = params.get("question"), step = Number(params.get("step"));
if (question !== null && QUESTION_ID.test(question)) {
  const back = new URLSearchParams({question});
  if (Number.isInteger(step) && step >= 1) back.set("step", step);
  for (const link of document.querySelectorAll("a[data-back-link]")) link.href = `/?${back}`;
}
