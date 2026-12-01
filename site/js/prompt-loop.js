/**
 * Runs the loop's picture on the prompt loop's deep dive. It lights the line from the first
 * station to the station on show, and shows that station's explanation in the box beside the
 * loop. Play follows one round, Back and Continue move one station, and a press on a station
 * puts that station on show.
 *
 * The picture is whole without this script. The page's HTML holds the stations, the line,
 * every explanation and every word, and the stylesheet draws them. This script writes no
 * word and no figure, reads no data file and loads no other script. It only sets these marks:
 * - on the loop, the element marked data-ring:
 *   - data-ring-step: the step on show, from 1. A number past the last station is the first
 *     station again, after a full round;
 *   - data-lit: set while part of the line is lit;
 *   - data-playing: set while a round plays;
 *   - data-jump: set for a moment, while the lit line takes a new length at once;
 * - on the station on show: data-state="current", and aria-current="step" on its link. Once
 *   a control or a station has been pressed, the words in it that are marked data-ring-here
 *   lose their hidden attribute, so a screen reader says the station when it changes;
 * - on the explanation of the station on show, marked data-ring-says: data-current. The
 *   stylesheet shows that explanation and hides the others;
 * - on the two parts of the lit line: the length of its one dash, and where the dash starts;
 * - on the Play button's two names: data-current on the one that shows;
 * - on Back: aria-disabled, while the first station is on show before a round.
 * It also scrolls the page, in two cases: to the station on show, when the menu or the
 * controls cover it, and to the box, when a pressed station's explanation is out of sight.
 *
 * A station's link names its explanation's id. An address that ends in that id, such as
 * /prompt-loop/#loop-4, opens the page with that station on show.
 *
 * Nothing here slides or fades. The stylesheet runs the lit line from one station to the
 * next, and base.css stops that when the visitor's computer asks for less motion. The
 * stations then still change one by one.
 */

// How long a station stays on show while a round plays, in milliseconds.
// why: three times --ring-run in prompt-loop.css, the time the lit line takes to reach a
// station. So the line arrives, and the station's name can be read, before the line moves
// on. Watch a round again after changing either.
const STAY_MS = 1500;
// How far apart the points are that the line is measured at, in pixels: first every
// COARSE_PX, then every FINE_PX around the nearest of those.
// why: a dot is about 26 pixels wide. Points 4 pixels apart always find the right stretch of
// the line, and half a pixel puts the lit line's end under the dot's middle.
const COARSE_PX = 4, FINE_PX = 0.5;

/**
 * Returns how far along `rail` the point nearest to (x, y) lies, in pixels from the rail's
 * start. `total` is the rail's whole length. Both use the units of the rail's drawing.
 */
function placeAlong(rail, total, x, y) {
  const gap = at => {
    const point = rail.getPointAtLength(at);
    return (point.x - x) ** 2 + (point.y - y) ** 2;
  };
  let best = 0, least = Infinity;
  const tryAt = at => {
    const found = gap(at);
    if (found < least) [best, least] = [at, found];
  };
  for (let at = 0; at < total; at += COARSE_PX) tryAt(at);
  const [from, to] = [Math.max(0, best - COARSE_PX), Math.min(total, best + COARSE_PX)];
  for (let at = from; at <= to; at += FINE_PX) tryAt(at);
  return best;
}

/**
 * Runs one loop. `stage` holds the loop, marked data-ring, its three controls, marked
 * data-ring-play, data-ring-back and data-ring-continue, and the explanations. Does nothing
 * when the line, a control, or a station's link or dot is missing. A station whose link
 * names no explanation still takes its turn, and the box then shows none.
 */
function runLoop(stage) {
  const ring = stage.querySelector("[data-ring]"), track = ring?.querySelector("svg");
  const rail = track?.querySelector("[data-ring-rail]"), lit = [...(track?.querySelectorAll("[data-ring-lit]") ?? [])];
  const play = stage.querySelector("[data-ring-play]"), back = stage.querySelector("[data-ring-back]");
  const forward = stage.querySelector("[data-ring-continue]"), controls = play?.parentElement;
  const menu = document.querySelector(".site-header");
  // The loop and the box together, or the loop alone on a page with no box.
  const body = stage.querySelector("[data-ring-body]") ?? ring;
  const stations = [...(ring?.querySelectorAll("[data-ring-stop]") ?? [])].map(element => {
    const link = element.querySelector("a");
    return {
      element,
      link,
      dot: element.querySelector("[data-ring-dot]"),
      here: element.querySelector("[data-ring-here]"),
      says: link?.hash ? document.getElementById(link.hash.slice(1)) : null,
    };
  });
  if (!rail || !lit.length || !play || !back || !forward || stations.length < 2) return;
  if (stations.some(({link, dot}) => !link || !dot)) return;

  // `step` is the step on show, as data-ring-step holds it. `places` holds how far along the
  // line each station's dot sits, and `total` is the line's whole length. `pressed` says
  // whether the visitor has pressed a control or a station yet.
  let step = 1, places = [], total = 0, timer = null, inView = true, pressed = false;
  // Whether the stations follow the direction the line is drawn in. They do in a wide loop,
  // and run against it in a narrow one.
  let withLine = true;

  /** Measures the line, and where each station's dot sits on it. */
  function measure() {
    const frame = track.getBoundingClientRect();
    total = rail.getTotalLength();
    places = stations.map(({dot}) => {
      const box = dot.getBoundingClientRect();
      return placeAlong(rail, total, box.left + box.width / 2 - frame.left, box.top + box.height / 2 - frame.top);
    });
    withLine = (places[1] - places[0] + total) % total < total / 2;
  }

  /** Returns the station that step `shown` shows, counted from 0. */
  function stationOf(shown) {
    return (shown - 1) % stations.length;
  }

  /**
   * Lights the line from the first station to the station on show. A full round lights the
   * whole line. The lit part is one dash: its length, and where it starts.
   * why: the dash's pattern repeats once round the line, so a dash that starts before the
   * line's start comes round from its end.
   */
  function light() {
    const first = places[0], reached = places[stationOf(step)];
    const span = withLine ? reached - first : first - reached;
    const length = step > stations.length ? total : (span + total) % total;
    const start = withLine ? first : first - length;
    for (const part of lit) {
      part.style.strokeDasharray = `${length} ${total - length}`;
      part.style.strokeDashoffset = `${-start}`;
    }
    ring.toggleAttribute("data-lit", length > 0);
  }

  /** Returns where the window shows the page: from under the menu to over the controls. */
  function sight() {
    return {top: menu ? menu.getBoundingClientRect().bottom : 0, foot: controls.getBoundingClientRect().top};
  }

  /**
   * Scrolls the station on show into view, when the menu or the controls cover it.
   * why: on a narrow screen the box lies under the loop. A visitor who has scrolled down to
   * the box sees each explanation change there, so the page stays where it is.
   */
  function keepInSight({element, dot, says}) {
    const {top, foot} = sight(), middle = (top + foot) / 2;
    const [name, mark] = [element.getBoundingClientRect(), dot.getBoundingClientRect()];
    if (Math.min(name.top, mark.top) >= top && Math.max(name.bottom, mark.bottom) <= foot) return;
    const words = says?.getBoundingClientRect();
    if (words && words.top >= ring.getBoundingClientRect().bottom && words.top <= middle && words.bottom >= middle) return;
    element.scrollIntoView({block: "center", behavior: "instant"});
  }

  /**
   * Scrolls to the box, when the start of the explanation `says` is out of sight: above the
   * menu, or in the lower half of what the window shows with more of it below the controls.
   * why: on a narrow screen a pressed station's explanation lies under the loop, below the
   * window. The press leads there, as the station's link does when the browser runs no script.
   */
  function bringWords(says) {
    const {top, foot} = sight(), words = says.getBoundingClientRect();
    const whole = words.top >= top && words.bottom <= foot;
    if (!whole && (words.top < top || words.top > (top + foot) / 2)) {
      says.scrollIntoView({block: "start", behavior: "instant"});
    }
  }

  /**
   * Shows step `next`. With `running` true, the stylesheet runs the lit line to its new
   * length. Otherwise the line takes it at once. With `following` true, the station on show
   * is scrolled into view when something covers it.
   */
  function show(next, running, following) {
    step = next;
    ring.dataset.ringStep = step;
    const current = stationOf(step);
    stations.forEach(({element, link, here, says}, index) => {
      if (index === current) {
        element.dataset.state = "current";
        link.setAttribute("aria-current", "step");
      } else {
        delete element.dataset.state;
        link.removeAttribute("aria-current");
      }
      // why: the words are said aloud when they show. Before a press nothing has changed, so
      // the page that has just loaded says nothing.
      if (here) here.hidden = index !== current || !pressed;
      says?.toggleAttribute("data-current", index === current);
    });
    back.setAttribute("aria-disabled", String(step === 1));
    ring.toggleAttribute("data-jump", !running);
    light();
    if (!running) {
      // why: the browser must lay the line out at its new length before it may run again.
      rail.getBoundingClientRect();
      ring.removeAttribute("data-jump");
    }
    if (following) keepInSight(stations[current]);
  }

  /**
   * Moves one station on. After a full round, the next round starts from the first station.
   * `following` is as for `show`.
   */
  function moveOn(following) {
    if (step > stations.length) show(1, false, false);
    show(step + 1, true, following);
  }

  /** Stops a round that plays, and gives the Play button its first name back. */
  function pause() {
    clearTimeout(timer);
    timer = null;
    ring.removeAttribute("data-playing");
    for (const name of play.querySelectorAll("[data-play-label]")) {
      name.toggleAttribute("data-current", name.dataset.playLabel === "play");
    }
  }

  /** Plays on from the station on show, until the line is back at the first station. */
  function start() {
    ring.setAttribute("data-playing", "");
    for (const name of play.querySelectorAll("[data-play-label]")) {
      name.toggleAttribute("data-current", name.dataset.playLabel === "pause");
    }
    // why: the press of Play brings the loop into view, as Back and Continue do. After
    // that, a station is followed only while some of the loop or the box is in view.
    const tick = following => {
      moveOn(following);
      if (step > stations.length) pause();
      else timer = setTimeout(() => tick(inView), STAY_MS);
    };
    tick(true);
  }

  play.addEventListener("click", () => {
    pressed = true;
    if (timer === null) start();
    else pause();
  });
  forward.addEventListener("click", () => {
    pressed = true;
    pause();
    moveOn(true);
  });
  back.addEventListener("click", () => {
    pressed = true;
    pause();
    if (step > 1) show(step - 1, false, true);
  });
  // A press on a station puts it on show, and its explanation in the box.
  stations.forEach(({link, says}, index) => link.addEventListener("click", event => {
    // why: a press with a key held down, or with another button, is the browser's to handle,
    // for example by opening the explanation's address in a new tab. The script leaves it.
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    pressed = true;
    pause();
    show(index + 1, false, false);
    if (says) bringWords(says);
  }));

  /** Puts on show the station whose explanation the page's address names, if it names one. */
  function showNamed() {
    const named = stations.findIndex(({says}) => says?.id && location.hash === `#${says.id}`);
    if (named < 0) return;
    pause();
    show(named + 1, false, false);
  }

  // why: the stations take other places when the loop changes width or height, and when the
  // font arrives. The lit line then takes its new length at once, and the page stays where
  // the reader left it.
  const redraw = () => {
    measure();
    show(step, false, false);
  };
  measure();
  show(1, false, false);
  showNamed();
  addEventListener("hashchange", showNamed);
  new ResizeObserver(redraw).observe(ring);
  document.fonts.ready.then(redraw);
  // why: a round that plays out of sight would scroll the page back to the loop.
  new IntersectionObserver(entries => {
    inView = entries.at(-1).isIntersecting;
    if (!inView) pause();
  }).observe(body);
}

for (const stage of document.querySelectorAll("[data-ring-stage]")) runLoop(stage);
