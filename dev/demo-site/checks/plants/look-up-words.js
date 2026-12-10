/**
 * Mark a recorded question's look-up words wherever their letters stand, as the page "Plan
 * the next step" once did. So "plan" is marked inside "airplanes", and in "plans" only
 * "plan" is marked, not the "s". The page's address names the recording, as
 * /__plants__/look-up-words.html?recording=<question id>.
 */
import {spansOf, writeMarked} from "/js/example.js";

const page = document.querySelector("[data-source-page]");
const example = page.querySelector("[data-example]");
example.dataset.recording = new URLSearchParams(location.search).get("recording");
try {
  const recording = await (await fetch(`/data/recordings/${encodeURIComponent(example.dataset.recording)}.json`)).json();
  const question = recording.question.question;
  const wordsFor = kind => [...page.querySelectorAll(`[data-word-list="${CSS.escape(kind)}"] [data-word]`)];
  const spans = recording.tool_evidence.flatMap(lookUp => Object.entries(lookUp.args).flatMap(([kind, id]) => [
    ...spansOf(question, id, "id", true),
    ...wordsFor(kind).flatMap(word => spansOf(question, word.textContent.trim(), "word")),
  ]));
  writeMarked(example.querySelector("[data-question]"), question, spans);
  page.dataset.pageState = "ready";
} catch (error) {
  // why: the browser check waits for a state. Without one, a recording that can't be read
  // would end the check with a timeout that names nothing.
  page.dataset.pageState = "failed";
  throw error;
}
