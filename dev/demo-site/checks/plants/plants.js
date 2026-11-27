/**
 * Trigger short motion, a late layout shift, an answer that takes its room or a console
 * error on the matching plant.
 */
const transition = document.querySelector("#transitioned");
if (transition) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    transition.classList.add("move");
    transition.animate([{opacity: 1}, {opacity: 0.5}], {duration: 60});
  }));
}

const arrivingEvent = document.querySelector("#arriving-event");
const player = arrivingEvent?.closest("[data-recording-player]");
if (player) {
  // ?far: a tall block pushes the event far below the first screen, where the same shift
  // then happens. Chrome reports it only when the window is as tall as the page.
  const far = new URLSearchParams(location.search).has("far");
  if (far) {
    const tall = document.createElement("div");
    tall.className = "tall";
    arrivingEvent.before(tall);
  }
  player.querySelector("[data-recording-play]").addEventListener("click", () => {
    player.dataset.recordingState = "playing";
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (new URLSearchParams(location.search).has("overflow")) {
        arrivingEvent.classList.add("after-event-overflow");
      } else if ((!location.search || far) && player.querySelector("[data-recording-speed]").value === "4") {
        // why: The plant only shifts when the check chooses the largest enabled speed.
        arrivingEvent.classList.add("after-event");
      }
      player.dataset.recordingState = "finished";
    }));
  });
}

// The answer plant: the answer takes its room, and the words below it move down. The page's
// address chooses what else happens:
// - no query: the words above the answer move down too, at the last step;
// - ?pushed: the answer itself is pushed down, at the last step;
// - ?early: nothing else moves, but the answer takes its room before the last step;
// - ?below: nothing else moves, and the answer takes its room at the last step.
const answerPlant = document.querySelector("#answer-plant");
if (answerPlant) {
  const variant = location.search.slice(1);
  const alsoMoves = {"": "above-moves", pushed: "answer-pushed"}[variant];
  const afterTwoFrames = step => requestAnimationFrame(() => requestAnimationFrame(step));
  const finish = () => {
    answerPlant.dataset.recordingState = "finished";
  };
  answerPlant.querySelector("[data-recording-play]").addEventListener("click", () => {
    answerPlant.dataset.recordingState = "playing";
    afterTwoFrames(() => {
      answerPlant.classList.add("answer-shows", ...alsoMoves ? [alsoMoves] : []);
      if (variant === "early") afterTwoFrames(finish);
      else finish();
    });
  });
}

if (document.querySelector("#console-plant")) console.error("Planted error");
