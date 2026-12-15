/**
 * The home page's player. It loads one recording, fills the page from it, and moves the
 * loop through the recording's steps as the visitor presses Play, Back or Continue. When
 * the visitor chooses another scenario in the list, it fills the same page from that
 * scenario's recording.
 *
 * The player reads the run from the recording and nothing else. The loop's steps and
 * arrows come from the page's own HTML, and the policy documents give each chunk its
 * title.
 *
 * What a test or another script can read on the element marked data-recording-player:
 * - data-recording-state: "ready" before the first step, "playing", "paused", "finished"
 *   on the last step, or "failed" when the recording couldn't load;
 * - data-recording-question: the question's id;
 * - data-recording-step: the place of the step on screen, counted from 1, or 0.
 *
 * An address can name a question and a step, as /?question=<id>&step=<n>, and the page then
 * opens on that step. Each link to a deep dive carries the question and step on screen, so
 * the deep dive's back link returns to them. The page's own address takes them as each step
 * shows, so a reload and the browser's Back button return to them too. A choice in the list
 * changes the address the same way, and loads no new page.
 *
 * On a host that /data/live.json lists, the page also shows the switch between Recorded and
 * Live, which live.js runs. While Live is chosen, the recorded player is hidden, and the
 * address ends with mode=live. No access code ever goes into the address.
 */
import {dataFile} from "./data.js";
import {setText, textElement} from "./text.js";
import {stayMs, visitsOf} from "./run.js";
import {drawLoop, readLoop} from "./loop.js";
import {describeRun, fitQuotes} from "./panels.js";
import {chunkIndex} from "./parts.js";
import {WORDS} from "./words.js";

const player = document.querySelector("[data-recording-player]");
const part = name => document.querySelector(`[data-${name}]`);

/**
 * Reads the question and the step that the page's address asks for.
 *
 * Returns {question, place, asked}. The question is one that the picker offers: any other
 * id, or none, gives the picker's first question. `place` is 0 unless the address names a
 * whole step number of 1 or more for that question. `asked` says whether the address named
 * the question.
 * why: the picker's list is the only source of ids, so the address can't make the page
 * fetch a file of the visitor's choosing.
 */
function asked(picker) {
  const offered = [...picker.options].map(option => option.value);
  const params = new URLSearchParams(location.search);
  const named = offered.includes(params.get("question"));
  const step = Number(params.get("step"));
  return {
    question: named ? params.get("question") : offered[0],
    place: named && Number.isInteger(step) && step >= 1 ? step : 0,
    asked: named,
  };
}

/**
 * Puts the switch between Recorded and Live into the page, on a host that live.json lists
 * for it. `settings` is what live.json holds, or null when the file couldn't be read.
 * `recorded`, `picker` and `onChange` are what `startLive` in live.js takes.
 *
 * Returns what `startLive` returns, or null on any other host. The page then holds no
 * switch, and never loads live.js.
 * why: the list keeps the switch off the domain until live mode opens there. A page that
 * can't read the list shows no switch, because it can't tell that it may.
 */
async function liveMode(settings, recorded, picker, onChange) {
  if (!settings?.switch_shown_on.includes(location.hostname)) return null;
  const {startLive} = await import("./live.js");
  return startLive({settings, recorded, picker, onChange});
}

/** Says on the page that a recording couldn't load, and why. */
function showFailure(error) {
  // why: every child of the step panel lies in one grid cell, on top of the others. So the
  // heading and the reason go in one block, or they would cover each other.
  const block = document.createElement("div");
  block.className = "stack gap-s-1";
  block.append(textElement("h2", WORDS.failed), textElement("p", error.message));
  part("step-panel").replaceChildren(block);
  player.dataset.recordingState = "failed";
}

async function start() {
  const picker = part("question-picker"), loop = part("loop");
  const {question: opensOn, place, asked: inAddress} = asked(picker);
  // The picker shows the question on the page as chosen.
  picker.value = opensOn;
  const recordingOf = id => dataFile(`/data/recordings/${id}.json`);
  const [recording, policies, answerKeys, liveSettings] = await Promise.all([
    recordingOf(opensOn), dataFile("/data/policies.json"), dataFile("/data/answer-keys.json"),
    // why: recorded mode needs nothing from this file, so it plays without it.
    dataFile("/data/live.json").catch(() => null),
  ]);
  // why: the switch takes its room before the loop is measured and before the player says
  // that it is ready. Put in later, it would move the whole page down.
  // `modeChanged` is set below, once the player can pause.
  let modeChanged = () => {};
  const modes = await liveMode(liveSettings, [picker.parentElement, player, part("run-facts")], picker, () => modeChanged());
  // why: a step's name wraps to fit its font, and the arrows are drawn from where the
  // steps land. So the fonts must be in before anything is measured.
  const family = getComputedStyle(document.body).fontFamily;
  await Promise.all([document.fonts.load(`1em ${family}`), document.fonts.load(`700 1em ${family}`)]);
  await document.fonts.ready;

  const board = readLoop(loop), picture = drawLoop(loop, board);
  const chunks = chunkIndex(policies), titles = new Map(policies.map(document => [document.id, document.title]));
  const panel = part("step-panel"), captions = part("arrow-captions"), answer = part("answer");
  const play = part("recording-play"), back = part("recording-back"), next = part("recording-continue");
  const speed = part("recording-speed");
  const progress = part("recording-progress"), live = part("recording-live");
  new ResizeObserver(() => fitQuotes(document)).observe(panel);
  for (const step of board.steps.values()) step.link.dataset.deepDive = step.deepDive;
  const skipped = visit => visit.result.review_on === false;
  // The question on screen: its id, its visits, and the key of each visit's tag. `named`
  // says whether the page's address names the question: the address or the visitor chose it.
  let question = opensOn, visits = [], tags = [], named = inAddress;
  // `at` is the place of the step on screen, or 0 before the first. `timer` is set while
  // the question plays. `remaining` is how long the step on screen still has to stay, at
  // 1×, and `since` is when that wait began. `pace` is the speed, which stays when the
  // visitor chooses another question.
  let at = 0, timer = null, remaining = 0, since = 0, pace = Number(speed.value), said = null;
  // How many times the visitor has chosen a question in the list.
  let choices = 0;
  /** The question and the step on screen, as an address's query: question=<id>&step=<n>. */
  const query = () => new URLSearchParams({question, ...at ? {step: at} : {}});

  /**
   * Write the question and the step on screen into the page's address, and mode=live while
   * Live is chosen. An address that names no question keeps "/" until the visitor moves a
   * step or chooses Live.
   */
  function writeAddress() {
    const names = at || named ? query() : new URLSearchParams();
    if (modes?.isLive()) names.set("mode", "live");
    const text = names.toString(), address = text ? `/?${text}` : "/";
    if (address !== location.pathname + location.search) history.replaceState(null, "", address);
  }

  /** Show the name that the Play button has now: Pause while the question plays. */
  function showPlayName() {
    for (const label of play.children) {
      label.toggleAttribute("data-current", label.dataset.playLabel === (timer === null ? "play" : "pause"));
    }
  }

  function show() {
    const visit = visits[at - 1] ?? null, steps = new Map(), arrows = new Map();
    for (const earlier of visits.slice(0, Math.max(at - 1, 0))) {
      steps.set(earlier.step, skipped(earlier) ? "skipped" : "done");
      if (earlier.arrow) arrows.set(board.arrows.get(earlier.arrow.arrow).drawnOn, "taken");
    }
    if (visit) {
      steps.set(visit.step, skipped(visit) ? "skipped" : "running");
      if (visit.arrow) arrows.set(board.arrows.get(visit.arrow.arrow).drawnOn, "current");
    }
    picture.show({steps, arrows, tag: visit ? tags[at - 1] : null, current: visit?.step ?? null});
    for (const stack of [panel, captions]) {
      [...stack.children].forEach((child, index) => child.toggleAttribute("data-current", index === at));
    }
    answer.toggleAttribute("data-shown", at === visits.length);
    showPlayName();
    back.setAttribute("aria-disabled", String(at === 0));
    next.setAttribute("aria-disabled", String(at === visits.length));
    progress.max = visits.length;
    progress.value = at;
    setText(part("recording-count"), at ? WORDS.place(at, visits.length) : WORDS.notStarted);
    // why: the live region speaks only when the step changes, not on Pause or a new speed.
    if (said !== at && visit) {
      const name = board.steps.get(visit.step).name;
      setText(live, (skipped(visit) ? WORDS.liveSkipped : WORDS.liveStep)(at, visits.length, name));
    } else if (said !== at && said !== null) {
      // Back has returned to the start, where no step is on screen.
      setText(live, WORDS.notStarted);
    }
    said = at;
    for (const link of document.querySelectorAll("[data-deep-dive]")) link.href = `${link.dataset.deepDive}?${query()}`;
    // why: changing the address at each step doesn't slow the play. In the browser check's
    // settings, 230 plays all ended within 1 s of the recording's length.
    writeAddress();
    Object.assign(player.dataset, {
      recordingQuestion: question,
      recordingStep: at,
      recordingState: timer !== null ? "playing" : at === visits.length ? "finished" : at === 0 ? "ready" : "paused",
    });
  }

  /**
   * Bring the question and the top of the loop into view, if the first step is out of sight.
   * why: on a phone the controls stay at the bottom of the window, and the loop can lie
   * under them or below the window. A visitor who then presses Play would see nothing move.
   * So the first press shows the loop. Later presses never scroll, because the visitor may
   * be reading the step panel.
   */
  function revealLoop() {
    if (at !== 0) return;
    const first = board.steps.get(visits[0].step).element.getBoundingClientRect();
    if (first.bottom > play.parentElement.getBoundingClientRect().top || first.top < 0) {
      part("question-text").parentElement.scrollIntoView({block: "start"});
    }
  }

  /** Wait out the rest of the stay of the step on screen, then move to the next step. */
  function wait() {
    since = performance.now();
    timer = setTimeout(() => {
      timer = null;
      forward();
      show();
    }, remaining / pace);
  }

  /** Move one step on. While the question plays, start the new step's stay. */
  function forward(playing = true) {
    at += 1;
    if (playing && at < visits.length) {
      remaining = stayMs(visits[at - 1], 1);
      wait();
    }
  }

  function stop() {
    clearTimeout(timer);
    timer = null;
  }

  /**
   * Fill the page from the recording of the question `id`, and show it at `place`, or at its
   * start. A question that was playing stops, and nothing of the question shown before stays.
   * Throws an Error when the recording can't be read, and then leaves the page as it was.
   */
  function open(id, recording, place = 0) {
    // why: both are made before the page changes, because either can throw.
    const steps = visitsOf(recording);
    const run = describeRun({recording, visits: steps, board, chunks, titles, answerKey: answerKeys.find(key => key.id === id)});
    stop();
    question = id;
    visits = steps;
    setText(part("question-text"), recording.question.question);
    panel.replaceChildren(run.before, ...run.panels);
    captions.replaceChildren(run.captionBefore, ...run.captions);
    part("answer-text").replaceChildren(...run.answerText);
    part("answer-sources").replaceChildren(...run.answerSources);
    part("run-facts").replaceChildren(...run.runFacts);
    picture.clearTags();
    // why: a tag must cover no line on show with it, and a left-out path shows once taken.
    const takenBefore = index => visits.slice(0, index).flatMap(visit => visit.arrow ? [visit.arrow.arrow] : []);
    tags = visits.map((visit, index) => run.tags[index] ? picture.tag(visit.arrow.arrow, run.tags[index], takenBefore(index)) : null);
    picture.draw();
    fitQuotes(document);
    at = Math.min(place, visits.length);
    // why: the live region starts empty, as on a fresh visit. `show` then names the step
    // only when the address asked for one. A screen reader doesn't read out an emptied
    // region, and the list itself says which question the visitor chose.
    said = null;
    setText(live, "");
    show();
  }

  /**
   * Show that the recording of the question `id` couldn't load. Nothing of the question shown
   * before stays beside the failure, and the controls do nothing until a recording loads.
   */
  function fail(id, error) {
    stop();
    question = id;
    visits = [];
    tags = [];
    at = 0;
    picture.clearTags();
    picture.show({steps: new Map(), arrows: new Map(), tag: null, current: null});
    for (const emptied of [captions, part("answer-text"), part("answer-sources"), part("run-facts")]) emptied.replaceChildren();
    for (const emptied of [part("question-text"), part("recording-count"), live]) setText(emptied, "");
    answer.removeAttribute("data-shown");
    progress.value = 0;
    for (const button of [back, next]) button.setAttribute("aria-disabled", "true");
    showPlayName();
    showFailure(error);
    for (const link of document.querySelectorAll("[data-deep-dive]")) link.href = link.dataset.deepDive;
    // The address names the question that failed, so a reload tries it again.
    history.replaceState(null, "", `/?${new URLSearchParams({question: id})}`);
    Object.assign(player.dataset, {recordingQuestion: id, recordingStep: 0});
  }

  /**
   * Show the question that the list now shows, from its start, in this page.
   * why: the visitor may choose again before a recording arrives. In Chrome on Windows, an
   * arrow key on the closed list chooses each question in turn. So a recording shows only
   * while its choice is still the last one made, whichever recording arrives last.
   */
  async function choose() {
    const id = picker.value, mine = ++choices;
    // The question on screen stops playing at once, while the new recording loads.
    if (timer !== null) {
      stop();
      show();
    }
    try {
      const chosen = await recordingOf(id);
      if (mine !== choices) return;
      named = true;
      open(id, chosen);
    } catch (error) {
      if (mine !== choices) return;
      fail(id, error);
      throw error;
    }
  }

  play.addEventListener("click", () => {
    // After a recording failed to load, the page holds no question to play.
    if (!visits.length) return;
    if (timer !== null) {
      stop();
    } else {
      // why: Play on the last step plays the question again from the start.
      if (at === visits.length) at = 0;
      revealLoop();
      forward();
    }
    show();
  });
  // Back pauses the question and moves one step back. `show` draws every part of the page
  // from the step's place alone, so the page then shows what that step's address opens on.
  back.addEventListener("click", () => {
    if (at === 0) return;
    stop();
    at -= 1;
    show();
  });
  next.addEventListener("click", () => {
    if (at === visits.length) return;
    stop();
    revealLoop();
    forward(false);
    show();
  });
  speed.addEventListener("change", () => {
    if (timer !== null) {
      // why: a new speed applies at once. What is left of this step's stay is worked out
      // at the old speed, then waited at the new one.
      remaining = Math.max(0, remaining - (performance.now() - since) * pace);
      stop();
      pace = Number(speed.value);
      wait();
    }
    pace = Number(speed.value);
  });
  picker.addEventListener("change", choose);
  // A change of mode pauses a question that is playing, and the address takes the mode.
  modeChanged = () => {
    if (timer === null) {
      writeAddress();
    } else {
      stop();
      show();
    }
  };
  open(opensOn, recording, place);
  // why: the visitor may have chosen another question while this one loaded.
  if (picker.value !== opensOn) choose();
}

start().catch(error => {
  showFailure(error);
  throw error;
});
