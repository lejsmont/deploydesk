/** Trigger short motion, a late layout shift or a console error on the matching plant. */
const transition = document.querySelector("#transitioned");
if (transition) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    transition.classList.add("move");
    transition.animate([{opacity: 1}, {opacity: 0.5}], {duration: 60});
  }));
}

const player = document.querySelector("[data-recording-player]");
if (player) {
  const arrivingEvent = document.querySelector("#arriving-event");
  player.querySelector("[data-recording-play]").addEventListener("click", () => {
    player.dataset.recordingState = "playing";
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (new URLSearchParams(location.search).has("overflow")) {
        arrivingEvent.classList.add("after-event-overflow");
      } else if (!location.search && player.querySelector("[data-recording-speed]").value === "4") {
        // why: The plant only shifts when the check chooses the largest enabled speed.
        arrivingEvent.classList.add("after-event");
      }
      player.dataset.recordingState = "finished";
    }));
  });
}

if (document.querySelector("#console-plant")) console.error("Planted error");
