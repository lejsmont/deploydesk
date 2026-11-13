/**
 * Play the sample run one step at a time, and tell the drawing what to show.
 *
 * It reads ../sample-run.json and ../storyboard.json. After each change, it sets data-state on
 * every [data-step] and [data-arrow] element and data-playback on <html>. It also fills the
 * step panel and dispatches a playbackchange event. It animates nothing; each drawing does.
 */
import {carriedText} from "./tags.mjs";
export {carriedText} from "./tags.mjs";
const root = document.documentElement;
const ready = Promise.all([
  fetch("../sample-run.json").then(readJSON),
  fetch("../storyboard.json").then(readJSON),
]);
let run, board, frames, frame = 0, timer;

/**
 * Return a response's JSON. If the request failed, throw an error naming the file and its HTTP
 * status. An error from reading the JSON passes through as it is.
 */
function readJSON(response) {
  if (!response.ok) throw new Error(`${response.url}: HTTP ${response.status}`);
  return response.json();
}

function words(name) {
  return name.replace(/\.md$/, "").replaceAll(/[_-]/g, " ").replace(/^./, letter => letter.toUpperCase());
}

function valueText(value) {
  if (value === null) return "None";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function paragraph(text, parent) {
  const element = document.createElement("p");
  element.textContent = text;
  parent.append(element);
}

function facts(record, parent) {
  const list = document.createElement("dl");
  list.className = "facts";
  for (const [key, value] of Object.entries(record)) {
    if (typeof value === "object" && value !== null) {
      facts(value, parent);
      continue;
    }
    const term = document.createElement("dt"), description = document.createElement("dd");
    term.textContent = words(key);
    description.textContent = valueText(value);
    list.append(term, description);
  }
  parent.append(list);
}

function showResult(step, result) {
  const target = document.querySelector("#step-result");
  target.replaceChildren();
  const trace = result.trace ?? {};
  if (result.next_step) paragraph(`Next: ${board.step.find(item => item.id === result.next_step).name}.`, target);
  if (step === "read") paragraph(trace.escalation_reason ? `Handed off: ${words(trace.escalation_reason)}.` : "The question can continue. No ticket request was needed.", target);
  for (const call of trace.tool_calls ?? []) paragraph(`Look-up: ${words(call.name)}. Outcome: ${call.outcome}.`, target);
  for (const record of result.tool_evidence ?? []) facts(record.data ?? record, target);
  for (const search of trace.retrieval_steps ?? []) {
    paragraph(`Searched for: ${search.query}`, target);
    const list = document.createElement("ol");
    list.className = "chunks stack";
    paragraph(`Chunks found: ${search.hits.length}.`, target);
    for (const hit of [...search.hits].sort((a, b) => a.rank - b.rank)) {
      const item = document.createElement("li");
      paragraph(`Rank ${hit.rank}. ${words(hit.doc_id)} · ${hit.status === "replaced" ? "Archived" : "Current"}`, item);
      if (hit.text) {
        paragraph(hit.text.split("\n\n")[0], item);
        const details = document.createElement("details"), summary = document.createElement("summary");
        summary.textContent = "Read the full chunk";
        details.append(summary);
        paragraph(hit.text, details);
        item.append(details);
      }
      list.append(item);
    }
    target.append(list);
  }
  if (result.answer?.text) {
    paragraph(result.answer.text, target);
    if (result.answer.citations) {
      paragraph(`Citations: ${result.answer.citations.length}.`, target);
      for (const citation of result.answer.citations) paragraph(citation.chunk_id, target);
    }
    paragraph(result.answer.needs_escalation ? "A billing specialist must answer." : "No handoff is needed.", target);
  }
  if (step === "check") {
    paragraph(`Verdict: ${trace.validation_verdicts?.length ? trace.validation_verdicts.map(words).join(", ") : "None recorded"}.`, target);
    if (trace.deficiency === null) paragraph("No missing evidence was recorded.", target);
  }
  if (result.skipped) paragraph("Answer review was off. This step is skipped.", target);
}

function duration() {
  const text = getComputedStyle(root).getPropertyValue("--dur-slow").trim();
  return parseFloat(text) * (text.endsWith("ms") ? 1 : 1000);
}

function stop() {
  clearInterval(timer);
  timer = undefined;
}

/**
 * Show the current frame: every step's and arrow's state, the step panel and the controls.
 *
 * A frame is one step_started event. Steps that finished before it are done or skipped, arrows
 * taken before it are taken, and the arrow taken just before it is current. `playback` sets
 * <html data-playback>, and defaults to its present value. Does nothing until the run loads.
 */
export function refresh(playback = root.dataset.playback) {
  if (!frames) return;
  const current = frames[frame];
  const steps = Object.fromEntries(board.step.map(step => [step.id, "waiting"]));
  const arrows = Object.fromEntries(board.arrow.map(arrow => [arrow.id, "waiting"]));
  for (const event of run.events.slice(0, current.index)) {
    if (event.event === "step_finished") steps[event.step] = event.result.skipped ? "skipped" : "done";
    if (event.event === "arrow_taken") arrows[event.arrow] = "taken";
  }
  steps[current.start.step] = current.finish.result.skipped ? "skipped" : "running";
  const incoming = run.events[current.index - 1];
  const arrow = incoming?.event === "arrow_taken" ? incoming : null;
  if (arrow) arrows[arrow.arrow] = "current";
  root.dataset.playback = playback;
  for (const [attribute, states] of [["step", steps], ["arrow", arrows]]) {
    for (const element of document.querySelectorAll(`[data-${attribute}]`)) {
      element.dataset.state = states[element.dataset[attribute]];
    }
  }
  const selected = board.step.find(step => step.id === current.start.step);
  root.style.setProperty("--current-edge", `var(--${selected.kind})`);
  root.style.setProperty("--on-current-edge", `var(--on-${selected.kind})`);
  document.querySelector("#step-name").textContent = selected.name;
  document.querySelector("#step-does").textContent = selected.does;
  document.querySelector("#deep-dive").href = `../../wireframes/deep-dive.html?step=${selected.id}`;
  showResult(selected.id, current.finish.result);
  document.querySelector("#play").textContent = timer ? "Pause" : "Play";
  document.querySelector("#play").setAttribute("aria-pressed", String(Boolean(timer)));
  document.querySelector("#back").disabled = frame === 0;
  document.querySelector("#continue").disabled = frame === frames.length - 1;
  const progress = document.querySelector("[role=progressbar]");
  progress.setAttribute("aria-valuenow", frame + 1);
  progress.setAttribute("aria-valuemax", frames.length);
  progress.style.setProperty("--progress", `${(frame + 1) / frames.length * 100}%`);
  document.querySelector("#count").textContent = `Step ${frame + 1} of ${frames.length}`;
  const tag = arrow ? carriedText(arrow.carries) : "The question arrives";
  document.querySelector("#arrow-caption").textContent = tag;
  for (const label of document.querySelectorAll(".arrow-tag")) label.textContent = arrow && label.closest("[data-arrow]").dataset.arrow === arrow.arrow ? tag : "";
  document.dispatchEvent(new CustomEvent("playbackchange", {
    detail: {frame: frame + 1, frameCount: frames.length, steps, arrows, currentArrow: arrow?.arrow ?? null, tag},
  }));
}

function advance() {
  frame = Math.min(frame + 1, frames.length - 1);
  if (frame === frames.length - 1) stop();
  refresh(frame === frames.length - 1 ? "finished" : timer ? "playing" : "paused");
}

/**
 * Load the run and the storyboard, let `initialize(board)` build the drawing, then enable Play.
 *
 * If loading or building fails, the step panel shows the error, <html data-playback> becomes
 * paused, and the error is thrown again.
 */
export async function attachDrawing(initialize) {
  try {
    [run, board] = await ready;
    frames = run.events.flatMap((event, index) => event.event === "step_started" ? [{
      start: event, index, finish: run.events[index + 1],
    }] : []);
    if (!frames.length) throw new Error("No playback frames were saved.");
    document.querySelector("#question").textContent = run.question;
    await initialize(board);
    document.querySelector("#continue").addEventListener("click", () => {stop(); advance();});
    document.querySelector("#back").addEventListener("click", () => {stop(); frame = Math.max(0, frame - 1); refresh("paused");});
    document.querySelector("#play").addEventListener("click", () => {
      if (timer) {stop(); refresh("paused"); return;}
      if (frame === frames.length - 1) frame = 0;
      timer = setInterval(advance, duration());
      refresh("playing");
    });
    document.querySelector("#play").disabled = false;
    refresh("ready");
  } catch (error) {
    document.querySelector("#step-name").textContent = "Playback could not load";
    document.querySelector("#step-does").textContent = error.message;
    root.dataset.playback = "paused";
    throw error;
  }
}

const theme = document.querySelector("#theme");
try {
  const saved = localStorage.getItem("direction-theme");
  if (["light", "dark"].includes(saved)) root.dataset.theme = saved;
} catch { /* A browser may deny storage; the system preference still works. */ }
function dark() {
  return root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
}
function themeLabel() {theme.textContent = dark() ? "Light mode" : "Dark mode";}
theme.addEventListener("click", () => {
  root.dataset.theme = dark() ? "light" : "dark";
  try {localStorage.setItem("direction-theme", root.dataset.theme);} catch { /* The choice still applies to this page. */ }
  themeLabel();
  document.dispatchEvent(new Event("themechange"));
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  themeLabel();
  document.dispatchEvent(new Event("themechange"));
});
themeLabel();
