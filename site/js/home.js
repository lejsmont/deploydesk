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
 * Live, which live.js runs. While Live is chosen, the address is /?mode=live and nothing
 * else: no access code, and nothing about a live run, ever goes into the address.
 *
 * A live run plays through this same player. live.js sends the question, and hands the
 * player each step event as it arrives:
 * - A step shows when its start arrives, never before. It stays for at least READING_MS
 *   divided by the chosen speed. When the next step has arrived by then, the player moves
 *   on at once, so it catches up with a run that is ahead of it. Otherwise it waits for the
 *   next step.
 * - While steps arrive, the step panel names the step and says what it does. All of its
 *   blocks are on the page from the start, so nothing moves. What each step found needs the
 *   run's last line. So the whole run takes its room once, with the answer, when the player
 *   reaches the last step after the run has ended.
 * - Pause stops the page moving on, and the steps go on arriving. Back and Continue move
 *   among the steps that have arrived. After the end, the run plays again as a recording
 *   does.
 * - The run lives only in this page's memory. Until it has ended on the page, a link to a
 *   deep dive opens in a new tab, because leaving the page would lose the run. Afterwards
 *   the link carries from=live, and the deep dive's back link asks the browser to go back
 *   to this page as it was.
 *
 * What a test can also read on the player during a live run:
 * - data-live-run: "arriving" until the run has ended on the page, then "finished", or
 *   "stopped" for a run that ended without an answer;
 * - data-recording-state: as above, and "stopped" for a run that stopped.
 */
import {dataFile} from "./data.js";
import {setText, textElement} from "./text.js";
import {READING_MS, stayMs, visitReader, visitsOf} from "./run.js";
import {drawLoop, readLoop} from "./loop.js";
import {describeRun, describeStream, fitQuotes, liveFacts} from "./panels.js";
import {chunkIndex, words} from "./parts.js";
import {WORDS} from "./words.js";

const player = document.querySelector("[data-recording-player]");
const part = name => document.querySelector(`[data-${name}]`);

// What live.js needs from the player to play a live run: `begin`, `event` and `end`, which
// `start` sets below, and `ready`. `ready` settles once the player can play, and rejects
// when the page couldn't load what the player needs.
let playerReady, playerFailed;
const stage = {ready: new Promise((resolve, reject) => {
  playerReady = resolve;
  playerFailed = reject;
})};
// why: on a host with no switch, nothing waits for `ready`, and a rejection that nothing
// handles would be reported as an error of its own.
stage.ready.catch(() => {});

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
 * `recorded`, `picker` and `onChange` are what `startLive` in live.js takes, with `stage`.
 *
 * Returns what `startLive` returns, or null on any other host. The page then holds no
 * switch, and never loads live.js.
 * why: a host shows the switch only after a reviewed diff adds it to the list. A page that
 * can't read the list shows no switch, because it can't tell that it may.
 */
async function liveMode(settings, recorded, picker, onChange, stage) {
  if (!settings?.switch_shown_on.includes(location.hostname)) return null;
  const {startLive} = await import("./live.js");
  return startLive({settings, recorded, picker, onChange, stage});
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
  const modes = await liveMode(liveSettings, [picker.parentElement, player, part("run-facts")], picker, () => modeChanged(), stage);
  // why: a step's name wraps to fit its font, and the arrows are drawn from where the
  // steps land. So the fonts must be in before anything is measured.
  const family = getComputedStyle(document.body).fontFamily;
  await Promise.all([document.fonts.load(`1em ${family}`), document.fonts.load(`700 1em ${family}`)]);
  await document.fonts.ready;

  const board = readLoop(loop), picture = drawLoop(loop, board);
  const chunks = chunkIndex(policies), titles = new Map(policies.map(document => [document.id, document.title]));
  const panel = part("step-panel"), captions = part("arrow-captions"), answer = part("answer"), facts = part("run-facts");
  const play = part("recording-play"), back = part("recording-back"), next = part("recording-continue");
  const speed = part("recording-speed");
  const progress = part("recording-progress"), region = part("recording-live");
  // The player's name for a screen reader while it plays a recording, as the page's HTML gives it.
  const recordedName = player.getAttribute("aria-label");
  new ResizeObserver(() => fitQuotes(document)).observe(panel);
  for (const step of board.steps.values()) step.link.dataset.deepDive = step.deepDive;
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
  // The recording on the page, and the step it stood on when a live run took its place.
  // The page returns to both when the visitor chooses Recorded again.
  let kept = {id: opensOn, recording, place: 0};
  // A live run on the page, or null while the page shows a recording. It holds:
  // - `text` and `reviewOn`: the question as sent, and whether answer review is on;
  // - `events` and `reader`: the step events that arrived, and the visits made from them;
  // - `stream`: the panels and captions that show while steps arrive, from `describeStream`;
  // - `ended`: null while the reply still arrives, then what `stage.end` was given;
  // - `concluded`: true once the page shows how the run ended. It then holds either the
  //   whole run, and `whole` is true, or the steps that arrived before the run stopped,
  //   and `stopped` is true.
  let live = null;
  // `following` is true while the page moves on by itself as a live run's steps arrive.
  // `dueAt` is when the step on screen has had its reading time.
  let following = false, dueAt = 0;
  /** The question and the step on screen, as an address's query: question=<id>&step=<n>. */
  const query = () => new URLSearchParams({question, ...at ? {step: at} : {}});
  /** Says whether the page shows the short panels of a live run: its steps arrive, or it stopped. */
  const arriving = () => live !== null && !live.whole;
  /** Says whether the page moves on by itself: a recording plays, or a live run is followed. */
  const playing = () => timer !== null || following;
  /**
   * Says whether a visit's step was skipped because answer review is off.
   * why: a live step that hasn't finished holds no result yet. Until it does, the run's own
   * request says whether answer review is on.
   */
  const skipped = visit => visit.result ? visit.result.review_on === false : visit.step === "review" && live?.reviewOn === false;

  /**
   * Write the page's address. While Live is chosen it is /?mode=live alone. Otherwise it
   * names the question and the step on screen. An address that names no question keeps "/"
   * until the visitor moves a step.
   * why: a live run is kept in the page's memory only, so the address says nothing of it.
   */
  function writeAddress() {
    const names = modes?.isLive() ? new URLSearchParams({mode: "live"}) : at || named ? query() : new URLSearchParams();
    const text = names.toString(), address = text ? `/?${text}` : "/";
    if (address !== location.pathname + location.search) history.replaceState(null, "", address);
  }

  /** Show the name that the Play button has now: Pause while the question plays. */
  function showPlayName() {
    for (const label of play.children) {
      label.toggleAttribute("data-current", label.dataset.playLabel === (playing() ? "pause" : "play"));
    }
  }

  function show() {
    const short = arriving();
    const visit = visits[at - 1] ?? null, steps = new Map(), arrows = new Map();
    for (const earlier of visits.slice(0, Math.max(at - 1, 0))) {
      steps.set(earlier.step, skipped(earlier) ? "skipped" : "done");
      if (earlier.arrow) arrows.set(board.arrows.get(earlier.arrow.arrow).drawnOn, "taken");
    }
    if (visit) {
      steps.set(visit.step, skipped(visit) ? "skipped" : "running");
      if (visit.arrow) arrows.set(board.arrows.get(visit.arrow.arrow).drawnOn, "current");
    }
    picture.show({steps, arrows, tag: visit && !short ? tags[at - 1] : null, current: visit?.step ?? null});
    // A whole run has one block for each visit, in order. While a live run's steps arrive,
    // each part holds one block for each thing it can show.
    const current = short && [visit ? live.stream.panelOf(visit, skipped(visit)) : live.stream.before, live.stream.captionOf(visit)];
    for (const stack of [panel, captions]) {
      [...stack.children].forEach((child, index) => child.toggleAttribute("data-current", short ? current.includes(child) : index === at));
    }
    answer.toggleAttribute("data-shown", short ? live.stopped : at === visits.length);
    showPlayName();
    back.setAttribute("aria-disabled", String(at === 0));
    next.setAttribute("aria-disabled", String(at === visits.length));
    if (short && !live.stopped) {
      // why: until a live run ends, nobody knows how many steps it has. So the bar shows
      // no share of the run, and the count names the step alone.
      progress.removeAttribute("value");
      setText(part("recording-count"), at ? WORDS.stepPlace(at) : WORDS.liveWaiting);
    } else {
      progress.max = Math.max(visits.length, 1);
      progress.value = at;
      setText(part("recording-count"), at ? WORDS.place(at, visits.length) : WORDS.notStarted);
    }
    // why: the live region speaks only when the step changes, not on Pause or a new speed.
    if (said !== at && visit) {
      const name = board.steps.get(visit.step).name;
      setText(region, short && !live.stopped ? (skipped(visit) ? WORDS.liveSkippedNow : WORDS.liveStepNow)(at, name)
        : (skipped(visit) ? WORDS.liveSkipped : WORDS.liveStep)(at, visits.length, name));
    } else if (said !== at && said !== null) {
      // Back has returned to the start, where no step is on screen.
      setText(region, WORDS.notStarted);
    }
    said = at;
    // why: a live run is in this page's memory only. Until it has ended on the page, a
    // link that left the page would lose it, so a deep dive opens in a new tab. Afterwards
    // the link says that it comes from a live run, and the deep dive's back link asks the
    // browser to go back to this page as it was.
    const newTab = live !== null && !live.concluded;
    for (const link of document.querySelectorAll("[data-deep-dive]")) {
      link.href = live ? `${link.dataset.deepDive}${newTab ? "" : "?from=live"}` : `${link.dataset.deepDive}?${query()}`;
      link.toggleAttribute("target", newTab);
      link.toggleAttribute("rel", newTab);
      if (newTab) Object.assign(link, {target: "_blank", rel: "noopener"});
    }
    // why: changing the address at each step doesn't slow the play. In the browser check's
    // settings, 230 plays all ended within 1 s of the recording's length.
    writeAddress();
    Object.assign(player.dataset, {
      recordingQuestion: live ? "" : question,
      recordingStep: at,
      recordingState: playing() ? "playing" : live?.stopped ? "stopped" : short ? "paused"
        : at === visits.length ? "finished" : at === 0 ? "ready" : "paused",
    });
    if (live) player.dataset.liveRun = live.whole ? "finished" : live.stopped ? "stopped" : "arriving";
    else delete player.dataset.liveRun;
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
  function forward(goesOn = true) {
    at += 1;
    if (goesOn && at < visits.length) {
      remaining = stayMs(visits[at - 1], 1);
      wait();
    }
  }

  /** Stop the page moving on by itself: a recording that plays, or a live run that is followed. */
  function stop() {
    clearTimeout(timer);
    timer = null;
    following = false;
  }

  /**
   * Put a whole run on the page: its question, and what `describeRun` made of it. `steps`
   * are the run's visits.
   */
  function fill(steps, run, text) {
    visits = steps;
    setText(part("question-text"), text);
    panel.replaceChildren(run.before, ...run.panels);
    captions.replaceChildren(run.captionBefore, ...run.captions);
    part("answer-text").replaceChildren(...run.answerText);
    part("answer-sources").replaceChildren(...run.answerSources);
    facts.replaceChildren(...run.runFacts);
    picture.clearTags();
    // why: a tag must cover no line on show with it, and a left-out path shows once taken.
    const takenBefore = index => visits.slice(0, index).flatMap(visit => visit.arrow ? [visit.arrow.arrow] : []);
    tags = visits.map((visit, index) => run.tags[index] ? picture.tag(visit.arrow.arrow, run.tags[index], takenBefore(index)) : null);
    picture.draw();
    fitQuotes(document);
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
    live = null;
    kept = {id, recording, place: 0};
    question = id;
    player.setAttribute("aria-label", recordedName);
    fill(steps, run, recording.question.question);
    at = Math.min(place, visits.length);
    // why: the live region starts empty, as on a fresh visit. `show` then names the step
    // only when the address asked for one. A screen reader doesn't read out an emptied
    // region, and the list itself says which question the visitor chose.
    said = null;
    setText(region, "");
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
    for (const emptied of [captions, part("answer-text"), part("answer-sources"), facts]) emptied.replaceChildren();
    for (const emptied of [part("question-text"), part("recording-count"), region]) setText(emptied, "");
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

  // ------------------------------------------------------------------------------------
  // A live run.

  /**
   * Show how a live run ended, once: the whole run with its answer, or the steps that
   * arrived before it stopped. Then show the step on screen.
   * why: this is the one moment a live run changes the page's layout. The panels of the
   * whole run and the answer take their room together.
   */
  function conclude() {
    stop();
    // What a screen reader hears of the ending, when this call is the one that shows it.
    let heard = null;
    if (!live.concluded) {
      const {finished, gateway, allowance, message, unreadable} = live.ended;
      live.concluded = true;
      let stopped = message;
      if (!stopped) {
        try {
          const recording = {
            header: {prompt_version: finished.prompt_version, data_version: finished.data_version},
            question: {question: live.text},
            events: live.events, answer: finished.answer, trace: finished.trace, tool_evidence: finished.tool_evidence,
          };
          // why: all of it is made before the page changes, because a last line that the
          // page can't read makes one of these throw.
          const steps = visitsOf(recording);
          const run = describeRun({recording, visits: steps, board, chunks, titles,
            live: liveFacts({finished, gateway, visits: steps, reviewOn: live.reviewOn, allowance})});
          fill(steps, run, live.text);
          live.whole = true;
          at = visits.length;
          heard = WORDS.liveEnded;
        } catch {
          stopped = unreadable;
        }
      }
      if (stopped) {
        live.stopped = true;
        live.stream.stopped();
        part("answer-text").replaceChildren(words("p", WORDS.noAnswer), stopped);
        part("answer-sources").replaceChildren();
        facts.replaceChildren(liveFacts({finished: null, gateway, visits, reviewOn: live.reviewOn, allowance}));
        heard = stopped.textContent;
      }
    }
    show();
    // why: `show` names the step when the step has just changed. The ending is said after
    // it, so that it is what a screen reader reads out.
    if (heard !== null) setText(region, heard);
  }

  /** Says whether the step on screen is the last of a live run that has ended, and not yet shown as ended. */
  const atTheEnd = () => live !== null && live.ended !== null && at === visits.length;

  /**
   * While the visitor follows a live run, move to the next step that has arrived, once the
   * step on screen has had its reading time. With no next step yet, do nothing: the next
   * step's arrival calls this again. At the last step of a run that has ended, show how it
   * ended.
   */
  function follow() {
    if (!following || timer !== null) return;
    if (at === visits.length) {
      if (live.ended) conclude();
      return;
    }
    timer = setTimeout(() => {
      timer = null;
      at += 1;
      dueAt = performance.now() + READING_MS / pace;
      if (atTheEnd()) {
        conclude();
      } else {
        show();
        follow();
      }
    }, Math.max(0, dueAt - performance.now()));
  }

  /**
   * Start a live run on the page, in place of what the player showed: `text` is the
   * question as sent, and `reviewOn` says whether answer review is on for it. The player
   * shows, with no step yet, and follows the run.
   */
  stage.begin = (text, reviewOn) => {
    if (!live) kept.place = at;
    stop();
    const stream = describeStream(board), reader = visitReader();
    live = {text, reviewOn, events: [], reader, stream, ended: null, concluded: false, whole: false, stopped: false};
    visits = reader.visits;
    tags = [];
    at = 0;
    for (const shown of [player, facts]) shown.hidden = false;
    player.setAttribute("aria-label", WORDS.livePlayer);
    setText(part("question-text"), text);
    panel.replaceChildren(...stream.panels);
    captions.replaceChildren(...stream.captions);
    for (const emptied of [part("answer-text"), part("answer-sources"), facts]) emptied.replaceChildren();
    picture.clearTags();
    picture.draw();
    said = null;
    setText(region, "");
    following = true;
    dueAt = 0;
    show();
    // why: the forms that sent the question stand above the player, and on a phone they
    // fill the screen. So the run starts with its question and the loop in view.
    part("question-text").parentElement.scrollIntoView({block: "start"});
  };

  /**
   * Take the next step event of the live run. Throws an Error for an event that names a
   * step or an arrow that the loop doesn't hold, or that comes out of order.
   */
  stage.event = event => {
    if (typeof event.step === "string" && !board.steps.has(event.step)) throw new Error("The loop has no such step.");
    if (event.event === "arrow_taken" && !board.arrows.has(event.arrow)) throw new Error("The loop has no such arrow.");
    live.events.push(event);
    const visit = live.reader.read(event);
    // A step that started can now be shown, and Continue can lead to it. A step that
    // finished changes what its own panel says.
    if (!visit || visit.tookMs !== null && visit.place !== at) return;
    show();
    follow();
  };

  /**
   * The live run's reply has ended. `finished` is its `run_finished` line and `gateway` its
   * `gateway_finished` line, each null when it didn't come. `allowance` is the allowance
   * left as the page shows it, or null. `message` is an element that says how a run without
   * an answer stopped, or null for a run that gave one. `unreadable` is the element to show
   * when the page can't read the answer's line.
   *
   * The page shows the ending once the visitor has seen every step that arrived.
   */
  stage.end = ended => {
    live.ended = ended;
    if (at === visits.length && timer === null) conclude();
  };

  play.addEventListener("click", () => {
    // After a recording failed to load, the page holds no question to play.
    if (!visits.length && !live) return;
    if (arriving()) {
      // A live run: Pause stops the page moving on, and the steps go on arriving. Play
      // moves on at once to the next step that has arrived.
      if (playing()) {
        stop();
      } else {
        if (live.stopped && at === visits.length) at = 0;
        following = true;
        dueAt = performance.now();
        follow();
      }
    } else if (timer !== null) {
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
  // Continue pauses the question and moves one step on. In a live run it leads only to a
  // step that has arrived.
  next.addEventListener("click", () => {
    if (at === visits.length) return;
    stop();
    if (!live) revealLoop();
    at += 1;
    if (atTheEnd()) conclude();
    else show();
  });
  speed.addEventListener("change", () => {
    const chosen = Number(speed.value);
    if (following) {
      // why: a new speed applies at once. What is left of this step's reading time was
      // worked out at the old speed, and is waited at the new one.
      const now = performance.now();
      dueAt = now + Math.max(0, dueAt - now) * pace / chosen;
      clearTimeout(timer);
      timer = null;
      pace = chosen;
      follow();
    } else if (timer !== null) {
      // why: a new speed applies at once. What is left of this step's stay is worked out
      // at the old speed, then waited at the new one.
      remaining = Math.max(0, remaining - (performance.now() - since) * pace);
      stop();
      pace = chosen;
      wait();
    }
    pace = chosen;
  });
  picker.addEventListener("change", choose);
  // A change of mode pauses a question that is playing, and the address takes the mode.
  // Choosing Recorded after a live run brings back the recording that the page showed.
  modeChanged = () => {
    if (live && !modes.isLive()) {
      open(kept.id, kept.recording, kept.place);
    } else if (playing()) {
      stop();
      show();
    } else {
      // why: `show` isn't called here. After a recording failed to load, it would write
      // over what the page says about the failure.
      writeAddress();
    }
  };
  // why: a page that the browser kept while the visitor read a deep dive comes back as it
  // was, and its timers go on. So a run that was playing pauses as the visitor leaves, and
  // waits on the step it had reached.
  let paused = false;
  addEventListener("pagehide", () => {
    paused = playing();
    stop();
  });
  addEventListener("pageshow", event => {
    if (event.persisted && paused) show();
  });
  try {
    open(opensOn, recording, place);
  } finally {
    // why: a live run needs the loop and the policies, which are here by now. It doesn't
    // need the first recording.
    playerReady();
  }
  // why: the visitor may have chosen another question while this one loaded.
  if (picker.value !== opensOn) choose();
}

start().catch(error => {
  playerFailed(error);
  showFailure(error);
  throw error;
});
